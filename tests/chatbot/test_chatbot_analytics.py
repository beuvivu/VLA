from __future__ import annotations

from datetime import date, timedelta
from math import comb
from pathlib import Path

import numpy as np
import pytest

from chatbot.analytics import Analytics, AnalyticsError, Window
from chatbot.read_model import build, open_read_only
from chatbot_helpers import (PLANTED_COLD, PLANTED_COLD_LAST, PLANTED_HOT, PLANTED_HOT_FROM, XSMB_DAYS, make_repo,
                             xsmb_rows)
from core.xsmb_domain import LOTO_BASELINE_RATE, PRIZE_FIELDS
from vietlott_engine.core.games import get_game


@pytest.fixture(scope="module")
def analytics(tmp_path_factory: pytest.TempPathFactory) -> Analytics:
    base = tmp_path_factory.mktemp("chatbot")
    root = make_repo(base / "repo")
    build(base / "bot.sqlite", root)
    connection = open_read_only(base / "bot.sqlite")
    yield Analytics(connection)
    connection.close()


def _naive_presence(rows: list[dict]) -> np.ndarray:
    out = np.zeros((len(rows), 100), dtype=bool)
    for i, row in enumerate(rows):
        for name in PRIZE_FIELDS:
            out[i, int(row[name][-2:])] = True
    return out


def _naive_window(rows: list[dict], window: Window) -> list[dict]:
    end = window.end or rows[-1]["date"]
    chosen = [r for r in rows if r["date"] <= end]
    if window.start:
        chosen = [r for r in chosen if r["date"] >= window.start]
    if window.days:
        first = (date.fromisoformat(end) - timedelta(days=window.days - 1)).isoformat()
        chosen = [r for r in chosen if r["date"] >= first]
    if window.draws:
        chosen = chosen[-window.draws:]
    return chosen


@pytest.mark.parametrize("window", [Window(draws=10), Window(days=15), Window(start="2026-01-20", end="2026-02-05"),
                                    Window(), Window(days=20, end="2026-01-31")])
def test_frequency_counts_every_draw_in_the_window_once(analytics: Analytics, window: Window) -> None:
    rows = _naive_window(xsmb_rows(), window)
    expected = _naive_presence(rows).sum(axis=0)
    table = analytics.frequency_table("xsmb", window)
    assert table["meta"]["draws"] == len(rows)
    assert table["meta"]["first_date"] == rows[0]["date"] and table["meta"]["last_date"] == rows[-1]["date"]
    assert [r["draws_hit"] for r in table["rows"]] == expected.tolist()


def test_nhay_counts_repeats_inside_a_draw(analytics: Analytics) -> None:
    rows = xsmb_rows()
    nhay = np.zeros(100, dtype=int)
    for row in rows:
        for name in PRIZE_FIELDS:
            nhay[int(row[name][-2:])] += 1
    table = analytics.frequency_table("xsmb", Window())
    assert [r["nhay"] for r in table["rows"]] == nhay.tolist()


def test_the_planted_hot_number_tops_the_ranking(analytics: Analytics) -> None:
    ranked = analytics.frequency_rank("xsmb", Window(draws=XSMB_DAYS - PLANTED_HOT_FROM), k=3)
    first = ranked["items"][0]
    assert first["number"] == f"{PLANTED_HOT:02d}"
    assert first["draws_hit"] == XSMB_DAYS - PLANTED_HOT_FROM
    assert first["expected_draws_hit"] == round((XSMB_DAYS - PLANTED_HOT_FROM) * LOTO_BASELINE_RATE, 2)
    assert f"{PLANTED_HOT:02d}" in ranked["significant_after_holm"]


def test_least_order_puts_the_never_seen_numbers_first(analytics: Analytics) -> None:
    ranked = analytics.frequency_rank("xsmb", Window(draws=20), k=1, order="least")
    assert ranked["items"][0]["number"] == f"{PLANTED_COLD:02d}"
    assert ranked["items"][0]["draws_hit"] == 0


