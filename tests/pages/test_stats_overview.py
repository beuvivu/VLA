from __future__ import annotations

import json
import random
from pathlib import Path

import pandas as pd
import pytest
from bs4 import BeautifulSoup
from scipy.stats import chisquare

from pages import build_stats_overview as page
from pages.build_stat_pages import PAGES as STAT_PAGES, render_page
from web.ui_theme import SITE_NAV_SECTIONS

ROOT = Path(__file__).resolve().parents[2]


def _draw(day: str, special: str, numbers: list[str]) -> dict:
    return {"d": day, "s": special, "n": numbers}


def test_special_gaps_count_the_cycle_and_the_draws_since_the_last_hit() -> None:
    draws = [_draw(f"2026-01-0{i + 1}", f"000{s}", []) for i, s in enumerate(["07", "12", "07", "33", "33", "12"])]
    gaps = page.special_gaps(draws)
    assert gaps["current"][7] == 3
    assert gaps["max"][7] == 2
    assert gaps["current"][12] == 0
    assert gaps["max"][12] == 4
    assert gaps["current"][33] == 1 and gaps["max"][33] == 1
    assert gaps["current"][99] == 6 and gaps["hits"][99] == 0


def test_position_gaps_take_the_longest_absent_digit_of_each_position() -> None:
    specials = [str(d) * 5 for d in range(10)] + ["00000", "11111"]
    draws = [_draw(f"2026-02-{i + 1:02d}", s, []) for i, s in enumerate(specials)]
    assert page.position_gaps(draws) == [{"digit": 2, "current": 9, "last": 2}] * 5
    draws.append(_draw("2026-02-13", "23456", []))
    rows = page.position_gaps(draws)
    assert rows[0] == {"digit": 3, "current": 9, "last": 3}
    assert rows[4] == {"digit": 2, "current": 10, "last": 2}
    short = [_draw("2026-03-01", "12345", []), _draw("2026-03-02", "92340", [])]
    assert page.position_gaps(short)[0] == {"digit": 0, "current": 2, "last": -1}
    assert page.position_gaps(short)[4] == {"digit": 1, "current": 2, "last": -1}


def test_position_gaps_match_the_current_column_of_the_trend_page() -> None:
    import numpy as np

    from stats import special_trend as trend

    rng = random.Random(20261221)
    specials = [f"{rng.randrange(100000):05d}" for _ in range(400)]
    draws = [_draw(f"d{i:04d}", s, []) for i, s in enumerate(specials)]
    digits = np.array([[int(c) for c in s] for s in reversed(specials)], dtype=np.int64)
    current = trend.omissions(digits)[0]
    for position, row in enumerate(page.position_gaps(draws)):
        assert row["current"] == current[position].max()
        assert row["digit"] == int(np.flatnonzero(current[position] == current[position].max())[0])
        assert specials[row["last"]][position] == str(row["digit"])
        assert all(s[position] != str(row["digit"]) for s in specials[row["last"] + 1:])


