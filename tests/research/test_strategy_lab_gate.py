from __future__ import annotations

from math import comb

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from core.xsmb_domain import baseline_rate
from research.strategy_lab import evaluate_lab, fair_tail, gate, registry
from stats.statistical_corrections import benjamini_hochberg

WARMUP = 180
EARLY, LATE = 1500, 500
REPEAT = "Đặc Biệt lặp lại"


def _history(early: int, late: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    days = WARMUP + 1 + EARLY + LATE
    rng = np.random.default_rng(20261225)
    values = rng.integers(0, 100, size=(days, 27))
    step = rng.integers(1, 100, size=days)
    start = WARMUP + 1
    step[start + np.linspace(0, EARLY - 1, early).astype(int)] = 0
    step[start + EARLY + np.linspace(0, LATE - 1, late).astype(int)] = 0
    values[:, 0] = np.cumsum(step) % 100
    dates = pd.date_range("2020-01-01", periods=days, freq="D")
    two = pd.DataFrame(values, columns=["special", "prize1", *[f"p{j}" for j in range(2, 27)]])
    two.insert(0, "date", dates)
    seen = np.zeros((days, 100), dtype=int)
    seen[np.arange(days)[:, None], values] = 1
    sparse = pd.DataFrame(seen, columns=range(100))
    sparse.insert(0, "date", dates)
    return two, sparse


def _repeat_row(early: int, late: int) -> tuple[pd.Series, pd.DataFrame]:
    table, _, _ = evaluate_lab(*_history(early, late), mode="de", warmup=WARMUP)
    row = table.set_index("strategy").loc[REPEAT]
    assert (row["full_hits"], row["full_active_days"]) == (early + late, EARLY + LATE)
    assert (row["recent_hits"], row["recent_active_days"]) == (late, LATE)
    return row, table


def test_a_lucky_last_quarter_is_not_enough() -> None:
    row, table = _repeat_row(early=15, late=15)
    recent_q = benjamini_hochberg(table["recent_p_value"].to_numpy())[table["strategy"].eq(REPEAT)]
    assert recent_q[0] < 0.01 and row["recent_lift"] == pytest.approx(3.0)
    assert not row["research_gate_pass"]
    assert not table["research_gate_pass"].any()


def test_a_rule_that_works_all_along_is_found() -> None:
    row, table = _repeat_row(early=45, late=15)
    assert row["full_lift"] == pytest.approx(3.0)
    assert row["full_p_value"] == pytest.approx(stats.binom.sf(59, 2000, 0.01), rel=1e-3)
    assert row["research_gate_pass"]
    assert table.iloc[0]["strategy"] == REPEAT


def test_a_rule_that_stopped_working_is_not_passed() -> None:
    row, _ = _repeat_row(early=60, late=3)
    assert row["full_q_value_fdr"] < 1e-6 and row["full_lift"] > 3.0
    assert row["recent_lift"] == pytest.approx(0.6)
    assert not row["research_gate_pass"]


@pytest.mark.parametrize(("mode", "effect"), [("loto", 0.005), ("de", 0.0007)])
def test_each_condition_of_the_gate_can_stop_a_rule(mode: str, effect: float) -> None:
    good = {"full_q_value_fdr": 0.01, "full_lift": 1.03, "full_effect": effect, "recent_lift": 1.001}
    rows = [good, {**good, "full_q_value_fdr": 0.0101}, {**good, "full_lift": 1.0299},
            {**good, "full_effect": effect * 0.99}, {**good, "recent_lift": 1.0}]
    assert gate(pd.DataFrame(rows), mode).tolist() == [True, False, False, False, False]


@pytest.mark.parametrize("mode", ["loto", "de"])
def test_every_rule_is_scored_against_the_fair_draw_and_corrected_for_the_whole_family(mode: str) -> None:
    table, _, _ = evaluate_lab(*_history(15, 5), mode=mode, warmup=WARMUP)
    assert len(table) == len(registry()) == 20
    p = table["full_p_value"].to_numpy()
    assert np.isfinite(p).all() and (np.diff(p) >= 0).all()
    assert table["full_q_value_fdr"].to_numpy() == pytest.approx(benjamini_hochberg(p))
    for scope in ("full", "recent"):
        expected = table[f"{scope}_predicted_numbers"] * baseline_rate(mode)
        assert table[f"{scope}_expected"].to_numpy() == pytest.approx(expected.to_numpy())
        assert table[f"{scope}_lift"].to_numpy() == pytest.approx((table[f"{scope}_hits"] / expected).to_numpy())
    assert (table["full_active_days"] >= 4 * table["recent_active_days"] - 4).all()


def _seen_of(size: int) -> np.ndarray:
    return np.array([
        comb(size, j) * sum((-1) ** i * comb(j, i) * (100 - size + j - i) ** 27 for i in range(j + 1)) / 100**27
        for j in range(min(size, 27) + 1)
    ])


def test_the_tail_is_exact_for_the_special_prize() -> None:
    for size, days, hits in ((1, 4125, 55), (3, 1031, 49), (10, 200, 31), (100, 7, 7)):
        assert fair_tail(hits, np.full(days, size), "de") == pytest.approx(stats.binom.sf(hits - 1, days, size / 100), rel=1e-6)
    law = np.array([1.0])
    sizes = np.array([1, 8, 19, 4, 8, 19, 19, 2])
    for size in sizes:
        law = np.convolve(law, [1 - size / 100, size / 100])
    for hits in range(len(sizes) + 1):
        assert fair_tail(hits, sizes, "de") == pytest.approx(law[hits:].sum(), abs=1e-12)


def test_the_tail_is_exact_for_the_twenty_seven_prizes() -> None:
    sizes = np.array([1, 5, 24, 24, 10, 3, 5])
    law = np.array([1.0])
    for size in sizes:
        law = np.convolve(law, _seen_of(int(size)))
    for hits in range(0, len(law), 3):
        assert fair_tail(hits, sizes, "loto") == pytest.approx(law[hits:].sum(), abs=1e-9)
    mean = sum(j * w for j, w in enumerate(_seen_of(10)))
    assert mean == pytest.approx(10 * baseline_rate("loto"), rel=1e-9)
