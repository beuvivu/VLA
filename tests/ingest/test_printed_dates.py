from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.time_policy import VIETNAM_TZ
from ingest import fetch_results, live_sync, sources
from ingest.lottery import Lottery, RepoPaths
from ingest.sources import (
    BOARD_DATE_LINES,
    PRIZE_ORDER,
    STALE_PAGE_ERROR,
    StalePage,
    _TextPageSource,
    extract_partial_prize_map,
    printed_date,
    received_values,
)

PAGES = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures" / "prize_pages.json").read_text(encoding="utf-8")
)
EMPTY = {key: [] for key in PRIZE_ORDER}
TWO_DAY_PAGE = PAGES["thuc_xoso_live_hom_nay_trong_hom_qua_du"]
TET_PAGE = PAGES["thuc_minhngoc_ngay_tet_hien_ky_truoc"]


def _page(*lines: str) -> str:
    return "".join(f"<div>{line}</div>" for line in lines)


def _source(html_by_url: dict[str, str], name: str = "www.minhngoc.net.vn") -> _TextPageSource:
    class Source(_TextPageSource):
        def date_urls(self, selected_date: date) -> tuple[str, ...]:
            return tuple(html_by_url)

        def live_urls(self, selected_date: date) -> tuple[str, ...]:
            return tuple(html_by_url)

    source = Source()
    source.name = name
    return source


class _Http:
    def __init__(self, html_by_url: dict[str, str]) -> None:
        self.pages = html_by_url

    def get(self, url: str, timeout: float = 20, **_: object) -> SimpleNamespace:
        return SimpleNamespace(status_code=200, text=self.pages[url])


@pytest.mark.parametrize(
    ("page", "asked", "special"),
    [
        ("thuc_xoso_live_hom_nay_trong_hom_qua_du", date(2026, 12, 23), "85622"),
        ("thuc_xoso_ngay_du_giai", date(2026, 12, 22), "47422"),
        ("thuc_mketqua_du_giai", date(2026, 12, 22), "47422"),
        ("thuc_minhngoc_live_du_giai", date(2026, 12, 23), "85622"),
        ("thuc_minhngoc_ngay_tet_hien_ky_truoc", date(2026, 2, 15), "22601"),
        ("thuc_minhngoc_ngay_tet_hien_ky_truoc", date(2026, 2, 14), "90630"),
    ],
)
def test_the_board_of_the_asked_day_is_read_whole(page: str, asked: date, special: str) -> None:
    parsed = extract_partial_prize_map(PAGES[page], asked)
    assert parsed["special"] == [special]
    assert received_values(parsed) == 27


@pytest.mark.parametrize(
    ("page", "asked", "shown"),
    [
        ("thuc_minhngoc_ngay_tet_hien_ky_truoc", date(2026, 2, 17), date(2026, 2, 15)),
        ("thuc_mketqua_du_giai", date(2026, 12, 23), date(2026, 12, 22)),
        ("thuc_minhngoc_live_du_giai", date(2026, 12, 24), date(2026, 12, 23)),
        ("thuc_xoso_ngay_du_giai", date(2026, 12, 24), date(2026, 12, 22)),
        ("thuc_xoso_live_hom_nay_trong_hom_qua_du", date(2026, 12, 25), date(2026, 12, 23)),
    ],
)
def test_a_page_of_another_day_is_refused_and_names_that_day(page: str, asked: date, shown: date) -> None:
    with pytest.raises(StalePage) as caught:
        extract_partial_prize_map(PAGES[page], asked)
    assert caught.value.shown == shown


def test_a_page_saying_there_was_no_draw_yields_nothing_and_is_not_stale() -> None:
    assert extract_partial_prize_map(PAGES["thuc_xoso_ngay_khong_quay"], date(2026, 2, 17)) == EMPTY


def test_the_empty_board_of_today_is_not_replaced_by_the_full_board_of_yesterday() -> None:
    assert received_values(extract_partial_prize_map(TWO_DAY_PAGE)) == 27
    assert extract_partial_prize_map(TWO_DAY_PAGE, date(2026, 12, 24)) == EMPTY


