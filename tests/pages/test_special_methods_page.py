from __future__ import annotations

import json
import re
from datetime import date, timedelta
from html.parser import HTMLParser

import numpy as np
import pytest

from forecast import special_methods as sm
from pages import build_special_methods as page


def _report() -> dict:
    rng = np.random.default_rng(7)
    size = sm.START + 70
    day = date(2021, 3, 1)
    dates = []
    for _ in range(size):
        dates.append(day.isoformat())
        day += timedelta(days=1)
    weekdays = np.array([date.fromisoformat(d).weekday() for d in dates])
    return sm.run(sm.History(dates, rng.integers(0, 100, size=size), weekdays), frozenset())


REPORT = _report()


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def _tags(markup: str) -> list[tuple[str, dict[str, str | None]]]:
    parser = _Tags()
    parser.feed(markup)
    return parser.tags


def test_the_page_prints_the_report_and_carries_it_for_the_browser():
    markup = page.render(REPORT)
    assert REPORT["verdict"].replace("<", "&lt;") in markup
    data = re.search(r'<script id="app-dd-data" type="application/json">(.*?)</script>', markup, re.S).group(1)
    assert json.loads(data) == REPORT
    numbers = re.search(r'<ul class="app-dd-dan" id="app-dd-dan"[^>]*>(.*?)</ul>', markup).group(1)
    assert re.findall(r"<li>(\d\d)</li>", numbers) == sm.next_numbers(REPORT, "consensus", 36)
    assert len(sm.next_numbers(REPORT, "consensus", 36)) == 36
    assert "vla" not in markup.lower()
    assert all("title" not in attrs for tag, attrs in _tags(markup) if tag != "link")


def test_each_kind_of_method_gives_its_own_dan():
    rank = REPORT["next"]["rank"]["v3"]
    top10 = [rank[i:i + 2] for i in range(0, 20, 2)]
    assert sm.next_numbers(REPORT, "v3", 10) == sorted(top10) != top10
    assert sm.next_numbers(REPORT, "union", 20) == re.findall("..", REPORT["next"]["sets"]["union"]["20"])
    assert sm.next_numbers(REPORT, "consensus", 64) == re.findall("..", REPORT["next"]["sets"]["consensus"]["64"])
    assert sm.next_numbers(REPORT, "msme", 10) == re.findall("..", REPORT["next"]["msme"]["numbers"])
    assert page.dan_note(REPORT, "union", 20).startswith(f"{len(sm.next_numbers(REPORT, 'union', 20))} số: hợp top 20")
    v5 = page.dan_note(REPORT, "v5", 50)
    assert "Bộ trọng số đang dùng" in v5 and f"{REPORT['next']['v5']['hits']}/{REPORT['next']['v5']['tests']} kỳ thử" in v5
    assert "Bộ trọng số" not in page.dan_note(REPORT, "v3", 50)
    state = REPORT["next"]["msme"]["state"]
    assert page.STATES[state] in page.dan_note(REPORT, "msme", 10)


def test_the_board_opens_the_page_at_its_default_size():
    assert page.DEFAULT_LEVEL == sm.DEFAULT_LEVEL
    assert sm.DEFAULT_LEVEL in sm.LEVELS
    script = (page.TEMPLATES / "special_methods.js").read_text(encoding="utf-8")
    assert f"const DEFAULT_LEVEL = {sm.DEFAULT_LEVEL};" in script


def test_every_method_has_its_own_short_name():
    keys = [key for key, _, _, _ in sm.METHODS]
    assert list(sm.SHORT) == keys
    assert len(set(sm.SHORT.values())) == len(keys)