def test_the_overview_table_prints_every_position_and_its_last_hit() -> None:
    specials = [str(d) * 5 for d in range(10)] + ["00000", "11111", "23456"]
    draws = [_draw(f"2026-02-{i + 1:02d}", s, []) for i, s in enumerate(specials)]
    table = BeautifulSoup(page.position_table(draws), "html.parser")
    rows = [[c.get_text(strip=True) for c in tr.find_all(["th", "td"])] for tr in table.select("tbody tr")]
    assert rows == [
        ["Chục nghìn", "3", "9", "04/02/2026"],
        ["Nghìn", "2", "10", "03/02/2026"],
        ["Trăm", "2", "10", "03/02/2026"],
        ["Chục", "2", "10", "03/02/2026"],
        ["Đơn vị", "2", "10", "03/02/2026"],
    ]
    first = BeautifulSoup(page.position_table(draws[:10]), "html.parser").select_one("tbody tr")
    assert [c.get_text(strip=True) for c in first.find_all(["th", "td"])] == ["Chục nghìn", "0", "9", "01/02/2026"]
    fresh = [_draw("2026-03-01", "12345", [])]
    rows = [[c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
            for tr in BeautifulSoup(page.position_table(fresh), "html.parser").select("tbody tr")]
    assert rows[0] == ["Chục nghìn", "0", "1", "—"]


def test_loto_gaps_count_the_draws_missed_between_two_hits() -> None:
    draws = [_draw("2026-01-01", "00000", ["05", "05"]), _draw("2026-01-02", "00000", ["17"]),
             _draw("2026-01-03", "00000", ["17"]), _draw("2026-01-04", "00000", ["05"]),
             _draw("2026-01-05", "00000", [])]
    gaps = page.loto_gaps(draws)
    assert gaps["hits"][5] == 2
    assert gaps["max"][5] == 2
    assert gaps["current"][5] == 1
    assert gaps["max"][17] == 0 and gaps["current"][17] == 2


def test_the_record_flag_uses_the_unit_of_each_record() -> None:
    assert page.beyond_record(346, 346, cycle=True)
    assert not page.beyond_record(345, 346, cycle=True)
    assert not page.beyond_record(24, 24, cycle=False)
    assert page.beyond_record(25, 24, cycle=False)


def test_chi_square_p_is_the_uniform_goodness_of_fit_test() -> None:
    assert page.chi_square_p([10] * 10) == pytest.approx(1.0)
    counts = [3, 18, 9, 11, 7, 14, 6, 12, 10, 10]
    assert page.chi_square_p(counts) == pytest.approx(float(chisquare(counts).pvalue))
    assert page.chi_square_p([0] * 10) == 1.0


def test_the_chance_a_reversed_pair_both_land_matches_a_prize_by_prize_count() -> None:
    state = {(False, False): 1.0}
    for _ in range(27):
        step: dict[tuple[bool, bool], float] = {}
        for (a, b), weight in state.items():
            for nxt, chance in (((True, b), 0.01), ((a, True), 0.01), ((a, b), 0.98)):
                step[nxt] = step.get(nxt, 0.0) + weight * chance
        state = step
    assert page.reverse_pair_chance() == pytest.approx(state[(True, True)], rel=1e-12)
    rng = random.Random(7)
    trials = 20_000
    both = sum(1 for _ in range(trials) if {12, 21} <= {rng.randrange(100) for _ in range(27)})
    assert page.reverse_pair_chance() == pytest.approx(both / trials, abs=0.006)


def test_heat_levels_follow_the_z_score_of_each_number() -> None:
    frame = pd.DataFrame({
        "number_str": [f"{n:02d}" for n in range(100)],
        "hits": [7] * 100, "trials": [30] * 100, "baseline_rate": [0.2377] * 100,
        "z_score": [2.4, 1.2, 0.4, -1.5, -2.6] + [0.0] * 95,
        "p_value": [0.5] * 100, "q_value_fdr": [0.9] * 100, "window_days": [30] * 100,
        "start_date": ["2026-11-14"] * 100, "end_date": ["2026-12-13"] * 100,
    })
    html, entries = page.heat_grid(frame)
    cells = {td.span.get_text(): td["data-z"] for td in BeautifulSoup(html, "html.parser").select("td[data-z]")}
    assert [cells[n] for n in ("00", "01", "02", "03", "04")] == ["2", "1", "0", "-1", "-2"]
    assert len(entries) == 100


def _significance(tmp: Path, q: float) -> Path:
    data = tmp / "data"
    folder = data / page.SIGNIFICANCE
    folder.mkdir(parents=True)
    for mode in ("de", "loto"):
        for window in page.WINDOWS:
            pd.DataFrame({
                "number_str": [f"{n:02d}" for n in range(100)], "hits": [1] * 100, "trials": [window] * 100,
                "baseline_rate": [0.01] * 100, "z_score": [0.0] * 100, "p_value": [0.5] * 100,
                "q_value_fdr": [q] + [0.9] * 99,
            }).to_csv(folder / f"number_significance_{mode}_{window}d.csv", index=False)
    (folder / "global_diagnostics.json").write_text(json.dumps({
        "draw_days": 361, "start_date": "2025-12-14", "end_date": "2026-12-13",
        "de_uniform_p_value": 0.11, "de_uniform_chi2": 116.3, "de_entropy_normalized": 0.963,
        "all_prizes_uniform_p_value": 0.69, "all_prizes_uniform_chi2": 91.7, "de_lag1_numeric_corr": -0.042,
    }), encoding="utf-8")
    return data


def test_the_verdict_turns_when_a_frequency_table_flags_a_number(tmp_path: Path) -> None:
    calm = _significance(tmp_path / "a", 0.9)
    box, tone, _ = page.randomness(calm, page.significance(calm))
    assert tone == "flat"
    assert "0 số có q < 0,05 trong 6 bảng" in BeautifulSoup(box, "html.parser").get_text()
    flagged = _significance(tmp_path / "b", 0.01)
    box, tone, _ = page.randomness(flagged, page.significance(flagged))
    assert tone == "signal"
    assert "6 số có q < 0,05" in BeautifulSoup(box, "html.parser").get_text()


def test_the_overview_links_every_page_of_the_statistics_menu() -> None:
    group = next(sections for name, sections in SITE_NAV_SECTIONS if name == "Thống kê")
    menu = {href for _, items in group for href, _, _ in items} - {page.PAGE}
    assert set(page.PAGES_LINKED) == menu
    published = BeautifulSoup((ROOT / "docs" / page.PAGE).read_text(encoding="utf-8"), "html.parser")
    hub = published.select_one('[data-hub="stats"]')
    links = {a["href"].split("#")[0] for a in hub.select("a[href]")}
    assert menu <= links, sorted(menu - links)


@pytest.mark.parametrize("slug", ["cau-giai-dac-biet", "cap-lon-loto"])
def test_the_family_link_lands_on_the_family_table(slug: str) -> None:
    href = BeautifulSoup(page.family_link(f"{slug}.html", "Bộ"), "html.parser").a["href"]
    target, ident = href.split("#")
    assert target == f"{slug}.html"
    spec = next(item for item in STAT_PAGES if item.slug == slug)
    draws = [{"d": "2026-10-01", "s": "00007", "n": ["07"] * 27}]
    heading = BeautifulSoup(render_page(spec, draws, generated=""), "html.parser").find(id=ident)
    assert heading is not None and heading.find_parent("section").select_one("table#sp-bo") is not None
    published = BeautifulSoup((ROOT / "docs" / page.PAGE).read_text(encoding="utf-8"), "html.parser")
    assert published.select_one(f'[data-hub="stats"] a[href="{href}"]') is not None


def test_the_published_overview_reads_special_first_then_loto() -> None:
    published = BeautifulSoup((ROOT / "docs" / page.PAGE).read_text(encoding="utf-8"), "html.parser")
    hub = published.select_one('[data-hub="stats"]')
    assert [s["id"] for s in hub.select("section.app-hub-section")] == [
        "app-stat-de", "app-stat-loto", "app-stat-relations", "app-stat-tests",
    ]
    assert not published.select("svg title, [data-hub] [title]")
