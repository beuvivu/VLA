from __future__ import annotations

import math
from copy import deepcopy

import numpy as np
from scipy.special import logsumexp

from vlm.multi_agent.memory import KnowledgeBaseManager
from vlm.multi_agent.meta import EXPERT_NAMES, POLICY, MetaLearner, mixture_marginals
from vlm.multi_agent.models import AlgorithmEnsemble


class MultiAgentExpert:

    def __init__(self, n: int, k: int, seed: int = 42) -> None:
        self.n, self.k, self.seed = n, k, seed
        self.knowledge = KnowledgeBaseManager(n, k)
        self.ensemble = AlgorithmEnsemble(n, k, seed)
        self.meta = MetaLearner(n, k)

    def _packet(self, marginals: bool = True) -> dict:
        history = self.knowledge.history
        retrieved, matches = self.knowledge.retrieve()
        forecasts = self.ensemble.predict_sync(history, retrieved)
        by_name = {f.name: f for f in forecasts}
        logits = [np.clip(by_name[name].logits, -4, 4).tolist()
                  for name in EXPERT_NAMES[:-1]] + [[0.] * self.n]
        context = self.meta.context(history)
        weights = self.meta.weights()
        distributions = self.meta.distributions(logits)
        return {'logits': logits, 'weights': weights.tolist(), 'context': context,
                'temperature': self.meta.temperature(weights),
                'public': {'mode': 'adaptive',
                           'marginals': mixture_marginals(distributions, weights).tolist() if marginals else None},
                'matches': matches,
                'explanations': [{'expert': f.name, 'evidence': f.evidence} for f in forecasts]}

    def distribution(self) -> tuple[np.ndarray, np.ndarray]:
        packet = self._packet(marginals=False)
        z = self.meta.slot_logits(packet['logits'])
        return np.exp(z - z.max(axis=1, keepdims=True)), np.array(packet['weights'])

    @property
    def slots(self) -> int:
        return len(self.meta.slots)

    def group_log_likelihood(self, expert_log_likelihoods: np.ndarray) -> float:
        if np.asarray(expert_log_likelihoods).shape != (self.slots,):
            raise ValueError('Nhóm đa thuật toán phải có đúng một likelihood cho mỗi cặp tác tử × nhiệt độ.')
        return float(logsumexp(np.log(self.meta.weights()) + expert_log_likelihoods))

    def learn(self, outcome: np.ndarray) -> None:
        row = self.ensemble._history(np.asarray(outcome).reshape(1, -1))[0]
        packet = self._packet()
        labels = np.flatnonzero(row).tolist()
        cycle = self.knowledge.total_observations
        self.meta.update(packet, labels)
        self.ensemble.learn(self.knowledge.history, row)
        self.knowledge.ingest(cycle, labels)

    def report(self) -> dict:
        packet = self._packet(marginals=False)
        evidence = self.meta.evidence()
        return {'observations': self.knowledge.total_observations,
                'weights': dict(zip(EXPERT_NAMES, self.meta.agent_weights(packet['weights']).tolist(), strict=True)),
                'temperature': packet['temperature'],
                'meta_policy': POLICY,
                'log10_gain_vs_uniform': evidence['log_e_value'] / math.log(10),
                'log10_loss_bound_vs_uniform': evidence['loss_bound_vs_uniform_nats'] / math.log(10),
                'context': 'shift' if packet['context'] else 'stable',
                'short_window': self.knowledge.short_window,
                'retained_observations': len(self.knowledge.history),
                'memory_matches': deepcopy(packet['matches']),
                'explanations': deepcopy(packet['explanations']),
                'calibration': self.meta.diagnostics(),
                'evaluation': 'retrospective_prequential_exploratory',
                'scope': 'main_set_only',
                'note': 'Trọng số này tham gia luật dự báo. Độ tin cậy công bố chỉ lấy từ sổ live.'}

    def to_dict(self) -> dict:
        return {'n': self.n, 'k': self.k, 'seed': self.seed,
                'knowledge': self.knowledge.state_dict(), 'ensemble': self.ensemble.state_dict(),
                'meta': self.meta.state_dict()}

    @classmethod
    def from_dict(cls, data: dict, *, n: int, k: int, seed: int) -> MultiAgentExpert:
        if (data['n'], data['k'], data['seed']) != (n, k, seed):
            raise ValueError('Checkpoint nhóm đa thuật toán khác cấu hình.')
        out = cls(n, k, seed)
        out.knowledge.load_state_dict(data['knowledge'])
        out.ensemble.load_state_dict(data['ensemble'])
        out.meta.load_state_dict(data['meta'])
        if out.knowledge.total_observations != out.meta.count or out.ensemble.steps != out.meta.count:
            raise ValueError('Số kỳ học của các lớp không đồng nhất.')
        return out
