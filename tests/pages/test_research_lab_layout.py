import json
from pathlib import Path

from bs4 import BeautifulSoup

from pages.build_research_lab import build


def _render(tmp_path: Path, diagnostics: dict, firewall: dict) -> BeautifulSoup:
    research = tmp_path / "data" / "research"
    research.mkdir(parents=True)
    for filename, payload in (("scientific_diagnostics.json", diagnostics),
                              ("research_firewall_report.json", firewall)):
        (research / filename).write_text(json.dumps(payload), encoding="utf-8")
    return BeautifulSoup(build(tmp_path / "data", tmp_path / "docs").read_text(), "html.parser")


def _render_folder(tmp_path: Path) -> str:
    page = BeautifulSoup(build(tmp_path / "data", tmp_path / "docs").read_text(), "html.parser")
    return "\n".join(panel.get_text(" ") for panel in page.select(".rl-panel")
                     if panel.select_one("h2").get_text().startswith("Phòng chiến lược"))


def test_overview_keeps_family_counts_and_holdout_scope_separate(tmp_path: Path) -> None:
    page = _render(tmp_path, {"draw_days": 123, "end_date": "2026-10-06"}, {
        "anchor_date": "2026-10-05", "modes": {
            "loto": {"hypotheses": 20, "fdr_significant_train": 2,
                     "holdout_days": 12, "production_eligible_count": 1},
            "de": {"hypotheses": 10, "fdr_significant_train": 1,
                   "holdout_days": 11, "production_eligible_count": 0},
        },
    })
    values = {el["id"]: el.get_text(strip=True) for el in page.select("[data-lab-metric]")}
    assert values == {"rl-hypotheses": "30", "rl-fdr": "3", "rl-holdout": "12", "rl-eligible": "1"}
    assert "2026-10-06" in page.select_one(".rl-hero-stats").get_text()
    assert "2026-10-05" in page.select_one(".rl-overview").get_text()
    assert "LOTO" in page.select_one("#rl-holdout").parent.get_text()
    assert "chưa tự động đưa vào vận hành" in page.select_one("#rl-eligible").parent.get_text()


def test_missing_reports_are_unknown_instead_of_zero_or_live(tmp_path: Path) -> None:
    page = _render(tmp_path, {}, {})
    assert [el.get_text(strip=True) for el in page.select("[data-lab-metric]")] == ["—"] * 4
    assert "Chưa có báo cáo" in page.select_one(".rl-overview").get_text()
    assert "LIVE AI PROCESSING" not in str(page)
    assert len(page.select(".rl-pipeline")) == 1


def test_lab_navigation_reaches_all_existing_research_tables(tmp_path: Path) -> None:
    page = _render(tmp_path, {}, {})
    links = page.select(".rl-nav a[href^='#']")
    assert len(links) >= 5
    for link in links:
        assert page.select_one(link["href"]) is not None
    assert len(page.select(".rl-panel table")) == 11
    assert all(table.select("th[scope='col']") for table in page.select(".rl-panel table"))


def test_the_conditional_table_sets_each_rate_beside_that_numbers_own_base(tmp_path: Path) -> None:
    folder = tmp_path / "data" / "stats" / "conditional"
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps({
        "anchor_date": "2026-12-24", "current_special_2d": "56", "rows": 9900, "fdr_05_count": 0}), encoding="utf-8")
    (folder / "current_special_next_loto.csv").write_text(
        "special,special_str,number,number_str,trials,hits,p_raw,p_eb,baseline,p_value,q_value_fdr\n"
        "56,56,8,08,39,16,0.4103,0.2411,0.2410,0.0140,0.98\n"
        "56,56,94,94,39,17,0.4359,0.2602,0.2601,0.0140,0.98\n"
        "56,56,85,85,39,17,0.4359,0.2342,0.2342,0.0050,0.97\n", encoding="utf-8")
    table = _render(tmp_path, {}, {}).select_one("#rl-conditional table")
    assert [th.text for th in table.select("thead th")] == [
        "Số", "Có về / số kỳ", "Tỉ lệ thô", "Nền", "Sau co", "p", "q"]
    assert [[td.text for td in tr.select("td")][:5] for tr in table.select("tbody tr")] == [
        ["85", "17/39", "0.4359", "0.2342", "0.2342"],
        ["94", "17/39", "0.4359", "0.2601", "0.2602"],
        ["08", "16/39", "0.4103", "0.2410", "0.2411"],
    ]


