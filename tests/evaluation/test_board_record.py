from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from evaluation import board_record
from evaluation.prediction_board import base_probability

DATA = Path(__file__).resolve().parents[2] / "data"


def _draw(tails: list[int]) -> list[str]:
    assert len(tails) == 27
    return [f"{7 * i % 10}{t:02d}" for i, t in enumerate(tails)]


def _item(rule: dict, prob: float | None = None) -> dict:
    return {"label": "x", "rule": rule, "prob": prob, "base": base_probability(rule)}


def _board(target: str, lists: dict[str, list[dict]]) -> dict:
    return {"target_date": target, "lists": [{"id": key, "title": key, "items": items} for key, items in lists.items()]}


TAILS = [46, 13, 13, 88] + [0] * 23
COUNTS, SPECIAL = board_record.outcome(_draw(TAILS))


@pytest.mark.parametrize(("rule", "hit"), [
    ({"on": "loto", "numbers": ["13"], "need": 1}, True),
    ({"on": "loto", "numbers": ["13"], "need": 2}, True),
    ({"on": "loto", "numbers": ["88"], "need": 2}, False),
    ({"on": "loto", "numbers": ["88", "13"], "need": 2}, True),
    ({"on": "loto", "numbers": ["13", "88"], "all": True}, True),
    ({"on": "loto", "numbers": ["13", "77"], "all": True}, False),
    ({"on": "special", "numbers": ["46", "64"]}, True),
    ({"on": "special", "numbers": ["64"]}, False),
    ({"on": "special_digit", "digits": [6]}, True),
    ({"on": "special_digit", "digits": [4]}, True),
    ({"on": "special_digit", "digits": [1, 2]}, False),
])
def test_hit_rules_match_the_live_page(rule: dict, hit: bool) -> None:
    assert bool(board_record.item_hits(rule, COUNTS, SPECIAL)[0]) is hit


@pytest.mark.parametrize("rule", [
    {"on": "loto", "numbers": ["13"], "need": 1},
    {"on": "loto", "numbers": ["07", "70"], "need": 2},
    {"on": "loto", "numbers": ["34", "35"], "all": True},
    {"on": "special", "numbers": ["34", "39", "43", "48"]},
    {"on": "special_digit", "digits": [0, 1]},
])
def test_the_fair_simulation_reproduces_the_exact_base_the_board_records(rule: dict) -> None:
    counts, special = board_record.fair_draws(np.random.default_rng(1), 200_000)
    hits = board_record.item_hits(rule, counts, special)
    p = base_probability(rule)
    assert abs(hits.mean() - p) < 4 * np.sqrt(p * (1 - p) / len(hits))


def _history(rng: np.random.Generator, draws: int, lists: dict, *, cheat: str | None = None):
    boards, results = [], {}
    for d in range(draws):
        target = f"2026-01-{d + 1:02d}"
        tails = rng.integers(0, 100, 27).tolist()
        results[target] = _draw(tails)
        day = {key: make(rng) for key, make in lists.items()}
        if cheat:
            day[cheat] = [_item({"on": "loto", "numbers": [f"{t:02d}"], "need": 1}) for t in tails[:10]]
        boards.append(_board(target, day))
    return boards, results


def _random_loto(rng: np.random.Generator) -> list[dict]:
    return [_item({"on": "loto", "numbers": [f"{n:02d}"], "need": 1}) for n in rng.choice(100, 10, replace=False)]


def _random_touch(rng: np.random.Generator) -> list[dict]:
    return [_item({"on": "special_digit", "digits": sorted(rng.choice(10, 2, replace=False).tolist())})
            for _ in range(10)]


def test_fair_histories_rarely_look_better_or_worse_than_chance() -> None:
    rng = np.random.default_rng(7)
    rejected = 0
    trials = 200
    for trial in range(trials):
        boards, results = _history(rng, 10, {"loto": _random_loto, "touch": _random_touch})
        record = board_record.build_record(boards, results, simulations=2_000, replicates=2_000, seed=trial)
        rejected += sum(row["p"] < 0.05 for row in record["lists"])
    rate = rejected / (2 * trials)
    assert rate <= 0.05 + 3 * np.sqrt(0.05 * 0.95 / (2 * trials)), rate


