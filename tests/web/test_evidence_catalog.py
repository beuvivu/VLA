from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import pytest
from bs4 import BeautifulSoup

from research import digit_sum_hypothesis, hot_tail_test, strategy_lab
from web import evidence_catalog
from web.evidence_catalog import covered_pages, ml_row_evidence, registry, registry_json, tag_rows, values_block
from web.page_output import _attach_evidence
from privacy_helpers import LEAK_TOKENS
from web.ui_theme import SITE_NAV

ROOT = Path(__file__).resolve().parents[2]
PAGES = sorted((ROOT / "docs").glob("*.html"))
_DATA = re.compile(r'<script type="application/json" id="app-evidence-data" data-app-evidence>(.*?)</script>', re.S)


def _published_registry(page: Path) -> dict:
    found = _DATA.findall(page.read_text(encoding="utf-8"))
    assert len(found) == 1, f"{page.name}: cần đúng một khối bằng chứng, có {len(found)}"
    return json.loads(found[0])


def test_the_catalog_covers_every_page_a_reader_can_reach() -> None:
    nav = {href.split("#")[0] for _, items in SITE_NAV for href, _, _ in items}
    published = {page.name for page in PAGES}
    assert published, "docs/ rỗng: phép kiểm không được quét tập rỗng"
    assert (nav | published) - covered_pages() == set()


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_every_published_page_carries_sources_and_steps(page: Path) -> None:
    data = _published_registry(page)
    assert data["schema"] == evidence_catalog.SCHEMA_VERSION
    assert data["page"]["sources"], page.name
    assert data["page"]["reasoningTrace"]["steps"], page.name
    for entry in data["sections"]:
        assert (entry.get("match") or entry.get("heading")) and entry["sources"], entry
        assert entry["reasoningTrace"]["steps"], entry
    html = page.read_text(encoding="utf-8")
    scripts = BeautifulSoup(html, "html.parser").select("script[data-app-evidence][src]")
    assert len(scripts) == 1
    assert urlsplit(scripts[0]["src"]).path == "assets/app-evidence.js"
    assert not urlsplit(scripts[0]["src"]).scheme and not urlsplit(scripts[0]["src"]).netloc
    assert scripts[0].has_attr("defer")


def test_the_published_script_is_the_source_script() -> None:
    assert (ROOT / "docs/assets/app-evidence.js").read_bytes() == (ROOT / "src/web/assets/app-evidence.js").read_bytes()


def _deepest_entry(soup: BeautifulSoup, element) -> dict:
    best, best_depth = None, -1
    for entry in registry("index.html")["sections"]:
        if not entry.get("match"):
            continue
        anchors = [a for a in soup.select(entry["match"]) if a is element or a in element.parents]
        for anchor in anchors:
            depth = len(list(anchor.parents))
            if depth > best_depth:
                best, best_depth = entry, depth
    assert best is not None
    return best


def test_the_home_page_explains_each_number_by_its_own_calculation() -> None:
    soup = BeautifulSoup((ROOT / "docs/index.html").read_text(encoding="utf-8"), "html.parser")
    expected = {
        "#inspect-prob": ("Căn cứ của số đang chọn", "Xác suất = độ tin × xác suất thô của mô hình"),
        "#inspect-score": ("Căn cứ của số đang chọn", "Trọng số các tín hiệu đặt cố định"),
        ".basis-merged td.col-hit_rate": ("Vị trí đường cầu", "«Tỷ lệ» là thương của hai số ấy"),
        "#inspect-lines li": ("Vị trí đường cầu", "Điểm quy tắc cộng tỉ lệ trúng"),
        ".app-bridge-best h3": ("Cầu đẹp nhất", "Ô cầu đẹp nhất xếp theo độ dài cầu"),
        ".app-ai-score [data-number]": ("Điểm AI của 100 số", "Trọng số các tín hiệu đặt cố định"),
        "#tan-suat-loto [data-number]": ("Tần suất", "Đếm số lần mỗi số"),
        ".app-next-day td": ("Hôm trước → hôm sau", "mức nền là tỉ lệ có về của chính số hôm sau ấy"),
        ".app-first-prize-gap td": ("Giải nhất lâu chưa về", "hai số cuối của giải nhất"),
        ".app-month-loto td": ("Tần suất LOTO của tháng", "Chỉ đếm các kỳ của tháng đang chạy"),
        ".app-model-report td": ("Kiểm định AI/ML", "«Chọn bừa» là xác suất ấy của K số bất kỳ"),
        ".app-next-forecast h3": ("Bảng kết quả", "Lấy kỳ quay đã lưu"),
    }
    for selector, (title, phrase) in expected.items():
        element = soup.select_one(selector)
        assert element is not None, selector
        entry = _deepest_entry(soup, element)
        assert entry["title"] == title, (selector, entry["title"])
        assert any(phrase in step for step in entry["reasoningTrace"]["steps"]), selector
    assert {len(soup.select(css)) for css in (".app-ai-score", ".app-next-day", ".app-model-report")} == {2}
    path_steps = [s for s in _deepest_entry(soup, soup.select_one("#inspect-lines li"))["reasoningTrace"]["steps"]]
    assert not any("cầu đẹp nhất" in s or "Tỷ lệ lịch sử" in s for s in path_steps)