def test_the_first_numbers_of_today_are_read_while_yesterday_is_still_below() -> None:
    drawing = TWO_DAY_PAGE.replace("<div>1</div><div>...</div>", "<div>1</div><div>40417</div>", 1)
    drawing = drawing.replace("<div>2</div><div>...</div>", "<div>2</div><div>90210</div>", 1)
    parsed = extract_partial_prize_map(drawing, date(2026, 12, 24))
    assert parsed == {**EMPTY, "prize1": ["40417"], "prize2": ["90210"]}


def test_a_board_without_a_printed_date_is_read_as_before() -> None:
    page = PAGES["thuc_minhngoc_du_giai"]
    assert extract_partial_prize_map(page, date(2026, 10, 12)) == extract_partial_prize_map(page)
    assert received_values(extract_partial_prize_map(page, date(2026, 10, 12))) == 27


def test_two_labels_for_one_special_prize_share_the_date_above_the_first() -> None:
    page = _page("Kết quả 22/12/2026", "Đặc biệt", "ĐB", "38287", "Giải nhất", "32680")
    assert extract_partial_prize_map(page, date(2026, 12, 22))["special"] == ["38287"]
    with pytest.raises(StalePage):
        extract_partial_prize_map(page, date(2026, 12, 23))


def test_a_board_does_not_borrow_the_date_of_the_board_before_it() -> None:
    page = _page("22/12/2026", "ĐB", "...", "Giải nhất", "...", "Giải ĐB", "11111")
    assert extract_partial_prize_map(page, date(2026, 12, 22)) == EMPTY


@pytest.mark.parametrize("above", [BOARD_DATE_LINES, BOARD_DATE_LINES + 1])
def test_only_a_date_close_above_the_board_belongs_to_it(above: int) -> None:
    page = _page("22/12/2026", *["quảng cáo"] * (above - 1), "ĐB", "38287")
    if above <= BOARD_DATE_LINES:
        with pytest.raises(StalePage):
            extract_partial_prize_map(page, date(2026, 12, 23))
    else:
        assert extract_partial_prize_map(page, date(2026, 12, 23))["special"] == ["38287"]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("XSMB 22/12/2026", date(2026, 12, 22)),
        ("Thứ ba ngày 22-12-2026", date(2026, 12, 22)),
        ("Ngày: 2/9/2026", date(2026, 9, 2)),
        ("XSMB 22/12/2026 - Xổ số miền Bắc ngày 22-12-2026", date(2026, 12, 22)),
        ("Từ 01/12/2026 đến 22/12/2026", None),
        ("31/02/2026", None),
        ("22/13/2026", None),
        ("122/12/2026", None),
        ("22/12/20261", None),
        ("22/12", None),
        ("22/12/1026", None),
        ("２２/１２/２０２６", None),
    ],
)
def test_a_line_dates_a_board_only_when_it_names_one_real_day(line: str, expected: date | None) -> None:
    assert printed_date(line) == expected


def test_a_source_whose_every_page_is_old_says_which_day_it_shows() -> None:
    pages = {"https://a.example/1": TET_PAGE, "https://a.example/2": "<html>404</html>"}
    with pytest.raises(StalePage) as caught:
        _source(pages).fetch_partial(date(2026, 2, 17), _Http(pages))
    assert caught.value.shown == date(2026, 2, 15)


def test_an_old_page_does_not_hide_a_later_page_of_the_asked_day() -> None:
    pages = {"https://a.example/1": TET_PAGE, "https://a.example/2": PAGES["thuc_mketqua_du_giai"]}
    parsed = _source(pages).fetch_partial(date(2026, 12, 22), _Http(pages))
    assert parsed["special"] == ["47422"]