def test_a_list_that_saw_the_answer_is_caught_and_honest_lists_are_not() -> None:
    rng = np.random.default_rng(100)
    boards, results = _history(rng, 8, {"loto": _random_loto, "touch": _random_touch}, cheat="biet-truoc")
    record = board_record.build_record(boards, results, simulations=4_000, replicates=4_000)
    rows = {row["id"]: row for row in record["lists"]}
    assert rows["biet-truoc"]["hits"] == 80
    assert rows["biet-truoc"]["p_high"] == pytest.approx(1 / 4_001, abs=1e-6)
    assert rows["biet-truoc"]["p_holm"] < 0.01
    assert rows["biet-truoc"]["verdict"] == "trúng nhiều hơn chọn bừa"
    assert record["family"]["verdict"] == "trúng nhiều hơn chọn bừa"
    assert {rows[key]["verdict"] for key in ("loto", "touch")} == {"chưa khác chọn bừa"}


def test_a_list_that_never_hits_is_called_worse() -> None:
    boards, results = [], {}
    for d in range(20):
        target = f"2026-02-{d + 1:02d}"
        results[target] = _draw([0] * 27)
        boards.append(_board(target, {"lech": [_item({"on": "loto", "numbers": [f"{n:02d}"], "need": 1})
                                               for n in range(1, 11)]}))
    row = board_record.build_record(boards, results, simulations=4_000, replicates=4_000)["lists"][0]
    assert (row["hits"], row["days_hit"]) == (0, 0)
    assert row["verdict"] == "trúng ít hơn chọn bừa"


def test_the_record_of_the_real_boards_adds_up_and_is_deterministic() -> None:
    draws = board_record.complete_draws(DATA)
    boards = board_record.scored_boards(DATA, draws)
    assert len(boards) >= 14, "sổ thật phải có ít nhất 14 kỳ đã chấm (21-10 → 03-11-2026)"
    first = board_record.build_record(boards, draws, simulations=2_000, replicates=2_000)
    again = board_record.build_record(boards, draws, simulations=2_000, replicates=2_000)
    assert json.dumps(first, sort_keys=True) == json.dumps(again, sort_keys=True)
    expected = {}
    for board in boards:
        for entry in board["lists"]:
            expected[entry["id"]] = expected.get(entry["id"], 0.0) + sum(
                base_probability(item["rule"]) for item in entry["items"])
    rows = {row["id"]: row for row in first["lists"]}
    assert set(rows) == {key for key, total in expected.items() if total > 0}
    for key, row in rows.items():
        assert row["expected"] == pytest.approx(expected[key], abs=1e-5)
        assert 0 <= row["days_hit"] <= row["draws"] and 0 <= row["hits"] <= row["items"]
    assert first["family"]["hits"] == sum(row["hits"] for row in first["lists"])
    raw = [row["p"] for row in first["lists"]]
    assert [row["p_holm"] for row in first["lists"]] == pytest.approx(board_record.holm(raw), abs=1e-6)
    assert any(row["p_holm"] > row["p"] + 1e-9 for row in first["lists"])


def test_the_simulated_special_is_one_of_the_27_counted_tails() -> None:
    counts, special = board_record.fair_draws(np.random.default_rng(2), 5_000)
    assert counts.sum(axis=1).tolist() == [27] * 5_000
    assert (counts[np.arange(5_000), special] >= 1).all()


