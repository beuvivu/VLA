from __future__ import annotations

from pathlib import Path

from pages.build_landing_page import _fmt2, build_landing_page
from web.web_security import json_for_html_script

ROOT = Path(__file__).resolve().parents[2]


def test_landing_page_contains_navigation_and_sections(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    outputs = build_landing_page(repo_root=repo_root, docs_dir=tmp_path)

    assert (tmp_path / "index.html") in outputs
    assert not (tmp_path / "landing.html").exists()

    html = (tmp_path / "index.html").read_text(encoding="utf-8")

    for section_id in [
        "tong-quan",
        "ket-qua",
        "chuc-don-vi",
        "ai-ml",
        "tan-suat-loto",
        "tan-suat-de",
        "gan-nhip",
        "cap-lon",
        "dau-duoi-tong",
        "db-tuan-thang",
        "duong-cau",
        "backtest",
    ]:
        assert f'id="{section_id}"' in html or f"id='{section_id}'" in html
        assert f"#{section_id}" in html

    assert 'class="app-rail"' in html
    assert 'class="dock"' not in html
    assert "Các phần trong trang" in html
    assert "Kết quả hàng ngày" in html
    assert "Chục × đơn vị" in html
    assert "data-number" in html
    assert "landing-data" in html
    assert "statistics.html" not in html
    assert "landing_desktop.html" not in html
    assert 'href="tan-suat-loto.html"' in html


def test_landing_page_is_self_contained(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    build_landing_page(repo_root=repo_root, docs_dir=tmp_path)
    html = (tmp_path / "index.html").read_text(encoding="utf-8")

    assert "https://cdn" not in html
    assert "http://cdn" not in html
    assert "<script type=\"application/json\" id=\"landing-data\">" in html


def test_landing_page_escapes_embedded_data_and_avoids_untrusted_inner_html(
    tmp_path: Path,
) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    build_landing_page(repo_root=repo_root, docs_dir=tmp_path)
    rendered = (tmp_path / "index.html").read_text(encoding="utf-8")

    payload = json_for_html_script({"value": "</script><img src=x onerror=alert(1)>&"})
    assert "</script>" not in payload
    assert "<img" not in payload
    assert "\\u003c" in payload and "\\u0026" in payload
    assert _fmt2("' onmouseover='alert(1)") == ""
    assert "li.innerHTML =" not in rendered
    assert "Content-Security-Policy" in rendered
    assert 'name="referrer" content="no-referrer"' in rendered


def test_the_landing_page_delegates_clicks_instead_of_binding_every_cell() -> None:
    nguon = (ROOT / "src" / "pages" / "build_landing_page.py").read_text(encoding="utf-8")
    assert "document.querySelectorAll('[data-number]').forEach" not in nguon, (
        "quay lại lối gắn trình nghe cho từng phần tử mang data-number"
    )
    assert "goc.closest('[data-number]')" in nguon, (
        "phải uỷ quyền bằng closest thay vì gắn từng phần tử"
    )


def test_every_number_element_on_the_landing_page_can_still_be_opened() -> None:
    trang = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for o in ("inspect-num", "inspect-mode", "inspect-title", "inspect-score",
              "inspect-prob", "inspect-reason", "inspect-evidence",
              "inspect-summary", "inspect-lines"):
        assert f'id="{o}"' in trang, f"thiếu ô {o} mà showNumber ghi vào"
    assert trang.count("data-number=") > 100, (
        "trang phải còn các phần tử mang data-number để uỷ quyền có việc"
    )


def test_the_panel_receives_probabilities_between_zero_and_one(tmp_path: Path) -> None:
    import pandas as pd

    from pages.build_landing_page import _load_explain_map

    out = tmp_path / "data" / "ai_ml"
    out.mkdir(parents=True)
    for mode, percent in (("de", ["0.9999", "1.0003"]), ("loto", ["23.7866", "24.1"])):
        pd.DataFrame({"number_str": ["07", "31"], "ai_cau_score": ["12.5", "49.8"], "ai_prob_percent": percent,
                      "primary_reason": "r", "ai_evidence": "e", "explain_text": "s"}).to_csv(
            out / f"cau_number_explain_{mode}.csv", index=False)
    pd.DataFrame({"number_str": ["31"], "rule_score": ["11.0668"], "lag_days": ["13"], "current_streak": ["0"],
                  "path_line": "L13", "reason": "Cầu bền", "p_mean": ["0.0146"], "hits": ["28"],
                  "trials": ["1980"]}).to_csv(out / "cau_position_evidence_de.csv", index=False)
    explain = _load_explain_map(tmp_path)
    assert {n: row["prob"] for n, row in explain["de"].items()} == {"07": 0.009999, "31": 0.010003}
    assert {n: row["prob"] for n, row in explain["loto"].items()} == {"07": 0.237866, "31": 0.241}
    assert explain["de"]["31"]["lines"] == [
        {"lag": "13", "path_line": "L13", "streak": "0", "score": "11.1", "reason": "Cầu bền"}]


def test_a_rate_is_never_read_as_a_percentage_by_its_size() -> None:
    from pages.build_landing_page import _pct

    assert [_pct(v) for v in (0.0, 0.0101, 0.2379, 1.0, 1.5)] == ["0.0%", "1.0%", "23.8%", "100.0%", "150.0%"]


def test_the_bridge_tables_print_the_ratio_they_can_be_checked_against(tmp_path: Path) -> None:
    import re

    from bs4 import BeautifulSoup

    build_landing_page(repo_root=ROOT, docs_dir=tmp_path)
    tables = BeautifulSoup((tmp_path / "index.html").read_text(encoding="utf-8"), "html.parser").select(
        ".basis-merged table")
    assert len(tables) == 2
    for table in tables:
        rows = table.select("tbody tr")
        assert rows
        for row in rows:
            hits, trials = map(int, row.select_one("td.col-hit_ratio").get_text(strip=True).split("/"))
            assert row.select_one("td.col-hit_rate").get_text(strip=True) == f"{100 * hits / trials:.1f}%"
            assert row.select_one("td.col-rule_kind").get_text(strip=True) in {"Đang chạy", "Ổn định"}
            assert re.search(r"dự báo kỳ tới \d+,\d{2}%", row.select_one("td.col-reason").get_text(strip=True))


def test_the_conditional_tables_print_the_baseline_and_fdr_beside_the_raw_rate() -> None:
    import pandas as pd

    from pages.build_landing_page import CONDITIONAL_COLUMNS, _render_table

    df = pd.DataFrame([{"prev_special_2d": "42", "next_loto": "96", "count": 21, "base_count": 40,
                        "conditional_rate": 0.525, "baseline_rate": 0.24, "posterior_rate": 0.24004,
                        "lift": 1.0, "p_value": 9.4e-5, "q_value_fdr": 0.94}])
    for prev in ("prev_special_2d", "prev_loto"):
        assert CONDITIONAL_COLUMNS[prev][:2] == [prev, "next_loto"]
    html = _render_table(title="t", subtitle="s", df=df, columns=CONDITIONAL_COLUMNS["prev_special_2d"])
    for label in ("Tỷ lệ có điều kiện", "Mức nền", "Ước lượng sau co về nền", "q (FDR)"):
        assert f">{label}</th>" in html
    assert ">52.5%</td>" in html and ">24.0%</td>" in html and ">0.94</td>" in html


def test_tied_rows_keep_their_file_order_on_every_machine() -> None:
    import pandas as pd

    from pages.build_landing_page import _sort_top

    df = pd.DataFrame({"id": range(300), "rule_score": [1.0, 2.0, 3.0] * 100})
    out = _sort_top(df, "rule_score", limit=300)
    for score, group in out.groupby("rule_score", sort=False):
        assert group["id"].is_monotonic_increasing, score