@pytest.mark.parametrize("name", sorted(covered_pages()))
def test_no_catalog_entry_spells_out_where_the_data_lives(name: str) -> None:
    text = json.dumps(registry(name), ensure_ascii=False)
    for token in LEAK_TOKENS:
        assert token not in text, f"{name} lộ {token!r}"
    published = {page.name: page for page in PAGES}
    data = registry(name)
    for entry in [data["page"], *data["sections"]]:
        for source in entry["sources"]:
            if "url" in source:
                page, _, anchor = source["url"].partition("#")
                assert page in published, source
                if anchor:
                    assert f'id="{anchor}"' in published[page].read_text(encoding="utf-8"), source


def test_attaching_twice_gives_the_same_page_even_after_attribute_reordering(tmp_path: Path) -> None:
    page = tmp_path / "tan-suat-loto.html"
    html = "<html><head><title>x</title></head><body><main><p>27</p></main></body></html>"
    once = _attach_evidence(page, html)
    assert _attach_evidence(page, once) == once
    reordered = once.replace(
        '<script src="assets/app-evidence.js" defer data-app-evidence></script>',
        '<script data-app-evidence="" defer="" src="assets/app-evidence.js"></script>',
    )
    assert reordered != once
    assert _attach_evidence(page, reordered) == once
    assert (tmp_path / "assets/app-evidence.js").exists()


def test_the_registry_cannot_close_its_own_script_tag(monkeypatch: pytest.MonkeyPatch) -> None:
    hostile = {"title": "</script><img src=x>", "snippet": "a & b"}
    monkeypatch.setattr(evidence_catalog, "_LOTO", hostile)
    text = registry_json("tan-suat-loto.html")
    assert "<" not in text and ">" not in text and "&" not in text
    assert hostile in json.loads(text)["page"]["sources"]


def _ml_frame(trust: float) -> pd.DataFrame:
    return pd.DataFrame({
        "number": [63, 5],
        "prob": [0.35 * 0.24213276 + 0.65 * 0.23797, 0.27],
        "raw_model_prob": [0.24213276, 0.31],
        "model_trust": [trust, trust],
        "quality_pass": [False, True],
    })


def test_ml_evidence_writes_out_the_shrinkage_with_real_numbers() -> None:
    rows = ml_row_evidence(_ml_frame(0.35), "loto")
    assert [ident for ident, _ in rows] == ["ml-loto-63", "ml-loto-05"]
    entry = rows[0][1]
    steps = " ".join(entry["reasoningTrace"]["steps"])
    assert "0,350 × 24,213% + 0,650 × 23,797% = 23,943%" in steps
    assert "quality_pass = False" in steps
    assert entry["reasoningTrace"]["confidenceScore"] == pytest.approx(0.35)
    assert entry["title"] == "Số 63 · ML LOTO"


