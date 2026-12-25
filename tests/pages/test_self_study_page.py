from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from draw_law_helpers import ONE
from forecast import self_study as ss
from pages import build_self_study as page

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = json.loads((ROOT / "data" / ss.OUT).read_text(encoding="utf-8"))
JOURNAL = ss.read_journal(ROOT / "data" / ss.JOURNAL)
REGISTRY = json.loads((ROOT / "data" / page.MODEL_REGISTRY).read_text(encoding="utf-8"))
KNOWLEDGE = json.loads((ROOT / "data" / page.KNOWLEDGE).read_text(encoding="utf-8"))
HTML = page.render(SUMMARY, JOURNAL, REGISTRY, KNOWLEDGE)
SECTIONS = ("knowledge", "found", "experience", "forecast")


def _soup(summary: dict = SUMMARY, journal: list[dict] = JOURNAL, registry: dict | None = REGISTRY,
          kb: dict | None = KNOWLEDGE) -> BeautifulSoup:
    return BeautifulSoup(page.render(summary, journal, registry, kb), "html.parser")


SOUP = _soup()


def _flat(text: str) -> str:
    return " ".join(text.split())


def _text(node) -> str:
    return _flat(node.get_text(" "))


def test_every_sentence_of_the_learner_is_on_the_page() -> None:
    text = _text(SOUP)
    assert len(SUMMARY["reading"]) == 10
    for sentence in SUMMARY["reading"].values():
        assert _flat(sentence) in text
    assert _text(SOUP.select_one("#app-hub-verdict")).endswith(SUMMARY["reading"]["conclusion"])


def test_special_prize_comes_before_loto_in_every_section() -> None:
    for name in SECTIONS:
        order = [node["id"] for node in SOUP.select(f"#app-study-{name} .app-hub-group[id]")]
        assert order == [f"app-study-{name}-de", f"app-study-{name}-loto"]
    assert "Đề" not in re.findall(r"\w+", _text(SOUP.select_one(".app-hub")))


def test_the_page_lists_every_idea_and_hypothesis_with_its_own_numbers() -> None:
    for mode in ss.MODES:
        block = SUMMARY["modes"][mode]
        rows = SOUP.select(f"#app-study-knowledge-{mode} tbody tr")
        assert {row["data-evidence-row"] for row in rows} == {f"study-{mode}-{item['key']}" for item in block["ideas"]}
        by_row = {row["data-evidence-row"]: _text(row) for row in rows}
        for item in block["ideas"]:
            text = by_row[f"study-{mode}-{item['key']}"]
            assert page.ui.pct(item["rate"]) in text and page.ui.pct(item["reach"], 1) in text
            assert page.idea_label(item["status"], SUMMARY["config"]["large"]) in text
        found = [_text(row.th) for row in SOUP.select(f"#app-study-found-{mode} tbody tr")]
        assert sorted(found) == sorted(_flat(item["text"]) for item in block["found"])
        numbers = [_text(row.th) for row in SOUP.select(f"#app-study-forecast-{mode} tbody tr")]
        assert numbers == [item["number"] for item in block["next"]] and len(numbers) == ss.TOP


def test_ideas_are_listed_by_verdict_then_by_the_size_of_the_deviation() -> None:
    order = page.STATUS_ORDER
    assert order[0] == "co-bang-chung" and order.index("theo-doi") < order.index("chua-du") < order.index("loai")
    assert order.index("con-dau-hieu") < order.index("dang-kiem") < order.index("khong-giu")
    for mode in ss.MODES:
        ideas = {f"study-{mode}-{item['key']}": item for item in SUMMARY["modes"][mode]["ideas"]}
        shown = [ideas[row["data-evidence-row"]] for row in SOUP.select(f"#app-study-knowledge-{mode} tbody tr")]
        keys = [(order.index(item["status"]), -abs(item["z"])) for item in shown]
        assert keys == sorted(keys) and any(item["z"] < 0 for item in shown)


def test_long_tables_show_ten_rows_and_keep_the_rest_behind_a_button() -> None:
    for name, rows in (("knowledge", "ideas"), ("found", "found")):
        for mode in ss.MODES:
            total = len(SUMMARY["modes"][mode][rows])
            block = SOUP.select_one(f"#app-study-{name}-{mode}")
            hidden = block.select("details tbody tr")
            assert len(block.select("tbody tr")) - len(hidden) == 10 and len(hidden) == total - 10
            assert _text(block.select_one("details summary")).startswith(f"Xem {total - 10} ")