def test_an_empty_conditional_table_spans_every_column(tmp_path: Path) -> None:
    table = _render(tmp_path, {}, {}).select_one("#rl-conditional table")
    assert int(table.select_one("tbody td")["colspan"]) == len(table.select("thead th"))


STRATEGY_HEAD = ("mode,strategy,category,full_active_days,full_hits,full_expected,full_lift,recent_lift,"
                 "full_p_value,full_q_value_fdr,research_gate_pass\n")


def _strategy_panels(tmp_path: Path, second: str) -> list:
    folder = tmp_path / "data" / "research"
    folder.mkdir(parents=True)
    (folder / "strategy_lab_loto.csv").write_text(
        STRATEGY_HEAD + "loto,Bộ Đặc Biệt,bong,4125,7202,7076.5,1.018,1.006,0.0399,0.24,False\n", encoding="utf-8")
    (folder / "strategy_lab_de.csv").write_text(STRATEGY_HEAD + second, encoding="utf-8")
    page = BeautifulSoup(build(tmp_path / "data", tmp_path / "docs").read_text(), "html.parser")
    return [panel for panel in page.select(".rl-panel") if panel.select_one("h2").get_text().startswith("Phòng chiến lược")]


def test_the_strategy_panels_say_no_rule_passed_when_the_table_says_so(tmp_path: Path) -> None:
    loto, special = _strategy_panels(tmp_path, (
        "de,Vị trí tail-tail plurality,position,4125,147,123.8,1.188,1.583,0.0210,0.26,False\n"
        "de,Lô rơi,repeat,4125,1032,983.1,1.050,1.094,0.0389,0.26,False\n"))
    rows = [[td.get_text(strip=True) for td in tr.select("td")] for tr in special.select("tbody tr")]
    assert rows[0] == ["Đồng thuận vị trí đuôi–đuôi", "Vị trí", "147 / 123.8", "1.188", "1.583", "0.0210", "0.26", "—"]
    assert [row[-1] for row in rows] == ["—", "—"]
    assert len(special.select("thead th")) == len(rows[0])
    text = special.get_text()
    assert "Không luật nào qua cổng: chưa có bằng chứng khác chọn bừa." in text and "Qua cổng:" not in text
    assert "2 luật chọn số cố định, chấm trên cả 4.125 kỳ" in text
    assert "«Đồng thuận vị trí đuôi–đuôi»: trúng 147, chọn bừa 123,8 (p = 0,021; q = 0,26)" in text
    assert "trúng 7.202, chọn bừa 7.076,5 (p = 0,040; q = 0,24)" in loto.get_text()


def test_the_strategy_panels_name_the_rule_that_passed(tmp_path: Path) -> None:
    _, special = _strategy_panels(tmp_path, (
        "de,Lô rơi,repeat,4125,1300,983.1,1.322,1.2,0.0000001,0.000002,True\n"
        "de,Sát kép,kep,4125,775,742.5,1.044,0.996,0.0978,0.39,False\n"))
    assert [tr.select("td")[-1].get_text(strip=True) for tr in special.select("tbody tr")] == ["ĐẠT", "—"]
    assert "Qua cổng: «Lô rơi»." in special.get_text() and "Không luật nào qua cổng" not in special.get_text()
    assert "chưa phải đủ điều kiện vận hành" in special.get_text()


def test_a_strategy_table_of_the_old_gate_prints_no_verdict(tmp_path: Path) -> None:
    folder = tmp_path / "data" / "research"
    folder.mkdir(parents=True)
    (folder / "strategy_lab_de.csv").write_text(
        "mode,strategy,category,holdout_precision,holdout_lift,holdout_q_value_fdr,research_gate_pass\n"
        "de,Lô rơi,repeat,0.0158,1.61,0.01,True\n", encoding="utf-8")
    text = _render_folder(tmp_path)
    assert "ĐẠT" not in text and "Qua cổng" not in text


