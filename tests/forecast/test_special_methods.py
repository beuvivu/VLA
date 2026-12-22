from __future__ import annotations

import itertools
import json
import math
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

from forecast import special_methods as sm

T = 520


def _history() -> sm.History:
    rng = np.random.default_rng(20261221)
    weights = np.zeros(100)
    weights[:60] = 1.0
    weights[60:90] = 0.08
    weights[[7, 13, 21]] = 4.0
    weights /= weights.sum()
    numbers = rng.choice(100, size=T, p=weights)
    numbers[200:330] = rng.choice([1, 2, 3, 11, 22, 33, 44], size=130)
    numbers[470:520] = np.where(rng.random(50) < 0.25, 7, numbers[470:520])
    day = date(2020, 1, 1)
    dates = []
    for _ in range(T):
        dates.append(day.isoformat())
        day += timedelta(days=2 if rng.random() < 0.12 else 1)
    weekdays = np.array([date.fromisoformat(d).weekday() for d in dates])
    return sm.History(dates, numbers.astype(np.int64), weekdays)


HISTORY = _history()
NEXT_DATE = (date.fromisoformat(HISTORY.dates[-1]) + timedelta(days=1)).isoformat()
TARGETS = list(range(sm.START, T + 1))


def r9(x: float) -> float:
    return float(np.round(x, 9))


def stable_order(score: list[float]) -> list[int]:
    return sorted(range(100), key=lambda n: (-r9(score[n]), n))


def weekday_of(t: int) -> int:
    return int(HISTORY.weekdays[t]) if t < T else date.fromisoformat(NEXT_DATE).weekday()