def test_hypotheses_are_listed_by_verdict_then_newest_first() -> None:
    for mode in ss.MODES:
        rows = SOUP.select(f"#app-study-found-{mode} tbody tr")
        pills = [row.select_one(".app-study-status")["data-status"] for row in rows]
        assert pills == sorted(pills, key=page.STATUS_ORDER.index)
        days = ["-".join(reversed(_text(row.select("td")[-1]).split("/"))) for row in rows]
        for status in set(pills):
            own = [day for day, pill in zip(days, pills, strict=True) if pill == status]
            assert own == sorted(own, reverse=True)
        by_text = {_flat(item["text"]): item for item in SUMMARY["modes"][mode]["found"]}
        for row in rows:
            item, cells = by_text[_text(row.th)], [_text(cell) for cell in row.select("td")]
            after = page.signed(item["z_after"], 2) if item["draws_after"] else "—"
            assert cells == [page.FOUND_STATUS[item["status"]], after, _flat(page.ui.count(item["draws_after"])),
                             page.signed(item["z"], 2), page.ui.day(item["registered_at"])]


def test_a_hypothesis_recorded_today_has_no_score_yet() -> None:
    item = {**SUMMARY["modes"]["de"]["found"][0], "draws_after": 0, "z_after": 0.0, "status": "dang-kiem"}
    row = BeautifulSoup(page.found_block({"found": [item]}, "de"), "html.parser").select_one("tbody tr")
    assert [_text(cell) for cell in row.select("td")][1:3] == ["—", "0"]
    assert page.found_block({"found": []}, "de") == ""


def test_the_forecast_prints_the_difference_from_an_equal_chance() -> None:
    for mode in ss.MODES:
        block, digits = SUMMARY["modes"][mode], page.POINT_DIGITS[mode]
        for row, item in zip(SOUP.select(f"#app-study-forecast-{mode} tbody tr"), block["next"], strict=True):
            cells = [_text(cell) for cell in row.select("td")]
            assert cells[0] == page.ui.pct(item["p"], digits)
            assert cells[1] == page.signed(100 * (item["p"] - ss.base_rate(mode, 1)), digits)
            for reason in item["reasons"]:
                assert f"{reason['text']} ({page.signed(100 * reason['delta'], digits)})" in cells[2]


def test_the_diary_prints_the_last_draws_from_the_ledger_newest_first() -> None:
    rows = SOUP.select("#app-study-today tbody tr")
    assert [_text(row.th) for row in rows] == [page.ui.day(item["date"]) for item in reversed(JOURNAL[-page.DIARY_DRAWS:])]
    for row, item in zip(rows, reversed(JOURNAL[-page.DIARY_DRAWS:]), strict=True):
        cells = [_text(cell) for cell in row.select("td")]
        assert cells[0] == ("trúng" if item["hits_de"] == "1" else "trượt")
        assert cells[1] == f"{item['hits_loto']} số, chọn bừa {page.ui.decimal(float(item['base_loto']), 1)}"
        assert cells[2] == f"{item['settled_de']} · {item['settled_loto']}"
        assert cells[3] == f"±{page.ui.pct(float(item['margin_de']), 1)} · ±{page.ui.pct(float(item['margin_loto']), 2)}"
    last = JOURNAL[-1]
    entry = {**last, "date": "2027-01-15", "new_loto": "gan*roi", "new_de": "", "phase": "hang-ngay"}
    markup = page.diary([*JOURNAL, entry], SUMMARY["launched_on"])
    assert "LOTO: «số vắng lâu» gặp «số vừa về kỳ trước (lô rơi)»" in markup and "15/01/2027" in markup
    assert "được dựng lại từ sổ kết quả" in page.diary([{**entry, "phase": "dung-lai"}], "2026-12-22")
    assert "được dựng lại" not in page.diary([entry], "2026-12-22")


def _unproven() -> dict:
    summary = copy.deepcopy(SUMMARY)
    for mode in ss.MODES:
        for row in [*summary["modes"][mode]["ideas"], *summary["modes"][mode]["found"]]:
            row["status"] = "dang-kiem" if "text" in row else "chua-du"
    return summary


def test_proven_ideas_change_the_colour_of_the_verdict_and_the_count() -> None:
    summary = _unproven()
    soup = _soup(summary)
    assert soup.select_one("#app-hub-verdict")["data-tone"] == ""
    assert _text(soup.select(".app-hub-kpi")[-1]).startswith("Bằng chứng 0 ")
    summary["modes"]["de"]["found"][0]["status"] = "co-bang-chung"
    soup = _soup(summary)
    assert soup.select_one("#app-hub-verdict")["data-tone"] == "signal"
    assert _text(soup.select_one("#app-study-found-de tbody tr .app-study-status")) == "Có bằng chứng"
    assert _text(soup.select(".app-hub-kpi")[-1]).startswith("Bằng chứng 1 ")


