from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

import draw_law_helpers as law
from stats.cycle_stats import _gap_series_calendar
from stats.hazard_stats import _calendar_ordinals, hazard_curve_de, hazard_curve_loto


def test_cycle_gap_counts_missing_calendar_dates_as_elapsed_time():
    all_dates = [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 5)]
    hit_dates = [date(2026, 1, 1), date(2026, 1, 2)]
    current, maximum, mean_gap, median_gap = _gap_series_calendar(hit_dates, all_dates)
    assert current == 3
    assert maximum == 3
    assert mean_gap == 0.0
    assert median_gap == 0.0


def test_cycle_between_hit_absence_uses_calendar_difference_minus_one():
    all_dates = [date(2026, 1, 1), date(2026, 1, 4), date(2026, 1, 5)]
    hit_dates = [date(2026, 1, 1), date(2026, 1, 4)]
    current, maximum, mean_gap, _ = _gap_series_calendar(hit_dates, all_dates)
    assert current == 1
    assert maximum == 2
    assert mean_gap == 1.0


def test_hazard_calendar_ordinals_do_not_collapse_missing_dates():
    df = pd.DataFrame({"date": ["2026-01-01", "2026-01-02", "2026-01-05"]})
    assert _calendar_ordinals(df).tolist() == [0, 1, 4]


@pytest.mark.parametrize(("curve", "width", "base"), [(hazard_curve_loto, 27, law.ONE), (hazard_curve_de, 1, 0.01)])
def test_the_gap_tables_match_a_plain_count_and_carry_the_fair_base(curve, width: int, base: float) -> None:
    dates = pd.date_range("2026-01-01", periods=400, freq="D").delete([50, 51, 52, 200])
    values = np.random.default_rng(3).integers(0, 100, size=(len(dates), 27))
    frame = pd.DataFrame(values, columns=["special", *[f"p{j}" for j in range(1, 27)]])
    frame.insert(0, "date", dates)
    seen, trials, hits, top = {}, {}, {}, 30
    for day, row in zip(dates, values, strict=True):
        came = set(row[:width].tolist())
        for number, last in seen.items():
            gap = min((day - last).days, top)
            trials[gap] = trials.get(gap, 0) + 1
            hits[gap] = hits.get(gap, 0) + (number in came)
        seen.update(dict.fromkeys(came, day))
    table = curve(frame, max_gap=top).set_index("gap")
    assert table["denom"].to_dict() == {gap: trials.get(gap, 0) for gap in range(top + 1)}
    assert table["hits"].to_dict() == {gap: hits.get(gap, 0) for gap in range(top + 1)}
    assert table["baseline_rate"].to_numpy() == pytest.approx(np.full(top + 1, base))
    assert table.loc[1, "hazard"] == pytest.approx(hits[1] / trials[1])
