from __future__ import annotations

import copy
import itertools
import json
import math
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import draw_law_helpers as law
from core.number_reference import BONG_DUONG, all_bo
from forecast import self_study as ss
from soi_cau.position_bridges import COLUMNS, WIDTHS, load_draws
from stats.statistical_corrections import holm

ROOT = Path(__file__).resolve().parents[2]
SHIPPED = copy.deepcopy(ss.CONFIG)
SMALL = {"learn_from": 60, "discover_from": 120, "min_live": 10}
SIZE = 330
LAUNCH = 200
SKIPPED = {47, 48, 49, 50, 211}
MODES = ss.MODES


@pytest.fixture(autouse=True)
def small(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in SMALL.items():
        monkeypatch.setitem(ss.CONFIG, key, value)
    monkeypatch.setattr(ss, "COHORT_EVERY", 60)
    monkeypatch.setattr(ss, "COHORT_MIN", 40)


def _dates(size: int) -> list[str]:
    days = (date(2020, 1, 1) + timedelta(days=i) for i in itertools.count() if i not in SKIPPED)
    return [day.isoformat() for day in itertools.islice(days, size)]


def _table(size: int = SIZE, seed: int = 5, tilt=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates, rows = _dates(size), []
    for t in range(size):
        weight = np.ones(100) if tilt is None or not t else tilt(dates[t], {value % 100 for value in rows[-1]})
        two = rng.choice(100, size=len(WIDTHS), p=weight / weight.sum())
        rows.append([int(rng.integers(0, 10 ** (width - 2))) * 100 + int(n) for width, n in zip(WIDTHS, two, strict=True)])
    return pd.DataFrame(rows, columns=COLUMNS).assign(date=dates)[["date", *COLUMNS]]


def _wednesday_repeat(day: str, previous: set[int]) -> np.ndarray:
    weight = np.ones(100)
    if date.fromisoformat(day).weekday() == 2:
        weight[sorted(previous)] = 3.0
    return weight


def _draws(table: pd.DataFrame) -> ss.Draws:
    dates, digits, values = load_draws(table)
    following = (date.fromisoformat(dates[-1]) + timedelta(days=1)).isoformat()
    return ss.Draws(dates, following, digits, values)


def _registry(launched: str) -> dict:
    return {"launched_on": launched, "alpha": ss.launch_alpha(0), "through": None, "found": {mode: [] for mode in MODES}}


def _write(folder: Path, table: pd.DataFrame) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    table.to_csv(folder / "xsmb.csv", index=False)
    return folder


def _run(folder: Path) -> tuple[dict, dict, str]:
    ss.run(folder, frozenset())
    return (json.loads((folder / ss.OUT).read_text(encoding="utf-8")),
            json.loads((folder / ss.REGISTRY).read_text(encoding="utf-8")),
            (folder / ss.JOURNAL).read_text(encoding="utf-8"))


FAIR = _table()
PLANTED = _table(seed=9, tilt=_wednesday_repeat)


@pytest.fixture(scope="module")
def fair() -> ss.Memory:
    return ss.Memory(_draws(FAIR))


@pytest.fixture(scope="module")
def planted() -> ss.Memory:
    return ss.Memory(_draws(PLANTED))


class Plain:

    def __init__(self, table: pd.DataFrame):
        self.dates = [*table["date"], (date.fromisoformat(table["date"].iloc[-1]) + timedelta(days=1)).isoformat()]
        self.rows = [[int(v) % 100 for v in row] for row in table[COLUMNS].to_numpy()]
        self.digits = [[int(c) for value, width in zip(row, WIDTHS, strict=True) for c in str(int(value)).zfill(width)]
                       for row in table[COLUMNS].to_numpy()]
        self.special = [row[0] for row in self.rows]
        self.family = {int(n): set(map(int, members)) for members in all_bo() for n in members}

    def window(self, seen: list, width: int | None, label) -> list[float]:
        counts = Counter(label(n) for row in (seen[-width:] if width else seen) for n in row)
        return [counts[label(n)] for n in range(100)]

    def gap(self, seen: list, label=lambda n: n) -> list[int]:
        out = []
        for n in range(100):
            back = next((i for i, row in enumerate(reversed(seen)) if label(n) in {label(m) for m in row}), len(seen))
            out.append(back)
        return out

    def votes(self, t: int, *, db: bool, streak: int) -> list[int]:
        votes = [0] * 100
        if t < 2:
            return votes
        for a, b in itertools.combinations(range(len(self.digits[0])), 2):
            run = 0
            for s in range(t - 2, -1, -1):
                x, y = self.digits[s][a], self.digits[s][b]
                pointed = {10 * x + y, 10 * y + x}
                drawn = {self.special[s + 1]} if db else set(self.rows[s + 1])
                if not pointed & drawn:
                    break
                run += 1
                if run >= streak:
                    break
            if run >= streak:
                x, y = self.digits[t - 1][a], self.digits[t - 1][b]
                for n in {10 * x + y, 10 * y + x}:
                    votes[n] += 1
        return votes

    def score(self, key: str, t: int) -> list[float]:
        loto, special = self.rows[:t], [[n] for n in self.special[:t]]
        day = date.fromisoformat(self.dates[t])
        same_day = [i for i in range(t) if date.fromisoformat(self.dates[i]).weekday() == day.weekday()][-52:]
        last = Counter(loto[-1])
        a, b = divmod(self.special[t - 1], 10)
        head, tail, total = (lambda n: n // 10), (lambda n: n % 10), (lambda n: (n // 10 + n % 10) % 10)
        reverse = lambda n: 10 * (n % 10) + n // 10  # noqa: E731
        shadow = lambda n: 10 * BONG_DUONG[n // 10] + BONG_DUONG[n % 10]  # noqa: E731
        touch = lambda *digits: [float(n // 10 in digits or n % 10 in digits) for n in range(100)]  # noqa: E731
        digits_seen = Counter(d for row in loto[-1:] for n in row for d in divmod(n, 10))
        windows = {"ts7": (loto, 7, None), "ts30": (loto, 30, None), "ts90": (loto, 90, None), "ts365": (loto, 365, None),
                   "ts_all": (loto, None, None), "dau30": (loto, 30, head), "duoi30": (loto, 30, tail),
                   "tong30": (loto, 30, total), "dau90": (loto, 90, head), "duoi90": (loto, 90, tail),
                   "dau365": (loto, 365, head), "duoi365": (loto, 365, tail), "dau_truoc": (loto, 1, head),
                   "duoi_truoc": (loto, 1, tail), "tong_truoc": (loto, 1, total), "db_ts30": (special, 30, None),
                   "db_ts100": (special, 100, None), "db_ts365": (special, 365, None), "db_all": (special, None, None),
                   "db_dau30": (special, 30, head), "db_duoi30": (special, 30, tail), "db_tong30": (special, 30, total)}
        gaps = {"gan": (loto, None), "db_gan": (special, None), "db_gan_dau": (special, head),
                "db_gan_duoi": (special, tail), "db_gan_tong": (special, total)}
        same = {"bo_db": lambda n: n in self.family[self.special[t - 1]], "cung_dau_db": lambda n: head(n) == a,
                "cung_duoi_db": lambda n: tail(n) == b, "cung_tong_db": lambda n: total(n) == (a + b) % 10,
                "roi": lambda n: n in last, "nhay2": lambda n: last[n] >= 2, "lon": lambda n: reverse(n) != n and reverse(n) in last,
                "bong": lambda n: shadow(n) in last,
                "ngay_thang": lambda n: n in {day.day, day.month, reverse(day.day), reverse(day.month)}}
        if key in windows:
            rows, width, label = windows[key]
            return self.window(rows, width, label or (lambda n: n))
        if key in gaps:
            rows, label = gaps[key]
            return [math.log1p(g) for g in self.gap(rows, label or (lambda n: n))]
        if key in same:
            return [float(same[key](n)) for n in range(100)]
        if key.startswith("lag"):
            return [float(n in loto[-int(key[3:])]) for n in range(100)]
        return {
            "gan_nhip": lambda: [g * sum(n in row for row in loto) / t for n, g in enumerate(self.gap(loto))],
            "gan_dinh": lambda: [g / max(1, *(self._gap_of(n, s) for s in range(t + 1))) for n, g in enumerate(self.gap(loto))],
            "ke_can": lambda: [float((n + 1) % 100 in last) + float((n - 1) % 100 in last) for n in range(100)],
            "bo": lambda: [sum(m in last for m in self.family[n] - {n}) / (len(self.family[n]) - 1) for n in range(100)],
            "cham_truoc": lambda: [digits_seen[n // 10] + digits_seen[n % 10] for n in range(100)],
            "cham_db": lambda: touch(a, b), "cham_bong_db": lambda: touch(BONG_DUONG[a], BONG_DUONG[b]),
            "cham_tong_db": lambda: touch((a + b) % 10),
            "cung_thu": lambda: self.window([self.rows[i] for i in same_day], 52, lambda n: n) if same_day else [0] * 100,
            "db_cung_thu": lambda: self.window([special[i] for i in same_day], 52, lambda n: n) if same_day else [0] * 100,
            "cau": lambda: self.votes(t, db=False, streak=3), "cau_db": lambda: self.votes(t, db=True, streak=1),
        }[key]()

    def _gap_of(self, n: int, s: int) -> int:
        return next((i for i, row in enumerate(reversed(self.rows[:s])) if n in row), s)


@pytest.mark.parametrize("key", sorted({key for mode in MODES for key, _, _ in ss.IDEAS[mode]}))
def test_every_idea_scores_the_hundred_numbers_by_its_plain_definition(fair: ss.Memory, key: str) -> None:
    plain, raw = Plain(FAIR), fair.raw(key)
    assert raw.shape == (SIZE + 1, 100)
    for t in (9, 52, 213, SIZE):
        assert raw[t].tolist() == pytest.approx(plain.score(key, t), abs=1e-9), t


def test_no_idea_reads_the_draw_it_scores_or_any_later_one(fair: ss.Memory) -> None:
    changed = FAIR.copy()
    changed.loc[changed.index >= 250, COLUMNS] = _table(seed=77).loc[changed.index >= 250, COLUMNS]
    other = ss.Memory(_draws(changed))
    for key in sorted({key for mode in MODES for key, _, _ in ss.IDEAS[mode]}):
        assert np.array_equal(fair.raw(key)[:251], other.raw(key)[:251]), key
        assert key == "ngay_thang" or not np.array_equal(fair.raw(key)[251:], other.raw(key)[251:]), key


def test_every_score_is_standardised_within_its_own_draw(fair: ss.Memory) -> None:
    z = fair.z("ts30")
    assert np.allclose(z[1:].mean(axis=1), 0.0) and np.allclose((z[1:] ** 2).mean(axis=1), 1.0)
    assert not fair.z("roi")[0].any()
    flat = ss.zscore_rows(np.full((1, 100), 0.1 + 0.2))
    assert not flat.any()


def test_candidates_pair_ideas_of_different_groups_and_try_each_weekday() -> None:
    for mode in MODES:
        ideas = ss.IDEAS[mode]
        group = {key: name for key, name, _ in ideas}
        idents = ss.candidates(mode)
        pairs = [ident.split("*") for ident in idents if "*" in ident]
        assert len(idents) == len(set(idents)) and all(group[a] != group[b] for a, b in pairs)
        assert len(pairs) == sum(group[a] != group[b] for a, b in itertools.combinations(group, 2))
        assert {ident for ident in idents if "@" in ident} == {f"{key}@{w}" for key in group for w in range(7)}


def test_a_weekday_hypothesis_only_speaks_on_its_own_day(fair: ss.Memory) -> None:
    z = ss.hypothesis_z(fair, "roi@4")
    fridays = np.array([date.fromisoformat(day).weekday() == 4 for day in [*fair.draws.dates, fair.draws.target_date]])
    assert np.array_equal(z.any(axis=1), fridays) and np.array_equal(z[fridays], fair.z("roi")[fridays])
    assert ss.describe("loto", "roi@4") == "«số vừa về kỳ trước (lô rơi)» riêng Thứ Sáu"
    product = ss.hypothesis_z(fair, "gan*ts7")
    assert np.allclose(product, ss.zscore_rows(fair.z("gan") * fair.z("ts7")))


@pytest.mark.parametrize("mode", MODES)
def test_the_likelihood_ratio_is_a_fair_bet_when_the_draw_is_uniform(fair: ss.Memory, mode: str) -> None:
    z, grid = np.repeat(fair.z("ts30")[100:101], 100, axis=0), ss.signed_grid(mode)
    one_ball = ss.log_ratios(z, np.eye(100), 1, grid)
    assert np.allclose(np.exp(one_ball).mean(axis=0), 1.0, atol=1e-12)
    single = [float(ss.evidence_path(one_ball[n: n + 1])[-1]) for n in range(100)]
    assert np.exp(single).mean() == pytest.approx(1.0) and np.ptp(single) > 0
    counts = fair.hits[100:101]
    whole = ss.log_ratios(fair.z("ts30")[100:101], counts, 27, grid)[0]
    assert np.allclose(whole, (one_ball * counts[0][:, None]).sum(axis=0))


def test_the_whole_false_alarm_budget_never_exceeds_one_percent_per_launch() -> None:
    terms = 200_000
    k = np.arange(1, terms + 1)
    spent = float((1.0 / (ss.SPENDING * (k + 1) * np.log(k + 1) ** 2)).sum()) + 1.0 / (ss.SPENDING * math.log(terms + 1))
    assert ss.spending(3) == pytest.approx(1.0 / (ss.SPENDING * 4 * math.log(4) ** 2))
    assert 1.0 <= spent <= 1.0 + 1e-6
    for retired in range(3):
        alpha = ss.launch_alpha(retired)
        total = sum(len(ss.IDEAS[mode]) / ss.idea_threshold(mode, alpha) + spent / ss.found_threshold(1, alpha) * ss.spending(1)
                    ** -1 + 1.0 / ss.blend_threshold(alpha) for mode in MODES)
        assert total == pytest.approx(ss.CONFIG["alpha"] / 2**retired, rel=2e-6)
    assert ss.found_threshold(2, 0.01) > ss.found_threshold(1, 0.01) > ss.blend_threshold(0.01)


def test_the_blend_equals_the_sum_over_every_way_of_switching_experts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(ss.CONFIG, "learn_from", 0)
    monkeypatch.setitem(ss.CONFIG, "share", 0.07)
    rng = np.random.default_rng(3)
    ratios = [rng.normal(0, 0.8, (6, 1)), rng.normal(0, 0.8, (6, 1))]
    learned = ss.learn(ratios, [0, 0], 2, 6)
    prior = np.array([0.75, 0.125, 0.125])
    move = 0.93 * np.eye(3) + 0.07 * prior[None]
    gains = np.exp(np.column_stack([np.zeros(6), *ratios]))
    total = sum(prior[path[0]] * gains[0, path[0]] * math.prod(move[i, j] * gains[t + 1, j] for t, (i, j) in
                                                              enumerate(itertools.pairwise(path)))
                for path in itertools.product(range(3), repeat=6))
    assert math.exp(learned.log_lr.sum()) == pytest.approx(total, rel=1e-12)


def test_a_late_hypothesis_enters_the_blend_by_splitting_the_uniform_share(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(ss.CONFIG, "learn_from", 0)
    monkeypatch.setitem(ss.CONFIG, "share", 0.07)
    rng = np.random.default_rng(8)
    ratios = [rng.normal(0.3, 0.8, (9, 2)) for _ in range(3)]
    learned = ss.learn(ratios, [0, 4, 6], 1, 9)
    prior = np.array([0.75, 0.125, 0.125, 0.0, 0.0, 0.0, 0.0])
    state, gains = prior.copy(), np.exp(np.concatenate([np.zeros((9, 1)), *ratios], axis=1))
    for t in range(9):
        for start, order in ((4, 1), (6, 2)):
            if t == start:
                part = 0.25 * ss.spending(order) / prior[0]
                split = np.zeros(7)
                split[2 * order + 1: 2 * order + 3] = part / 2
                state = state + state[0] * split - part * state * (np.arange(7) == 0)
                prior = prior + prior[0] * split - part * prior * (np.arange(7) == 0)
        state = state * gains[t]
        state = 0.93 * state + 0.07 * state.sum() * prior
    assert math.exp(learned.log_lr.sum()) == pytest.approx(state.sum(), rel=1e-12)
    assert learned.kept[9].tolist() == pytest.approx((state / state.sum()).tolist())


def test_a_new_hypothesis_takes_its_share_from_the_uniform_forecast_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(ss.CONFIG, "learn_from", 0)
    size = 40
    ratios = [np.zeros((size, 2)) for _ in range(4)]
    learned = ss.learn(ratios, [0, 10, 10, size], 1, size, keep_from=0)
    ideas, reserve = ss.CONFIG["prior_ideas"], 1.0 - ss.CONFIG["prior_uniform"] - ss.CONFIG["prior_ideas"]
    for t, weight in learned.kept.items():
        shares = weight[1:].reshape(4, 2).sum(axis=1)
        joined = [k for k, start in enumerate((10, 10, size), 1) if t >= start]
        assert weight.sum() == pytest.approx(1.0) and shares[0] == pytest.approx(ideas)
        assert shares[1:].tolist() == pytest.approx([reserve * ss.spending(k) if k in joined else 0.0 for k in (1, 2, 3)])
        assert weight[0] >= ss.CONFIG["prior_uniform"]
    assert not learned.log_lr.any()


def test_the_blend_never_falls_below_its_bound_even_when_every_expert_is_wrong() -> None:
    size, rng = 400, np.random.default_rng(11)
    ratios = [np.concatenate([rng.normal(0.4, 0.2, (200, 2)), rng.normal(-1.5, 1.0, (200, 2))]) for _ in range(5)]
    learned = ss.learn(ratios, [0, 0, 90, 150, 205], 2, size)
    path = np.cumsum(learned.log_lr)
    after = np.arange(1, size + 1) - ss.CONFIG["learn_from"]
    bound = -np.array([ss.fixed_share_bound(max(int(n), 0)) for n in after])
    assert (path >= bound - 1e-12).all() and path.max() > 10.0
    assert ss.fixed_share_bound(0) == pytest.approx(math.log(2))
    assert ss.fixed_share_bound(1000) == pytest.approx(math.log(2) + 0.5, abs=2e-4)
    alone = ss.learn([np.full((size, 1), -5.0)], [0], 1, size)
    assert alone.log_lr.sum() < math.log(ss.CONFIG["prior_uniform"] + 0.25) + 1e-9


@pytest.mark.parametrize(("mode", "balls"), sorted(ss.BALLS.items()))
def test_the_forecast_is_the_base_plus_the_reasons_it_prints(mode: str, balls: int) -> None:
    rng, grid = np.random.default_rng(4), ss.signed_grid(mode)
    rows, weight = ss.zscore_rows(rng.normal(size=(3, 100))), rng.random(1 + 3 * len(grid))
    weight /= weight.sum()
    p = ss.predictive(rows, weight, grid, balls)
    seen = law.appears if balls == law.BALLS else np.asarray
    plain = np.full(100, weight[0] * float(seen(0.01)))
    for h, g in itertools.product(range(3), range(len(grid))):
        q = np.exp(grid[g] * rows[h])
        plain += weight[1 + h * len(grid) + g] * seen(q / q.sum())
    assert np.allclose(p, plain, rtol=1e-12)
    assert np.allclose(ss.base_rate(mode, 1) + ss.contributions(rows, weight, grid, balls).sum(axis=0), p, rtol=1e-12)


@pytest.mark.parametrize(("mode", "key"), [("loto", "duoi30"), ("loto", "roi"), ("de", "cham_db"), ("de", "db_gan")])
def test_the_interval_solves_the_exact_likelihood(fair: ss.Memory, mode: str, key: str) -> None:
    first, balls = ss.CONFIG["learn_from"], ss.BALLS[mode]
    z, counts = fair.z(key), fair.outcome(mode)
    ratios = ss.log_ratios(z[:SIZE], counts, balls, ss.signed_grid(mode))
    path = ss.interval_path(mode, z, counts, ratios, np.array([200, SIZE]))
    rows, seen = z[first:SIZE], counts[first:]
    mix = ss.evidence_path(ratios[first:])[-1]

    def slack(theta: float) -> float:
        own = ss.log_ratios(rows, seen, balls, np.array([theta])).sum()
        return mix - own - math.log(1.0 / ss.CONFIG["interval"])

    for end, away in ((path.low[-1], -2.0), (path.high[-1], 2.0)):
        inside, outside = path.effect[-1], away
        for _ in range(60):
            middle = (inside + outside) / 2
            inside, outside = (middle, outside) if slack(middle) < 0 else (inside, middle)
        assert end == pytest.approx(inside, abs=0.01 * (path.high[-1] - path.low[-1]))
    base, low, high = ss.base_rate(mode), path.rate_low, path.rate_high
    assert path.margin()[-1] == pytest.approx((high[-1] - low[-1]) / (2 * base))
    assert path.reach()[-1] == pytest.approx(max(high[-1] / base - 1, 1 - low[-1] / base))
    assert path.high[1] - path.low[1] < path.high[0] - path.low[0]


def _model_rate(mode: str, rows: np.ndarray, theta: float) -> float:
    rates = []
    for row in rows.tolist():
        if not any(row):
            continue
        weight = [math.exp(theta * z) for z in row]
        chosen = sorted(range(100), key=lambda n: (-row[n], n))[:10]
        q = [weight[n] / sum(weight) for n in chosen]
        rates.append(sum(q) if mode == "de" else float(law.appears(q).sum()) / 10)
    return sum(rates) / len(rates)


@pytest.mark.parametrize(("mode", "key"), [("loto", "nhay2"), ("loto", "ngay_thang"), ("de", "bo_db"), ("de", "ngay_thang")])
def test_the_printed_rate_is_the_models_own_chance_draw_by_draw(fair: ss.Memory, mode: str, key: str) -> None:
    first, z = ss.CONFIG["learn_from"], fair.z(key).copy()
    z[first + 5: first + 40] = 0.0
    counts, marks = fair.outcome(mode), np.array([200, 260, SIZE])
    path = ss.interval_path(mode, z, counts, ss.log_ratios(z[:SIZE], counts, ss.BALLS[mode], ss.signed_grid(mode)), marks)
    for i, mark in enumerate(marks):
        for theta, rate in ((path.effect, path.rate), (path.low, path.rate_low), (path.high, path.rate_high)):
            assert rate[i] == pytest.approx(_model_rate(mode, z[first:mark], float(theta[i])), rel=1e-6)
    assert path.rate_low[-1] < ss.base_rate(mode) < path.rate_high[-1]


def _extreme(best, mode: str, row: np.ndarray, low: float, high: float) -> float:
    for _ in range(3):
        thetas = np.linspace(low, high, 401)
        rates = [float(ss.draw_rates(mode, row, theta)[0]) for theta in thetas]
        at = best(range(len(rates)), key=rates.__getitem__)
        low, high = thetas[max(at - 1, 0)], thetas[min(at + 1, len(rates) - 1)]
    return rates[at]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("raised", [1, 20])
def test_the_rate_and_its_range_stay_exact_however_steep_the_model_gets(mode: str, raised: int) -> None:
    row = ss.zscore_rows((np.arange(100) >= 100 - raised).astype(float)[None])
    ranked, live, pick = np.repeat(row, 4, axis=0), np.array([1.0, 1.0, 0.0, 1.0]), np.array([1, 3])
    for span in (0.5, 3.0):
        effect, low, high = span * np.array([[0.05, 0.3], [-1.0, 0.2], [0.7, 1.0]])
        rates = ss.mean_rates(mode, ranked, live, pick, effect, low, high)
        for i in range(len(pick)):
            want = (ss.draw_rates(mode, row, effect[i])[0], *(_extreme(best, mode, row, low[i], high[i]) for best in (min, max)))
            assert rates[:, i] == pytest.approx(want, abs=1e-6)
        assert (rates >= 0).all()


def test_the_range_covers_a_rate_that_rises_and_falls_inside_the_interval() -> None:
    lone = ss.zscore_rows((np.arange(100) == 99).astype(float)[None])
    start, stop = (float(ss.draw_rates("loto", lone, theta)[0]) for theta in (0.1, 0.5))
    rate, low, high = ss.mean_rates("loto", lone, np.ones(1), np.array([0]), *(np.array([x]) for x in (0.2, 0.1, 0.5)))[:, 0]
    assert low == pytest.approx(min(start, stop)) and high > max(start, stop) + 0.015 and low < rate < high
    path = ss.Path95("loto", *(np.array([x]) for x in (0.2, 0.1, 0.5, rate, low, high)))
    assert path.reach()[0] == pytest.approx(high / ss.base_rate("loto") - 1) and path.margin()[0] > 0


@pytest.mark.parametrize(("low", "high", "want"), [(-1.0, 1.0, (-0.69, 1.0)), (0.5, 1.0, (0.51, 0.96)), (-0.5, 0.1, (0.36, 0.96))])
@pytest.mark.parametrize("noise", [0.0, 1e-20])
def test_a_turning_point_counts_only_inside_the_interval(low: float, high: float, want: tuple[float, float], noise: float) -> None:
    parabola = np.array([0.41, 0.6, -0.5, *[noise] * 10])
    assert ss.rate_range(parabola, low, high) == pytest.approx(want, abs=1e-12)


@pytest.mark.parametrize("mode", MODES)
def test_an_idea_that_never_spoke_is_left_wide_open(fair: ss.Memory, mode: str) -> None:
    silent, counts = np.zeros((SIZE + 1, 100)), fair.outcome(mode)
    path = ss.interval_path(mode, silent, counts, ss.log_ratios(silent[:SIZE], counts, ss.BALLS[mode], ss.signed_grid(mode)),
                            np.array([SIZE]))
    assert (path.effect[0], path.low[0], path.high[0]) == (0.0, -math.inf, math.inf)
    assert (path.rate[0], path.rate_low[0], path.rate_high[0]) == (pytest.approx(ss.base_rate(mode)), 0.0, 1.0)
    assert path.reach()[0] >= 1.0 and path.margin()[0] > 1.0


def test_an_idea_is_settled_only_when_the_whole_interval_is_near_chance(planted: ss.Memory) -> None:
    study = ss.study(planted, "loto", _registry(planted.draws.dates[LAUNCH - 1]))
    rows = {row["key"]: row for row in study.summary["ideas"]}
    for row in rows.values():
        far = max(abs(row["rate_low"] / study.summary["base"] - 1), abs(row["rate_high"] / study.summary["base"] - 1))
        assert row["settled"] == (far < ss.CONFIG["large"]) and row["reach"] == pytest.approx(far)
    adjusted = holm([math.erfc(abs(row["z"]) / math.sqrt(2)) for row in rows.values()])
    watched = {key for (key, row), p in zip(rows.items(), adjusted, strict=True) if p < 0.05}
    assert "roi" in watched
    assert watched == {key for key, row in rows.items() if row["status"] in ("theo-doi", "co-bang-chung")}
    wide = {"settled": True, "prospective": {"log10_peak": 0.0, "log10_threshold": 4.0}}
    assert ss.idea_status(wide, False) == "loai" and ss.idea_status({**wide, "settled": False}, False) == "chua-du"
    assert ss.idea_status(wide, True) == "theo-doi"
    assert ss.idea_status({**wide, "prospective": {"log10_peak": 4.0, "log10_threshold": 4.0}}, True) == "co-bang-chung"


def test_the_learner_finds_a_planted_effect_by_itself_and_later_draws_confirm_it(planted: ss.Memory) -> None:
    launched = planted.draws.dates[LAUNCH - 1]
    block = ss.study(planted, "loto", _registry(launched)).summary
    found = next(row for row in block["found"] if row["id"] == "roi@2")
    assert found["registered_at"] < launched and found["effect"] > 0 and found["status"] == "co-bang-chung"
    assert found["prospective"]["draws"] == SIZE - LAUNCH
    assert found["prospective"]["log10_peak"] >= math.log10(ss.found_threshold(found["order"], ss.launch_alpha(0)))
    assert block["prospective"]["ready"] and block["walk"]["z"] > ss.PROMOTE_Z
    assert block["next"][0]["p"] > block["base_one"]
    assert {row["prospective"]["draws"] for row in block["ideas"]} == {SIZE - LAUNCH}
    late = ss.study(planted, "loto", _registry(planted.draws.dates[-1])).summary
    assert late["walk"] == block["walk"] and late["prospective"]["draws"] == 0 and not late["prospective"]["ready"]


@pytest.mark.parametrize(("peak", "effect", "after", "z_after", "info", "status"), [
    (4.0, 0.1, 0.1, 3.0, 900.0, "co-bang-chung"), (3.9, 0.1, 0.1, 3.0, 900.0, "con-dau-hieu"),
    (0.0, 0.2, 0.01, 0.3, 900.0, "khong-giu"), (0.0, 0.2, 0.1, 3.0, 900.0, "con-dau-hieu"),
    (0.0, 0.05, 0.01, 0.3, 900.0, "dang-kiem"), (0.0, 0.2, 0.0, 0.0, 0.0, "dang-kiem"),
])
def test_a_hypothesis_is_dropped_when_later_draws_contradict_it(peak, effect, after, z_after, info, status) -> None:
    item = {"effect": effect, "effect_after": after, "z_after": z_after,
            "prospective": {"log10_peak": peak, "log10_threshold": 4.0}}
    assert ss.found_status(item, info) == status


def test_the_recent_score_counts_the_ten_leading_numbers_of_each_forecast(planted: ss.Memory) -> None:
    registry = _registry(planted.draws.dates[LAUNCH - 1])
    for mode in MODES:
        study = ss.study(planted, mode, registry)
        grid = ss.signed_grid(mode)
        hits = expected = 0
        for t in range(ss.CONFIG["learn_from"], SIZE):
            rows = np.stack([ss.hypothesis_z(planted, ident)[t] for ident in study.idents])
            p = ss.predictive(rows, study.learned.kept[t], grid, ss.BALLS[mode])
            top = sorted(range(100), key=lambda n: (-round(float(p[n]), 12), n))[:10]
            drawn = set(np.flatnonzero(planted.outcome(mode)[t]))
            hits, expected = hits + len(drawn & set(top)), expected + 10 * len(drawn) / 100
        recent = study.summary["recent"]
        assert recent["draws"] == SIZE - ss.CONFIG["learn_from"]
        assert (recent["hits"], recent["expected"]) == (hits, pytest.approx(expected))


def test_fair_draws_give_no_evidence_and_the_forecast_stays_near_uniform(fair: ss.Memory) -> None:
    missed = ideas = 0
    for mode in MODES:
        block = ss.study(fair, mode, _registry(fair.draws.dates[LAUNCH - 1])).summary
        assert block["found"] and not any(row["status"] == "co-bang-chung" for row in [*block["ideas"], *block["found"]])
        assert not block["prospective"]["ready"]
        assert block["walk"]["total"] >= -ss.fixed_share_bound(SIZE - ss.CONFIG["learn_from"])
        missed += sum(not row["low"] <= 0 <= row["high"] for row in block["ideas"])
        ideas += len(block["ideas"])
    assert missed <= ss.CONFIG["interval"] * ideas


def test_a_hypothesis_is_graded_only_on_draws_after_it_was_recorded(fair: ss.Memory) -> None:
    dates = fair.draws.dates
    launched = dates[LAUNCH - 1]
    for mode in MODES:
        study = ss.study(fair, mode, _registry(launched))
        counts, balls = fair.outcome(mode), ss.BALLS[mode]
        assert {row["registered_at"] > launched for row in study.summary["found"]} == {True, False}
        for row in study.summary["found"]:
            after = [t for t, day in enumerate(dates) if day > row["registered_at"]]
            z = ss.hypothesis_z(fair, row["id"])
            info = balls * sum(bool(z[t].any()) for t in after)
            score = sum(float((z[t] * counts[t]).sum()) for t in after)
            assert row["draws_after"] == len(after)
            assert row["prospective"]["draws"] == sum(day > max(launched, row["registered_at"]) for day in dates)
            if info:
                assert row["z_after"] == pytest.approx(math.copysign(1, row["effect"]) * score / math.sqrt(info), abs=1e-9)


def test_each_draw_records_at_most_one_hypothesis_and_only_a_strong_one(fair: ss.Memory) -> None:
    scores = ss.candidate_scores(fair, "loto")
    found = ss.discover(fair, "loto", scores, [], None)
    assert [row["order"] for row in found] == list(range(1, len(found) + 1))
    assert len({row["registered_at"] for row in found}) == len(found) == len({row["id"] for row in found})
    first, day = found[0], fair.draws.dates.index(found[0]["registered_at"])
    assert day >= ss.CONFIG["discover_from"] - 1
    z = scores.z_at(day + 1, 27)
    assert abs(z).max() == pytest.approx(abs(first["z"]), abs=1e-6) and scores.idents[int(np.argmax(abs(z)))] == first["id"]
    assert all(abs(row["z"]) >= ss.CONFIG["min_z"] for row in found)
    live = scores.live[:, day]
    assert not z[live < ss.CONFIG["min_live"]].any() and (live < ss.CONFIG["min_live"]).any()


def test_a_draw_already_searched_is_never_searched_again(fair: ss.Memory) -> None:
    scores = ss.candidate_scores(fair, "loto")
    found = ss.discover(fair, "loto", scores, [], None)
    assert len(found) > 3
    for done in (1, 3, len(found)):
        assert ss.discover(fair, "loto", scores, found[:done], found[done - 1]["registered_at"]) == found
    assert ss.discover(fair, "loto", scores, found, fair.draws.dates[-1]) == found


def test_the_warm_up_draws_count_neither_for_nor_against_a_hypothesis(fair: ss.Memory) -> None:
    first, scores = ss.CONFIG["learn_from"], ss.candidate_scores(fair, "loto")
    assert not scores.total[:, first - 1].any() and not scores.live[:, first - 1].any()
    for ident in ("gan*ts7", "roi@2"):
        i, rows = scores.idents.index(ident), ss.hypothesis_z(fair, ident)[first:250]
        assert scores.total[i, 249] == pytest.approx(float((rows * fair.hits[first:250]).sum()))
        assert scores.live[i, 249] == rows.any(axis=1).sum()


def test_experience_grades_last_years_best_on_the_following_draws(fair: ss.Memory) -> None:
    scores = ss.candidate_scores(fair, "loto")
    block = ss.experience(fair, "loto", scores)
    dates = fair.draws.dates
    assert [row["from"] for row in block["cohorts"]] == [dates[seen - 1] for seen in (120, 180, 240)]
    row = block["cohorts"][1]
    z = np.round(scores.z_at(180, 27), 9)
    best = sorted(range(len(z)), key=lambda i: (-abs(z[i]), i))[: ss.COHORT_TOP]
    later = []
    for i in best:
        rows = ss.hypothesis_z(fair, scores.idents[i])[180:240]
        info = 27 * int(rows.any(axis=1).sum())
        later.append(math.copysign(1, z[i]) * float((rows * fair.hits[180:240]).sum()) / math.sqrt(info))
    assert row["to"] == dates[239] and row["count"] == len(best)
    assert row["z_after"] == pytest.approx(float(np.mean(later))) and row["same_side"] == sum(v > 0 for v in later)
    assert row["z_before"] == pytest.approx(float(np.mean([abs(z[i]) for i in best])))


def test_a_nightly_run_matches_a_run_that_caught_up_later(tmp_path: Path) -> None:
    nightly, late = tmp_path / "moi-toi", tmp_path / "bu"
    for size in range(300, 305):
        summary, registry, journal = _run(_write(nightly, FAIR.iloc[:size]))
    _run(_write(late, FAIR.iloc[:300]))
    assert (summary, registry, journal) == _run(_write(late, FAIR.iloc[:304]))
    assert registry["launched_on"] == FAIR["date"][299] and registry["through"] == FAIR["date"][303]
    assert summary["journal_consistent"] and summary["as_of"] == FAIR["date"][303]
    rows = ss.read_journal(nightly / ss.JOURNAL)
    assert [row["date"] for row in rows] == list(FAIR["date"][300 - ss.JOURNAL_BACK:304])
    assert [row["phase"] for row in rows] == ["dung-lai"] * ss.JOURNAL_BACK + ["hang-ngay"] * 4
    recorded = {(mode, row["registered_at"]): row["id"] for mode in MODES for row in registry["found"][mode]}
    assert recorded and all(row[f"new_{mode}"] == recorded.get((mode, row["date"]), "") for row in rows for mode in MODES)


def test_running_twice_on_the_same_draws_changes_no_byte(tmp_path: Path) -> None:
    folder = _write(tmp_path, FAIR.iloc[:300])
    _run(folder)
    before = {name: (folder / name).read_bytes() for name in (ss.OUT, ss.REGISTRY, ss.JOURNAL)}
    _run(folder)
    assert before == {name: (folder / name).read_bytes() for name in before}


def test_the_ledger_keeps_its_first_entries_when_the_past_is_rewritten(tmp_path: Path) -> None:
    folder = _write(tmp_path, FAIR.iloc[:300])
    _, registry, journal = _run(folder)
    changed = FAIR.iloc[:301].copy()
    changed.loc[280, COLUMNS] = FAIR.loc[20, COLUMNS]
    summary, later, text = _run(_write(folder, changed))
    assert not summary["journal_consistent"]
    assert text.startswith(journal) and len(text.splitlines()) == len(journal.splitlines()) + 1
    for mode in MODES:
        assert later["found"][mode][: len(registry["found"][mode])] == registry["found"][mode]


def test_a_new_rule_starts_a_new_launch_with_half_the_budget(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = _write(tmp_path, FAIR.iloc[:290])
    _, first, journal = _run(folder)
    monkeypatch.setitem(ss.CONFIG, "min_z", 3.0)
    monkeypatch.setattr(ss, "VERSION", ss.VERSION + 1)
    summary, second, text = _run(_write(folder, FAIR.iloc[:300]))
    assert second["retired"] == [{key: value for key, value in first.items() if key != "retired"}]
    assert second["alpha"] == first["alpha"] / 2 == summary["alpha"] and second["launched_on"] == FAIR["date"][299]
    assert second["found"] != first["found"] and summary["journal_consistent"]
    assert text.startswith(journal) and [row["version"] for row in ss.read_journal(folder / ss.JOURNAL)][-10:] == ["2"] * 10
    assert ss.open_registry(second, "2030-01-01") is second
    monkeypatch.setitem(ss.CONFIG, "min_z", 3.5)
    third = ss.open_registry(second, "2030-01-01")
    assert third["alpha"] == first["alpha"] / 4 and [item["alpha"] for item in third["retired"]] == [0.01, 0.005]


def test_the_target_skips_the_closed_days(tmp_path: Path) -> None:
    folder = _write(tmp_path, FAIR.iloc[:300])
    last = date.fromisoformat(FAIR["date"][299])
    closed = frozenset((last + timedelta(days=i)).isoformat() for i in (1, 2))
    assert ss.load(folder, frozenset()).target_date == (last + timedelta(days=1)).isoformat()
    assert ss.load(folder, closed).target_date == (last + timedelta(days=3)).isoformat()


def test_too_short_a_ledger_is_refused() -> None:
    with pytest.raises(ValueError, match="cần hơn 61 kỳ để học, sổ chỉ có 61 kỳ"):
        ss.study(ss.Memory(_draws(FAIR.iloc[:61])), "de", _registry(FAIR["date"][60]))


def test_every_sentence_is_read_from_the_measured_numbers(planted: ss.Memory) -> None:
    launched = planted.draws.dates[LAUNCH - 1]
    modes = {mode: ss.study(planted, mode, _registry(launched)).summary for mode in MODES}
    summary = {"modes": modes, "config": dict(ss.CONFIG), "as_of": planted.draws.dates[-1], "launched_on": launched}
    loto = modes["loto"]
    proven = [row for row in [*loto["ideas"], *loto["found"]] if row["status"] == "co-bang-chung"]
    text = ss.reading_conclusion(summary)
    assert f"có bằng chứng trên kỳ mới cho {len(proven)} căn cứ" in text and "riêng Thứ Tư" in text
    assert "Bộ học đủ điều kiện xét đưa vào tổ hợp." in ss.reading_forecast(summary, "loto")
    for row in proven:
        row["status"] = "dang-kiem"
    assert "chưa có bằng chứng" in ss.reading_conclusion(summary)
    assert f"hơn dự báo đều {loto['walk']['total']:.2f} nat".replace(".", ",") in ss.reading_forecast(summary, "loto")
    loto["walk"]["total"], loto["prospective"]["ready"] = -1.25, False
    assert "kém dự báo đều 1,25 nat" in ss.reading_forecast(summary, "loto")
    assert "chưa vào tổ hợp" in ss.reading_forecast(summary, "loto")
    for row in loto["ideas"]:
        row["settled"] = True
    assert f"{len(loto['ideas'])}/{len(loto['ideas'])} căn cứ đã rõ" in ss.reading_knowledge(summary, "loto")
    assert f"{len(loto['ideas'])}/{len(loto['ideas'])} căn cứ LOTO hơn kém chọn bừa không quá 5%" in ss.reading_conclusion(summary)
    assert "giả thuyết mới" not in ss.reading_today(summary)
    loto["found"][-1]["registered_at"] = summary["as_of"]
    assert loto["found"][-1]["text"] in ss.reading_today(summary)
    block = loto["experience"]
    block["mean_after"], block["error_after"] = 0.9, 0.1
    assert "khác 0 rõ rệt" in ss.reading_experience(summary, "loto") and "chỉ còn giữ" not in ss.reading_experience(summary, "loto")
    block["mean_after"] = 0.1
    assert "không khác 0 rõ rệt" in ss.reading_experience(summary, "loto")
    lost = sum(row["status"] == "khong-giu" for row in loto["found"])
    assert f"{lost} không giữ được hiệu ứng" in ss.reading_found(summary, "loto")
    loto["found"] = []
    assert ss.reading_found(summary, "loto") == "LOTO: bộ học chưa tự ghi nhận giả thuyết ghép nào."


def test_the_committed_ledgers_follow_the_frozen_rule() -> None:
    data = ROOT / "data"
    summary = json.loads((data / ss.OUT).read_text(encoding="utf-8"))
    registry = json.loads((data / ss.REGISTRY).read_text(encoding="utf-8"))
    journal = ss.read_journal(data / ss.JOURNAL)
    assert registry["version"] == summary["version"] == ss.VERSION
    assert registry["config"] == summary["config"] == ss.definition(SHIPPED)
    assert registry["alpha"] == ss.launch_alpha(len(registry["retired"]), SHIPPED) == summary["alpha"]
    assert registry["launched_on"] == summary["launched_on"] <= summary["as_of"] == registry["through"]
    assert [row["date"] for row in journal] == sorted({row["date"] for row in journal})
    assert journal[-1]["date"] == summary["as_of"] and list(journal[0]) == ss.JOURNAL_FIELDS
    assert all((row["phase"] == "hang-ngay") == (row["date"] > registry["launched_on"]) for row in journal
               if row["version"] == str(ss.VERSION))
    for mode in MODES:
        found = registry["found"][mode]
        assert [row["order"] for row in found] == list(range(1, len(found) + 1))
        assert {row["id"] for row in found} <= set(ss.candidates(mode)) and len({row["id"] for row in found}) == len(found)
        assert all(abs(row["z"]) >= SHIPPED["min_z"] and row["registered_at"] <= registry["through"] for row in found)
        assert [row["id"] for row in summary["modes"][mode]["found"]] == [row["id"] for row in found]


@pytest.mark.parametrize(("log10", "text"), [(0.0, "1,0"), (math.log10(7.46), "7,5"), (math.log10(16200), "16 200"),
                                             (12.34, "10^12,3")])
def test_an_e_value_is_printed_as_a_plain_number_until_it_is_huge(log10: float, text: str) -> None:
    assert ss.e_text(log10) == text


def test_the_command_skips_a_folder_without_results(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert ss.main(["--data-dir", str(tmp_path)]) == 0
    assert "bỏ qua" in capsys.readouterr().out and not any(tmp_path.iterdir())
