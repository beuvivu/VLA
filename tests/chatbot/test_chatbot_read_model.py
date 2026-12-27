from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from chatbot import read_model
from chatbot.read_model import ReadModelError, build, open_read_only
from chatbot_helpers import PLANTED_COLD, XSMB_DAYS, make_repo, xsmb_rows
from core.xsmb_schedule import venue_for


@pytest.fixture()
def fixture_db(tmp_path: Path) -> tuple[Path, sqlite3.Connection]:
    root = make_repo(tmp_path / "repo")
    out = tmp_path / "out" / "bot.sqlite"
    build(out, root)
    connection = open_read_only(out)
    yield out, connection
    connection.close()


def _numbers(connection: sqlite3.Connection, key: str) -> list[int]:
    return [r[0] for r in connection.execute(
        "SELECT number FROM vietlott_numbers WHERE draw_key = ? AND is_bonus = 0 ORDER BY ord", (key,))]


def test_every_draw_of_every_ledger_lands_once(fixture_db) -> None:
    _, connection = fixture_db
    counts = dict(connection.execute("SELECT lottery_type, COUNT(*) FROM draw GROUP BY 1").fetchall())
    assert counts == {"xsmb": XSMB_DAYS, "xsmn": 16, "xsmt": 6, "mega645": 4, "power655": 2, "lotto535": 1}
    info = dict(connection.execute("SELECT key, value FROM build_info").fetchall())
    assert json.loads(info["counts"]) == counts
    assert json.loads(info["last_dates"])["xsmb"] == xsmb_rows()[-1]["date"]


def test_draw_index_counts_draws_per_station_in_date_order(fixture_db) -> None:
    _, connection = fixture_db
    for lottery, province in (("xsmb", ""), ("xsmn", "Long An"), ("xsmn", "Hồ Chí Minh")):
        rows = connection.execute("SELECT draw_index, draw_date FROM draw WHERE lottery_type = ? AND province = ? "
                                  "ORDER BY draw_date", (lottery, province)).fetchall()
        assert [r[0] for r in rows] == list(range(1, len(rows) + 1))


def test_xsmb_prizes_keep_their_digits_and_tails(fixture_db) -> None:
    _, connection = fixture_db
    row = xsmb_rows()[7]
    key = f"xsmb::{row['date']}"
    stored = {(c, p): (n, t, h, d, ln) for c, p, n, t, h, d, ln in connection.execute(
        "SELECT prize_category, position, prize_number, two_digit_tail, head_digit, tail_digit, prize_length "
        "FROM prize_result WHERE draw_key = ?", (key,))}
    assert len(stored) == 27
    assert stored[("DB", 1)][0] == row["special"]
    assert stored[("G7", 4)][0] == row["prize7_4"]
    for number, tail, head, digit, length in stored.values():
        assert tail == int(number[-2:]) and head == tail // 10 and digit == tail % 10 and length == len(number)
    station = connection.execute("SELECT station FROM draw WHERE draw_key = ?", (key,)).fetchone()[0]
    assert station == venue_for(row["date"])


def test_regional_draws_hold_eighteen_prizes_each(fixture_db) -> None:
    _, connection = fixture_db
    sizes = {n for (n,) in connection.execute(
        "SELECT COUNT(*) FROM prize_result p JOIN draw d USING (draw_key) WHERE d.lottery_type IN ('xsmn','xsmt') "
        "GROUP BY p.draw_key")}
    assert sizes == {18}
    widths = dict(connection.execute(
        "SELECT prize_category, MAX(prize_length) FROM prize_result p JOIN draw d USING (draw_key) "
        "WHERE d.lottery_type = 'xsmn' GROUP BY 1").fetchall())
    assert widths["DB"] == 6 and widths["G8"] == 2


def test_an_official_draw_outranks_a_mirror_that_disagrees(fixture_db) -> None:
    _, connection = fixture_db
    assert _numbers(connection, "mega645:3") == [13, 14, 15, 16, 17, 18]
    source = connection.execute("SELECT source FROM draw WHERE draw_key = 'mega645:3'").fetchone()[0]
    assert source == "vietlott.vn"


def test_an_agreeing_journal_row_adds_its_jackpot(fixture_db) -> None:
    _, connection = fixture_db
    rows = connection.execute("SELECT prize_tier, winner_count, prize_value FROM vietlott_prize "
                              "WHERE draw_key = 'mega645:3'").fetchall()
    rows = [tuple(r) for r in rows]
    assert rows == [("jackpot1", 2, 15000000000)]


