from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

from ensemble.ensemble_utils import finalize_blend
from ensemble.pick_diversity import diversified_order
from ml.ml_train import model_trust
from forecast.online_learning import _posterior, _prob, proper_losses
from core.xsmb_domain import baseline_rate

if TYPE_CHECKING:
    from .engine import KnowledgeBaseManager

LAYERS = ("statistical", "probabilistic", "pattern")
LABELS = {"statistical": "Tần suất · n-gram · nhịp",
          "probabilistic": "Bayes · Markov · đồ thị trễ",
          "pattern": "Mạng chuỗi hai tầng · ngữ cảnh",
          "constant": "Mức nền", "incumbent": "Xác suất đang công bố"}
WINDOWS = (10, 30, 180)
GAP_EDGES = (0, 1, 2, 4, 8, 16, 32)
GRAPH_SHRINKAGE = 100
VALIDATION_DRAWS = 365
MIN_VALIDATION_DRAWS = 60
TRAIN_WINDOW = 240
MIN_PATTERN_DRAWS = 90
AGENT_POLICY = 3


@dataclass(frozen=True)
class EnsembleResult:
    probabilities: dict[str, np.ndarray]
    raw: dict[str, np.ndarray]
    diagnostics: dict

    def picks(self, mode: str, weights: dict[str, float], count: int = 5) -> list[dict]:
        own, raw = (sum(weights[name] * vectors[name] for name in LAYERS) for vectors in (self.probabilities, self.raw))
        order = np.lexsort((np.arange(100), -raw, -own))
        rank = np.empty(100)
        rank[order] = np.arange(100)
        chosen = diversified_order(-rank, count) if mode == "loto" else order[:count].tolist()
        return [{"number": n, "raw": {name: float(self.raw[name][n]) for name in LAYERS}} for n in chosen]


@dataclass(frozen=True)
class Walk:
    statistical: np.ndarray
    probabilistic: np.ndarray
    transitions: int
    edges: list[dict]


def feasible(mode: str, values: np.ndarray) -> np.ndarray:
    return _prob(mode, finalize_blend(np.asarray(values, dtype=float), mode))


def validated(mode: str, forecasts: np.ndarray, outcomes: np.ndarray) -> dict:
    base = np.full(100, baseline_rate(mode))
    own = [proper_losses(mode, p, y) for p, y in zip(forecasts, outcomes, strict=True)]
    flat = [proper_losses(mode, base, y) for y in outcomes]
    loss, reference = ({name: float(np.mean([row[name] for row in rows])) for name in ("logloss", "brier")}
                       for rows in (own, flat))
    skill = {name: (reference[name] - loss[name]) / reference[name] for name in loss}
    return {"validation_draws": len(own),
            "validation_logloss": loss["logloss"], "validation_brier": loss["brier"],
            "baseline_validation_logloss": reference["logloss"], "baseline_validation_brier": reference["brier"],
            "validation_skill": skill, "trust": model_trust(skill["logloss"], skill["brier"])}


def trusted(mode: str, raw: np.ndarray, trust: float) -> np.ndarray:
    return feasible(mode, trust * raw + (1.0 - trust) * np.full(100, baseline_rate(mode)))


def strongest_edges(conditional: np.ndarray, support: np.ndarray, active: np.ndarray, prior: np.ndarray) -> list[dict]:
    gains = conditional[active] - prior
    edges = []
    for flat in np.argsort(-gains, axis=None, kind="stable")[:5]:
        a, b = divmod(int(flat), 100)
        edges.append({"from": f"{active[a]:02d}", "to": f"{b:02d}", "support": int(support[active[a]]),
                      "probability": float(conditional[active[a], b]), "descriptive_only": True})
    return edges