CROSSLAG_COLUMNS = ("operator,position_a_name,position_b_name,lag_a_days,lag_b_days,train_p_value,train_lift,"
                    "validation_lift,holdout_lift,train_q_value_fdr,research_gate_pass\n")


def _crosslag_panel(tmp_path: Path, rows: str, **counts: int):
    folder = tmp_path / "data" / "research" / "crosslag_positional"
    folder.mkdir(parents=True)
    (folder / "report.json").write_text(json.dumps(counts), encoding="utf-8")
    (folder / "crosslag_rules_top.csv").write_text(CROSSLAG_COLUMNS + rows, encoding="utf-8")
    page = BeautifulSoup(build(tmp_path / "data", tmp_path / "docs").read_text(), "html.parser")
    panel = page.select_one("#rl-crosslag")
    return panel, [[td.get_text(strip=True) for td in tr.select("td")] for tr in panel.select("tbody tr")]


def test_the_cross_lag_table_is_ranked_by_training_and_shows_what_came_after(tmp_path: Path) -> None:
    panel, rows = _crosslag_panel(
        tmp_path,
        "tong,prize7_3,prize5_5,1,2,0.38,1.02,0.90,1.43,0.92,False\n"
        "tong,prize5_5,prize7_3,1,2,0.50,1.01,0.95,1.10,0.93,False\n"
        "tong,prize6_3,prize5_4,1,1,0.002,1.20,1.03,0.89,0.33,False\n"
        "concat,special,prize3_4,1,1,0.0001,1.14,1.01,1.05,0.21,False\n"
        "tong,prize5_4,prize6_3,1,1,0.002,1.20,1.03,0.89,0.33,False\n"
        "concat,prize3_4,special,1,1,0.05,1.10,0.98,1.02,0.70,False\n"
        "cham,prize1,,1,-1,0.06,1.08,1.00,0.97,0.71,False\n",
        hypotheses=5832, train_fdr_05_count=0, research_gate_pass_count=0)
    assert len(panel.select("thead th")) == len(rows[0])
    assert rows == [
        ["Ghép → LOTO", "special", "1", "prize3_4", "1", "1.140", "1.010", "1.050", "0.21", "—"],
        ["Tổng → đuôi Đặc Biệt", "prize6_3", "1", "prize5_4", "1", "1.200", "1.030", "0.890", "0.33", "—"],
        ["Ghép → LOTO", "prize3_4", "1", "special", "1", "1.100", "0.980", "1.020", "0.70", "—"],
        ["Chạm → Đặc Biệt", "prize1", "1", "—", "—", "1.080", "1.000", "0.970", "0.71", "—"],
        ["Tổng → đuôi Đặc Biệt", "prize7_3", "1", "prize5_5", "2", "1.020", "0.900", "1.430", "0.92", "—"],
        ["Tổng → đuôi Đặc Biệt", "prize5_5", "1", "prize7_3", "2", "1.010", "0.950", "1.100", "0.93", "—"],
    ]
    text = panel.get_text()
    assert "5.832 quy tắc, 0 quy tắc qua FDR 5% ở tập huấn luyện." in text
    assert "6 dòng của bảng có độ nâng trung bình 1,09 ở huấn luyện, 0,98 ở kiểm định và 1,08 ở giữ lại" in text
    assert "Không quy tắc nào qua cổng." in text


def test_a_cross_lag_rule_that_passed_the_gate_comes_first_and_is_counted(tmp_path: Path) -> None:
    panel, rows = _crosslag_panel(
        tmp_path,
        "lon,prize2_1,prize1,1,2,0.0001,1.30,0.97,0.95,0.04,False\n"
        "bo,prize4_2,prize1,1,2,0.0004,1.25,1.20,1.19,0.05,True\n",
        hypotheses=1200, train_fdr_05_count=2, research_gate_pass_count=1)
    assert [(row[0], row[-1]) for row in rows] == [("Bộ → LOTO", "CẦN XEM XÉT"), ("Lộn → LOTO", "—")]
    assert "1.200 quy tắc, 2 quy tắc qua FDR 5%" in panel.get_text()
    assert "1 quy tắc qua cổng: đáng xem tiếp, chưa phải đủ điều kiện vận hành." in panel.get_text()


