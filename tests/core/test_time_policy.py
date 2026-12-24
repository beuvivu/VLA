from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from core import time_policy
from core.time_policy import (
    DEFAULT_DRAW_CUTOFF,
    VIETNAM_TZ,
    closed_days,
    iso_local,
    iso_utc,
    latest_complete_draw_date,
    latest_draw_day,
    missed_draws,
    next_draw_day,
    utc_cron_for_vietnam,
    vietnam_date,
)

TET_2026 = frozenset({"2026-02-16", "2026-02-17", "2026-02-18", "2026-02-19"})


def test_vietnam_clock_is_the_single_cron_and_date_authority() -> None:
    assert utc_cron_for_vietnam(18, 0) == "0 11 * * *"
    assert utc_cron_for_vietnam(18, 35) == "35 11 * * *"
    assert utc_cron_for_vietnam(7, 15) == "15 0 * * *"
    utc = datetime(2026, 9, 3, 17, 0, tzinfo=UTC)
    assert vietnam_date(utc).isoformat() == "2026-09-04"


def test_latest_completed_draw_respects_utc7_cutoff() -> None:
    before = datetime(2026, 9, 3, 11, 34, 59, tzinfo=UTC)
    at_cutoff = datetime(2026, 9, 3, 11, 35, tzinfo=UTC)
    assert latest_complete_draw_date(now=before) == datetime(2026, 9, 2).date()
    assert latest_complete_draw_date(now=at_cutoff) == datetime(2026, 9, 3).date()
    assert DEFAULT_DRAW_CUTOFF.hour == 18 and DEFAULT_DRAW_CUTOFF.minute == 35


def test_timestamp_rendering_is_explicit_and_stable() -> None:
    instant = datetime(2026, 9, 3, 11, 0, tzinfo=UTC)
    assert iso_local(instant) == "2026-09-03T18:00:00+07:00"
    assert iso_utc(instant) == "2026-09-03T11:00:00Z"


def test_naive_clock_is_rejected() -> None:
    with pytest.raises(ValueError):
        vietnam_date(datetime(2026, 9, 3, 11, 0))
    with pytest.raises(ValueError):
        latest_complete_draw_date(now=datetime(2026, 9, 3, 11, 0))


@pytest.mark.parametrize(("last", "expected"), [
    ("2026-02-14", "2026-02-15"),
    ("2026-02-15", "2026-02-20"),
    ("2026-02-17", "2026-02-20"),
    ("2026-02-19", "2026-02-20"),
    ("2026-02-20", "2026-02-21"),
])
def test_the_next_draw_skips_every_closed_day(last: str, expected: str) -> None:
    assert next_draw_day(date.fromisoformat(last), TET_2026) == date.fromisoformat(expected)
    assert next_draw_day(date.fromisoformat(last)) == date.fromisoformat(expected)
    assert next_draw_day(date.fromisoformat(last), frozenset()).toordinal() == date.fromisoformat(last).toordinal() + 1


@pytest.mark.parametrize(("until", "expected"), [
    ("2026-02-15", "2026-02-15"),
    ("2026-02-16", "2026-02-15"),
    ("2026-02-19", "2026-02-15"),
    ("2026-02-20", "2026-02-20"),
])
def test_the_latest_draw_day_steps_back_over_closed_days(until: str, expected: str) -> None:
    assert latest_draw_day(date.fromisoformat(until), TET_2026) == date.fromisoformat(expected)
    assert latest_draw_day(date.fromisoformat(until)) == date.fromisoformat(expected)


@pytest.mark.parametrize(("last", "until", "expected"), [
    ("2026-02-15", "2026-02-15", 0),
    ("2026-02-15", "2026-02-19", 0),
    ("2026-02-15", "2026-02-20", 1),
    ("2026-02-14", "2026-02-19", 1),
    ("2026-02-14", "2026-02-21", 3),
    ("2026-02-20", "2026-02-15", 0),
])
def test_missed_draws_counts_only_days_that_had_a_draw(last: str, until: str, expected: int) -> None:
    assert missed_draws(date.fromisoformat(last), date.fromisoformat(until), TET_2026) == expected
    assert missed_draws(date.fromisoformat(last), date.fromisoformat(until)) == expected


@pytest.mark.parametrize(("local", "expected"), [
    ("2026-02-15T18:34", "2026-02-14"),
    ("2026-02-15T18:35", "2026-02-15"),
    ("2026-02-16T18:34", "2026-02-15"),
    ("2026-02-16T18:35", "2026-02-15"),
    ("2026-02-19T23:59", "2026-02-15"),
    ("2026-02-20T18:34", "2026-02-15"),
    ("2026-02-20T18:35", "2026-02-20"),
])
def test_no_draw_is_expected_from_a_closed_day(local: str, expected: str) -> None:
    now = datetime.fromisoformat(local).replace(tzinfo=VIETNAM_TZ)
    assert latest_complete_draw_date(now=now) == date.fromisoformat(expected)
    assert latest_complete_draw_date(now=now, closed=TET_2026) == date.fromisoformat(expected)


def test_without_closed_days_the_calendar_is_every_day() -> None:
    now = datetime(2026, 2, 17, 19, 0, tzinfo=VIETNAM_TZ)
    assert latest_complete_draw_date(now=now, closed=frozenset()) == date(2026, 2, 17)
    assert missed_draws(date(2026, 2, 15), date(2026, 2, 19), frozenset()) == 4


def test_a_calendar_with_no_draw_left_is_refused() -> None:
    every_day = frozenset(date.fromordinal(day).isoformat()
                          for day in range(date(2026, 1, 1).toordinal(), date(2028, 1, 1).toordinal()))
    with pytest.raises(ValueError, match="không có kỳ quay nào"):
        next_draw_day(date(2026, 3, 1), every_day)


def test_closed_days_come_from_the_registered_list(tmp_path, monkeypatch) -> None:
    assert TET_2026 <= closed_days()
    registry = tmp_path / "non_draw_days.json"
    registry.write_text('{"ngay_khong_quay": ["2030-01-02"]}', encoding="utf-8")
    monkeypatch.setattr(time_policy, "NON_DRAW_DAYS", registry)
    closed_days.cache_clear()
    try:
        assert closed_days() == {"2030-01-02"}
        assert next_draw_day(date(2030, 1, 1)) == date(2030, 1, 3)
        monkeypatch.setattr(time_policy, "NON_DRAW_DAYS", tmp_path / "vang.json")
        closed_days.cache_clear()
        assert closed_days() == frozenset()
    finally:
        closed_days.cache_clear()
