from __future__ import annotations

import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

from evaluation.prediction_board import SOURCES
from pages import build_next_draw_page as page

ROOT = Path(__file__).resolve().parents[2]


def _loto(n: str, prob: float | None = None) -> dict:
    return {"label": n, "rule": {"on": "loto", "numbers": [n], "need": 1}, "prob": prob, "base": 0.2377}


def _special(n: str, prob: float | None = None) -> dict:
    return {"label": n, "rule": {"on": "special", "numbers": [n]}, "prob": prob, "base": 0.01}


def _entry(ident: str, items: list[dict]) -> dict:
    spec = next(s for s in SOURCES if s[0] == ident)
    return {"id": ident, "group": spec[1], "title": spec[2], "page": spec[3], "kind": spec[4], "items": items}


def _board(target: str = "2026-12-14", lists: list[dict] | None = None, missing: list[dict] | None = None) -> dict:
    return {
        "target_date": target,
        "generated_at": "2026-12-13T11:42:14Z",
        "locks_at": f"{target}T18:10+07:00",
        "lists": lists if lists is not None else [
            _entry("ensemble-de", [_special("38", 0.0102), _special("22", 0.0101)]),
            _entry("cau-keo-de", [_special("38", 0.01)]),
            _entry("ensemble-loto", [_loto("04", 0.2386), _loto("24", 0.2383)]),
            _entry("ml-loto", [_loto("24", 0.2379)]),
            _entry("bridge-loto", [{"label": "24 · 42 (3 cầu)",
                                    "rule": {"on": "loto", "numbers": ["24", "42"], "need": 1}, "base": 0.42},
                                   {"label": "24 (1 cầu)",
                                    "rule": {"on": "loto", "numbers": ["24"], "need": 1}, "base": 0.42}]),
            _entry("bridge-bo-so", [{"label": "bộ 14 (5 cầu)",
                                     "rule": {"on": "special", "numbers": ["14", "41", "19", "91", "64", "46", "69", "96"]},
                                     "base": 0.08}]),
        ],
        "missing": missing or [],
        "vectors": {"de": [0.01] * 100, "loto": [0.2377] * 100},
    }


def _record(p: float = 0.81, verdict: str = "chưa khác chọn bừa") -> dict:
    return {
        "draws": 54, "first": "2026-10-21", "last": "2026-12-13",
        "method": {"simulations": 20000, "alpha": 0.05},
        "family": {"lists": 25, "hits": 2483, "expected": 2468.6, "p": p, "verdict": verdict,
                   "band_exits": 1, "band_exits_expected": 1.2},
        "lists": [{"id": "ensemble-de", "title": "Tổ hợp xác suất · Top 10 Đặc Biệt", "draws": 54, "hits": 5,
                   "expected": 5.4, "p": 1.0, "p_holm": 1.0, "verdict": "chưa khác chọn bừa",
                   "path": {"at": ["2026-10-21", "2026-12-13"], "excess": [0.0, -0.4],
                            "lower": [-1.0, -3.0], "upper": [1.0, 3.0]}}],
    }


def _write_data(tmp: Path, board: dict | None, record: dict | None, last: str = "2026-12-13") -> Path:
    data = tmp / "data"
    (data / page.BOARD_DIR).mkdir(parents=True)
    (data / "xsmb.csv").write_text(f"date,special\n2026-12-12,86211\n{last},56008\n", encoding="utf-8")
    if board:
        (data / page.BOARD_DIR / f"{board['target_date']}.json").write_text(json.dumps(board), encoding="utf-8")
    if record:
        (data / page.RECORD).parent.mkdir(parents=True)
        (data / page.RECORD).write_text(json.dumps(record), encoding="utf-8")
    return data