def test_ml_evidence_without_skill_says_the_probability_is_the_baseline() -> None:
    frame = _ml_frame(0.0).assign(prob=[0.2383, 0.2383])
    steps = ml_row_evidence(frame, "loto")[0][1]["reasoningTrace"]["steps"]
    assert any("model_trust = 0" in step and "23,830%" in step for step in steps)
    de = ml_row_evidence(_ml_frame(0.35).assign(prob=[0.0108, 0.0101]), "de")[0][1]["reasoningTrace"]["steps"]
    assert any("chuẩn hoá" in step for step in de)
    assert not any(re.search(r"× \d+,\d+%", step) for step in de), "Đặc Biệt chuẩn hoá sau khi trộn: không được bịa nền"


def test_row_tags_go_to_body_rows_in_order() -> None:
    table = "<table><thead><tr><th>#</th></tr></thead><tbody><tr><td>1</td></tr>\n<tr class='x'><td>2</td></tr></tbody></table>"
    tagged = tag_rows(table, ["a", "b"])
    assert '<thead><tr><th>' in tagged
    assert re.findall(r'data-evidence-row="(\w)"', tagged) == ["a", "b"]
    assert 'data-evidence-cols' not in tagged
    assert tagged.count('data-evidence-cols="1,2"') == 0
    assert tag_rows(table, ["a", "b"], cols=(1, 2)).count('data-evidence-cols="1,2"') == 2
    block = values_block([("a", {"title": "</script>"})])
    assert block.startswith('<script type="application/json" data-app-evidence-values>')
    assert "</script>" not in block[len('<script type="application/json" data-app-evidence-values>'):-len("</script>")]


def test_the_published_dashboard_tags_every_ml_row_with_its_evidence() -> None:
    html = (ROOT / "docs/dashboard.html").read_text(encoding="utf-8")
    values: dict = {}
    for block in re.findall(r"data-app-evidence-values>(.*?)</script>", html, re.S):
        values.update(json.loads(block))
    ml = [src for src in _published_registry(ROOT / "docs" / "dashboard.html")["page"]["sources"]
          if src["title"] == "Mô hình ML thành phần"]
    assert [src["url"] for src in ml] == ["dashboard.html#app-dash-ml-loto", "dashboard.html#app-dash-ml-de"]
    for mode in ("loto", "de"):
        rows = re.findall(r'data-evidence-row="(ml-' + mode + r'-\d\d)" data-evidence-cols="2,3"', html)
        assert len(rows) == 10, (mode, rows)
        assert set(rows) <= set(values)
        anchor = f"dashboard.html#app-dash-ml-{mode}"
        assert {values[row]["sources"][0]["url"] for row in rows} == {anchor}
        assert f'id="app-dash-ml-{mode}"' in html


def test_ml_evidence_flags_files_made_under_the_old_trust_policy() -> None:
    from ml.ml_train import TRUST_POLICY_VERSION

    for trust in (0.0, 0.001075):
        steps = " ".join(ml_row_evidence(_ml_frame(trust), "loto")[0][1]["reasoningTrace"]["steps"])
        assert "luật trust CŨ" not in steps and "không ghi phiên bản" not in steps, trust
    unknown = " ".join(ml_row_evidence(_ml_frame(0.35), "loto")[0][1]["reasoningTrace"]["steps"])
    assert "luật trust CŨ" not in unknown and "không ghi phiên bản" in unknown
    current = _ml_frame(0.0).assign(prob=[0.2383, 0.2383], trust_policy_version=TRUST_POLICY_VERSION)
    steps = " ".join(ml_row_evidence(current, "loto")[0][1]["reasoningTrace"]["steps"])
    assert "luật trust CŨ" not in steps
    stale = current.assign(trust_policy_version=TRUST_POLICY_VERSION - 1)
    assert "luật trust CŨ" in " ".join(ml_row_evidence(stale, "loto")[0][1]["reasoningTrace"]["steps"])


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_every_catalog_section_points_at_a_block_the_page_really_has(page: Path) -> None:
    html = page.read_text(encoding="utf-8")
    for entry in _published_registry(page)["sections"]:
        if "heading" in entry:
            heads = [re.sub(r"<[^>]+>", "", h) for h in re.findall(r"<h[23][^>]*>(.*?)</h[23]>", html, re.S)]
            assert any(h.strip().startswith(entry["heading"]) for h in heads), (page.name, entry["heading"])
            continue
        ids = re.findall(r"#([\w-]+)", entry["match"])
        classes = re.findall(r"(?<![\w-])\.([\w-]+)", entry["match"])
        assert ids or classes, entry["match"]
        assert any(f'id="{ident}"' in html for ident in ids) or any(
            re.search(rf"""class=(["'])(?:(?!\1).)*?(?<![\w-]){re.escape(c)}(?![\w-])""", html) for c in classes
        ), (page.name, entry["match"])
        for col in re.findall(r"data-col='([\w-]+)'", entry["match"]):
            assert f"data-col='{col}'" in html or f'data-col="{col}"' in html, (page.name, col)


