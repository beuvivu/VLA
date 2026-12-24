from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from core.path_models import build_rawdata_digits_from_row
from core.xsmb_domain import FIELD_WIDTHS
from pages.build_docs import _path_payload
from soi_cau.run_path_ui import _build_path_lines

TET = {date(2026, 2, day) for day in (16, 17, 18, 19)}
LAST_BEFORE, FIRST_AFTER = date(2026, 2, 15), date(2026, 2, 20)
LAGS = range(1, 13)


def _history(until: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(20260220)
    rows, day = [], date(2025, 12, 20)
    while day <= until:
        values = {field: int(rng.integers(10**width)) for field, width in FIELD_WIDTHS}
        if day not in TET:
            rows.append({"date": pd.Timestamp(day), **values})
        day += timedelta(days=1)
    raw = pd.DataFrame(rows)
    two = raw.copy()
    for field, _ in FIELD_WIDTHS:
        two[field] = two[field] % 100
    return raw, two


def _lines(until: date, mode: str) -> tuple[pd.DataFrame, pd.DataFrame, dict[date, np.ndarray]]:
    raw, two = _history(until)
    dates = [day.date() for day in raw["date"]]
    digits = {day: build_rawdata_digits_from_row(row) for day, (_, row) in zip(dates, raw.iterrows(), strict=True)}
    rules = pd.DataFrame([{"lag": lag, "i": lag, "j": 20 + lag, "p_mean": 0.3, "p_next": 0.24, "hits": 9,
                           "trials": 90, "current_streak": 3, "max_streak": 4} for lag in LAGS])
    lines = _build_path_lines(stats_df=rules, df_raw=raw, df_2digits=two, raw_by_date=digits, dates=dates,
                              anchor_date=until, mode=mode, display_days=10, top_paths=50)
    return lines, raw, digits


def _shown(value: object) -> str | None:
    return None if pd.isna(value) else str(value)


def _expected(digits: dict[date, np.ndarray], target: date, lag: int) -> str | None:
    source = digits.get(target - timedelta(days=lag))
    return None if source is None else f"{source[lag]}{source[20 + lag]}"


@pytest.mark.parametrize("mode", ["loto", "de"])
@pytest.mark.parametrize("until", [LAST_BEFORE, FIRST_AFTER, FIRST_AFTER + timedelta(days=3)])
def test_every_cell_reads_the_draw_exactly_lag_calendar_days_earlier(until: date, mode: str) -> None:
    lines, _, digits = _lines(until, mode)
    following = FIRST_AFTER if until == LAST_BEFORE else until + timedelta(days=1)
    days = [column[:-4] for column in lines.columns if column.endswith("_num")]
    assert len(days) == 10 and days[-1] == until.isoformat()
    silent = 0
    for _, row in lines.iterrows():
        lag = int(row["lag"])
        assert _shown(row["next_day_pred"]) == _expected(digits, following, lag)
        for day in days:
            number = _expected(digits, date.fromisoformat(day), lag)
            assert _shown(row[f"{day}_num"]) == number, (day, lag)
            silent += number is None
            if number is None:
                assert (row[f"{day}_hit"], row[f"{day}_is_de"]) == (0, 0)
    assert bool(silent) == (until >= FIRST_AFTER)


@pytest.mark.parametrize("until", [LAST_BEFORE, FIRST_AFTER, FIRST_AFTER + timedelta(days=3)])
def test_the_path_page_accepts_the_lines_drawn_across_the_break(until: date) -> None:
    lines, raw, digits = _lines(until, "loto")
    payload = _path_payload(lines, raw, anchor_date=until.isoformat(), mode="loto", kind="stable")
    assert payload["target_date"] == (FIRST_AFTER if until == LAST_BEFORE else until + timedelta(days=1)).isoformat()
    for row in payload["rows"]:
        for cell in [*row["cells"], row["forecast"]]:
            target = date.fromisoformat(cell["target_date"])
            assert cell["source_date"] == (target - timedelta(days=row["lag"])).isoformat()
            assert cell["num"] == _expected(digits, target, row["lag"])
            if cell is row["forecast"]:
                assert cell["state"] == "future"
            elif cell["num"] is None:
                assert cell["state"] == "unknown"