def test_absence_counts_draws_since_the_last_appearance(analytics: Analytics) -> None:
    ranked = analytics.absence_rank("xsmb", k=1)
    top = ranked["items"][0]
    assert top["number"] == f"{PLANTED_COLD:02d}"
    assert top["current_gap"] == XSMB_DAYS - 1 - PLANTED_COLD_LAST
    assert top["max_gap"] == XSMB_DAYS - 1 - PLANTED_COLD_LAST
    assert top["last_date"] == xsmb_rows()[PLANTED_COLD_LAST]["date"]
    assert top["fair_chance_of_this_gap"] == round((1 - LOTO_BASELINE_RATE) ** top["current_gap"], 6)


def test_cycle_lengths_match_a_plain_count(analytics: Analytics) -> None:
    present = _naive_presence(xsmb_rows())
    profile = analytics.number_profile("xsmb", list(range(10)), Window())
    for item in profile["items"]:
        where = np.flatnonzero(present[:, int(item["number"])])
        gaps = np.diff(where)
        assert item["appearances"] == where.size
        assert item["current_gap"] == XSMB_DAYS - 1 - where[-1]
        assert item["mean_cycle"] == round(float(gaps.mean()), 2)
        assert item["min_cycle"] == int(gaps.min())
        assert item["max_gap"] == max(int(where[0]), int((gaps - 1).max()), XSMB_DAYS - 1 - int(where[-1]))


def test_number_profile_names_the_prize_a_number_came_from(analytics: Analytics) -> None:
    profile = analytics.number_profile("xsmb", [PLANTED_COLD], Window())
    item = profile["items"][0]
    assert item["by_prize"] == {"G6": 1}
    assert item["recent_dates"] == [xsmb_rows()[PLANTED_COLD_LAST]["date"]]


def test_two_numbers_also_report_how_often_they_came_together(analytics: Analytics) -> None:
    rows = _naive_window(xsmb_rows(), Window(draws=30))
    present = _naive_presence(rows)
    profile = analytics.number_profile("xsmb", [PLANTED_HOT, 27], Window(draws=30))
    assert profile["together"]["draws_both"] == int((present[:, PLANTED_HOT] & present[:, 27]).sum())