def test_the_summary_tiles_count_what_the_sections_list() -> None:
    summary = _unproven()
    for mode, kept in (("de", -0.2), ("loto", 0.064)):
        summary["modes"][mode]["experience"]["kept"] = kept
        for item in summary["modes"][mode]["found"][:3]:
            item["status"] = "khong-giu"
    tiles = [_text(tile) for tile in _soup(summary).select(".app-hub-kpi")]
    ideas = [item for mode in ss.MODES for item in SUMMARY["modes"][mode]["ideas"]]
    assert tiles[1].startswith(f"Kiến thức {sum(item['settled'] for item in ideas)} /{len(ideas)} ")
    total = sum(len(SUMMARY["modes"][mode]["found"]) for mode in ss.MODES)
    assert tiles[2].startswith(f"Giả thuyết {total} ") and "6 đã không giữ được" in tiles[2]
    assert tiles[3].startswith("Kinh nghiệm 0% · 6% ")


def test_an_inconsistent_ledger_is_announced_on_the_page() -> None:
    warning = "Sổ nhật ký không khớp phép tính lại"
    assert warning not in page.render({**SUMMARY, "journal_consistent": True}, JOURNAL, REGISTRY, KNOWLEDGE)
    assert warning in page.render({**SUMMARY, "journal_consistent": False}, JOURNAL, REGISTRY, KNOWLEDGE)


def test_every_idea_opens_its_own_evidence() -> None:
    data = json.loads(SOUP.select_one("[data-app-evidence-values]").string)
    values = data.get("values", data)
    idents = {row["data-evidence-row"] for row in SOUP.select("[data-evidence-row]")}
    assert idents and idents <= set(values)
    for mode in ss.MODES:
        block = SUMMARY["modes"][mode]
        for item in block["ideas"]:
            steps = values[f"study-{mode}-{item['key']}"]["reasoningTrace"]["steps"]
            assert f"về {page.ui.pct(item['rate'])}, khoảng 95% từ {page.ui.pct(item['rate_low'])} đến" in steps[1]
            assert f"chọn bừa về {page.ui.pct(block['base'])}." in steps[1] and f"z = {page.signed(item['z'], 2)};" in steps[2]
            assert f"ngưỡng {ss.e_text(item['prospective']['log10_threshold'])}." in steps[3]


def test_the_other_learners_come_from_the_model_registry() -> None:
    rows = [_text(row.th) for row in SOUP.select("#app-study-others tbody tr")]
    assert rows[:4] == ["Học trực tuyến (Hedge hai trí nhớ) · Đặc Biệt", "Học trực tuyến (Hedge hai trí nhớ) · LOTO",
                        "Hệ ba tác tử · Đặc Biệt", "Hệ ba tác tử · LOTO"]
    assert "Kho tri thức" in rows and not any("tự học hằng ngày" in row.lower() for row in rows)
    entry = next(item for item in REGISTRY["models"] if item["model_id"] == "xsmb/online_hedge/loto")
    other = {"models": [{**entry, "model_id": "xsmt/online_hedge/loto"}, {**entry, "deployment": "production"}]}
    only = BeautifulSoup("<table>" + "".join(page.learner_rows(other)) + "</table>", "html.parser").select("tr")
    assert len(only) == 1 and _text(only[0].select("td")[0]) == "Đang dùng"
    assert "Chưa có sổ đăng ký mô hình." in _text(_soup(registry=None).select_one("#app-study-others"))
    assert "Luật tiến xa nhất" in _text(SOUP.select_one("#app-study-others"))
    assert "Luật tiến xa nhất" not in _text(_soup(kb=None).select_one("#app-study-others"))
    proven = copy.deepcopy(KNOWLEDGE)
    rules = [rule for rule in proven["rules"] if rule["kind"] == "lag"]
    for rule in rules:
        rule["status"] = "dang-kiem"
    assert "Chưa luật nào có bằng chứng." in page.knowledge_note(proven)
    rules[0]["status"] = "co-bang-chung"
    assert "1 luật đã có bằng chứng." in page.knowledge_note(proven)
    for rule, peak, threshold in zip(rules, (90.0, 50.0), (9000.0, 100.0), strict=False):
        rule["prospective"]["e_max"], rule["threshold_e"] = peak, threshold
    assert f"tiến xa nhất là «{rules[1]['text']}»: e cao nhất 50,00, ngưỡng 100." in page.knowledge_note(proven)


def test_the_guide_explains_every_limit_with_the_rule_in_force() -> None:
    guide = _text(_soup({**SUMMARY, "alpha": 0.01}).select_one("#app-study-guide"))
    assert "không quá 1,0%" in guide and page.ui.day(SUMMARY["launched_on"]) in guide
    low, high = (f"{100 * edge * ONE:.2f}".replace(".", ",") for edge in (0.95, 1.05))
    assert f"Đặc Biệt từ 9,50% đến 10,50%; LOTO từ {low}% đến {high}%" in guide
    halved = _text(_soup({**SUMMARY, "alpha": 0.005}).select_one("#app-study-guide"))
    assert "không quá 0,5%" in halved