@lru_cache(maxsize=None)
def newest_first(t: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    return (tuple(int(x) for x in HISTORY.numbers[:t][::-1]), tuple(int(w) for w in HISTORY.weekdays[:t][::-1]))


@lru_cache(maxsize=None)
def feats(t: int, tw: int) -> dict:
    H, W = newest_first(t)
    HL = len(H)
    first = {}
    for i, x in enumerate(H):
        first.setdefault(x, i)
    gan = [first.get(n, HL) for n in range(100)]
    c30, c100, c365, call = Counter(H[:30]), Counter(H[:100]), Counter(H[:365]), Counter(H)
    wd = Counter(x for i, x in enumerate(H[:365]) if W[i] == tw)
    occ = {n: [i for i, x in enumerate(H) if x == n] for n in range(100)}
    return {
        "HL": HL, "gan": gan,
        "f30": [c30[n] for n in range(100)], "f100": [c100[n] for n in range(100)],
        "f365": [c365[n] for n in range(100)], "fall": [call[n] for n in range(100)],
        "wd": [wd[n] for n in range(100)], "wd_days": sum(1 for w in W[:365] if w == tw), "occ": occ,
    }


def g1(g: int) -> float:
    return 50 - 0.1 * (g - 100) if g >= 100 else 0.5 * g if g > 10 else 0.0


def g3(g: int) -> float:
    return (50 - 0.1 * (g - 100)) * 2 if g >= 100 else g * 1.0 if g > 10 else 0.0


def naive_v1(F):
    return [g1(F["gan"][n]) + 5 * F["f30"][n] + 100 * F["fall"][n] / F["HL"] for n in range(100)]


def naive_v2(F):
    return [g1(F["gan"][n]) + 5 * F["f30"][n] + 2 * (F["f100"][n] - F["f30"][n]) + 0.5 * (F["f365"][n] - F["f100"][n])
            + 3 * F["wd"][n] for n in range(100)]


def naive_v3(F):
    return [g3(F["gan"][n]) + 3 * F["f30"][n] + 4 * (F["f100"][n] - F["f30"][n]) + 0.5 * (F["f365"][n] - F["f100"][n])
            + 1 * F["wd"][n] for n in range(100)]


def naive_v7(F):
    v3 = naive_v3(F)
    out = []
    for n in range(100):
        s = v3[n]
        if F["gan"][n] >= 30:
            s -= (F["gan"][n] - 29) * 0.8
        if F["f30"][n] >= 6:
            s -= (F["f30"][n] - 5) * 1.0
        out.append(s)
    return out


def digit_gan(H, key) -> list[int]:
    out = []
    for d in range(10):
        out.append(next((i for i, x in enumerate(H) if key(x) == d), len(H)))
    return out


def naive_v4(t: int, F, mode: int):
    H, _ = newest_first(t)
    head = digit_gan(H, lambda x: x // 10)
    tail = digit_gan(H, lambda x: x % 10)
    total = digit_gan(H, lambda x: (x // 10 + x % 10) % 10)
    cham = [min(head[d], tail[d]) for d in range(10)]
    thr_c, thr_o = {1: (10, 10), 2: (12, 15), 3: (15, 20)}[mode]
    v3 = naive_v3(F)
    out = []
    for n in range(100):
        a, b = divmod(n, 10)
        bad = (cham[a] > thr_c or cham[b] > thr_c or head[a] > thr_o or tail[b] > thr_o
               or total[(a + b) % 10] > thr_o)
        out.append(-5000.0 if bad else v3[n])
    return out, sum(1 for n in range(100) if out[n] == -5000.0)


GRID = [(w30, w100, 0.5, wd, gt, gw) for w30 in (1, 3) for w100 in (2, 4) for wd in (1, 3) for gt in (10, 14)
        for gw in (1, 2)]


def naive_combo(F, combo):
    w30, w100, w365, wdw, gt, gw = combo
    out = []
    for n in range(100):
        g = F["gan"][n]
        gan_score = g * gw if gt <= g < 100 else 100 * gw - 0.1 * (g - 100) if g >= 100 else 0
        out.append(gan_score + w30 * F["f30"][n] + w100 * (F["f100"][n] - F["f30"][n])
                   + w365 * (F["f365"][n] - F["f100"][n]) + wdw * F["wd"][n])
    return out


@lru_cache(maxsize=None)
def inner_rank(c: int, s: int) -> int:
    F = feats(s, int(HISTORY.weekdays[s]))
    return stable_order(naive_combo(F, GRID[c])).index(int(HISTORY.numbers[s]))


def inner_hit(c: int, s: int) -> bool:
    return inner_rank(c, s) < 50


def naive_v5(t: int, F):
    limit = min(150, t - 365)
    if limit == 0:
        return naive_v3(F), None
    counts = [sum(inner_hit(c, s) for s in range(t - limit, t)) for c in range(len(GRID))]
    best = counts.index(max(counts))
    return naive_combo(F, GRID[best]), (best, counts[best], limit)


def v8_value(f30, f100, f365, g, wd, wd_days, wd_total, max_gap, HL):
    eps = 0.001
    avg30, avg100, avg365 = (max(min(w, HL) / 100, eps) for w in (30, 100, 365))
    base = 1.5 * f30 / avg30 + 3 * f100 / avg100 + f365 / avg365
    raw = (f30 / 30 + eps) / (f100 / 100 + eps)
    momentum = 1 + min((raw - 1) * 0.5, 0.25) if raw >= 1.3 else max(1 - (1 - raw) * 0.3, 0.82) if raw <= 0.55 else 1
    p = g / max(max_gap, 35)
    if p <= 0.15:
        gan_factor = 0.70
    elif p <= 1:
        gan_factor = 0.70 + 0.90 * math.exp(-((p - 0.6) ** 2) / 0.18)
    else:
        gan_factor = max(0.70 * math.exp(-2.5 * (p - 1)), 0.20)
    bonus = ((wd + 0.5) / (wd_days + 1) / (wd_total / 100 / wd_days + eps) - 1) * 0.15 if wd_days else 0
    return base * momentum * gan_factor * (1 + bonus)


def naive_v8(F):
    out = []
    for n in range(100):
        occ = F["occ"][n]
        max_gap = max([occ[j + 1] - occ[j] - 1 for j in range(len(occ) - 1)] + [F["gan"][n]]) if occ else F["HL"]
        out.append(v8_value(F["f30"][n], F["f100"][n], F["f365"][n], F["gan"][n], F["wd"][n], F["wd_days"],
                            sum(F["wd"]), max_gap, F["HL"]))
    return out


def naive_ranked(t: int) -> dict[str, list[float]]:
    F = feats(t, weekday_of(t))
    return {
        "v1": naive_v1(F), "v2": naive_v2(F), "v3": naive_v3(F),
        "v4_1": naive_v4(t, F, 1)[0], "v4_2": naive_v4(t, F, 2)[0], "v4_3": naive_v4(t, F, 3)[0],
        "v5": naive_v5(t, F)[0], "v7": naive_v7(F), "v8": naive_v8(F),
    }


def simple_value(f30: int, g: int) -> int:
    return 3 * f30 + (2 if g > 5 else 0)


def simple_set(t: int) -> list[int]:
    F = feats(t, 0)
    return stable_order([simple_value(F["f30"][n], F["gan"][n]) for n in range(100)])[:40]


def naive_state(t: int) -> int:
    H, _ = newest_first(t)
    streak = 0
    for j in (1, 2, 3):
        if len(H) - j < 20 or H[j - 1] in simple_set(t - j):
            break
        streak += 1
    return min(streak, 2)


def naive_msme(t: int) -> dict:
    tw = weekday_of(t)
    F = feats(t, tw)
    H, W = newest_first(t)
    HL = len(H)
    state = naive_state(t)
    dow_count = sum(1 for w in W if w == tw)
    dow_freq = Counter(x for x, w in zip(H, W, strict=True) if w == tw)
    head_f = Counter(x // 10 for x in H)
    tail_f = Counter(x % 10 for x in H)
    head_dow = Counter(x // 10 for x, w in zip(H, W, strict=True) if w == tw)
    tail_dow = Counter(x % 10 for x, w in zip(H, W, strict=True) if w == tw)
    avg = [min(w, HL) / 100 for w in (30, 100, 365)]
    scores, ps, max_gaps, phases = [], [], [], []
    for n in range(100):
        occ = F["occ"][n]
        g = F["gan"][n]
        base = 2 * F["f30"][n] / (avg[0] + 1e-9) + 3 * F["f100"][n] / (avg[1] + 1e-9) + 1.5 * F["f365"][n] / (avg[2] + 1e-9)
        max_gap = max([30] + [occ[j + 1] - occ[j] for j in range(len(occ) - 1)])
        p = g / max_gap
        if p < 0.4:
            gan_factor = 0.6 + 0.75 * p
        elif p < 0.75:
            gan_factor = 0.9 + 2 * (p - 0.4)
        elif p < 1.1:
            gan_factor = 1.6 + 1.5 * (p - 0.75)
        else:
            gan_factor = 2.15 + min(3.5 * (p - 1.1), 3)
        cycle = (occ[-1] - occ[0]) / (len(occ) - 1) if len(occ) >= 3 else 100
        phase = (g % max(cycle, 5)) / cycle
        lag = 0.75 + phase ** 2
        if dow_count >= 10:
            ratio = dow_freq[n] / (dow_count / 100)
            dow_factor = 0.85 + min(0.3 * ratio, 0.3)
        else:
            dow_factor = 1
        a, b = divmod(n, 10)
        if dow_count >= 10:
            pattern = 0.9 + 5 * head_dow[a] / dow_count + 2 * head_f[a] / HL + 5 * tail_dow[b] / dow_count + 2 * tail_f[b] / HL
        else:
            pattern = 0.9 + 5 * head_f[a] / HL + 5 * tail_f[b] / HL
        if state == 1:
            state_factor = 1 + ((p - 0.6) * 3 if p > 0.6 else 0) + ((phase - 0.7) * 2 if phase > 0.7 else 0)
            if dow_count >= 10 and dow_freq[n] >= 2:
                state_factor += dow_freq[n] / (dow_count / 100) * 0.3
        elif state == 2:
            if p >= 1:
                state_factor = 4.5 + 5 * (p - 1)
            elif p >= 0.8:
                state_factor = 2.5 + 10 * (p - 0.8)
            elif p >= 0.5:
                state_factor = 1.2 + 4 * (p - 0.5)
            else:
                state_factor = 0.5
        else:
            state_factor = 1
        scores.append(base * gan_factor * lag * dow_factor * pattern * state_factor)
        ps.append(p)
        max_gaps.append(max_gap)
        phases.append(phase)
    order = stable_order(scores)
    top = [r9(scores[n]) for n in order]
    c = min(1.0, max(0.0, (sum(top[:10]) / 10 / (sum(top[:50]) / 50) - 1.3) / 1.5))
    size = 50 if state == 2 else math.floor(44 - 4 * c + 0.5) if state == 1 else math.floor(36 - 6 * c + 0.5)
    size = min(50, max(30, size))
    must = {n for n in range(100) if F["gan"][n] >= 0.8 * max_gaps[n]}
    if state == 2 and dow_count >= 10:
        heads = sorted(range(10), key=lambda d: (-head_dow[d], d))[:3]
        tails = sorted(range(10), key=lambda d: (-tail_dow[d], d))[:4]
        must |= {n for n in range(100) if n // 10 in heads and n % 10 in tails}
    chosen = [n for n in order if n in must][:size]
    chosen += [n for n in order if n not in must][:size - len(chosen)]
    return {"numbers": sorted(chosen), "state": state, "size": size, "confidence": c, "scores": scores, "p": ps,
            "phase": phases, "dow_freq": [dow_freq[n] for n in range(100)], "count": [len(F["occ"][n]) for n in range(100)]}


def naive_level_sets(t: int, k: int) -> tuple[list[int], set[int]]:
    scores = naive_ranked(t)
    ranks = {key: {n: i for i, n in enumerate(stable_order(scores[key]))} for key in ("v1", "v2", "v3", "v4_2", "v5")}
    votes = {n: sum(ranks[key][n] < k for key in ranks) for n in range(100)}
    total = {n: sum(ranks[key][n] for key in ranks) for n in range(100)}
    consensus = sorted(range(100), key=lambda n: (-(votes[n] * 1000 - total[n]), n))[:k]
    union = {n for key in ranks for n in range(100) if ranks[key][n] < k}
    return consensus, union


@pytest.fixture(scope="module")
def module_scores():
    tables = sm.Tables(HISTORY)
    t_all = np.array(TARGETS)
    f = sm.features(tables, t_all, np.array([weekday_of(t) for t in TARGETS]))
    scores, chosen = sm.scores_all(tables, f, sm.v5_hits(tables, HISTORY))
    return tables, scores, chosen


@pytest.fixture(scope="module")
def report():
    return sm.run(HISTORY, frozenset())


CHECKED = [365, 366, 367, 380, 420, 470, 514, 515, 516, 519, 520]


@pytest.mark.parametrize("t", CHECKED)
def test_every_ranked_method_scores_like_a_literal_newest_first_reading(module_scores, t):
    _, scores, _ = module_scores
    row = TARGETS.index(t)
    naive = naive_ranked(t)
    for key in sm.RANKED:
        assert np.allclose(scores[key][row], naive[key], rtol=1e-12, atol=1e-12), key
        assert sm.order_of(scores[key][row]).tolist() == stable_order(naive[key]), key


def test_the_checked_targets_reach_every_branch_of_the_formulas(module_scores):
    _, _, chosen = module_scores
    gans = [g for t in CHECKED for g in feats(t, weekday_of(t))["gan"]]
    assert any(10 < g < 100 for g in gans) and any(g >= 100 for g in gans) and any(g <= 10 for g in gans)
    assert any(f >= 6 for t in CHECKED for f in feats(t, weekday_of(t))["f30"])
    excluded = {mode: [naive_v4(t, feats(t, weekday_of(t)), mode)[1] for t in CHECKED] for mode in (1, 2, 3)}
    assert all(0 < sum(excluded[mode]) for mode in (1, 2, 3)) and excluded[1] != excluded[3]
    assert any(0 < n < 100 for n in excluded[2])
    combos = {chosen[TARGETS.index(t)][0] for t in CHECKED}
    assert None in combos and len(combos - {None, 0}) >= 1
    assert chosen[TARGETS.index(520)][2] == 150 and chosen[TARGETS.index(366)][2] == 1


@pytest.mark.parametrize("t", CHECKED)
def test_v5_keeps_the_first_grid_entry_with_the_most_inner_hits(module_scores, t):
    _, _, chosen = module_scores
    _, info = naive_v5(t, feats(t, weekday_of(t)))
    assert chosen[TARGETS.index(t)] == (info if info is not None else (None, 0, 0))


def test_the_adaptive_set_follows_its_rules_on_every_target(module_scores):
    tables, _, _ = module_scores
    simple = sm.simple_hits(tables, HISTORY)
    seen = []
    for t in TARGETS:
        state = sm.miss_state(simple, t)
        assert state == naive_state(t), t
        want = naive_msme(t)
        assert np.allclose(sm.msme_score(tables, t, weekday_of(t), state), want["scores"], rtol=1e-12, atol=1e-8), t
        got = sm.msme(tables, t, weekday_of(t), state)
        assert got["numbers"] == want["numbers"], t
        assert (got["state"], got["size"]) == (want["state"], want["size"]), t
        assert got["confidence"] == pytest.approx(want["confidence"], abs=1e-6), t
        seen.append(want)
    assert {w["state"] for w in seen} == {0, 1, 2}
    ps = [p for w in seen for p in w["p"]]
    assert all(any(lo <= p < hi for p in ps) for lo, hi in ((0, 0.4), (0.4, 0.75), (0.75, 1.1), (1.1, 2), (2, 99)))
    two = [w for w in seen if w["state"] == 2]
    two_ps = [p for w in two for p in w["p"]]
    assert all(any(lo <= p < hi for p in two_ps) for lo, hi in ((0, 0.5), (0.5, 0.8), (0.8, 1), (1, 99)))
    one = [w for w in seen if w["state"] == 1]
    assert any(p > 0.6 for w in one for p in w["p"]) and any(x > 0.7 for w in one for x in w["phase"])
    assert {d >= 2 for w in one for d in w["dow_freq"]} == {True, False}
    assert {c >= 3 for w in seen for c in w["count"]} == {True, False}
    assert len({w["size"] for w in seen}) >= 3


def test_v5_inner_tests_match_the_literal_reading(module_scores):
    tables, _, _ = module_scores
    hits = sm.v5_hits(tables, HISTORY)
    assert sm.V5_GRID == tuple(GRID)
    assert hits[:, :sm.START].sum() == 0
    ranks = [(c, s, inner_rank(c, s)) for c in range(len(GRID)) for s in range(sm.START, T)]
    assert [bool(hits[c, s]) for c, s, _ in ranks] == [r < 50 for _, _, r in ranks]
    assert any(r == 49 for _, _, r in ranks) and any(r == 50 for _, _, r in ranks)


def _line(values) -> np.ndarray:
    return np.asarray(values, dtype=np.int64)[None, :]


def _crafted(gan, f30, f100, f365, wd, wd_days):
    row = _line
    return sm.Features(np.array([400]), np.array([0]), row(gan), row(f30), row(f100), row(f365), row(f365),
                       row(wd), np.array([wd_days]))


def test_the_formulas_hold_at_every_threshold():
    gan = np.array([0, 4, 5, 6, 9, 10, 11, 13, 14, 15, 28, 29, 30, 31, 99, 100, 101, 150, 240, 400] * 5)
    f30 = np.repeat(np.arange(10), 10)
    f100 = f30 + np.tile(np.arange(10), 10)
    f365 = f100 + np.tile(np.arange(0, 20, 2), 10)
    wd = np.zeros(100, dtype=np.int64)
    wd[:52] = 1
    wd[[3, 40, 77]] += 2
    f = _crafted(gan, f30, f100, f365, wd, int(wd.sum()))
    F = {"gan": gan.tolist(), "f30": f30.tolist(), "f100": f100.tolist(), "f365": f365.tolist(), "wd": wd.tolist()}
    for combo in GRID:
        assert np.allclose(sm.score_combo(f, combo)[0], naive_combo(F, combo), rtol=1e-12, atol=1e-12), combo
    assert sm.simple_score(f)[0].tolist() == [simple_value(a, g) for a, g in zip(f30, gan, strict=True)]
    max_gap = np.maximum(gan, np.tile([0, 20, 40, 60, 90, 120, 200, 260, 300, 500], 10))
    want = [v8_value(f30[n], f100[n], f365[n], gan[n], wd[n], int(wd.sum()), int(wd.sum()), max_gap[n], 400)
            for n in range(100)]
    assert np.allclose(sm.score_v8(f, max_gap[None, :])[0], want, rtol=1e-12, atol=1e-12)
    raw = (f30 / 30 + 0.001) / (f100 / 100 + 0.001)
    p = gan / np.maximum(max_gap, 35)
    assert any(1.2 <= r < 1.3 for r in raw) and any(r >= 1.5 for r in raw) and any(0.55 < r < 0.6 for r in raw)
    assert any(r <= 0.4 for r in raw) and any(p <= 0.15) and any(0.15 < x < 1 for x in p) and any(p == 1)


def test_the_report_tracks_each_method_without_looking_ahead(report):
    track = report["track"]
    days = list(range(T - 1, T - 61, -1))
    assert report["levels"] == [10, 20, 36, 40, 50, 64]
    assert track["dates"] == [HISTORY.dates[t] for t in days]
    assert track["actual"] == [f"{int(HISTORY.numbers[t]):02d}" for t in days]
    for key in sm.RANKED:
        want = [stable_order(naive_ranked(t)[key]).index(int(HISTORY.numbers[t])) for t in days]
        assert track["rank"][key] == want, key
    for k in sm.LEVELS:
        sets = [naive_level_sets(t, k) for t in days]
        assert track["consensus"][str(k)] == [int(int(HISTORY.numbers[t]) in c) for t, (c, _) in zip(days, sets, strict=True)]
        assert track["union"][str(k)] == [int(int(HISTORY.numbers[t]) in u) for t, (_, u) in zip(days, sets, strict=True)]
        assert track["union_size"][str(k)] == [len(u) for _, u in sets]
    msme = [naive_msme(t) for t in days]
    assert track["msme"]["hit"] == [int(int(HISTORY.numbers[t]) in m["numbers"]) for t, m in zip(days, msme, strict=True)]
    assert track["msme"]["size"] == [m["size"] for m in msme]
    assert track["msme"]["state"] == [m["state"] for m in msme]


def test_the_next_draw_lists_come_from_the_whole_ledger(report):
    assert report["as_of"] == HISTORY.dates[-1] and report["target_date"] == NEXT_DATE
    naive = naive_ranked(T)
    for key in sm.RANKED:
        assert report["next"]["rank"][key] == sm.codes(stable_order(naive[key])[:64]), key
    for k in sm.LEVELS:
        consensus, union = naive_level_sets(T, k)
        assert report["next"]["sets"]["consensus"][str(k)] == sm.codes(sorted(consensus))
        assert report["next"]["sets"]["union"][str(k)] == sm.codes(sorted(union))
    want = naive_msme(T)
    assert report["next"]["msme"]["numbers"] == sm.codes(want["numbers"])
    assert report["next"]["msme"]["size"] == want["size"]
    _, (best, count, limit) = naive_v5(T, feats(T, weekday_of(T)))
    v5 = report["next"]["v5"]
    assert (v5["w30"], v5["w100"], v5["w365"], v5["wd"], v5["gt"], v5["gw"]) == GRID[best]
    assert (v5["hits"], v5["tests"]) == (count, limit)


def test_the_summary_counts_every_walk_forward_target(report):
    rows = {(row["method"], row["level"]): row for row in report["summary"]}
    assert len(rows) == len(report["summary"]) == 9 * 6 + 6 + 6 + 1
    evaluated = TARGETS[:-1]
    for key in ("v3", "v8"):
        ranks = [stable_order(naive_ranked(t)[key]).index(int(HISTORY.numbers[t])) for t in evaluated]
        for k in sm.LEVELS:
            row = rows[(key, k)]
            assert row["n"] == len(evaluated) and row["hits"] == sum(r < k for r in ranks)
            assert row["expected"] == pytest.approx(len(evaluated) * k / 100)
            last30 = ranks[-30:]
            assert row["windows"]["30"] == [sum(r < k for r in last30), 30, pytest.approx(30 * k / 100)]
    union = [naive_level_sets(t, 20)[1] for t in evaluated]
    row = rows[("union", 20)]
    assert row["hits"] == sum(int(HISTORY.numbers[t]) in u for t, u in zip(evaluated, union, strict=True))
    assert row["expected"] == pytest.approx(sum(len(u) for u in union) / 100)
    msme = [naive_msme(t) for t in evaluated]
    row = rows[("msme", 0)]
    assert row["hits"] == sum(int(HISTORY.numbers[t]) in m["numbers"] for t, m in zip(evaluated, msme, strict=True))
    assert row["expected"] == pytest.approx(sum(m["size"] for m in msme) / 100)
    misses = [int(HISTORY.numbers[t]) not in m["numbers"] for t, m in zip(evaluated, msme, strict=True)]
    longest = max(len(list(g)) for miss, g in itertools.groupby(misses) if miss)
    assert row["longest_miss"] == longest
    assert row["current_miss"] == len(misses) - 1 - max(i for i, miss in enumerate(misses) if not miss)
    from stats.statistical_corrections import holm
    assert [row["p_holm"] for row in report["summary"]] == pytest.approx(
        holm([row["p"] for row in report["summary"]]), rel=1e-5)


def test_a_later_draw_never_changes_an_earlier_score():
    changed = sm.History(HISTORY.dates, HISTORY.numbers.copy(), HISTORY.weekdays)
    changed.numbers[470] = (changed.numbers[470] + 37) % 100
    targets = np.arange(sm.START, 471)
    wd = HISTORY.weekdays[targets]
    out = []
    for history in (HISTORY, changed):
        tables = sm.Tables(history)
        f = sm.features(tables, targets, wd)
        scores, _ = sm.scores_all(tables, f, sm.v5_hits(tables, history))
        simple = sm.simple_hits(tables, history)
        out.append((scores, [sm.msme(tables, int(t), int(w), sm.miss_state(simple, int(t))) for t, w in zip(targets, wd, strict=True)]))
    for key in sm.RANKED:
        assert np.array_equal(out[0][0][key], out[1][0][key]), key
    assert out[0][1] == out[1][1]


def test_ties_keep_the_smaller_number_first():
    scores = np.zeros((1, 100))
    scores[0, [5, 50, 70]] = 2.0
    scores[0, 9] = 2.0 + 1e-12
    scores[0, 3] = 3.0
    assert sm.order_of(scores[0]).tolist()[:5] == [3, 5, 9, 50, 70]
    assert sm.ranks_of(scores, np.array([50])).tolist() == [3]
    rng = np.random.default_rng(3)
    many = rng.integers(0, 4, size=(50, 100)).astype(float)
    actual = rng.integers(0, 100, size=50)
    orders = sm.order_of(many)
    assert sm.ranks_of(many, actual).tolist() == [orders[i].tolist().index(a) for i, a in enumerate(actual)]


def test_binomial_and_poisson_binomial_pmfs_are_exact():
    n, p = 12, 0.36
    want = [math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1)]
    assert sm.pmf_binomial(n, p) == pytest.approx(want, rel=1e-10)
    probs = np.array([0.1, 0.35, 0.5, 0.5, 0.64, 0.2, 0.9, 1.0, 0.0, 0.45])
    brute = np.zeros(len(probs) + 1)
    for bits in itertools.product((0, 1), repeat=len(probs)):
        brute[sum(bits)] += math.prod(q if b else 1 - q for b, q in zip(bits, probs, strict=True))
    assert sm.pmf_poisson_binomial(probs) == pytest.approx(brute, abs=1e-15)


def test_the_two_sided_p_adds_every_outcome_no_likelier_than_the_observed_one():
    pmf = sm.pmf_binomial(20, 0.4)
    for observed in range(21):
        want = sum(Fraction(x) for x in pmf if x <= pmf[observed] * (1 + 1e-7))
        assert sm.two_sided(pmf, observed) == pytest.approx(float(min(want, 1)), rel=1e-12)
    assert sm.two_sided(pmf, 8) == 1.0
    assert sm.two_sided(pmf, 0) < 0.001 and sm.two_sided(pmf, 16) < 0.001


def test_the_longest_miss_probability_matches_enumeration():
    q = np.array([0.9, 0.5, 0.7, 0.8, 0.64, 0.9, 0.3, 0.9, 0.95, 0.6, 0.5, 0.9])
    for length in range(0, 14):
        want = 0.0
        for bits in itertools.product((0, 1), repeat=len(q)):
            if sm.longest_run(np.array(bits, dtype=bool)) >= length:
                want += math.prod(m if b else 1 - m for b, m in zip(bits, q, strict=True))
        assert sm.p_longest_at_least(q, length) == pytest.approx(want, abs=1e-12), length


def test_runs_are_counted_from_the_newest_draw():
    misses = np.array([True, True, False, True, True, True, False, True, True])
    assert sm.longest_run(misses) == 3 and sm.current_run(misses) == 2
    assert sm.current_run(np.array([True, False])) == 0 and sm.longest_run(np.zeros(4, dtype=bool)) == 0


def _row(method, level, hits, expected, p_holm, longest=3, p_longest_holm=1.0):
    return {"method": method, "level": level, "hits": hits, "expected": expected, "p_holm": p_holm,
            "longest_miss": longest, "p_longest_holm": p_longest_holm}


def test_the_verdict_is_printed_from_the_numbers():
    quiet = sm.verdict([_row("v3", 10, 40, 39.4, 1.0), _row("msme", 0, 10, 11.0, 0.9)], "2016-01-05", "2026-12-20", 3937)
    assert quiet.startswith("Đi tiến 3.937 kỳ từ 05/01/2016 đến 20/12/2026")
    assert "2 phép kiểm" in quiet and "mức 0,05" in quiet
    assert "Không phương pháp nào trúng khác chọn bừa" in quiet
    assert "Chuỗi trượt dài nhất của mọi phương pháp cũng nằm trong mức của chọn bừa." in quiet
    loud = sm.verdict([_row("v3", 10, 60, 39.4, 0.012), _row("msme", 0, 5, 11.0, 0.03, 40, 0.004)],
                      "2016-01-05", "2026-12-20", 3937)
    assert "V3 · gan nặng hơn dàn 10 số trúng nhiều hơn chọn bừa (p sau Holm 0,012)" in loud
    assert "Dàn động 30–50 số trúng ít hơn chọn bừa (p sau Holm 0,03)" in loud
    assert "Dàn động 30–50 số trượt liền 40 kỳ (p sau Holm 0,004)" in loud
    assert "Không phương pháp nào" not in loud and "nằm trong mức" not in loud


def test_main_writes_the_same_bytes_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(sm, "load", lambda data_dir: HISTORY)
    monkeypatch.setattr(sm, "next_draw_date", lambda last, closed=None: NEXT_DATE)
    (tmp_path / "xsmb.csv").write_text("date\n", encoding="utf-8")
    assert sm.main(["--data-dir", str(tmp_path)]) == 0
    out = tmp_path / sm.OUT
    first = out.read_bytes()
    assert sm.main(["--data-dir", str(tmp_path)]) == 0
    assert out.read_bytes() == first
    data = json.loads(first)
    assert data["version"] == sm.VERSION and "generated_at" not in data
    assert [m["key"] for m in data["methods"]] == [*sm.RANKED, "consensus", "union", "msme"]


def test_main_skips_a_missing_ledger(tmp_path):
    assert sm.main(["--data-dir", str(tmp_path)]) == 0
    assert not (tmp_path / sm.OUT).exists()


def test_the_real_ledger_loads_the_last_two_digits_of_the_special_prize(tmp_path):
    header = (Path(__file__).resolve().parents[2] / "data" / "xsmb.csv").open(encoding="utf-8").readline().strip()
    rest = ",".join(["11111"] * (header.count(",") - 1))
    (tmp_path / "xsmb.csv").write_text(f"{header}\n2026-12-02,04507,{rest}\n2026-12-01,98321,{rest}\n", encoding="utf-8")
    history = sm.load(tmp_path)
    assert history.dates == ["2026-12-01", "2026-12-02"]
    assert history.numbers.tolist() == [21, 7]
    assert history.weekdays.tolist() == [1, 2]
