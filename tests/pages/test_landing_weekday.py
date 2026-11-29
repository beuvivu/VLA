from __future__ import annotations

import json
from pathlib import Path

from bs4 import BeautifulSoup

from pages.build_landing_page import WEEKDAY_SUMMARY, _render_weekday_loto

NAMES = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def _summary(next_weekday: int = 3) -> dict:
    return {
        "draws": 700, "first": "2025-01-06", "through": "2026-12-06", "baseline_rate": 0.2376,
        "simulations": 200, "posterior_range": [0.2376, 0.2376],
        "verdict": "Chưa thứ nào có con số khác chọn bừa <thử>",
        "note": "Tỉ lệ = số kỳ có về ÷ số kỳ & mức nền 23,8%.",
        "next_draw": {"date": "2026-12-10", "weekday": next_weekday},
        "weekdays": [{
            "index": w, "name": NAMES[w], "draws": 100,
            "top": [{"number": f"{w}{k}", "hit_draws": 31 - k, "rate": (31 - k) / 100} for k in range(5)],
            "fair_top_median": 0.282, "fair_top_p95": 0.296, "top_p_holm": 0.0004 if w == 0 else 1.0,
        } for w in range(7)],
    }


def _render(tmp_path: Path, summary: dict | None) -> BeautifulSoup:
    path = tmp_path / WEEKDAY_SUMMARY
    path.parent.mkdir(parents=True, exist_ok=True)
    if summary is not None:
        path.write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
    return BeautifulSoup(_render_weekday_loto(tmp_path), "html.parser")


def test_each_weekday_is_one_row_with_its_five_numbers_and_rates(tmp_path: Path) -> None:
    soup = _render(tmp_path, _summary())
    rows = soup.select(".app-weekday-table tbody tr")
    assert [r.th.get_text(" ", strip=True).replace(" Kỳ tới", "") for r in rows] == NAMES
    monday = rows[0]
    assert [b.get_text() for b in monday.select(".app-weekday-num")] == ["00", "01", "02", "03", "04"]
    assert [s.get_text() for s in monday.select(".app-weekday-rate")] == ["31,0%", "30,0%", "29,0%", "28,0%", "27,0%"]
    assert monday.select_one(".app-weekday-count").get_text() == "31/100 kỳ"
    assert monday.select_one("td[data-label='p sau hiệu chỉnh']").get_text() == "< 0,001"
    assert rows[1].select_one("td[data-label='p sau hiệu chỉnh']").get_text() == "1,000"
    assert "28,2%" in monday.select_one("td[data-label='Con đầu khi quay công bằng']").get_text()


def test_the_weekday_of_the_next_draw_is_marked(tmp_path: Path) -> None:
    rows = _render(tmp_path, _summary(next_weekday=3)).select(".app-weekday-table tbody tr")
    assert [i for i, r in enumerate(rows) if "is-next" in (r.get("class") or [])] == [3]
    assert rows[3].select_one(".app-weekday-badge").get_text() == "Kỳ tới"


def test_the_verdict_and_note_are_printed_from_the_summary_and_escaped(tmp_path: Path) -> None:
    _render(tmp_path, _summary())
    html = _render_weekday_loto(tmp_path)
    assert "&lt;thử&gt;" in html and "<thử>" not in html
    assert "&amp; mức nền 23,8%" in html


def test_a_missing_summary_shows_an_empty_state(tmp_path: Path) -> None:
    soup = _render(tmp_path, None)
    assert soup.select_one(".empty").get_text() == "Chưa có dữ liệu LOTO theo thứ."
    assert soup.select(".app-weekday-table") == []


def test_the_built_home_page_carries_the_section_and_its_nav_entry() -> None:
    page = (Path(__file__).resolve().parents[2] / "docs" / "index.html").read_text(encoding="utf-8")
    soup = BeautifulSoup(page, "html.parser")
    section = soup.select_one("section#theo-thu")
    assert section is not None and len(section.select(".app-weekday-table tbody tr")) == 7
    assert soup.select_one("a[href$='#theo-thu']") is not None