def _live_payloads(monkeypatch: pytest.MonkeyPatch, page: str, now: datetime) -> dict:
    pages = {"https://a.example/live": page}
    names = [s.name for s in sources.default_sources()]
    fakes = [_source(pages, name) for name in names]
    monkeypatch.setattr(sources, "primary_sources", lambda: fakes[:1])
    monkeypatch.setattr(sources, "fallback_sources", lambda: fakes[1:])
    monkeypatch.setattr(live_sync.requests, "Session", lambda: _Http(pages))
    return live_sync.fetch_snapshot(now=now, previous=None)


def test_the_live_snapshot_needs_no_stored_draw_to_refuse_an_old_page(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = _live_payloads(
        monkeypatch, PAGES["thuc_minhngoc_live_du_giai"], datetime(2026, 12, 24, 18, 20, tzinfo=VIETNAM_TZ)
    )
    assert payload["received_values"] == 0
    assert payload["status"] == "waiting"
    assert [row["error"] for row in payload["source_status"]] == [STALE_PAGE_ERROR] * 3


def test_the_live_snapshot_follows_the_primary_from_its_first_number(monkeypatch: pytest.MonkeyPatch) -> None:
    drawing = TWO_DAY_PAGE.replace("<div>1</div><div>...</div>", "<div>1</div><div>40417</div>", 1)
    payload = _live_payloads(monkeypatch, drawing, datetime(2026, 12, 24, 18, 17, tzinfo=VIETNAM_TZ))
    assert payload["prizes"]["prize1"] == ["40417"]
    assert payload["received_values"] == 1
    assert payload["failover"]["fallback_activated"] is False


def test_the_poller_reports_an_old_page_without_a_stored_draw(monkeypatch: pytest.MonkeyPatch) -> None:
    pages = {"https://a.example/live": PAGES["thuc_mketqua_du_giai"]}
    monkeypatch.setattr(fetch_results, "build_session", lambda: _Http(pages))
    _, prize_map, error, _, _ = fetch_results._fetch_one(_source(pages), date(2026, 12, 24), 5.0)
    assert (prize_map, error) == (EMPTY, STALE_PAGE_ERROR)


def _lottery(tmp_path: Path, *found: _TextPageSource, http: _Http) -> Lottery:
    paths = RepoPaths(root=tmp_path, data_dir=tmp_path / "data", images_dir=tmp_path / "images")
    return Lottery(paths=paths, http=http, sources=list(found))


def test_history_filled_newest_first_never_puts_an_old_draw_on_a_closed_day(tmp_path: Path) -> None:
    pages = {"https://a.example/ngay": TET_PAGE}
    lottery = _lottery(tmp_path, _source(pages), http=_Http(pages))
    for day in (date(2026, 2, 17), date(2026, 2, 16), date(2026, 2, 15), date(2026, 2, 14)):
        lottery.fetch(day)
    assert {day: draw.special for day, draw in lottery._data.items()} == {
        date(2026, 2, 15): 22601, date(2026, 2, 14): 90630,
    }
    assert [lottery.is_no_draw(date(2026, 2, day)) for day in (14, 15, 16, 17)] == [False, False, True, True]


@pytest.mark.parametrize("min_agreement", [1, 2])
def test_a_closed_day_is_recognised_at_every_agreement_level(tmp_path: Path, min_agreement: int) -> None:
    pages = {"https://a.example/ngay": TET_PAGE}
    lottery = _lottery(tmp_path, _source(pages, "a"), _source(pages, "b"), http=_Http(pages))
    assert lottery.fetch(date(2026, 2, 17), min_agreement=min_agreement) is False
    assert lottery.is_no_draw(date(2026, 2, 17))


def test_an_old_page_hands_over_to_the_next_source(tmp_path: Path) -> None:
    old, new = {"https://a.example/ngay": TET_PAGE}, {"https://b.example/ngay": PAGES["thuc_mketqua_du_giai"]}
    lottery = _lottery(tmp_path, _source(old, "a"), _source(new, "b"), http=_Http({**old, **new}))
    assert lottery.fetch(date(2026, 12, 22)) is True
    assert lottery._data[date(2026, 12, 22)].special == 47422
    assert not lottery.is_no_draw(date(2026, 12, 22))