def test_live_forecasts_cite_the_cau_keo_table_not_the_live_draw() -> None:
    sections = {s["match"]: s for s in registry("live.html")["sections"]}
    titles = [src["title"] for src in sections["#live-predictions"]["sources"]]
    assert "Mô hình cầu-kèo AI/ML" in titles
    assert "Dự báo đã công bố trước kỳ quay" not in titles
    steps = " ".join(sections["#live-predictions"]["reasoningTrace"]["steps"])
    assert "không phải xác suất" in steps
    assert "Bảng kết quả đang quay" not in titles
    assert "Bảng kết quả đang quay" in [src["title"] for src in registry("live.html")["page"]["sources"]]
    snippets = " ".join(src["snippet"] for src in sections["#live-predictions"]["sources"])
    assert not re.search(r"cho kỳ \d\d-\d\d-\d{4}", snippets), snippets


def test_mixed_forecast_blocks_cite_both_model_pages() -> None:
    def ml_links(entry: dict) -> set[str]:
        return {s["url"] for s in entry["sources"] if s["title"] == "Mô hình ML thành phần"}

    both = {"dashboard.html#app-dash-ml-loto", "dashboard.html#app-dash-ml-de"}
    assert ml_links(registry("dashboard.html")["page"]) == both
    summaries = [s for s in registry("dashboard.html")["sections"] if s.get("title") == "Tóm tắt bản dự báo ML"]
    assert [s["match"] for s in summaries] == ["#app-dash-ml-loto .app-lab-summary", "#app-dash-ml-de .app-lab-summary"]
    assert [ml_links(s) for s in summaries] == [{"dashboard.html#app-dash-ml-loto"}, {"dashboard.html#app-dash-ml-de"}]


def test_dashboard_diagnostics_have_their_own_derivations() -> None:
    sections = {s.get("heading"): s for s in registry("dashboard.html")["sections"]}
    assert {"Trọng số", "Hiệu chỉnh"} <= set(sections)
    steps = " ".join(sections["Trọng số"]["reasoningTrace"]["steps"])
    assert "MẶC ĐỊNH" in steps and "ngoài mẫu" in steps
    assert "vector xác suất 100 số" not in steps.lower()


def test_confidence_page_risk_numbers_get_the_simulation_derivation() -> None:
    sections = {s.get("heading"): s for s in registry("do-tin-cay.html")["sections"]}
    risk = " ".join(sections["Rủi ro / lợi nhuận"]["reasoningTrace"]["steps"])
    assert "10 000 kỳ" in risk and "100/27" in risk
    assert "High" not in risk and "Medium" not in risk
    assert "Vòng phản hồi" in sections


def test_each_registered_hypothesis_card_is_explained_by_its_own_registration() -> None:
    sections = {s.get("heading"): s for s in registry("do-tin-cay.html")["sections"]}
    opening = "Giả thuyết đang kiểm tiến cứu: "
    cards = [h for h in _card_headings("do-tin-cay.html") if h.startswith(opening)]
    assert cards == [opening + "đuôi nóng", opening + "tổng – bóng – chạm"]
    for card, module in zip(cards, (hot_tail_test, digit_sum_hypothesis), strict=True):
        [entry] = [s for h, s in sections.items() if h and card.startswith(h)]
        steps = " ".join(entry["reasoningTrace"]["steps"])
        for day in (module.REGISTERED_ON, module.FIRST_TARGET):
            assert date.fromisoformat(day).strftime("%d-%m-%Y") in steps, (card, day)
        assert f"{module.MIN_DRAWS} kỳ" in steps and f"α = {module.ALPHA:.2f}".replace(".", ",") in steps, card
        assert card.removeprefix(opening) in entry["title"]


