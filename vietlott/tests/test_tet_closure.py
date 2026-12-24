from __future__ import annotations

import asyncio
import gzip
import json
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pytest

from vietlott_engine.core.products import ProductCode as P
from vietlott_engine.forecast.data import Series
from vietlott_engine.forecast.schedule import CLOSED_DAYS, TET_NEW_YEAR, VN, WEEKLY, record_window, target_draw_time
from vlm.forecast.pipeline import MLConfig, MLForecaster
from vlm.tools.gap_analyzer import analyze_game
from vlm.updates.runner import UpdateRunner
from vlm.updates.schedule import freshness, latest_completed_slot, poll_interval

SEED = Path(__file__).resolve().parents[1] / "data" / "seed"
RECORDS = {
    "power645.jsonl": WEEKLY[P.MEGA_645],
    "power655.jsonl": WEEKLY[P.POWER_655],
    "max3d.jsonl": WEEKLY[P.MAX3D],
    "max3d_pro.jsonl": WEEKLY[P.MAX3D_PRO],
    "max4d.jsonl": (1, 3, 5),
}
DAILY = {"power535.jsonl": 1, "keno.jsonl.gz": 7, "bingo18.jsonl.gz": 2}
AROUND = range(-3, 5)
FIRST_AFTER_TET_2027 = {
    P.MEGA_645: ("2027-02-03", "2027-02-07"),
    P.POWER_655: ("2027-02-04", "2027-02-09"),
    P.MAX3D: ("2027-02-03", "2027-02-08"),
    P.MAX3D_PRO: ("2027-02-04", "2027-02-09"),
}
ACROSS = [(code, date.fromisoformat(last), date.fromisoformat(following))
          for code, (last, following) in FIRST_AFTER_TET_2027.items()]


def draws_per_day(name: str) -> Counter[date]:
    path = SEED / name
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as lines:
        return Counter(date.fromisoformat(json.loads(line)["date"][:10]) for line in lines if line.strip())


def tets_inside(days: Counter[date]) -> list[date]:
    return [tet for tet in TET_NEW_YEAR if min(days) <= tet + timedelta(days=AROUND[0])
            and tet + timedelta(days=AROUND[-1]) <= max(days)]


@pytest.mark.parametrize("name", RECORDS)
def test_past_draws_skip_exactly_the_two_closed_days_of_every_tet(name: str) -> None:
    drawn = draws_per_day(name)
    tets = tets_inside(drawn)
    scheduled = [tet + timedelta(days=offset) for tet in tets for offset in AROUND
                 if (tet + timedelta(days=offset)).weekday() in RECORDS[name]]
    assert len(tets) >= 5
    assert {day for day in scheduled if day not in drawn} == {day for day in scheduled if day in CLOSED_DAYS} != set()


@pytest.mark.parametrize("name", DAILY)
def test_products_that_draw_every_day_never_stopped_for_tet(name: str) -> None:
    drawn = draws_per_day(name)
    tets = tets_inside(drawn)
    assert len(tets) == DAILY[name]
    for tet in tets:
        assert len({drawn[tet + timedelta(days=offset)] for offset in AROUND}) == 1, tet
        assert drawn[tet] > 0


def test_the_closed_days_are_new_year_and_the_day_before_for_every_year_ahead() -> None:
    years = [tet.year for tet in TET_NEW_YEAR]
    assert years == list(range(2017, years[-1] + 1))
    assert date.today().year < years[-1]
    assert all(date(tet.year, 1, 21) <= tet <= date(tet.year, 2, 20) for tet in TET_NEW_YEAR)
    assert CLOSED_DAYS == {day for tet in TET_NEW_YEAR for day in (tet - timedelta(days=1), tet)}


@pytest.mark.parametrize(("code", "last", "following"), ACROSS)
def test_the_next_draw_skips_tet_and_can_be_forecast_during_it(code: P, last: date, following: date) -> None:
    target = datetime.combine(following, time(18), VN)
    during = datetime(2027, 2, 6, 20, tzinfo=VN)
    assert target_draw_time(code, last, 1) == target
    ok, note, recorded = record_window(code, np.array([last], dtype="datetime64[D]"), during)
    assert ok and recorded == target, note
    a_week_later = last + timedelta(days=14)
    assert (target_draw_time(code, a_week_later, 1).date() - a_week_later).days in (2, 3)