def _main(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser").select_one('[data-hub="next"]')


def test_every_list_the_board_records_has_exactly_one_place_on_the_page() -> None:
    placed = page.placed_ids()
    assert len(placed) == len(set(placed))
    assert set(placed) == {s[0] for s in SOURCES}
    kinds = {s[0]: s[4] for s in SOURCES}
    for mode, _, _, groups in page.SECTIONS:
        for _, _, ids in groups:
            for ident in ids:
                assert page.SECTION_OF_KIND[kinds[ident]] == mode, ident
    assert all(kinds[i] not in page.SECTION_OF_KIND for i in page.EXTRA)


def test_special_comes_before_loto_and_each_list_sits_in_its_own_section() -> None:
    main = _main(page.render(_board(), _record(), ROOT / "data", "2026-12-13", "56008"))
    sections = [s["id"] for s in main.select("section.app-hub-section")]
    assert sections[:2] == ["app-next-de", "app-next-loto"]
    for card in main.select("article[data-list]"):
        ident = card["data-list"]
        kind = next((s[4] for s in SOURCES if s[0] == ident), None)
        if kind in page.SECTION_OF_KIND:
            assert card.find_parent("section")["id"] == f"app-next-{page.SECTION_OF_KIND[kind]}", ident
    nav = [a["href"] for a in main.select("nav.app-hub-jump a")]
    assert nav[:2] == ["#app-next-de", "#app-next-loto"]


def test_a_board_for_a_draw_already_held_is_not_shown_as_the_next_draw(tmp_path: Path) -> None:
    board = _board(target="2026-12-13")
    data = _write_data(tmp_path, board, _record())
    assert page.load_board(data, "2026-12-13") is None
    out = page.build(data, tmp_path / "docs")
    main = _main(out.read_text(encoding="utf-8"))
    assert main.select_one('[data-state="waiting"]') is not None
    assert not main.select("article[data-list]")
    assert "đang chờ tính" in main.get_text()


def test_a_fresh_board_is_shown_with_its_target_and_lock_time(tmp_path: Path) -> None:
    board = _board(target="2026-12-14")
    board["locks_at"] = "2026-12-14T18:05+07:00"
    data = _write_data(tmp_path, board, _record())
    main = _main(page.build(data, tmp_path / "docs").read_text(encoding="utf-8"))
    assert main.select_one('[data-state="waiting"]') is None
    assert "14/12/2026" in main.select_one("h1").get_text()
    meta = main.select_one(".app-hub-meta").get_text(" ")
    assert "Khoá lúc 18:05 14/12" in meta
    assert "Sổ ghi lúc 18:42 13/12" in meta


def test_the_verdict_is_printed_from_the_record_not_written_into_the_page() -> None:
    flat = _main(page.render(_board(), _record(0.81, "LỜI-KẾT-TỪ-SỔ"), ROOT / "data", "2026-12-13", "56008"))
    box = flat.select_one("#app-hub-verdict")
    assert "LỜI-KẾT-TỪ-SỔ" in box.get_text()
    assert "p = 0,81" in box.get_text()
    assert box["data-tone"] == "flat"
    signal = _main(page.render(_board(), _record(0.01, "khác chọn bừa"), ROOT / "data", "2026-12-13", "56008"))
    assert signal.select_one("#app-hub-verdict")["data-tone"] == "signal"


def test_consensus_counts_lists_that_name_a_number_and_skips_wide_items() -> None:
    board = _board()
    named = page.consensus(board["lists"], "de")
    assert sorted(named) == ["22", "38"]
    assert [w["title"] for w in named["38"]] == ["Tổ hợp xác suất · Top 10 Đặc Biệt", "Cầu Kèo · Top 10 Đặc Biệt"]
    loto = page.consensus(board["lists"], "loto")
    assert len(loto["24"]) == 3
    assert len(loto["42"]) == 1
    html, entries = page.consensus_grid(board, "de", "Đặc Biệt")
    grid = BeautifulSoup(html, "html.parser")
    levels = {td.span.get_text(): td["data-level"] for td in grid.select("td[data-level]")}
    assert levels["38"] == "2" and levels["22"] == "1" and levels["14"] == "0"
    assert {ident for ident, _ in entries} == {"next-de-38", "next-de-22"}
    assert "38 (2)" in grid.select_one(".app-hub-leaders").get_text()


def test_a_list_missing_from_the_board_keeps_its_card_and_says_why() -> None:
    board = _board(missing=[{"id": "path-de-active", "title": "Đường cầu đang chạy · Top 10 Đặc Biệt",
                             "reason": "danh sách rỗng"}])
    record = _record()
    record["lists"].append({**record["lists"][0], "id": "agents-de", "title": "Hệ ba tác tử · 5 số Đặc Biệt"})
    main = _main(page.render(board, record, ROOT / "data", "2026-12-13", "56008"))
    card = main.select_one('article[data-list="path-de-active"]')
    assert card["data-empty"] == "true"
    assert "danh sách rỗng" in card.get_text()
    graded = main.select_one('article[data-list="agents-de"]')
    assert graded["data-empty"] == "true"
    assert "không có trong sổ kỳ này" in graded.get_text()
    assert graded.select_one('.app-hub-record[data-record="flat"]') is not None
    assert main.select_one('article[data-list="ml-de"]') is None


def test_every_list_card_prints_its_rule_and_its_chance_by_luck() -> None:
    main = _main(page.render(_board(), _record(), ROOT / "data", "2026-12-13", "56008"))
    rule = main.select_one('article[data-list="bridge-loto"] .app-hub-rule').get_text()
    assert "số và số lộn cộng gộp" in rule
    assert "42,00%" in rule
    de = main.select_one('article[data-list="ensemble-de"]')
    assert "Chọn bừa: 1,00% mỗi mục." in de.get_text()
    assert [li.b.get_text() for li in de.select(".app-hub-chips li")] == ["38", "22"]


def _sets() -> dict:
    def item(name: str, numbers: list[str], key: str) -> dict:
        return {"label": f"{name} ({len(numbers)} số)", "rule": {"on": "special", "numbers": numbers}, "prob": None,
                "base": len(numbers) / 100, "name": name, "query": {"pp": key, "muc": 36}}

    return _entry("special-methods", [item("V1", [f"{n:02d}" for n in range(36)], "v1"),
                                      item("Dàn động", [f"{n:02d}" for n in range(31)], "msme")])


def test_a_set_is_named_by_its_method_and_opens_on_its_own_page() -> None:
    board = _board()
    board["lists"].append(_sets())
    main = _main(page.render(board, _record(), ROOT / "data", "2026-12-13", "56008"))
    card = main.select_one('article[data-list="special-methods"]')
    assert card.find_parent("section")["id"] == "app-next-de"
    links = card.select(".app-hub-chips a")
    assert [a.get_text(" ") for a in links] == ["V1 36 số", "Dàn động 31 số"]
    assert [a["href"] for a in links] == ["dan-dac-biet.html?pp=v1&muc=36", "dan-dac-biet.html?pp=msme&muc=36"]
    rule = card.select_one(".app-hub-rule").get_text()
    assert "nằm trong các số của mục" in rule
    assert "31,00% – 36,00%" in rule
    assert sorted(page.consensus(board["lists"], "de")) == ["22", "38"]


def test_a_group_without_a_single_card_is_left_out() -> None:
    board = _board()

    def groups() -> list[str]:
        main = _main(page.render(board, _record(), ROOT / "data", "2026-12-13", "56008"))
        for block in main.select(".app-hub-group"):
            assert block.select_one("article, table"), block.select_one("h3").get_text()
        return [head.get_text() for head in main.select("#app-next-de .app-hub-group h3")]

    assert "Dàn số" not in groups()
    board["lists"].append(_sets())
    assert "Dàn số" in groups()


def test_the_rule_counts_the_numbers_only_when_every_item_has_as_many() -> None:
    def items(*sizes: int) -> list[dict]:
        return [{"rule": {"on": "special", "numbers": [f"{n:02d}" for n in range(size)]}} for size in sizes]

    assert "nhóm 8 số" in page.list_rule(items(8, 8))
    assert "nằm trong các số của mục" in page.list_rule(items(8, 4))
    assert page.list_rule(items(2, 1)) == page.rule_text(items(2)[0]["rule"])


def test_no_chart_carries_a_native_tooltip() -> None:
    html = page.render(_board(), _record(), ROOT / "data", "2026-12-13", "56008")
    soup = BeautifulSoup(html, "html.parser")
    assert soup.select("svg")
    assert not soup.select("svg title, [title]")
    assert not re.search(r"<title[^>]*>[^<]*</title>", html.split("</head>", 1)[1])