def test_cau_keo_scores_get_the_score_formula_not_the_probability_derivation() -> None:
    sections = {s.get("match"): s for s in registry("index.html")["sections"]}
    steps = " ".join(sections["#ai-ml"]["reasoningTrace"]["steps"])
    assert "0,38" in steps and "0,42" in steps, steps
    assert "không phải xác suất" in steps
    assert "vector xác suất 100 số" not in steps
    assert "Mô hình cầu-kèo AI/ML" in [src["title"] for src in sections["#ai-ml"]["sources"]]


def _card_headings(page: str) -> list[str]:
    html = (ROOT / "docs" / page).read_text(encoding="utf-8")
    body = html[re.search(r'class="(?:[^"]* )?ui-grid(?: [^"]*)?"', html).start():]
    heads = [re.sub(r"<[^>]+>", "", h).strip() for h in re.findall(r"<h[23][^>]*>(.*?)</h[23]>", body, re.S)]
    assert len(heads) >= 8, heads
    return heads


@pytest.mark.parametrize("page", ["do-tin-cay.html", "research-lab.html", "model-quality.html"])
def test_every_block_of_the_research_pages_carries_its_own_derivation(page: str) -> None:
    reg = registry(page)
    prefixes = [s["heading"] for s in reg["sections"] if "heading" in s]
    for head in _card_headings(page):
        if head.startswith("⚠"):
            continue
        assert any(head.startswith(prefix) for prefix in prefixes), (page, head)
    generic = " ".join(reg["page"]["reasoningTrace"]["steps"])
    for claim in ("High", "Medium", "FDR", "tập giữ lại", "hậu nghiệm"):
        assert claim not in generic, (page, claim)


def test_research_blocks_describe_what_their_numbers_are() -> None:
    lab = {s.get("heading") or s.get("match"): s for s in registry("research-lab.html")["sections"]}
    gaps = " ".join(lab["Gan tổng / chạm"]["reasoningTrace"]["steps"])
    assert "mô tả" in gaps and "0–18" in gaps and "FDR" not in gaps
    assert ".rl-metrics" in lab
    conf = {s.get("heading"): s for s in registry("do-tin-cay.html")["sections"]}
    assert "0,05 / k" in " ".join(conf["Các trục cầu kèo so với ngẫu nhiên"]["reasoningTrace"]["steps"])
    oos = " ".join(conf["Kiểm ngoài mẫu"]["reasoningTrace"]["steps"])
    assert "2015–2023" in oos and "từng kỳ" in oos
    assert "Holm" in " ".join(conf["Giả thuyết kỳ quay bị sắp đặt"]["reasoningTrace"]["steps"])


def test_the_strategy_text_quotes_the_gate_the_code_applies() -> None:
    lab = {s.get("heading"): s for s in registry("research-lab.html")["sections"]}
    text = " ".join(lab["Phòng chiến lược"]["reasoningTrace"]["steps"])
    limits = [f"{value:g}".replace(".", ",") for value in (strategy_lab.GATE_Q, strategy_lab.MIN_LIFT)]
    assert f"q ≤ {limits[0]}, độ nâng ≥ {limits[1]}" in text
    assert f"BH-FDR trên {len(strategy_lab.registry())} chiến lược" in text
    assert "tập giữ lại" not in text and "tập huấn luyện" not in text


def test_the_cross_lag_text_says_what_ranks_the_table_and_what_only_checks_it() -> None:
    lab = {s.get("heading"): s for s in registry("research-lab.html")["sections"]}
    text = " ".join(lab["Họ vị trí chéo độ trễ"]["reasoningTrace"]["steps"])
    assert "xếp theo p ở tập huấn luyện" in text and "tập giữ lại" in text and "không dùng để xếp hạng" in text