@pytest.mark.parametrize(("code", "last", "following"), ACROSS)
def test_no_draw_is_due_until_the_break_is_over(code: P, last: date, following: date) -> None:
    status = lambda now: freshness(code.value, now, last.isoformat(), 1)["status"]
    moment = datetime.combine(last, time(18, 30), VN)
    while moment < datetime.combine(following, time(18, 30), VN):
        assert status(moment) == "caught_up", moment
        assert latest_completed_slot(code.value, moment).date() == last
        moment += timedelta(hours=1)
    due = datetime.combine(following, time(18, 30), VN)
    assert status(due) == "publication_pending"
    assert status(due + timedelta(minutes=90)) == "behind_schedule"


@pytest.mark.parametrize(("code", "last", "following"), ACROSS)
def test_a_closed_draw_day_is_polled_like_any_day_without_a_draw(code: P, last: date, following: date) -> None:
    days = [last + timedelta(days=k) for k in range((following - last).days + 1)]
    fast = [day for day in days if poll_interval(code.value, datetime.combine(day, time(18, 10), VN)) == 120]
    assert fast == [last, following]
    assert any(day in CLOSED_DAYS and day.weekday() in WEEKLY[code] for day in days)


@pytest.mark.parametrize("closed", ["2027-02-05", "2027-02-06"])
def test_daily_products_keep_their_slots_and_polling_on_a_closed_day(closed: str) -> None:
    day = date.fromisoformat(closed)
    assert day in CLOSED_DAYS
    at = lambda hour, minute=0: datetime.combine(day, time(hour, minute), VN)
    assert latest_completed_slot("lotto535", at(22)) == at(21, 10)
    assert target_draw_time(P.LOTTO_535, day - timedelta(days=1), 2) == at(13)
    assert freshness("lotto535", at(23), (day - timedelta(days=1)).isoformat(), 2)["status"] == "behind_schedule"
    assert [poll_interval(product, at(13, 30)) for product in ("lotto535", "keno", "bingo18")] == [120] * 3


@pytest.mark.parametrize("game", ["mega645", "power655", "max3d", "max3dplus", "max3dpro"])
def test_the_gap_report_asks_for_no_draw_on_a_closed_day(game: str) -> None:
    code = P.MAX3D if game == "max3dplus" else P(game)
    last, following = FIRST_AFTER_TET_2027[code]
    result = {"mega645": [1, 2, 3, 4, 5, 6], "power655": [1, 2, 3, 4, 5, 6, 7]}.get(game, ["123"] * 20)
    due = lambda now: analyze_game(game, [{"id": 1, "date": last, "result": result}],
                                   as_of=datetime.fromisoformat(now)).scheduled_updates_due
    assert due(f"{following}T18:29:00+07:00") == []
    assert due(f"{following}T18:30:00+07:00") == [f"{following}T18:00:00+07:00"]


def test_a_forecast_issued_before_tet_is_scored_by_the_first_draw_after_it() -> None:
    size = 40
    rng = np.random.default_rng(7)
    drawn = np.zeros((size, 45), dtype=bool)
    for row in drawn:
        row[rng.choice(45, 6, replace=False)] = True
    days = np.full(size, "2027-02-03")
    days[-1] = "2027-02-07"
    series = Series(P.MEGA_645, np.arange(1, size + 1), days, {"main": {"X": drawn, "bonus": np.zeros(size, dtype=int)}})
    forecaster = MLForecaster("mega645", MLConfig(bootstrap=100, warmup=8, tree_every=20, tree_buffer=24, search_nodes=50))
    forecaster.update(series.head(size - 1), now=datetime(2027, 2, 3, 20, tzinfo=VN))
    target = target_draw_time(P.MEGA_645, date(2027, 2, 3), 1)
    assert forecaster.issue(target.isoformat(), "2027-02-03T20:00:00+07:00")
    forecaster.update(series, now=datetime(2027, 2, 7, 20, tzinfo=VN))
    assert forecaster.live_scored == 1
    assert "issued_target_missing_or_date_mismatch" not in forecaster.warnings


def test_the_updater_stays_green_through_the_whole_break(tmp_path: Path) -> None:
    async def run() -> list[str]:
        clock = datetime(2027, 2, 4, 20, tzinfo=VN)

        async def update(product: str) -> dict:
            last = FIRST_AFTER_TET_2027[P(product)][0]
            return {"last_draw_id": 1, "last_draw_date": last, "draws_on_last_date": 1, "inserted": 0}

        runner = UpdateRunner(tmp_path / "status.json", update, products=tuple(code.value for code in WEEKLY),
                              clock=lambda: clock)
        seen = []
        while clock < datetime(2027, 2, 7, 18, tzinfo=VN):
            products = (await runner.tick(force=True))["products"]
            seen += [entry["freshness"]["status"] for entry in products.values()]
            clock += timedelta(hours=6)
        return seen

    statuses = asyncio.run(run())
    assert len(statuses) >= 40 and set(statuses) == {"caught_up"}
