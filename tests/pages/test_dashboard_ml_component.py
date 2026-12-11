import json
from pathlib import Path

import pandas as pd
import pytest
from bs4 import BeautifulSoup

from pages import build_dashboard


def _render(tmp_path: Path, monkeypatch, frames: dict[str, pd.DataFrame]) -> BeautifulSoup:
    ml = tmp_path / "data" / "ml"
    ml.mkdir(parents=True)
    for mode, frame in frames.items():
        frame.to_csv(ml / f"predict_next_{mode}_ml_top10.csv", index=False)
    monkeypatch.chdir(tmp_path)
    build_dashboard.main(["--docs-dir", str(tmp_path / "docs")])
    assert sorted(p.name for p in (tmp_path / "docs").glob("*.html")) == ["dashboard.html"]
    return BeautifulSoup((tmp_path / "docs" / "dashboard.html").read_text(encoding="utf-8"), "html.parser")


def _entries(page: BeautifulSoup) -> dict:
    out: dict = {}
    for block in page.select("[data-app-evidence-values]"):
        out.update(json.loads(block.get_text()))
    return out


@pytest.fixture
def forecast() -> pd.DataFrame:
    return pd.DataFrame({
        "predict_for_date": ["2026-10-26"] * 3,
        "number": ["07", "00", "83"],
        "prob_percent": [1.23456, 0.78912, 0.67891],
        "prob": [0.0123456, 0.0078912, 0.0067891],
        "raw_model_prob": [0.05, 0.04, 0.03],
        "model_trust": [0.0, 0.0, 0.0],
        "quality_pass": [False, False, False],
    })


def test_the_ml_component_is_one_group_of_the_dashboard(tmp_path: Path, monkeypatch, forecast) -> None:
    page = _render(tmp_path, monkeypatch, {"loto": forecast, "de": forecast})
    groups = page.select("section.app-dash-group")
    titles = [g.select_one("h2").get_text(strip=True) for g in groups]
    assert titles[-1] == "Thành phần học máy"
    last = groups[-1]
    assert [card["id"] for card in last.select("section[id^=app-dash-ml-]")] == ["app-dash-ml-loto", "app-dash-ml-de"]
    for mode, label in (("loto", "LOTO"), ("de", "Đặc Biệt")):
        card = last.select_one(f"#app-dash-ml-{mode}")
        assert label in card.get_text(" ", strip=True)
        region = card.select_one('.ui-table-wrap[role="region"][tabindex="0"][aria-label]')
        assert region is not None and region.select_one("table") is not None
    assert page.select_one('a[href="#app-dash-ml-loto"]') is not None
    guide = page.select_one("details#app-lab-guide")
    assert guide is not None and "Thành phần ML" in guide.get_text()


@pytest.mark.parametrize("mode", ["de", "loto"])
def test_the_ranking_keeps_published_order_precision_and_evidence(
    tmp_path: Path, monkeypatch, forecast, mode: str,
) -> None:
    page = _render(tmp_path, monkeypatch, {"loto": forecast, "de": forecast})
    card = page.select_one(f"#app-dash-ml-{mode}")
    rows = card.select("table tbody tr")
    assert [th.get_text(strip=True) for th in card.select("table thead th")][0] == "Hạng"
    assert [[cell.get_text(strip=True) for cell in row.select("td")] for row in rows] == [
        ["1", "07", "1.235%", "0.012346"],
        ["2", "00", "0.789%", "0.007891"],
        ["3", "83", "0.679%", "0.006789"],
    ]
    assert [row["data-evidence-row"] for row in rows] == [f"ml-{mode}-07", f"ml-{mode}-00", f"ml-{mode}-83"]
    assert all(row["data-evidence-cols"] == "2,3" for row in rows)
    entries = _entries(page)
    for row in rows:
        assert entries[row["data-evidence-row"]]["sources"]
    trust = card.select_one("[data-ml-trust]")
    match = entries[trust["data-evidence"]]["match"]
    assert page.select(match) == [card.select_one(".app-lab-summary")]
    assert card.select_one(".app-lab-forecast-date").get_text(strip=True) == "2026-10-26"
    assert trust.get_text(strip=True) == "0,0%"
    assert card.select_one('[data-ml-trust-state="zero"]') is not None
    assert "xác suất nền" in card.select_one(".app-lab-trust-note").get_text(" ", strip=True)