def test_the_page_has_no_tooltip_and_no_data_address() -> None:
    assert not [tag.name for tag in SOUP.find_all(True) if tag.has_attr("title")]
    assert "vla" not in HTML.lower() and "github" not in HTML.lower()
    assert HTML.count("<h1>") == 1


def test_an_end_label_moves_to_the_side_with_fewer_lines_under_it() -> None:
    assert page.label_side(100.0, [], [], []) == "above"
    assert page.label_side(100.0, [77.0] * 3, [], []) == "below"
    assert page.label_side(100.0, [77.0] * 3 + [123.0] * 5, [], []) == "above"
    assert page.label_side(100.0, [], [80.0], []) == "below"
    assert page.label_side(100.0, [123.0], [80.0, 77.0], []) == "above"
    assert page.label_side(100.0, [123.0] * 9, [], [70.0]) == "below"


def test_a_line_that_ends_beside_a_spike_gets_its_label_off_the_line() -> None:
    dates = [f"{2000 + i // 12}-{i % 12 + 1:02d}-01" for i in range(120)]
    flat, spike = [0.0] * 120, [0.0] * 90 + [8.0, 14.0, 12.0, 11.5] + [10.0] * 26
    markup = page.line_chart(dates, [("de", flat, "Đặc Biệt 0,00"), ("loto", spike, "LOTO +10,00")], label="mẫu",
                             ticks=[(0.0, "0"), (5.0, "5"), (10.0, "10"), (15.0, "15")], scale=float, reference=(0.0, "mốc"))
    soup = BeautifulSoup(markup, "html.parser")
    ends = {g["data-tone"]: (float(g.circle["cy"]), g.text and float(g.find("text")["y"]), g.find("text")["data-side"])
            for g in soup.select("g[data-tone]")}
    assert ends["loto"][2] == "below" and ends["loto"][1] == pytest.approx(ends["loto"][0] + 21)
    assert ends["de"][2] == "above" and ends["de"][1] == pytest.approx(ends["de"][0] - 12)
    assert ends["loto"][0] < ends["de"][0] == float(soup.select_one(".app-study-reference")["y1"])
    assert page.line_chart(dates[:1], [], label="", ticks=[], scale=float, reference=(0.0, "")).startswith('<p class="app-hub-empty">')


def test_the_precision_chart_starts_and_ends_at_the_measured_errors() -> None:
    caption = _text(SOUP.select_one("#app-study-knowledge > figure figcaption"))
    for mode in ss.MODES:
        margin = SUMMARY["modes"][mode]["curve"]["margin"]
        assert f"{ss.MODE_NAME[mode]} từ ±{page.ui.pct(margin[0], 1)} xuống ±{page.ui.pct(margin[-1], 1)}" in caption
    for section, key in (("knowledge", "margin"), ("forecast", "gain")):
        figure = SOUP.select_one(f"#app-study-{section} > figure")
        labels = [_text(node) for node in figure.select(".app-study-end-label")]
        for mode, label, line in zip(page.MODES, labels, figure.select("polyline"), strict=True):
            curve = SUMMARY["modes"][mode]["curve"]
            assert len(line["points"].split()) == len(curve["dates"])
            last = f"±{page.ui.pct(curve[key][-1], 1)}" if key == "margin" else page.signed(curve[key][-1], 2)
            assert label == f"{ss.MODE_NAME[mode]} {last}"


def test_each_experience_cohort_is_drawn_and_tabulated() -> None:
    for mode in ss.MODES:
        cohorts = SUMMARY["modes"][mode]["experience"]["cohorts"]
        block = SOUP.select_one(f"#app-study-experience-{mode}")
        before, after = (block.select(f"circle.app-study-{name}") for name in ("before", "after"))
        assert len(before) == len(after) == len(cohorts)
        values = [c[key] for key in ("z_before", "z_after") for c in cohorts]
        heights = [float(node["cy"]) for node in [*before, *after]]
        scale = (max(heights) - min(heights)) / (max(values) - min(values))
        assert heights == pytest.approx([min(heights) + scale * (max(values) - value) for value in values], abs=0.12)
        assert len(block.select("tbody tr")) == len(cohorts)
        assert f"{cohorts[-1]['same_side']}/{cohorts[-1]['count']}" in _text(block.select("tbody tr")[-1])


def test_the_builder_skips_the_page_when_the_learner_has_not_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data, docs = tmp_path / "data", tmp_path / "docs"
    data.mkdir()
    assert page.build(data, docs) is None and not docs.exists()
    assert "bỏ qua" in capsys.readouterr().out
