from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from stats.number_dynamics import build_dynamics_signal, lag_dependency_table, transition_posterior


def _synthetic_loto(days: int = 240) -> np.ndarray:
    rng = np.random.default_rng(7)
    hit = (rng.random((days, 100)) < 0.16).astype(np.int8)
    for t in range(days - 1):
        if hit[t, 12]:
            hit[t + 1, 34] = 1
    return hit


def _dates(days: int) -> pd.DatetimeIndex:
    return pd.date_range("2025-01-01", periods=days, freq="D")


def test_transition_matrix_recovers_injected_relationship() -> None:
    hit = _synthetic_loto()
    _, lift, trials, _, kappa = transition_posterior(hit, prior_strength=30.0)
    assert kappa.shape == (100,)
    assert (kappa == 30.0).all()
    assert lift.shape == (100, 100)
    assert trials[12] > 20
    assert lift[12, 34] > 1.15


def test_the_lag_table_counts_each_state_against_the_numbers_own_rate() -> None:
    hit = _synthetic_loto(90)
    table = lag_dependency_table(hit, (1, 7))
    assert len(table) == 100 * 2 * 2
    for row in table.sample(80, random_state=1).to_dict("records"):
        number, lag = int(row["number"]), int(row["lag"])
        pairs = [(hit[t, number], hit[t + lag, number]) for t in range(90 - lag)]
        after = [later for earlier, later in pairs if earlier == row["state"]]
        assert (row["count"], row["base_count"]) == (sum(after), len(after))
        assert row["baseline_rate"] == pytest.approx(sum(later for _, later in pairs) / len(pairs))
        if after:
            assert row["conditional_rate"] == pytest.approx(sum(after) / len(after))


def test_a_planted_repeat_is_the_strongest_row_and_noise_reads_the_base() -> None:
    hit = (np.random.default_rng(11).random((600, 100)) < 0.24).astype(np.int8)
    fair = lag_dependency_table(hit)
    assert fair["q_value_fdr"].min() > 0.05
    np.testing.assert_allclose(fair["lift"], 1.0, atol=2e-3)
    for t in range(7, 600):
        hit[t, 58] = hit[t - 7, 58] if t % 10 else hit[t, 58]
    top = lag_dependency_table(hit).sort_values("p_value", kind="stable").iloc[0]
    assert (int(top["number"]), int(top["lag"]), int(top["state"])) == (58, 7, 1)
    assert top["q_value_fdr"] < 0.01 and top["conditional_rate"] > 2 * top["baseline_rate"]


def test_loto_dynamics_outputs_are_finite_and_bounded() -> None:
    hit = _synthetic_loto()
    artifacts = build_dynamics_signal(hit, dates=_dates(len(hit)), mode="loto")
    current = artifacts.current.sort_values("number")
    assert len(current) == 100
    assert artifacts.transition_prob.shape == (100, 101)
    assert artifacts.transition_lift.shape == (100, 101)
    assert artifacts.cooccurrence_phi.shape == (100, 101)
    assert len(artifacts.lag_dependency) == 100 * 2 * 6
    assert np.isfinite(current["prob"].to_numpy()).all()
    assert ((current["prob"] > 0) & (current["prob"] < 1)).all()
    assert 0.15 <= artifacts.diagnostics["global_dynamics_reliability"] <= 0.80
    assert artifacts.diagnostics["calendar_contiguous"] is True


def test_de_dynamics_is_a_normalized_distribution() -> None:
    days = 320
    sequence = np.array([(7 * t + 13) % 100 for t in range(days)], dtype=int)
    hit = np.zeros((days, 100), dtype=np.int8)
    hit[np.arange(days), sequence] = 1

    artifacts = build_dynamics_signal(hit, dates=_dates(days), mode="de")
    p = artifacts.current.sort_values("number")["prob"].to_numpy(dtype=float)
    assert np.isfinite(p).all()
    assert np.isclose(p.sum(), 1.0, atol=1e-10)
    assert (p > 0).all()


def test_cooccurrence_phi_is_symmetric_with_unit_diagonal() -> None:
    hit = _synthetic_loto()
    artifacts = build_dynamics_signal(hit, dates=_dates(len(hit)), mode="loto")
    phi = artifacts.cooccurrence_phi.drop(columns=["source"]).to_numpy(dtype=float)
    assert np.allclose(phi, phi.T, atol=1e-12)
    assert np.allclose(np.diag(phi), 1.0, atol=1e-12)
    assert np.nanmax(np.abs(phi)) <= 1.0 + 1e-12


def test_dynamics_rejects_missing_calendar_day() -> None:
    hit = _synthetic_loto(40)
    dates = _dates(41).delete(20)
    with pytest.raises(ValueError, match="requires contiguous calendar days"):
        build_dynamics_signal(hit, dates=dates, mode="loto")


def test_dynamics_rejects_date_hit_length_mismatch() -> None:
    hit = _synthetic_loto(40)
    with pytest.raises(ValueError, match="date/hit length mismatch"):
        build_dynamics_signal(hit, dates=_dates(39), mode="loto")