def test_the_track_follows_each_kind_of_method():
    track = REPORT["track"]
    rows = page.track_rows(REPORT, "v8", 20)
    assert [r[2] for r in rows] == [rank < 20 for rank in track["rank"]["v8"]]
    assert [r[3] for r in rows] == [str(rank + 1) for rank in track["rank"]["v8"]]
    assert [r[3] for r in page.track_rows(REPORT, "union", 40)] == [str(x) for x in track["union_size"]["40"]]
    assert [r[2] for r in page.track_rows(REPORT, "union", 40)] == [bool(x) for x in track["union"]["40"]]
    assert [r[3] for r in page.track_rows(REPORT, "consensus", 40)] == ["40"] * 60
    assert [r[2] for r in page.track_rows(REPORT, "msme", 40)] == [bool(x) for x in track["msme"]["hit"]]
    assert "Hạng của số về" in page.track_inner(REPORT, "v1", 10) and "Cỡ dàn" in page.track_inner(REPORT, "msme", 10)


def test_the_matrix_marks_the_selected_cell_and_every_flagged_one():
    flagged = json.loads(json.dumps(REPORT))
    for row in flagged["summary"]:
        if (row["method"], row["level"]) in (("v7", 20), ("msme", 0)):
            row["p_holm"] = 0.001
    buttons = [attrs for tag, attrs in _tags(page.matrix_inner(flagged, ("v2", 50))) if tag == "button"]
    assert len(buttons) == 11 * 6 + 1
    marked = {(b["data-pp"], b["data-muc"]) for b in buttons if "app-dd-flag" in b["class"]}
    assert marked == {("v7", "20"), ("msme", "0")}
    assert [(b["data-pp"], b["data-muc"]) for b in buttons if b["aria-pressed"] == "true"] == [("v2", "50")]
    assert not any("app-dd-flag" in b["class"] for tag, b in _tags(page.matrix_inner(REPORT, ("v2", 50))) if tag == "button")


@pytest.mark.parametrize(("p", "text"), [
    (0.0, "< 0,001"), (0.000499, "< 0,001"), (0.0005, "0,001"), (0.0125, "0,013"), (0.05, "0,05"), (0.5, "0,5"),
    (0.5554, "0,555"), (0.9994, "0,999"), (0.9995, "1"), (1.0, "1"),
])
def test_p_values_round_half_up(p, text):
    assert page.p_text(p) == text


def test_rates_and_ratios_use_integer_rounding():
    assert page.expected_text(393.7) == "393,7" and page.expected_text(716.25) == "716,3"
    assert page.expected_text(1417.25) == "1.417,3" and page.expected_text(12.34) == "12,3"
    assert page.rate_tenths(49, 400) == 123 and page.rate_tenths(1, 3) == 333 and page.rate_tenths(2, 3) == 667
    assert page.ratio_text(10, 9.995) == "1,00" and page.ratio_text(406, 393.7) == "1,03" and page.ratio_text(7, 8) == "0,88"
    stats = page.stats_inner(REPORT, "v1", 10)
    row = next(r for r in REPORT["summary"] if r["method"] == "v1" and r["level"] == 10)
    assert f"<td>{page.expected_text(row['expected'])}</td>" in stats and "<td>10,0%</td>" in stats


def test_the_stats_note_reads_the_measured_p_values():
    row = next(r for r in REPORT["summary"] if r["method"] == "union" and r["level"] == 50)
    note = page.stats_note(REPORT, "union", 50)
    assert f"sau hiệu chỉnh Holm: {page.p_text(row['p_holm'])}" in note
    assert f"Chuỗi trượt dài nhất {row['longest_miss']} kỳ" in note and f"Đang trượt {row['current_miss']} kỳ" in note


def test_build_writes_the_page_only_when_the_report_exists(tmp_path):
    data_dir, docs_dir = tmp_path / "data", tmp_path / "docs"
    assert page.build(data_dir, docs_dir) == []
    source = data_dir / sm.OUT
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps(REPORT, ensure_ascii=False), encoding="utf-8")
    assert page.build(data_dir, docs_dir) == [docs_dir / page.PAGE]
    assert "app-dd-dan" in (docs_dir / page.PAGE).read_text(encoding="utf-8")