def test_written_record_is_byte_stable(tmp_path: Path) -> None:
    (tmp_path / "evaluation" / "prediction_board").mkdir(parents=True)
    boards, results = _history(np.random.default_rng(5), 4, {"loto": _random_loto})
    for board in boards:
        (tmp_path / "evaluation" / "prediction_board" / f"{board['target_date']}.json").write_text(
            json.dumps(board), encoding="utf-8")
    rows = ["date," + ",".join(board_record.PRIZE_COLUMNS)]
    rows += [target + "," + ",".join(values) for target, values in results.items()]
    (tmp_path / "xsmb.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    first = board_record.write_record(tmp_path).read_bytes()
    assert board_record.write_record(tmp_path).read_bytes() == first
    assert json.loads(first)["draws"] == 4


def test_an_honest_list_leaves_the_chance_band_about_one_time_in_twenty() -> None:
    rng = np.random.default_rng(11)
    trials, exits = 200, 0
    for trial in range(trials):
        boards, results = _history(rng, 12, {"loto": _random_loto, "touch": _random_touch})
        record = board_record.build_record(boards, results, simulations=2_000, replicates=200, seed=trial,
                                           band_replicates=2_000)
        exits += sum(not row["path"]["inside"] for row in record["lists"])
    rate = exits / (2 * trials)
    spread = 3 * np.sqrt(0.05 * 0.95 / (2 * trials))
    assert 0.05 - spread <= rate <= 0.05 + spread, rate


def test_the_band_holds_the_level_on_every_draw_at_once() -> None:
    rng = np.random.default_rng(3)
    per_draw = [rng.integers(0, 4, 5_000) for _ in range(30)]
    bases = [1.5] * 30
    picks = np.random.default_rng(4).integers(0, 5_000, size=(4_000, 30))
    lower, upper, cover = board_record.chance_band(per_draw, bases, picks)
    assert board_record.BAND_LEVEL <= cover < board_record.BAND_LEVEL + 0.01
    fresh = np.cumsum(np.stack([d[np.random.default_rng(9).integers(0, 5_000, 4_000)] for d in per_draw], axis=1)
                      - 1.5, axis=1)
    inside = ((fresh >= lower) & (fresh <= upper)).all(axis=1).mean()
    pointwise = ((fresh >= lower) & (fresh <= upper)).mean(axis=0).min()
    assert abs(inside - board_record.BAND_LEVEL) < 0.02
    assert pointwise > 0.98


@pytest.mark.parametrize("nudge", [0.0, 1.0, -1.0])
def test_rounding_never_decides_which_paths_the_band_holds(nudge: float) -> None:
    rng = np.random.default_rng(3)
    per_draw = [rng.integers(0, 4, 5_000) for _ in range(30)]
    bases = [float(base) for base in rng.uniform(1.0, 2.0, 30)]
    picks = np.random.default_rng(4).integers(0, 5_000, size=(4_000, 30))
    whole = np.cumsum(np.stack([d[picks[:, k]] for k, d in enumerate(per_draw)], axis=1), axis=1)
    moved = [float(np.nextafter(base, nudge * np.inf)) if nudge else base for base in bases]
    lower, upper, cover = board_record.chance_band(per_draw, moved, picks)
    low, high = np.rint(lower + np.cumsum(bases)), np.rint(upper + np.cumsum(bases))
    assert cover == ((whole >= low) & (whole <= high)).all(axis=1).mean()
    plain = board_record.chance_band(per_draw, bases, picks)
    assert cover == plain[2]
    assert np.allclose(lower, plain[0], rtol=0, atol=1e-9) and np.allclose(upper, plain[1], rtol=0, atol=1e-9)


def test_the_path_adds_up_to_the_table_and_a_list_that_saw_the_answer_leaves_the_band() -> None:
    rng = np.random.default_rng(100)
    boards, results = _history(rng, 8, {"loto": _random_loto, "touch": _random_touch}, cheat="biet-truoc")
    record = board_record.build_record(boards, results, simulations=4_000, replicates=4_000)
    assert record["dates"] == [board["target_date"] for board in boards]
    for row in record["lists"]:
        path = row["path"]
        assert path["at"] == list(range(8))
        assert path["excess"][-1] == pytest.approx(row["hits"] - row["expected"], abs=1e-3)
        assert len(path["lower"]) == len(path["upper"]) == len(path["excess"]) == 8
        assert all(lo <= hi for lo, hi in zip(path["lower"], path["upper"], strict=True))
        outside = [e < lo - 1e-3 or e > hi + 1e-3 for e, lo, hi in
                   zip(path["excess"], path["lower"], path["upper"], strict=True)]
        assert path["outside"] == [k for k, out in enumerate(outside) if out]
        assert path["inside"] is (not any(outside))
    rows = {row["id"]: row for row in record["lists"]}
    cheat = rows["biet-truoc"]["path"]
    assert not cheat["inside"] and cheat["first_outside"] == boards[0]["target_date"]
    assert cheat["excess"][-1] > cheat["upper"][-1]
    family = record["family"]
    assert family["path"]["excess"][-1] == pytest.approx(family["hits"] - family["expected"], abs=1e-3)
    assert family["band_exits"] == sum(not row["path"]["inside"] for row in record["lists"])
    assert family["band_exits_expected"] == pytest.approx(
        sum(1 - row["path"]["cover"] for row in record["lists"]), abs=1e-5)


def test_a_list_that_never_hits_falls_below_the_band() -> None:
    boards, results = [], {}
    for d in range(20):
        target = f"2026-02-{d + 1:02d}"
        results[target] = _draw([0] * 27)
        boards.append(_board(target, {"lech": [_item({"on": "loto", "numbers": [f"{n:02d}"], "need": 1})
                                               for n in range(1, 11)]}))
    path = board_record.build_record(boards, results, simulations=4_000, replicates=4_000)["lists"][0]["path"]
    assert not path["inside"] and path["excess"][-1] < path["lower"][-1]


def test_drawing_the_band_does_not_move_any_p_value() -> None:
    rng = np.random.default_rng(21)
    boards, results = _history(rng, 6, {"loto": _random_loto, "touch": _random_touch})
    one = board_record.build_record(boards, results, simulations=2_000, replicates=2_000, band_replicates=500)
    two = board_record.build_record(boards, results, simulations=2_000, replicates=2_000, band_replicates=3_000)
    strip = lambda record: [{k: v for k, v in row.items() if k != "path"} for row in record["lists"]]
    assert strip(one) == strip(two)
    assert one["family"]["p"] == two["family"]["p"]


def test_a_new_draw_only_widens_the_band_of_the_draws_already_shown() -> None:
    rng = np.random.default_rng(31)
    boards, results = _history(rng, 14, {"loto": _random_loto, "touch": _random_touch})
    before = board_record.build_record(boards[:-1], results, simulations=2_000, replicates=200,
                                       band_replicates=1_000)
    after = board_record.build_record(boards, results, simulations=2_000, replicates=200, band_replicates=1_000)
    pairs = [(before["family"]["path"], after["family"]["path"])]
    old_rows = {row["id"]: row["path"] for row in before["lists"]}
    pairs += [(old_rows[row["id"]], row["path"]) for row in after["lists"]]
    for old, new in pairs:
        shown = len(old["at"])
        assert new["at"][:shown] == old["at"] and new["excess"][:shown] == old["excess"]
        assert all(n <= o for n, o in zip(new["lower"], old["lower"], strict=False))
        assert all(n >= o for n, o in zip(new["upper"], old["upper"], strict=False))
        assert {k for k in new["outside"] if k < shown} <= set(old["outside"])
    assert any(n < o for old, new in pairs for n, o in zip(new["lower"], old["lower"], strict=False)) or any(
        n > o for old, new in pairs for n, o in zip(new["upper"], old["upper"], strict=False))


def test_each_draw_date_has_its_own_band_stream() -> None:
    days = [f"2026-01-{d:02d}" for d in range(1, 31)]
    picks = np.stack([board_record.band_picks(day, 2_000, 4_000, 7) for day in days])
    same = (picks[:, None, :] == picks[None, :, :]).mean(axis=2)
    assert same[~np.eye(len(days), dtype=bool)].max() < 0.01
    assert np.array_equal(board_record.band_picks("2026-01-05", 2_000, 4_000, 7), picks[4])
    assert (board_record.band_picks("2026-01-05", 2_000, 4_000, 8) != picks[4]).mean() > 0.99