def test_sharpness_counts_get_the_histogram_not_the_brier_decomposition() -> None:
    sections = {s.get("heading"): s for s in registry("model-quality.html")["sections"]}
    sharp = " ".join(sections["Độ sắc"]["reasoningTrace"]["steps"])
    assert "24 khoảng" in sharp and "Brier" not in sharp
    assert "phân rã" not in " ".join(registry("model-quality.html")["page"]["reasoningTrace"]["steps"]).lower()


@pytest.mark.parametrize("trust", [0.0, 1.0])
def test_de_rows_at_trust_bounds_still_say_the_probabilities_are_normalised(trust: float) -> None:
    de = " ".join(ml_row_evidence(_ml_frame(trust), "de")[0][1]["reasoningTrace"]["steps"])
    assert "chuẩn hoá" in de and "dùng nguyên" not in de
    loto = " ".join(ml_row_evidence(_ml_frame(trust), "loto")[0][1]["reasoningTrace"]["steps"])
    assert "chuẩn hoá" not in loto


def test_ledger_actual_results_and_scores_are_not_explained_as_simulated_draws() -> None:
    sections = {s.get("match"): s for s in registry("index.html")["sections"]}
    steps = lambda m: " ".join(sections[m]["reasoningTrace"]["steps"])
    actual = steps(".fun-ledger td[data-col='actual']")
    assert "sổ kết quả" in actual and "Rút" not in actual
    loto = steps(".fun-ledger td[data-col='loto']")
    assert "26" in loto and "23,8%" in loto
    assert "xác suất mô hình" in steps(".fun-ledger td[data-col='sim']")
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert re.search(r"<td[^>]*data-col=.actual.", html), "sổ nhật ký phải gắn tên cột cho từng ô"


def test_bar_labels_are_identifiers_not_scores() -> None:
    sections = {s.get("match"): s for s in registry("index.html")["sections"]}
    label = " ".join(sections[".bar-label"]["reasoningTrace"]["steps"])
    assert "định danh" in label and "0,38" not in label
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'class="bar-value"[^>]*data-evidence-primary', html), "điểm phải là số chính của nút thanh"


@pytest.mark.parametrize("page", ["soi-cau-vi-tri.html", "index.html"])
def test_shadow_numbers_get_the_digit_mapping_not_the_bridge_derivation(page: str) -> None:
    sections = {s.get("match"): s for s in registry(page)["sections"]}
    steps = " ".join(sections["#app-main .app-bridge-shadow"]["reasoningTrace"]["steps"])
    assert "0↔5" in steps and "KHÔNG tham gia" in steps
    assert "10·d[a]" not in steps


def test_home_matrix_cells_open_their_value_and_pair_labels_are_split() -> None:
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    cell = re.search(r'<button class="matrix-cell"[^>]*>', html).group(0)
    value = re.search(r'data-value="([^"]*)"', cell).group(1)
    assert f'data-evidence-value="{value}"' in cell
    assert re.search(r'class="bar-label"><span>\d\d</span>-<span>\d\d</span>', html), "cặp phải tách thành hai phần tử số"


def test_dashboard_suggestion_metadata_is_not_a_forecast_probability() -> None:
    sections = {s.get("heading"): s for s in registry("dashboard.html")["sections"]}
    steps = " ".join(sections["Danh sách gợi ý"]["reasoningTrace"]["steps"])
    assert "siêu dữ liệu" in steps and "không phải xác suất" in steps


def test_calendar_values_cite_the_calendar_engine_and_only_results_cite_the_ledger() -> None:
    sections = {s.get("match"): s for s in registry("index.html")["sections"]}
    cal = sections["#app-calendar"]
    assert [src["title"] for src in cal["sources"]] == ["Bộ tính lịch âm dương Việt Nam"]
    assert "không đọc từ sổ kết quả" in " ".join(cal["reasoningTrace"]["steps"])
    snippet = cal["sources"][0]["snippet"]
    assert "kinh độ Mặt Trời" in snippet and "Julius" in snippet and "địa chi" in snippet
    special = sections["#app-calendar .app-calendar-result, #app-calendar .app-calendar-special"]
    assert any(src["title"].startswith("Sổ kết quả") for src in special["sources"])
