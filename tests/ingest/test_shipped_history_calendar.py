from __future__ import annotations


import csv
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from core.calendar_alignment import known_non_draw_days, missing_calendar_dates, registered_date_moves

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL = REPO_ROOT / "data" / "xsmb.csv"


def _shipped_dates() -> list[str]:
    with CANONICAL.open(encoding="utf-8") as handle:
        return [row["date"] for row in csv.DictReader(handle)]


def test_every_gap_in_shipped_history_is_a_declared_non_draw_day() -> None:
    gaps = set(missing_calendar_dates(_shipped_dates()))
    undeclared = sorted(gaps - known_non_draw_days())
    assert not undeclared, (
        "Lịch sử đã xuất bản có ngày vắng chưa khai trong data/non_draw_days.json. "
        "Vắng vì KHÔNG QUAY thì thêm vào tệp đó; vắng vì CÀO HỤT thì phải cào lại. "
        f"{len(undeclared)} ngày: {undeclared[:10]}"
    )


def test_declared_non_draw_days_are_not_silently_stale() -> None:
    present = set(_shipped_dates())
    first, last = min(present), max(present)
    contradictions = sorted(
        d for d in known_non_draw_days() if first <= d <= last and d in present
    )
    assert not contradictions, (
        "Ngày vừa được khai là KHÔNG QUAY vừa có bản ghi trong data/xsmb.csv: "
        f"{contradictions[:10]}"
    )


TET = json.loads((REPO_ROOT / "tests" / "fixtures" / "tet_calendar.json").read_text(encoding="utf-8"))


def tet_violations(new_year: dict[str, str], drawn: set[str], closed: frozenset[str]) -> tuple[list[str], list[str]]:
    first, last = min(drawn), max(drawn)
    checked, problems = [], []
    for year, day in sorted(new_year.items()):
        mung_1 = date.fromisoformat(day)
        before, after = (mung_1 - timedelta(days=2)).isoformat(), (mung_1 + timedelta(days=3)).isoformat()
        if before < first or after > last:
            continue
        checked.append(year)
        closure = [(mung_1 + timedelta(days=offset)).isoformat() for offset in range(-1, 3)]
        undeclared = [d for d in closure if d not in closed]
        drawn_inside = [d for d in closure if d in drawn]
        edges = [d for d in (before, after) if d not in drawn or d in closed]
        if undeclared or drawn_inside or edges:
            problems.append(
                f"Tết {year} (mùng 1 {day}): nghỉ phải đúng {closure[0]} → {closure[-1]} (ngày cuối năm âm lịch → "
                f"mùng 3), có kỳ ở {before} và {after}; chưa khai nghỉ {undeclared}, có kỳ trong kỳ nghỉ "
                f"{drawn_inside}, thiếu kỳ ngay trước/sau {edges}"
            )
    return checked, problems


def test_every_tet_closure_runs_from_the_last_day_of_the_lunar_year_through_mung_3() -> None:
    dates = _shipped_dates()
    years = {str(year) for year in range(int(min(dates)[:4]), int(max(dates)[:4]) + 1)}
    assert years <= set(TET["mung_1_tet"]), (
        f"thêm mùng 1 Tết của năm {sorted(years - set(TET['mung_1_tet']))} vào tests/fixtures/tet_calendar.json"
    )
    checked, problems = tet_violations(TET["mung_1_tet"], set(dates), known_non_draw_days())
    assert not problems, "\n".join(problems)
    assert {str(year) for year in range(2015, 2027)} <= set(checked), checked


@pytest.mark.parametrize(
    ("closed", "holds"),
    [
        ({"2015-02-18", "2015-02-19", "2015-02-20", "2015-02-21"}, True),
        ({"2015-02-17", "2015-02-18", "2015-02-19", "2015-02-20"}, False),
        ({"2015-02-17", "2015-02-18", "2015-02-19", "2015-02-20", "2015-02-21"}, False),
        ({"2015-02-18", "2015-02-19", "2015-02-20"}, False),
    ],
    ids=["đúng", "sớm một ngày", "năm ngày", "ba ngày"],
)
def test_the_tet_rule_itself_catches_a_misplaced_closure(closed: set[str], holds: bool) -> None:
    days = {(date(2015, 2, 10) + timedelta(days=offset)).isoformat() for offset in range(20)}
    checked, problems = tet_violations({"2015": "2015-02-19"}, days - closed, frozenset(closed))
    assert checked == ["2015"]
    assert (not problems) is holds, problems