def test_the_later_of_two_equal_rank_sources_wins(fixture_db) -> None:
    _, connection = fixture_db
    assert _numbers(connection, "mega645:5") == [36, 37, 38, 39, 40, 42]


def test_a_registered_correction_fixes_a_mirror_draw_but_not_an_official_one(fixture_db) -> None:
    _, connection = fixture_db
    assert _numbers(connection, "mega645:4") == [40, 41, 42, 43, 44, 45]
    assert _numbers(connection, "mega645:1") == [1, 2, 3, 4, 5, 6]


def test_an_excluded_draw_never_enters(fixture_db) -> None:
    _, connection = fixture_db
    assert connection.execute("SELECT COUNT(*) FROM draw WHERE draw_key = 'mega645:2'").fetchone()[0] == 0


def test_power_keeps_its_special_number_apart_from_the_six(fixture_db) -> None:
    _, connection = fixture_db
    rows = connection.execute("SELECT number, is_bonus FROM vietlott_numbers WHERE draw_key = 'power655:1' "
                              "ORDER BY ord").fetchall()
    assert [n for n, b in rows if not b] == [1, 2, 3, 4, 5, 6]
    assert [n for n, b in rows if b] == [55]


def test_official_prize_tables_fill_winner_counts(fixture_db) -> None:
    _, connection = fixture_db
    rows = {t: (w, v) for t, w, v in connection.execute(
        "SELECT prize_tier, winner_count, prize_value FROM vietlott_prize WHERE draw_key = 'mega645:1'")}
    assert rows == {"first": (9, None), "jackpot1": (1, 12000000000)}


def test_number_reference_describes_all_hundred_numbers(fixture_db) -> None:
    _, connection = fixture_db
    rows = {r[0]: r for r in connection.execute("SELECT * FROM number_ref")}
    assert sorted(rows) == list(range(100))
    assert rows[27][1:] == ("27", 2, 7, 9, 9, 1, 0, 0, 1, 72)
    assert rows[44][8] == 1 and rows[94][9] == 1


def test_a_failed_rebuild_leaves_the_previous_model_untouched(tmp_path: Path) -> None:
    root = make_repo(tmp_path / "repo")
    out = tmp_path / "bot.sqlite"
    build(out, root)
    before = out.read_bytes()
    path = root / "data" / "xsmb.csv"
    path.write_text(path.read_text(encoding="utf-8").replace(xsmb_rows()[3]["special"], "12a45", 1), encoding="utf-8")
    with pytest.raises(ReadModelError):
        build(out, root)
    assert out.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir() if p.suffix == ".tmp"] == []


def test_an_unknown_regional_prize_stops_the_build(tmp_path: Path) -> None:
    root = make_repo(tmp_path / "repo")
    path = root / "data" / "regions" / "xsmt.csv"
    path.write_text(path.read_text(encoding="utf-8").replace(",G.8,", ",G.9,", 1), encoding="utf-8")
    with pytest.raises(ReadModelError):
        build(tmp_path / "bot.sqlite", root)


def test_the_bot_opens_the_model_read_only(fixture_db) -> None:
    _, connection = fixture_db
    with pytest.raises(sqlite3.OperationalError):
        connection.execute("DELETE FROM draw")


def test_a_model_of_another_schema_version_is_refused(fixture_db, monkeypatch: pytest.MonkeyPatch) -> None:
    out, _ = fixture_db
    monkeypatch.setattr(read_model, "SCHEMA_VERSION", read_model.SCHEMA_VERSION + 1)
    with pytest.raises(ReadModelError):
        open_read_only(out)


def test_a_missing_model_is_reported_not_created(tmp_path: Path) -> None:
    with pytest.raises(ReadModelError):
        open_read_only(tmp_path / "absent.sqlite")
    assert not (tmp_path / "absent.sqlite").exists()


def test_the_planted_cold_number_appears_exactly_once(fixture_db) -> None:
    _, connection = fixture_db
    hits = connection.execute("SELECT COUNT(*) FROM prize_result p JOIN draw d USING (draw_key) "
                              "WHERE d.lottery_type = 'xsmb' AND p.two_digit_tail = ?", (PLANTED_COLD,)).fetchone()
    assert hits[0] == 1
