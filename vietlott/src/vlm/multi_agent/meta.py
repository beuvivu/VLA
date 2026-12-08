from __future__ import annotations

import math
import copy
from collections.abc import Sequence
from numbers import Integral

import numpy as np
from scipy.special import logsumexp

from .models import SubsetDistribution


EXPERT_NAMES = ('statistical', 'bayesian_markov_graph', 'temporal_neural', 'uniform')
POLICY = 2
TEMPERATURES = (1., 2., 4., 8., 16., 32., 64.)
SHARE = 2e-4
UNIFORM_PRIOR = .5


def mixture_log_prob(distributions: Sequence[SubsetDistribution], weights: Sequence[float],
                     outcome: Sequence[int]) -> float:
    values = np.array([math.log(float(w)) + d.log_prob(outcome)
                       for w, d in zip(weights, distributions, strict=True) if float(w) > 0])
    return min(0.0, float(np.logaddexp.reduce(values)))


def mixture_marginals(distributions: Sequence[SubsetDistribution], weights: Sequence[float]) -> np.ndarray:
    return sum((float(w) * d.marginals for w, d in zip(weights, distributions, strict=True)),
               start=np.zeros(len(distributions[0].marginals)))


def fixed_share_bound(cycles: int, share: float = SHARE, uniform_prior: float = UNIFORM_PRIOR) -> float:
    return math.log(1 / uniform_prior) + max(0, cycles - 1) * -math.log1p(-share)