def announced_violations(new_year: dict[str, str], closed: frozenset[str], last_draw: str) -> list[str]:
    closures = {year: {(date.fromisoformat(day) + timedelta(days=offset)).isoformat() for offset in range(-1, 3)}
                for year, day in new_year.items()}
    ahead = {year: days for year, days in closures.items() if max(days) > last_draw}
    problems = []
    stray = sorted({d for d in closed if d > last_draw} - set().union(*ahead.values(), set()))
    if stray:
        problems.append(f"ngày khai nghỉ sau kỳ {last_draw} không thuộc kỳ nghỉ Tết nào: {stray}")
    if not ahead:
        problems.append(f"tests/fixtures/tet_calendar.json chưa có mùng 1 Tết nào sau kỳ {last_draw}")
        return problems
    for year, days in sorted(ahead.items()):
        missing = sorted(days - closed)
        if missing and (year == min(ahead) or len(missing) < len(days)):
            problems.append(f"Tết {year} chưa khai nghỉ {missing} trong data/non_draw_days.json")
    return problems


def test_the_next_tet_is_declared_before_it_comes() -> None:
    problems = announced_violations(TET["mung_1_tet"], known_non_draw_days(), max(_shipped_dates()))
    assert not problems, (
        "\n".join(problems) + "\nLịch chính thức khác luật bốn ngày thì sửa danh sách và cả luật ở phép kiểm này."
    )


@pytest.mark.parametrize(
    ("closed", "last_draw", "holds"),
    [
        ({"2027-02-05", "2027-02-06", "2027-02-07", "2027-02-08"}, "2026-12-22", True),
        ({"2027-02-05", "2027-02-06", "2027-02-07", "2027-02-08"}, "2027-02-04", True),
        ({"2027-02-05", "2027-02-06", "2027-02-07", "2027-02-08"}, "2027-02-09", False),
        ({"2027-02-05", "2027-02-06", "2027-02-07"}, "2026-12-22", False),
        ({"2027-02-05", "2027-02-06", "2027-02-07", "2027-02-08", "2027-02-09"}, "2026-12-22", False),
        ({"2027-02-05", "2027-02-06", "2027-02-07", "2027-02-08", "2028-01-25"}, "2026-12-22", False),
        (set(), "2026-12-22", False),
    ],
    ids=["đủ bốn ngày", "ngay trước Tết", "Tết sau chưa khai", "thiếu một ngày", "thừa một ngày",
         "Tết 2028 khai dở", "chưa khai gì"],
)
def test_the_announcement_rule_itself_catches_a_wrong_list(closed: set[str], last_draw: str, holds: bool) -> None:
    calendar = {"2026": "2026-02-17", "2027": "2027-02-06", "2028": "2028-01-26"}
    problems = announced_violations(calendar, frozenset(closed | {"2026-02-16"}), last_draw)
    assert (not problems) is holds, problems


def test_the_last_draw_before_each_tet_2015_2019_keeps_the_date_two_records_give_it() -> None:
    with CANONICAL.open(encoding="utf-8") as handle:
        rows = {row["date"]: row for row in csv.DictReader(handle)}
    verified = TET["ky_truoc_tet_da_doi_chieu"]
    assert len(verified) == 5
    for day, cells in verified.items():
        assert day in rows, f"sổ chuẩn thiếu kỳ {day}"
        assert {field: rows[day][field] for field in cells} == cells, f"kỳ {day} khác bản đã đối chiếu"
        assert len(cells) == 27


def test_every_registered_date_move_leaves_a_closed_day_for_the_draw_it_moved() -> None:
    moves = json.loads((REPO_ROOT / "data" / "date_corrections.json").read_text(encoding="utf-8"))["doi_ngay"]
    with CANONICAL.open(encoding="utf-8") as handle:
        rows = {row["date"]: row for row in csv.DictReader(handle)}
    closed = known_non_draw_days()
    assert dict(registered_date_moves()) == {move["den"]: move["tu"] for move in moves}
    assert set(TET["ky_truoc_tet_da_doi_chieu"]) <= set(registered_date_moves())
    for move in moves:
        assert move["den"] in rows and rows[move["den"]]["special"] == move["giai_dac_biet"], move
        assert move["tu"] in closed and move["tu"] not in rows, move
