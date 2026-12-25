from __future__ import annotations

import csv
import hashlib
import json
import math
import warnings
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from core.number_reference import BONG_AM
from forecast import special_rules as sr
from soi_cau.position_bridges import COLUMNS, N_POS, WIDTHS

ROOT = Path(__file__).resolve().parents[2]
SMALL = {"lags": 2, "block": 50, "birth": 0.02, "alpha": 0.01}
HARMONIC = 1 + 1 / 2


def _dates(n: int) -> list[str]:
    return [(date(2025, 1, 1) + timedelta(days=i)).isoformat() for i in range(n)]


def _draws(n: int, seed: int) -> sr.Draws:
    days = _dates(n + 1)
    return sr.Draws(days[:-1], days[-1], np.random.default_rng(seed).integers(0, 10, (n, N_POS)))


def _with_special(draws: sr.Draws, number: np.ndarray, where: np.ndarray) -> sr.Draws:
    digits = draws.digits.copy()
    digits[where, 3], digits[where, 4] = number[where] // 10, number[where] % 10
    return sr.Draws(draws.dates, draws.target_date, digits)


def _wanted(rule: dict, digits: np.ndarray, t: int, weekday: int) -> set[int]:
    if rule["family"] == "fixed":
        if rule["weekday"] is not None and weekday != rule["weekday"]:
            return set()
        said = rule["value"]
    else:
        before = [int(x) for x in digits[t - rule["lag"]]]

        def moved(place: int, shift: int) -> int:
            return BONG_AM[before[place]] if shift == 10 else (before[place] + shift) % 10

        if rule["family"] == "pair":
            said = 10 * moved(rule["a"], rule["shift_a"]) + moved(rule["b"], rule["shift_b"])
        elif rule["family"] == "single":
            said = moved(rule["a"], rule["shift_a"])
        elif rule["family"] == "sum":
            said = (before[rule["a"]] + before[rule["b"]] + rule["plus"]) % 10
        else:
            end = sum(WIDTHS[: rule["prize"] + 1])
            tens, units = before[end - 2], before[end - 1]
            said = ((10 * units + tens if rule["reverse"] else 10 * tens + units) + rule["plus"]) % 100
    return {n for n in range(100) if {
        "so": n == said, "dau": n // 10 == said, "duoi": n % 10 == said, "tong": (n // 10 + n % 10) % 10 == said,
        "cham": said in (n // 10, n % 10)}[rule["kind"]]}


def _plain_share(rule: dict, draws: sr.Draws, evidence: float, config: dict) -> float:
    shift = {0: 1 / 2, 5: 1 / 8, 10: 1 / 8}
    plus = {0: 1 / 2, 5: 1 / 8}
    weight = 1 / 5
    if rule["family"] == "fixed":
        weight *= (1 / 2 if rule["weekday"] is None else 1 / 14) / 5 / (100 if rule["kind"] == "so" else 10)
    else:
        weight *= 1 / rule["lag"] / sum(1 / k for k in range(1, config["lags"] + 1))
    if rule["family"] == "pair":
        weight *= shift.get(rule["shift_a"], 1 / 32) * shift.get(rule["shift_b"], 1 / 32) / 107**2
    elif rule["family"] == "single":
        weight *= shift.get(rule["shift_a"], 1 / 32) / 107 / 4
    elif rule["family"] == "sum":
        weight *= (1 if rule["a"] == rule["b"] else 2) / 107**2 * plus.get(rule["plus"], 3 / 64) / 4
    elif rule["family"] == "prize":
        weight *= (1 / 2 if rule["plus"] == 0 else 1 / 198) / 54
    base = {"so": 0.01, "cham": 0.19}.get(rule["kind"], 0.1)
    rates = sr.RATES[rule["kind"]]
    mass = [0.0] * len(rates)
    for t in range(draws.size + 1):
        if t % config["block"] == 0:
            born = config["birth"] * (1 - config["birth"]) ** (t // config["block"])
            mass = [m + born / len(rates) for m in mass]
        if t == draws.size or (rule["family"] != "fixed" and t < rule["lag"]):
            continue
        wanted = _wanted(rule, draws.digits, t, date.fromisoformat(draws.dates[t]).weekday())
        if wanted:
            hit = int(draws.number[t]) in wanted
            mass = [m * (r / base if hit else (1 - r) / (1 - base)) for m, r in zip(mass, rates, strict=True)]
    return weight * sum(mass) / evidence


@pytest.mark.parametrize("size", [99, 100, 101])
def test_evidence_grows_by_a_hundred_times_the_probability_of_the_number_that_came(size: int) -> None:
    draws = _draws(size + 1, 7)
    before = draws.until(size)
    told = sr.scan(before, config=SMALL, workers=1)
    assert told.forecast.sum() == pytest.approx(1.0, abs=1e-12) and told.forecast.min() > 0
    order = np.argsort(-told.forecast, kind="stable")
    for number in (int(order[0]), int(order[-1]), int(draws.number[size])):
        came = _with_special(draws, np.full(size + 1, number), np.arange(size + 1) == size)
        after = sr.scan(came, config=SMALL, workers=1)
        assert after.evidence[-1] / told.evidence[-1] == pytest.approx(100 * told.forecast[number], rel=1e-12)


def test_each_rule_weighs_what_counting_its_hits_one_draw_at_a_time_gives() -> None:
    draws = _draws(130, 11)
    found = sr.scan(draws, config=SMALL, workers=1)
    families = {rule["family"] for _, rule in found.leaders}
    wide = sr.lag_parts(draws, 2, found.line, SMALL)
    rows = [*found.leaders,
            *((mass / 5 / found.evidence[-1], rule) for part in wide.values() for mass, rule in part.leaders),
            *((mass / 5 / found.evidence[-1], rule) for mass, rule in sr.fixed_part(draws, found.line).leaders[::4])]
    assert {rule["family"] for _, rule in rows} == set(sr.FAMILIES) and families
    for share, rule in rows:
        direct = _plain_share(rule, draws, found.evidence[-1], SMALL)
        assert share == pytest.approx(direct, rel=1e-9), sr.code(rule)
        run = sr.track(draws, rule, found.line)
        assert math.exp(run.log_mass) * sr.rule_weight(rule, SMALL) / found.evidence[-1] == pytest.approx(direct, rel=1e-9)


def test_the_prior_gives_every_family_and_every_lag_its_whole_share() -> None:
    draws = _draws(60, 3)
    line = sr.Timeline.of(draws.size, (1,), SMALL)
    assert line.fair[-1] + line.births.sum() == pytest.approx(1.0, abs=1e-15)
    for lag in (1, 2):
        for name, part in sr.lag_parts(draws, lag, line, SMALL).items():
            assert part.curve[0] == pytest.approx(SMALL["birth"] / lag / HARMONIC, rel=1e-12), name
    fixed = [sr.rule_weight({"family": "fixed", "kind": kind, "weekday": day, "value": value}, SMALL)
             for day in (None, *range(7)) for kind, cover in sr.COVER.items() for value in range(len(cover))]
    assert sum(fixed) == pytest.approx(1 / 5, rel=1e-12) and len(fixed) == sr.rule_count(SMALL)["fixed"]
    counts = sr.rule_count()
    assert counts["pair"] == 30 * (107 * 11) ** 2 and counts["single"] == 30 * 4 * 107 * 11
    assert counts["sum"] == 30 * 4 * 10 * 107 * 108 // 2 and counts["prize"] == 30 * 27 * 2 * 100


PLANTED = [
    ({"family": "pair", "kind": "so", "lag": 2, "a": 36, "shift_a": 0, "b": 98, "shift_b": 5}, 0.25),
    ({"family": "single", "kind": "duoi", "lag": 1, "a": 60, "shift_a": 10}, 0.45),
    ({"family": "sum", "kind": "tong", "lag": 1, "a": 20, "b": 71, "plus": 3}, 0.5),
    ({"family": "prize", "kind": "so", "lag": 1, "prize": 9, "reverse": True, "plus": 0}, 0.2),
    ({"family": "fixed", "kind": "dau", "weekday": 5, "value": 6}, 0.7),
    ({"family": "fixed", "kind": "dau", "weekday": 2, "value": 6}, 0.7),
]


def _plant(rule: dict, rate: float, n: int, seed: int, first: int = 0) -> sr.Draws:
    draws, rng = _draws(n, seed), np.random.default_rng(seed + 1)
    special, touched = draws.number.copy(), np.zeros(n, dtype=bool)
    for t in range(max(first, 2), n):
        wanted = sorted(_wanted(rule, draws.digits, t, date.fromisoformat(draws.dates[t]).weekday()))
        if wanted and rng.random() < rate:
            special[t], touched[t] = rng.choice(wanted), True
    return _with_special(draws, special, touched)


@pytest.mark.parametrize(("rule", "rate"), PLANTED)
def test_a_planted_rule_of_every_family_is_found_and_leads_the_forecast(rule: dict, rate: float) -> None:
    draws = _plant(rule, rate, 402, 5)
    found = sr.scan(draws, config=SMALL, workers=1)
    assert found.evidence[-1] >= 100
    share, leader = found.leaders[0]
    assert leader == rule and share > 0.5
    due = _wanted(rule, np.vstack([draws.digits, np.zeros((1, N_POS), dtype=np.int64)]), draws.size,
                  date.fromisoformat(draws.target_date).weekday())
    assert due == set(np.flatnonzero(found.forecast > 0.012).tolist())
    run = sr.track(draws, leader, found.line)
    if due:
        measured = min(run.hits / run.trials, max(sr.RATES[rule["kind"]]))
        assert abs(sum(found.forecast[n] for n in due) - measured) < 0.12 and run.says >= 0
    else:
        assert run.says == -1 and rule["weekday"] == 2


def test_a_rule_that_only_started_lately_is_dated_from_its_own_block() -> None:
    rule = PLANTED[0][0]
    draws = _plant(rule, 0.4, 500, 9, first=400)
    found = sr.scan(draws, config=SMALL, workers=1)
    run = sr.track(draws, found.leaders[0][1], found.line)
    assert found.leaders[0][1] == rule and found.evidence[-1] >= 100 and run.since == 400
    assert run.trials == 100 and run.hits == sum(int(draws.number[t]) in _wanted(rule, draws.digits, t, 0)
                                                 for t in range(400, 500))


def test_overwhelming_evidence_stays_finite_and_keeps_the_forecast() -> None:
    draws = _draws(402, 6)
    stuck = _with_special(draws, np.full(402, 37), np.ones(402, dtype=bool))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        found = sr.scan(stuck, config=SMALL, workers=1)
    assert np.isfinite(found.evidence).all() and found.evidence[-1] > 1e280
    assert found.forecast.sum() == pytest.approx(1.0, abs=1e-9)
    assert int(found.forecast.argmax()) == 37 and found.forecast[37] > 0.1
    assert sr.track(stuck, found.leaders[0][1], found.line).says == 37


def test_reading_the_evidence_at_a_past_draw_does_not_change_it() -> None:
    draws = _draws(230, 21)
    plain, marked = sr.scan(draws, config=SMALL, workers=1), sr.scan(draws, (73, 100, 180, 200), SMALL, 1)
    assert marked.evidence[-1] == pytest.approx(plain.evidence[-1], rel=1e-12)
    assert marked.forecast == pytest.approx(plain.forecast, rel=1e-12)
    for size in (73, 100, 180, 200):
        early = sr.scan(draws.until(size), config=SMALL, workers=1)
        assert marked.evidence[marked.line.at(size)] == pytest.approx(early.evidence[-1], rel=1e-12)


def test_worker_processes_return_the_same_numbers_as_one_process() -> None:
    draws = _draws(130, 2)
    alone, shared = sr.scan(draws, config=SMALL, workers=1), sr.scan(draws, config=SMALL, workers=2)
    assert shared.evidence == pytest.approx(alone.evidence, rel=1e-12)
    assert shared.forecast == pytest.approx(alone.forecast, rel=1e-12)
    assert [rule for _, rule in shared.leaders] == [rule for _, rule in alone.leaders]
    assert [share for share, _ in shared.leaders] == pytest.approx([share for share, _ in alone.leaders], rel=1e-12)


def _write_ledger(data: Path, draws: sr.Draws) -> None:
    ends = np.cumsum(WIDTHS)
    with (data / "xsmb.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", *COLUMNS])
        for day, row in zip(draws.dates, draws.digits, strict=True):
            writer.writerow([day, *(int("".join(map(str, row[end - width: end]))) for end, width in
                                    zip(ends, WIDTHS, strict=True))])


@pytest.fixture
def small(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in SMALL.items():
        monkeypatch.setitem(sr.CONFIG, key, value)


def test_the_journal_only_grows_and_a_second_run_changes_nothing(tmp_path: Path, small: None) -> None:
    draws, closed = _draws(120, 13), frozenset()
    _write_ledger(tmp_path, draws.until(118))
    out = sr.run(tmp_path, closed, 1)
    journal = tmp_path / sr.JOURNAL
    first = journal.read_bytes(), out.read_bytes()
    sr.run(tmp_path, closed, 1)
    assert (journal.read_bytes(), out.read_bytes()) == first
    _write_ledger(tmp_path, draws)
    sr.run(tmp_path, closed, 1)
    assert journal.read_bytes().startswith(first[0])
    rows = sr.read_journal(journal)
    assert [row["date"] for row in rows] == [draws.dates[117], draws.dates[119]]
    summary = json.loads(out.read_text(encoding="utf-8"))
    assert summary["prospective"]["consistent"] and summary["as_of"] == draws.dates[-1]
    assert rows[-1]["top"].split() == [item["number"] for item in summary["next"]]
    assert float(rows[-1]["log10_e"]) == pytest.approx(summary["evidence"]["log10_e"], abs=1e-6)


def test_only_draws_after_the_launch_can_confirm_a_rule() -> None:
    rule, rate = PLANTED[0]
    draws = _plant(rule, rate, 402, 5)
    limit = -math.log10(sr.alpha(SMALL))

    def state(launched: str, stored: list[dict] = ()) -> dict:
        return sr.study(draws, list(stored), launched, SMALL, 1)[0]

    past, half = state(draws.dates[-1]), state(draws.dates[200])
    assert past["state"] == "dau-hieu" and past["prospective"] == {
        "draws": 0, "log10_e": 0.0, "log10_peak": 0.0, "consistent": True}
    assert half["state"] == "co-quy-luat" and half["prospective"]["draws"] == 201
    before = sr.scan(draws.until(201), config=SMALL, workers=1)
    assert half["prospective"]["log10_e"] == pytest.approx(
        half["evidence"]["log10_e"] - math.log10(before.evidence[-1]), abs=1e-9)
    assert half["prospective"]["log10_e"] >= limit
    fair = sr.study(_draws(402, 5), [], draws.dates[200], SMALL, 1)[0]
    assert fair["state"] == "chua-co" and fair["evidence"]["log10_e"] < 1
    row = {"date": draws.dates[300], "version": str(sr.VERSION), "log10_e": "0.5", "log10_new": "0.0"}
    broken = state(draws.dates[200], [row])
    assert not broken["prospective"]["consistent"] and broken["state"] == "dau-hieu"
    old = {**row, "version": "0"}
    assert state(draws.dates[200], [old])["state"] == "co-quy-luat"


def test_the_highest_evidence_once_recorded_is_kept() -> None:
    draws = _draws(130, 4)
    now = sr.scan(draws.until(120), config=SMALL, workers=1)
    row = {"date": draws.dates[119], "version": str(sr.VERSION), "log10_e": f"{math.log10(now.evidence[-1]):.6f}",
           "log10_new": "2.5"}
    summary, written = sr.study(draws, [row], draws.dates[60], SMALL, 1)
    assert summary["prospective"]["log10_peak"] == 2.5 and summary["state"] == "co-quy-luat"
    assert written["date"] == draws.dates[-1] and float(written["log10_new"]) == pytest.approx(
        summary["prospective"]["log10_e"], abs=1e-6)


def test_each_new_version_has_half_the_error_budget_of_the_one_before(monkeypatch: pytest.MonkeyPatch) -> None:
    spent = []
    for version in range(1, 30):
        monkeypatch.setattr(sr, "VERSION", version)
        spent.append(sr.alpha())
    assert spent[:3] == [0.01, 0.005, 0.0025] and sum(spent) < 0.02


def test_a_ledger_too_short_to_look_back_is_refused() -> None:
    with pytest.raises(ValueError, match="cần hơn 2 kỳ"):
        sr.scan(_draws(2, 1), config=SMALL, workers=1)
    assert sr.scan(_draws(3, 1), config=SMALL, workers=1).forecast.sum() == pytest.approx(1.0, abs=1e-12)


def test_the_strength_called_visible_is_found_nine_times_in_ten() -> None:
    rng, rates = np.random.default_rng(8), np.array(sr.RATES["so"])
    rule = {"family": "pair", "kind": "so", "lag": 1, "a": 0, "shift_a": 0, "b": 0, "shift_b": 0}
    seen = [sr.reach(trials) for trials in (100, 365, 4000)]
    assert seen == sorted(seen, reverse=True) and sr.reach(3) is None
    for trials, rate in zip((365, 4000), seen[1:], strict=True):
        hits = rng.binomial(trials, rate, 4000)[:, None]
        grown = (hits * np.log(rates / 0.01) + (trials - hits) * np.log((1 - rates) / 0.99)).max(axis=1)
        need = math.log(len(rates) / (sr.alpha() * sr.CONFIG["birth"] * sr.rule_weight(rule)))
        assert 0.86 < float((grown >= need).mean()) < 0.96, trials


def test_rules_are_described_by_the_places_they_read() -> None:
    texts = {
        "ghép chữ số 2 của G3.4 với bóng dương chữ số 3 của G6.3, cách 2 kỳ": PLANTED[0][0],
        "đuôi bằng bóng âm chữ số 3 của G4.3, kỳ trước": PLANTED[1][0],
        "tổng bằng chữ số 1 của G3.1 cộng chữ số 2 của G5.2 cộng 3, kỳ trước": PLANTED[2][0],
        "hai số cuối G3.6 đảo lại, kỳ trước": PLANTED[3][0],
        "luôn chọn đầu 6 vào Thứ Bảy": PLANTED[4][0],
    }
    found = {sr.describe(rule): rule for rule in texts.values()}
    assert found.keys() == texts.keys()
    assert len({sr.code(rule) for rule in texts.values()}) == len(texts)
    assert sr.says({"kind": "so"}, 7) == "07" and sr.says({"kind": "cham"}, 7) == "chạm 7"
    assert sr.says({"kind": "so"}, -1) == "không báo"


def test_the_registered_definition_only_changes_with_its_version() -> None:
    definition = [sr.VERSION, sr.LAUNCHED_ON, sr.CONFIG, sr.RATES, sr.SHIFTS.tolist(), sr.SHIFT_WEIGHT.tolist(),
                  sr.PLUS_WEIGHT.tolist(), sr.PRIZE_PLUS.tolist(), sorted(sr.WEEKDAY_WEIGHT.items(), key=str),
                  list(sr.FAMILIES), {kind: cover.astype(int).tolist() for kind, cover in sr.COVER.items()}]
    digest = hashlib.sha256(json.dumps(definition, sort_keys=True).encode()).hexdigest()[:16]
    assert digest == "ed944182ca0e4c21", "đổi luật thì tăng VERSION và dời LAUNCHED_ON tới ngày chưa quay"


def test_the_shipped_journal_follows_the_shipped_ledger() -> None:
    rows = sr.read_journal(ROOT / "data" / sr.JOURNAL)
    summary = json.loads((ROOT / "data" / sr.OUT).read_text(encoding="utf-8"))
    dates = [row["date"] for row in rows]
    with (ROOT / "data" / "xsmb.csv").open(encoding="utf-8", newline="") as handle:
        ledger = {row["date"][:10] for row in csv.DictReader(handle)}
    assert dates and dates == sorted(set(dates)) and set(dates) <= ledger
    assert rows[-1]["date"] == summary["as_of"] and summary["prospective"]["consistent"]
    assert summary["rules"] == sum(sr.rule_count().values()) == sum(row["rules"] for row in summary["families"])
    assert summary["state"] == "chua-co" or summary["evidence"]["log10_e"] >= summary["evidence"]["log10_threshold"]