@pytest.mark.parametrize("trust, expected", [(0.0, "0,0%"), (0.25, "25,0%"), (None, "—"),
                                           ([0.1, 0.2], "10,0%–20,0%")])
def test_the_summary_reads_trust_without_substituting_probability(
    tmp_path: Path, monkeypatch, trust, expected: str,
) -> None:
    count = len(trust) if isinstance(trust, list) else 1
    values = {"predict_for_date": ["2026-10-08"] * count, "number": ["03", "07"][:count],
              "prob": [0.24] * count, "prob_percent": [24.0] * count}
    if trust is not None:
        values["model_trust"] = trust if isinstance(trust, list) else [trust]
    frame = pd.DataFrame(values)
    page = _render(tmp_path, monkeypatch, {"loto": frame, "de": frame})
    entries = _entries(page)
    for mode in ("loto", "de"):
        card = page.select_one(f"#app-dash-ml-{mode}")
        metric = card.select_one("[data-ml-trust]")
        assert metric.get_text(strip=True) == expected
        assert entries[metric["data-evidence"]]["sources"]
        note = card.select_one(".app-lab-trust-note").get_text(" ", strip=True)
        if trust == 0:
            assert "xác suất nền" in note
        if trust is None:
            assert "Chưa có" in note
        assert card.select_one(".app-lab-forecast-date").get_text(strip=True) == "2026-10-08"
        assert "24.000%" in card.select_one("table").get_text()


def test_a_missing_forecast_never_invents_ranks(tmp_path: Path, monkeypatch) -> None:
    page = _render(tmp_path, monkeypatch, {})
    for mode in ("loto", "de"):
        card = page.select_one(f"#app-dash-ml-{mode}")
        assert card.select_one("table") is None
        assert "Chưa có bản dự báo" in card.select_one(".ui-table-empty").get_text()
        assert card.select_one(".app-lab-forecast-date").get_text(strip=True) == "—"
        assert card.select_one("[data-ml-trust]").get_text(strip=True) == "—"
        assert card.select_one('[data-ml-trust-state="missing"]') is not None


def _rule(css: str, selector: str) -> tuple[int, str]:
    start = css.find(selector + "{")
    assert start >= 0, f"thiếu luật {selector}"
    body = css[start + len(selector) + 1:css.index("}", start)]
    return start, body


def test_the_ml_table_owns_its_column_widths_and_keeps_numbers_whole(
    tmp_path: Path, monkeypatch, forecast,
) -> None:
    page = _render(tmp_path, monkeypatch, {"loto": forecast, "de": forecast})
    assert "app-dash-ml" in page.select_one("#app-dash-ml-loto table")["class"]
    css = page.select_one("#app-dashboard-style").get_text()
    shared_at, shared = _rule(css, ".app-lab-dashboard .ui-table th:first-child")
    assert "width:52%" in shared
    rank_at, rank = _rule(css, ".app-lab-dashboard .app-dash-ml th:first-child")
    assert rank_at > shared_at, "luật cột Hạng cùng độ ưu tiên với luật chung nên phải đứng sau"
    assert float(rank.split("width:", 1)[1].split("%", 1)[0]) <= 20
    _, numbers = _rule(css, ".app-lab-dashboard .app-dash-ml td:nth-child(n+3)")
    assert "white-space:nowrap" in numbers and "overflow-wrap:normal" in numbers
    _, summary = _rule(css, ".app-lab-dashboard .app-dash-ml-summary")
    assert "grid-template-columns:minmax(0,1fr)" in summary
    assert "app-dash-ml-summary" in page.select_one("#app-dash-ml-loto .app-lab-summary")["class"]