class MetaLearner:

    def __init__(self, n: int, k: int) -> None:
        self.n, self.k = n, k
        self.temperatures = TEMPERATURES
        self.share = SHARE
        agents = len(EXPERT_NAMES) - 1
        self.slots = tuple((agent, temperature) for agent in range(agents) for temperature in self.temperatures)
        self.slots += ((agents, 1.),)
        self.prior = np.full(len(self.slots), (1 - UNIFORM_PRIOR) / (len(self.slots) - 1))
        self.prior[-1] = UNIFORM_PRIOR
        self.log_weights = np.log(self.prior)
        self.count = 0
        self.log_e_value = 0.0
        self.records: list[dict] = []
        self.expert_brier = np.zeros(len(EXPERT_NAMES))
        self.agent_log_loss = np.zeros(len(EXPERT_NAMES))
        self.alpha, self.minimum_evidence = .05, 64
        self._cache: tuple[bytes, list[SubsetDistribution]] | None = None

    @property
    def uniform_log_loss(self) -> float:
        return math.log(math.comb(self.n, self.k))

    def context(self, history: np.ndarray) -> int:
        if len(history) < 40:
            return 0
        distance = np.abs(history[-20:].mean(axis=0) - history[-40:-20].mean(axis=0)).sum() / (2 * self.k)
        return int(distance > .25)

    def weights(self) -> np.ndarray:
        return np.exp(self.log_weights - logsumexp(self.log_weights))

    def agent_weights(self, weights: Sequence[float] | None = None) -> np.ndarray:
        values = self.weights() if weights is None else np.asarray(weights, dtype=float)
        out = np.zeros(len(EXPERT_NAMES))
        np.add.at(out, [agent for agent, _ in self.slots], values)
        return out

    def temperature(self, weights: Sequence[float] | None = None) -> float:
        values = (self.weights() if weights is None else np.asarray(weights, dtype=float))[:-1]
        if values.sum() <= 0:
            return 1.
        logs = np.log([temperature for _, temperature in self.slots[:-1]])
        return float(np.exp(values @ logs / values.sum()))

    def slot_logits(self, logits: Sequence[Sequence[float]]) -> np.ndarray:
        rows = np.asarray(logits, dtype=float)
        if rows.shape != (len(EXPERT_NAMES), self.n):
            raise ValueError('Meta-learner needs one logit row per expert.')
        return np.stack([rows[agent] / temperature for agent, temperature in self.slots])

    def distributions(self, logits: Sequence[Sequence[float]]) -> list[SubsetDistribution]:
        rows = self.slot_logits(logits)
        key = rows.tobytes()
        if self._cache is None or self._cache[0] != key:
            self._cache = (key, [SubsetDistribution(row, self.k) for row in rows])
        return list(self._cache[1])

    def evidence(self) -> dict:
        recent = self.records[-64:]
        gain = float(np.mean([r['shadow_log_gain'] for r in recent])) if recent else 0.0
        enabled = (self.count >= self.minimum_evidence
                   and self.log_e_value >= math.log(1 / self.alpha) and gain > 0)
        return {'cycles_scored': self.count, 'log_e_value': self.log_e_value,
                'log_e_threshold': math.log(1 / self.alpha), 'alpha': self.alpha,
                'minimum_cycles': self.minimum_evidence, 'recent_shadow_mean_log_gain': gain,
                'adaptive_enabled': bool(enabled),
                'loss_bound_vs_uniform_nats': fixed_share_bound(self.count, self.share),
                'null_hypothesis': 'Every next k-subset is conditionally uniform.',
                'interpretation': 'Evidence against the null; not future accuracy or profit.'}

    def diagnostics(self) -> dict:
        if not self.records:
            return {'sample_cycles': 0, 'calibration_status': 'insufficient_evidence'}
        probabilities = np.array([r['marginals'] for r in self.records])
        outcomes = np.array([r['target'] for r in self.records])
        bins = []
        edges = np.linspace(0.0, 1.0, 11)
        membership = np.minimum(np.searchsorted(edges, probabilities, side='right') - 1, 9)
        for index, (left, right) in enumerate(zip(edges[:-1], edges[1:], strict=True)):
            mask = membership == index
            if mask.any():
                bins.append({'lower': float(left), 'upper': float(min(1, right)),
                             'label_observations': int(mask.sum()),
                             'mean_probability': float(probabilities[mask].mean()),
                             'observed_rate': float(outcomes[mask].mean())})
        return {'sample_cycles': len(self.records),
                'mean_log_loss': float(np.mean([r['log_loss'] for r in self.records])),
                'mean_brier': float(np.mean([r['brier'] for r in self.records])),
                'calibration_bins': bins,
                'calibration_status': 'empirical_only_no_calibration_guarantee',
                'note': 'Labels within a cycle are dependent; bin counts are not independent trials.'}

    def update(self, pending: dict, outcome: Sequence[int]) -> dict:
        target = np.zeros(self.n)
        target[list(outcome)] = 1
        weights = np.asarray(pending['weights'], dtype=float)
        if weights.shape != (len(self.slots),) or not np.isfinite(weights).all() or (weights < 0).any():
            raise ValueError('Frozen meta-learner weights do not match the slot contract.')
        weights = weights / weights.sum()
        distributions = self.distributions(pending['logits'])
        slot_log_prob = np.array([d.log_prob(outcome) for d in distributions])
        with np.errstate(divide='ignore'):
            joint = np.log(weights) + slot_log_prob
        mixture = float(logsumexp(joint))
        shadow_loss = -min(0.0, mixture)
        posterior = np.exp(joint - mixture)
        self.log_weights = np.log((1 - self.share) * posterior + self.share * self.prior)
        agent_of = np.array([agent for agent, _ in self.slots])
        agent_marginals = np.zeros((len(EXPERT_NAMES), self.n))
        for agent in range(len(EXPERT_NAMES)):
            mask = agent_of == agent
            local = weights[mask]
            if local.sum() > 0:
                local = local / local.sum()
                self.agent_log_loss[agent] -= float(logsumexp(np.log(np.maximum(local, 1e-300)) + slot_log_prob[mask]))
                agent_marginals[agent] = mixture_marginals([d for d, m in zip(distributions, mask, strict=True) if m], local)
            else:
                agent_marginals[agent] = np.full(self.n, self.k / self.n)
        self.expert_brier = .98 * self.expert_brier + .02 * np.mean((agent_marginals - target) ** 2, axis=1)
        issued = pending['public']
        actual_loss = shadow_loss if issued['mode'] == 'adaptive' else self.uniform_log_loss
        brier = float(np.mean((np.array(issued['marginals']) - target) ** 2))
        gain = self.uniform_log_loss - shadow_loss
        self.log_e_value += gain
        self.count += 1
        record = {'log_loss': float(actual_loss), 'brier': brier, 'shadow_log_gain': float(gain),
                  'marginals': issued['marginals'], 'target': target.tolist()}
        self.records.append(record)
        self.records = self.records[-256:]
        return {'log_loss': float(actual_loss), 'brier': brier, 'shadow_log_gain': float(gain),
                'updated_weights': dict(zip(EXPERT_NAMES, self.agent_weights().tolist(), strict=True)),
                'confidence_matrix': {
                    name: {'cumulative_log_loss': float(self.agent_log_loss[j]),
                           'ewma_brier': float(self.expert_brier[j])}
                    for j, name in enumerate(EXPERT_NAMES)},
                'next_temperature': self.temperature(), 'evidence': self.evidence()}

    def state_dict(self) -> dict:
        return {'policy': POLICY, 'log_weights': self.log_weights.tolist(),
                'count': self.count, 'log_e_value': self.log_e_value, 'records': copy.deepcopy(self.records),
                'expert_brier': self.expert_brier.tolist(), 'agent_log_loss': self.agent_log_loss.tolist()}

    def load_state_dict(self, state: dict) -> None:
        try:
            if state.get('policy') != POLICY:
                raise ValueError('Meta-learner checkpoint is from an older policy; refit from history.')
            log_weights = np.array(state['log_weights'], dtype=float)
            brier = np.array(state['expert_brier'], dtype=float)
            agent_loss = np.array(state['agent_log_loss'], dtype=float)
            count, log_e = state['count'], float(state['log_e_value'])
            records = copy.deepcopy(state['records'])
            if (log_weights.shape != (len(self.slots),) or brier.shape != (len(EXPERT_NAMES),)
                    or agent_loss.shape != (len(EXPERT_NAMES),)
                    or not np.isfinite(log_weights).all() or not np.isclose(logsumexp(log_weights), 0., atol=1e-9)
                    or not all(np.isfinite(a).all() and (a >= 0).all() for a in (brier, agent_loss))
                    or (brier > 1).any() or not math.isfinite(log_e)
                    or isinstance(count, bool) or not isinstance(count, Integral) or count < 0
                    or not isinstance(records, list) or len(records) != min(count, 256)):
                raise ValueError('Invalid meta-learner checkpoint.')
            for record in records:
                probabilities = np.array(record['marginals'], dtype=float)
                target = np.array(record['target'], dtype=float)
                metrics = [record['log_loss'], record['brier'], record['shadow_log_gain']]
                if (probabilities.shape != (self.n,) or target.shape != (self.n,)
                        or not np.isfinite(probabilities).all() or not np.isfinite(metrics).all()
                        or (probabilities < 0).any() or (probabilities > 1).any()
                        or not np.isclose(probabilities.sum(), self.k)
                        or not np.isin(target, (0, 1)).all() or target.sum() != self.k
                        or record['log_loss'] < -1e-10 or not 0 <= record['brier'] <= 1):
                    raise ValueError('Invalid prospective diagnostic record.')
        except (KeyError, TypeError, OverflowError, AttributeError) as error:
            raise ValueError('Malformed meta-learner checkpoint.') from error
        self.log_weights, self.expert_brier, self.agent_log_loss = log_weights, brier, agent_loss
        self.count, self.log_e_value, self.records = int(count), log_e, records