def test_head_and_tail_counts_cover_every_loto(analytics: Analytics) -> None:
    result = analytics.head_tail("xsmb", Window(draws=10))
    rows = xsmb_rows()[-10:]
    tails = [int(r[n][-2:]) for r in rows for n in PRIZE_FIELDS]
    assert result["loto_count"] == len(tails) == 270
    assert result["head"]["counts"] == {str(d): sum(1 for t in tails if t // 10 == d) for d in range(10)}
    assert result["tail"]["counts"] == {str(d): sum(1 for t in tails if t % 10 == d) for d in range(10)}


def test_pairs_count_draws_with_both_numbers(analytics: Analytics) -> None:
    present = _naive_presence(xsmb_rows())
    result = analytics.pair_cooccurrence("xsmb", Window(), k=5)
    for item in result["items"]:
        a, b = (int(x) for x in item["pair"])
        assert item["draws_both"] == int((present[:, a] & present[:, b]).sum())
    best = max(int((present[:, a] & present[:, b]).sum()) for a in range(100) for b in range(a + 1, 100))
    assert result["items"][0]["draws_both"] == best


def test_special_stats_read_the_special_prize_only(analytics: Analytics) -> None:
    rows = xsmb_rows()
    result = analytics.special_stats("xsmb", Window(), k=100)
    counts = {f"{n:02d}": 0 for n in range(100)}
    for row in rows:
        counts[row["special"][-2:]] += 1
    assert {i["number"]: i["count"] for i in result["top"]} == counts
    assert result["recent"][0] == {"date": rows[-1]["date"], "special_tail": rows[-1]["special"][-2:]}


def test_compare_periods_refuses_overlapping_windows(analytics: Analytics) -> None:
    with pytest.raises(AnalyticsError):
        analytics.compare_periods("xsmb", Window(draws=30), Window(draws=10))
    result = analytics.compare_periods("xsmb", Window(end="2026-02-09"), Window(start="2026-02-10"), k=1)
    assert result["items"][0]["number"] == f"{PLANTED_HOT:02d}"
    assert result["items"][0]["rate_second"] == 1.0


def test_regional_scope_follows_the_chosen_station(analytics: Analytics) -> None:
    whole = analytics.frequency_table("xsmn", Window())
    one = analytics.frequency_table("xsmn", Window(), province="Long An")
    assert whole["meta"]["draws"] == 16 and whole["meta"]["unit"] == "kỳ đài"
    assert one["meta"]["draws"] == 8 and one["meta"]["unit"] == "kỳ"


@pytest.mark.parametrize("call", [
    lambda a: a.frequency_table("xsmb", Window(), province="Long An"),
    lambda a: a.frequency_table("xsmn", Window(), province="Atlantis"),
    lambda a: a.frequency_table("keno", Window()),
    lambda a: a.frequency_rank("xsmb", Window(), k=0),
    lambda a: a.frequency_rank("xsmb", Window(draws=0)),
    lambda a: a.frequency_rank("xsmb", Window(start="2030-01-01")),
    lambda a: a.number_profile("xsmb", [100], Window()),
    lambda a: a.special_stats("xsmn", Window()),
    lambda a: a.results("xsmb", "2025-01-01"),
    lambda a: a.vietlott_frequency("mega645", 0),
])
def test_bad_questions_get_a_clear_refusal(analytics: Analytics, call) -> None:
    with pytest.raises(AnalyticsError):
        call(analytics)


def test_results_print_the_board_of_the_day(analytics: Analytics) -> None:
    row = xsmb_rows()[5]
    board = analytics.results("xsmb", row["date"])["boards"][0]
    assert board["prizes"]["DB"] == [row["special"]]
    assert board["prizes"]["G2"] == [row["prize2_1"], row["prize2_2"]]
    assert board["loto"] == sorted(row[n][-2:] for n in PRIZE_FIELDS)


def test_vietlott_frequency_counts_the_six_and_the_special_apart(analytics: Analytics) -> None:
    power = analytics.vietlott_frequency("power655", None, k=55)
    counts = {i["number"]: i["count"] for i in power["most"]}
    assert counts[55] == 1 and counts[1] == 1 and counts[10] == 1
    assert sum(counts.values()) == 12
    assert {i["number"]: i["count"] for i in power["bonus"]["most"] if i["count"]} == {55: 1, 1: 1}
    mega = analytics.vietlott_frequency("mega645", 2, k=1)
    assert mega["draws"] == 2 and mega["first"]["draw_id"] == 4 and mega["note"] is None
    everything = analytics.vietlott_frequency("mega645", 99, k=1)
    assert everything["draws"] == 4 and everything["note"] == "sổ chỉ có 4 kỳ; dùng cả 4 kỳ"


def test_vietlott_odds_come_from_the_game_rules(analytics: Analytics) -> None:
    odds = analytics.vietlott_odds("power655")
    tiers = {t["tier"]: t["probability"] for t in odds["tiers"]}
    assert tiers["jackpot1"] == pytest.approx(1 / comb(55, 6))
    assert odds["any_prize"] == pytest.approx(get_game("power655").p_any_prize)
    assert sum(tiers.values()) == pytest.approx(odds["any_prize"])


def test_every_answer_names_the_data_it_was_computed_on(analytics: Analytics) -> None:
    meta = analytics.frequency_rank("xsmb", Window(days=7))["meta"]
    assert meta["data_last_date"] == xsmb_rows()[-1]["date"]
    assert meta["window"] == "7 ngày gần nhất" and meta["draws"] == 7
    assert meta["source_commit"]


def test_the_shipped_ledgers_agree_with_the_sparse_table(tmp_path: Path) -> None:
    import pandas as pd
    from core.paths import REPO_ROOT
    build(tmp_path / "real.sqlite", REPO_ROOT)
    connection = open_read_only(tmp_path / "real.sqlite")
    try:
        analytics = Analytics(connection)
        sparse = pd.read_csv(REPO_ROOT / "data" / "xsmb-sparse.csv")
        table = analytics.frequency_table("xsmb", Window())
        assert table["meta"]["draws"] == len(sparse)
        assert [r["draws_hit"] for r in table["rows"]] == (sparse.iloc[:, 1:] > 0).sum(axis=0).tolist()
        assert [r["nhay"] for r in table["rows"]] == sparse.iloc[:, 1:].sum(axis=0).tolist()
        for game in ("mega645", "power655", "lotto535"):
            ids = [r[0] for r in connection.execute(
                "SELECT draw_id FROM draw WHERE lottery_type = ? ORDER BY draw_id", (game,))]
            assert ids == list(range(1, len(ids) + 1)), game
    finally:
        connection.close()