def test_an_empty_cross_lag_table_spans_every_column_and_reads_nothing(tmp_path: Path) -> None:
    panel = _render(tmp_path, {}, {}).select_one("#rl-crosslag")
    assert int(panel.select_one("tbody td")["colspan"]) == len(panel.select("thead th"))
    assert "quy tắc qua cổng" not in panel.get_text() and "Không quy tắc nào" not in panel.get_text()


def test_venue_cards_print_the_measured_reading_or_say_nothing_is_measured(tmp_path: Path) -> None:
    empty = _render(tmp_path / "trong", {}, {})
    assert "Chưa có số đo theo đài quay." in empty.select_one("#rl-venue").get_text()
    assert "Chưa có số đo theo đài." in empty.select_one("#rl-venue-tests").get_text()

    venue_dir = tmp_path / "co" / "data" / "stats" / "venue"
    venue_dir.mkdir(parents=True)
    (venue_dir / "xsmb_venue_effects.json").write_text(json.dumps({
        "reading": "Câu kết luận đo được 12345.",
        "cage_monitor": [{"venue": "Đài Thử", "draws": 610, "draws_per_week": 1, "p_value": 0.5, "p_holm": 0.9,
                          "detector_log10_max": 7.5, "detector_log10_threshold": 6.1,
                          "detector_alarm_on": "2024-04-20", "detector_alarm_last": "2024-11-24",
                          "detector_in_alarm": False}],
        "heterogeneity": [{"label": "số lần ra của 100 con LOTO", "grouping": "đài", "p_value": 0.004,
                           "p_holm": 0.04, "rejected": False}],
        "benchmark": {"test_draws": 730, "modes": {"loto": {"comparisons": {
            "đài": {"vs_pooled": {"z": 2.5}, "promoted": True}}}},
            "adaptive_cage": {"draws": 3908, "gated": {"z": 0.91, "promoted": False}}},
    }), encoding="utf-8")
    page = _render(tmp_path / "co", {}, {})
    monitor = page.select_one("#rl-venue")
    assert "Câu kết luận đo được 12345." in monitor.get_text()
    row = [td.get_text(strip=True) for td in monitor.select("tbody tr")[0].select("td")]
    assert row[0] == "Đài Thử" and row[-1] == "Từ 2024-04-20 tới 2024-11-24"
    tests = page.select_one("#rl-venue-tests").get_text()
    assert "z = 2.50" in tests and "z = 0.91" in tests
    assert page.select_one(".rl-nav a[href='#rl-venue']") is not None


def test_cage_bayes_card_prints_the_measured_rows_or_says_nothing_is_measured(tmp_path: Path) -> None:
    empty = _render(tmp_path / "trong", {}, {})
    assert "Chưa có số đo của bộ máy Bayes theo đoạn." in empty.select_one("#rl-cage-bayes").get_text()

    out = tmp_path / "co" / "data" / "forecast" / "cage_bayes"
    out.mkdir(parents=True)
    year = {"label": "2024", "loto": {"draws": 362, "total": 7.63, "z": 1.3}, "de": {"draws": 362, "total": 2.42, "z": 1.9},
            "uniform_weight": 0.417, "log10_lr": 4.55}
    (out / "summary.json").write_text(json.dumps({
        "reading": "Câu đọc đo được 67890.",
        "by_year": [year],
        "windows": {"all": {**year, "label": "toàn bộ"}, "last": {**year, "label": "730 kỳ cuối"}},
        "prospective": {"registered_on": "2026-11-23", "draws": 4, "log10_e": -0.12, "log10_threshold": 2.0},
    }), encoding="utf-8")
    card = _render(tmp_path / "co", {}, {}).select_one("#rl-cage-bayes")
    assert "Câu đọc đo được 67890." in card.get_text()
    rows = [[td.get_text(strip=True) for td in tr.select("td")] for tr in card.select("tbody tr")]
    assert [row[0] for row in rows] == ["2024", "toàn bộ", "730 kỳ cuối", "Tiến cứu từ sau 2026-11-23"]
    assert rows[0][2] == "+7.63 (z = 1.30)" and rows[0][4] == "41.7%" and rows[0][5] == "4.55"
    assert rows[-1][-1] == "-0.12 / ngưỡng 2"
