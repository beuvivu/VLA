from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from core.path_models import build_daily_targets
from stats.markov_stats import build_markov_chain, compute_markov_for_loto
from stats.number_dynamics import lag_dependency_table


def test_exclusive_markov_chain_counts_smoothing_and_row_sums() -> None:
    chain = build_markov_chain([0, 1, 0, 1, 1], alpha=1.0, states=[0, 1])

    np.testing.assert_array_equal(chain.transition_counts, [[0, 2], [1, 1]])
    np.testing.assert_array_equal(chain.outgoing_counts, [2, 2])
    np.testing.assert_allclose(chain.transition_probabilities, [[0.25, 0.75], [0.5, 0.5]])
    np.testing.assert_allclose(chain.transition_probabilities.sum(axis=1), 1.0)


def test_markov_smoothing_assigns_uniform_probability_to_unseen_state() -> None:
    chain = build_markov_chain([0], alpha=0.5, states=[0, 1, 2])
    np.testing.assert_allclose(chain.transition_probabilities[1], [1 / 3] * 3)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"alpha": True},
        {"alpha": "1"},
        {"states": [0, 1.5]},
    ],
)
def test_exclusive_markov_chain_rejects_ambiguous_numeric_types(
    kwargs: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        build_markov_chain([0, 1], **kwargs)

    with pytest.raises(ValueError, match="observations"):
        build_markov_chain([0, 1.5])


def test_the_repeat_table_is_the_one_day_row_of_the_lag_table_in_evidence_order() -> None:
    rng = np.random.default_rng(17)
    draws = pd.DataFrame(rng.integers(0, 100, (400, 27)), columns=["special", *(f"p{i}" for i in range(26))])
    draws.insert(0, "date", pd.date_range("2025-01-01", periods=400, freq="D"))
    table = compute_markov_for_loto(draws)
    assert table["p_value"].is_monotonic_increasing and not table["lift"].is_monotonic_decreasing
    _, targets, _ = build_daily_targets(draws)
    hit = np.zeros((400, 100), dtype=np.int8)
    for t, numbers in enumerate(targets):
        hit[t, [int(x) for x in numbers]] = 1
    lag = lag_dependency_table(hit, (1,)).query("state == 1").set_index("number")
    ours = table.set_index("number").loc[lag.index]
    for mine, other in {"prev1_curr1": "count", "prev1_total": "base_count", "baseline_rate": "baseline_rate",
                        "p_value": "p_value"}.items():
        np.testing.assert_allclose(ours[mine].to_numpy(dtype=float), lag[other].to_numpy(dtype=float), rtol=1e-12)
    assert table["q_value_fdr"].min() > 0.05
    np.testing.assert_allclose(table["posterior_rate"], table["baseline_rate"], rtol=2e-3)


@pytest.mark.parametrize(
    ("alpha", "beta"),
    [
        (float("nan"), 1.0),
        (1.0, float("inf")),
        (-1.0, 1.0),
        (0.0, 0.0),
        (True, 1.0),
    ],
)
def test_binary_markov_rejects_invalid_smoothing(alpha: float, beta: float) -> None:
    with pytest.raises(ValueError, match="alpha"):
        compute_markov_for_loto(pd.DataFrame(), alpha=alpha, beta=beta)
