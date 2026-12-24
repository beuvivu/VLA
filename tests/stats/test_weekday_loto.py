from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from core.xsmb_domain import LOTO_BASELINE_RATE
from stats import weekday_loto as wl

ROOT = Path(__file__).resolve().parents[2]
PRIZES = ["special", "prize1", "prize2_1", "prize2_2", *[f"prize3_{i}" for i in range(1, 7)],
          *[f"prize4_{i}" for i in range(1, 5)], *[f"prize5_{i}" for i in range(1, 7)],
          *[f"prize6_{i}" for i in range(1, 4)], *[f"prize7_{i}" for i in range(1, 5)]]


def _ledger(tmp_path: Path, dates: list[date], values: np.ndarray) -> Path:
    frame = pd.DataFrame(values, columns=PRIZES).map(lambda v: f"{int(v):02d}")
    frame.insert(0, "date", [d.isoformat() for d in dates])
    frame.to_csv(tmp_path / wl.LEDGER, index=False)
    return tmp_path


def _fair(n: int, seed: int, start: date = date(2020, 1, 6)) -> tuple[list[date], np.ndarray]:
    rng = np.random.default_rng(seed)
    return [start + timedelta(days=i) for i in range(n)], rng.integers(0, 100, size=(n, 27))


def test_the_weekday_comes_from_the_draw_date_not_the_row_position(tmp_path: Path) -> None:
    dates = [date(2026, 11, 23), date(2026, 11, 25)]
    values = np.zeros((2, 27), dtype=int)
    values[1, 0] = 42
    table_path, _ = wl.write(_ledger(tmp_path, dates, values), simulations=5)
    table = pd.read_csv(table_path, dtype={"number": str})
    wednesday = table[(table["weekday"] == 2) & (table["number"] == "42")].iloc[0]
    assert wednesday["weekday_name"] == "Thứ Tư" and wednesday["hit_draws"] == 1 and wednesday["draws"] == 1
    assert table[table["weekday"] == 1]["draws"].iloc[0] == 0


def test_a_number_repeated_in_one_draw_counts_one_draw_but_every_nhay() -> None:
    values = np.full((1, 27), 7)
    table = wl.cell_table(np.array([0]), values)
    cell = table[(table["weekday"] == 0) & (table["number"] == "07")].iloc[0]
    assert cell["hit_draws"] == 1 and cell["nhay"] == 27 and cell["rate"] == 1.0 and cell["rank"] == 1


def test_rates_baseline_p_and_rank_follow_their_definitions() -> None:
    dates, values = _fair(300, seed=3)
    weekdays = np.array([d.weekday() for d in dates])
    table = wl.cell_table(weekdays, values)
    assert len(table) == 700 and table["baseline_rate"].eq(LOTO_BASELINE_RATE).all()
    assert (table["rate"] - table["hit_draws"] / table["draws"]).abs().max() < 1e-12
    monday = table[table["weekday"] == 0].sort_values("rank", kind="stable")
    assert monday["hit_draws"].is_monotonic_decreasing
    best = monday.iloc[0]
    from scipy.stats import binom
    assert best["p_value"] == pytest.approx(binom.sf(best["hit_draws"] - 1, best["draws"], LOTO_BASELINE_RATE))
    assert (table["q_value"] >= table["p_value"] - 1e-12).all()


def test_the_fair_null_is_seeded_and_sits_above_the_baseline() -> None:
    draws = np.array([60, 60, 60, 60, 60, 60, 60])
    first, family = wl.fair_top_rates(draws, simulations=50, seed=1)
    again, _ = wl.fair_top_rates(draws, simulations=50, seed=1)
    assert np.array_equal(first, again)
    assert (first > LOTO_BASELINE_RATE).all() and np.allclose(family, first.max(axis=1))


def test_a_fair_history_says_no_weekday_differs(tmp_path: Path) -> None:
    dates, values = _fair(1400, seed=11)
    _, summary_path = wl.write(_ledger(tmp_path, dates, values), simulations=200)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["verdict"].startswith("Chưa thứ nào có con số khác chọn bừa")
    assert summary["family_p"] >= wl.ALPHA and summary["min_q"] >= wl.ALPHA
    assert [w["index"] for w in summary["weekdays"]] == list(range(7))
    assert all(len(w["top"]) == wl.TOP for w in summary["weekdays"])


def test_a_planted_monday_number_is_reported(tmp_path: Path) -> None:
    dates, values = _fair(1400, seed=11)
    for i, day in enumerate(dates):
        if day.weekday() == 0 and i % 2 == 0:
            values[i, 0] = 42
    _, summary_path = wl.write(_ledger(tmp_path, dates, values), simulations=200)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    monday = summary["weekdays"][0]
    assert monday["top"][0]["number"] == "42"
    assert summary["family_p"] < wl.ALPHA and summary["min_q"] < wl.ALPHA
    assert summary["verdict"].startswith("Có ô lệch khỏi mức chọn bừa")
    assert monday["top"][0]["posterior_rate"] > LOTO_BASELINE_RATE + 0.01


def test_the_summary_names_the_first_draw_after_the_tet_break(tmp_path: Path) -> None:
    dates, values = _fair(60, seed=5, start=date(2025, 12, 18))
    assert dates[-1] == date(2026, 2, 15)
    _, summary_path = wl.write(_ledger(tmp_path, dates, values), simulations=5)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["next_draw"] == {"date": "2026-02-20", "weekday": 4}


def test_the_committed_summary_matches_the_committed_table_and_ledger() -> None:
    summary = json.loads((ROOT / "data" / wl.OUT_DIR / wl.SUMMARY).read_text(encoding="utf-8"))
    table = pd.read_csv(ROOT / "data" / wl.OUT_DIR / wl.TABLE, dtype={"number": str})
    ledger = pd.read_csv(ROOT / "data" / wl.LEDGER, usecols=["date"], dtype=str)
    assert summary["through"] == ledger["date"].max() and summary["draws"] == len(ledger)
    assert sum(w["draws"] for w in summary["weekdays"]) == len(ledger) and len(table) == 700
    for entry in summary["weekdays"]:
        cells = table[table["weekday"] == entry["index"]].sort_values("rank", kind="stable")
        assert [t["number"] for t in entry["top"]] == cells["number"].head(wl.TOP).tolist()
        assert [t["hit_draws"] for t in entry["top"]] == cells["hit_draws"].head(wl.TOP).tolist()