def walk(mode: str, y: np.ndarray, dates, first: int) -> Walk:
    n, column, base = len(y), np.arange(100), np.full(100, baseline_rate(mode))
    seen, totals = y.astype(int), np.vstack([np.zeros((1, 100)), y.cumsum(axis=0)])
    next_day = np.diff(np.array(dates, dtype="datetime64[D]")).astype(int) == 1
    last = np.full(100, -1)
    gap_trials, gap_hits = np.zeros((2, len(GAP_EDGES) + 1, 100))
    two_trials, two_hits = np.zeros((2, 4, 100))
    one_trials, one_hits = np.zeros((2, 2, 100))
    together, support, transitions = np.zeros((100, 100)), np.zeros(100), 0
    statistical, probabilistic, edges = [], [], []
    for t in range(n + 1):
        bucket = np.digitize(t - last - 1, GAP_EDGES)
        if t >= first:
            prior = np.mean([_posterior(mode, totals[t] - totals[max(t - w, 0)], min(w, t), base) for w in WINDOWS], axis=0)
            ngram = prior
            if t >= 3 and next_day[t - 2]:
                state = 2 * seen[t - 2] + seen[t - 1]
                ngram = _posterior(mode, two_hits[state, column], two_trials[state, column], prior)
            hazard = _posterior(mode, gap_hits[bucket, column], gap_trials[bucket, column], prior)
            frequency = feasible(mode, .60 * prior + .20 * ngram + .20 * hazard)
            statistical.append(frequency)
            if transitions:
                conditional = (together + GRAPH_SHRINKAGE * frequency) / (support[:, None] + GRAPH_SHRINKAGE)
                active, state = np.flatnonzero(seen[t - 1]), seen[t - 1]
                graph = conditional[active].mean(axis=0)
                markov = _posterior(mode, one_hits[state, column], one_trials[state, column], frequency)
                probabilistic.append(feasible(mode, .5 * markov + .5 * graph))
                if t == n:
                    edges = strongest_edges(conditional, support, active, frequency)
            else:
                probabilistic.append(frequency)
        if t == n:
            break
        gap_trials[bucket, column] += 1
        gap_hits[bucket, column] += y[t]
        last[seen[t] > 0] = t
        if t and next_day[t - 1]:
            state = seen[t - 1]
            transitions += 1
            support += state
            together[state > 0] += y[t]
            one_trials[state, column] += 1
            one_hits[state, column] += y[t]
            if t >= 2 and next_day[t - 2]:
                state = 2 * seen[t - 2] + state
                two_trials[state, column] += 1
                two_hits[state, column] += y[t]
    return Walk(np.array(statistical), np.array(probabilistic), transitions, edges)


class AlgorithmEnsemble:

    def __init__(self, knowledge: KnowledgeBaseManager) -> None:
        self.knowledge = knowledge

    def temporal_features(self, mode: str) -> tuple[np.ndarray, np.ndarray]:
        y = self.knowledge.outcomes[mode]
        n = len(y)
        csum = np.vstack([np.zeros((1, 100)), y.cumsum(axis=0)])
        first = max(2, n - TRAIN_WINDOW)
        indices = np.arange(first, n + 1)
        rates = []
        for window in (10, 30, 180):
            start = np.maximum(indices - window, 0)
            span = indices - start
            rates.append((csum[indices] - csum[start] + 100 * baseline_rate(mode)) /
                         (span[:, None] + 100))
        heat = np.zeros((n + 1, 100))
        last = np.full(100, -np.inf)
        for t in range(n + 1):
            heat[t] = np.exp(-(t - last) / 30)
            if t < n:
                last[y[t] > 0] = t
        analog = np.array([self.knowledge.analog_probability(mode, int(t)) for t in indices])
        blocks = [*rates, y[indices - 1], y[indices - 2], heat[indices], analog]
        numbers = np.arange(100)
        blocks += [np.broadcast_to(numbers // 10 / 9, rates[0].shape),
                   np.broadcast_to(numbers % 10 / 9, rates[0].shape)]
        return np.stack(blocks, axis=2), indices

    def frequency_and_transition(self, mode: str) -> tuple[tuple[np.ndarray, np.ndarray, dict], ...]:
        y = self.knowledge.outcomes[mode]
        first = min(len(y), max(len(y) - VALIDATION_DRAWS, WINDOWS[-1]))
        path = walk(mode, y, self.knowledge.frame["date"], first)
        about = ({"windows": list(WINDOWS), "ngram_order": 2,
                  "cycle": "Hazard có co Bayes theo nhóm độ gan", "history_draws": len(y)},
                 {"transitions": path.transitions, "edges": path.edges,
                  "prior": "Tác tử thống kê", "shrinkage": GRAPH_SHRINKAGE})
        return tuple(self._published(mode, raw, y[first:], info)
                     for raw, info in zip((path.statistical, path.probabilistic), about, strict=True))

    @staticmethod
    def _published(mode: str, raw: np.ndarray, outcomes: np.ndarray, info: dict) -> tuple[np.ndarray, np.ndarray, dict]:
        if len(outcomes) < MIN_VALIDATION_DRAWS:
            measured = {"status": "insufficient_history", "validation_draws": len(outcomes),
                        "minimum": MIN_VALIDATION_DRAWS, "trust": 0.0}
        else:
            measured = {"status": "fitted", **validated(mode, raw[:-1], outcomes)}
        return trusted(mode, raw[-1], measured["trust"]), raw[-1], {**info, **measured, "policy": AGENT_POLICY}

    def pattern(self, mode: str) -> tuple[np.ndarray, np.ndarray, dict]:
        base = np.full(100, baseline_rate(mode))
        n = len(self.knowledge.frame)
        if n < MIN_PATTERN_DRAWS:
            return base, base, {"status": "insufficient_history", "draws": n,
                                "minimum": MIN_PATTERN_DRAWS, "trust": 0.0, "policy": AGENT_POLICY}
        features, indices = self.temporal_features(mode)
        train_x = features[:-1]
        train_y = self.knowledge.outcomes[mode][indices[:-1]]
        split = len(train_x) - 30
        if split < 30 or np.unique(train_y[:split]).size < 2:
            return base, base, {"status": "insufficient_classes", "trust": 0.0, "policy": AGENT_POLICY}
        trials = []

        def fit(alpha: float, x: np.ndarray, y: np.ndarray):
            scaler = StandardScaler().fit(x.reshape(-1, x.shape[-1]))
            model = MLPClassifier(hidden_layer_sizes=(24, 12), alpha=alpha,
                                  max_iter=35, batch_size=512, shuffle=False,
                                  early_stopping=False, random_state=17)
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always", ConvergenceWarning)
                model.fit(scaler.transform(x.reshape(-1, x.shape[-1])), y.reshape(-1))
            converged = not any(isinstance(w.message, ConvergenceWarning) for w in captured)
            return scaler, model, converged

        def predict(scaler, model, x: np.ndarray) -> np.ndarray:
            raw = model.predict_proba(scaler.transform(x.reshape(-1, x.shape[-1])))[:, 1]
            return np.array([feasible(mode, row) for row in raw.reshape(-1, 100)])

        for alpha in (1.0, 10.0):
            scaler, model, _ = fit(alpha, train_x[:split], train_y[:split])
            trials.append((validated(mode, predict(scaler, model, train_x[split:]), train_y[split:]), alpha))
        measured, alpha = min(trials, key=lambda row: (row[0]["validation_logloss"], row[1]))
        scaler, model, converged = fit(alpha, train_x, train_y)
        raw = predict(scaler, model, features[-1:])[0]
        return trusted(mode, raw, measured["trust"]), raw, {
            "status": "fitted", "hidden_layers": [24, 12], "alpha": alpha, **measured, "policy": AGENT_POLICY,
            "training_draws": len(train_x), "training_until": str(self.knowledge.frame.iloc[-1]["date"]),
            "converged": converged, "retrieval_feature": True, "validation_is_prospective": False}

    def predict(self, mode: str, incumbent: np.ndarray) -> EnsembleResult:
        _prob(mode, incumbent)
        agents = (*self.frequency_and_transition(mode), self.pattern(mode))
        return EnsembleResult(*(dict(zip(LAYERS, column, strict=True)) for column in zip(*agents, strict=True)))
