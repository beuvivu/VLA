from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from core.atomic_io import atomic_write_text
from core.calendar_alignment import next_draw_date
from soi_cau.position_bridges import load_draws
from stats.statistical_corrections import holm

VERSION = 1
OUT = Path("forecast") / "special_methods" / "latest.json"
LEVELS = (10, 20, 36, 40, 50, 64)
DEFAULT_LEVEL = 36
START = 365
TRACK_DAYS = 60
WINDOWS = (30, 60, 90, 180, 365)
ALPHA = 0.05
EPS = 0.001
DECIMALS = 9
GAN_MODES = {1: (10, 10), 2: (12, 15), 3: (15, 20)}
V5_GRID = tuple(
    (w30, w100, 0.5, wd, gt, gw)
    for w30 in (1, 3) for w100 in (2, 4) for wd in (1, 3) for gt in (10, 14) for gw in (1, 2)
)
V5_LOOKBACK = 150
V5_TOP = 50
SIMPLE_TOP = 40
RANKED = ("v1", "v2", "v3", "v4_1", "v4_2", "v4_3", "v5", "v7", "v8")
CONSENSUS_FROM = ("v1", "v2", "v3", "v4_2", "v5")
METHODS = (
    ("v1", "V1 · gan và tần suất", "rank",
     "Điểm = phần gan + 5 × số lần về trong 30 kỳ + 100 × tỉ lệ về trên toàn sổ. Phần gan bằng nửa số kỳ gan khi gan từ "
     "11 đến 99 kỳ, bằng 50 − 0,1 × (gan − 100) khi gan từ 100 kỳ, và bằng 0 khi gan từ 10 kỳ trở xuống."),
    ("v2", "V2 · 365 kỳ và cùng thứ", "rank",
     "Như V1 nhưng thay tỉ lệ toàn sổ bằng 2 × số lần về ở kỳ 31–100, 0,5 × số lần về ở kỳ 101–365 và 3 × số lần về "
     "trong 365 kỳ gần nhất rơi đúng thứ của kỳ tới."),
    ("v3", "V3 · gan nặng hơn", "rank",
     "Phần gan bằng nguyên số kỳ gan (11–99 kỳ) hoặc gấp đôi phần gan của V1 khi gan từ 100 kỳ; cộng 3 × số lần về trong "
     "30 kỳ, 4 × ở kỳ 31–100, 0,5 × ở kỳ 101–365 và 1 × số lần về cùng thứ."),
    ("v4_1", "V4 · lọc gan cơ bản", "rank",
     "Xếp theo V3, rồi đẩy xuống cuối mọi số có một chữ số đã vắng cả ở đầu lẫn đuôi hơn 10 kỳ, hoặc có đầu, đuôi hay tổng "
     "đã vắng hơn 10 kỳ (xét hai số cuối giải Đặc Biệt)."),
    ("v4_2", "V4 · lọc gan khuyến cáo", "rank",
     "Như V4 cơ bản với ngưỡng chạm 12 kỳ và đầu, đuôi, tổng 15 kỳ."),
    ("v4_3", "V4 · lọc gan an toàn", "rank",
     "Như V4 cơ bản với ngưỡng chạm 15 kỳ và đầu, đuôi, tổng 20 kỳ."),
    ("v5", "V5 · tự chọn trọng số", "rank",
     "Thử 32 bộ trọng số (tần suất 30 kỳ, 31–100 kỳ, cùng thứ, ngưỡng và hệ số gan) trên 150 kỳ ngay trước kỳ cần đoán, "
     "giữ bộ đưa số về vào top 50 nhiều nhất rồi xếp kỳ cần đoán bằng bộ ấy."),
    ("v7", "V7 · phạt gan dài, về dồn", "rank",
     "Điểm V3 trừ 0,8 × (gan − 29) khi gan từ 30 kỳ và trừ (số lần về trong 30 kỳ − 5) khi số ấy về từ 6 lần."),
    ("v8", "V8 · tần suất, đà, gan, thứ", "rank",
     "Nhân bốn nhân tố: tần suất 30/100/365 kỳ so với trung bình, đà (30 kỳ so với 100 kỳ), mức gan so với quãng chưa về "
     "dài nhất của chính số ấy, và độ lệch tần suất cùng thứ."),
    ("consensus", "Đồng thuận V1–V5", "level-set",
     "Với dàn k số: mỗi số được một phiếu khi lọt top k của V1, V2, V3, V4 khuyến cáo hoặc V5; xếp theo số phiếu rồi theo "
     "tổng thứ hạng."),
    ("union", "Dàn hợp V1–V5", "level-set",
     "Hợp top k của V1, V2, V3, V4 khuyến cáo và V5, nên dàn có từ k số trở lên (tối đa 5k và không quá 100)."),
    ("msme", "Dàn động 30–50 số", "set",
     "Đếm số kỳ liền gần nhất mà dàn 40 số đơn giản bị trượt (0, 1, từ 2 kỳ), nhân điểm tần suất với nhân tố gan, chu kỳ, "
     "cùng thứ, đầu đuôi và trạng thái trượt; cỡ dàn đổi theo trạng thái và độ tách điểm, từ 30 tới 50 số."),
)

SHORT = {
    "v1": "V1", "v2": "V2", "v3": "V3", "v4_1": "V4 cơ bản", "v4_2": "V4 khuyến cáo", "v4_3": "V4 an toàn", "v5": "V5",
    "v7": "V7", "v8": "V8", "consensus": "Đồng thuận", "union": "Dàn hợp", "msme": "Dàn động",
}


@dataclass(frozen=True)
class History:
    dates: list[str]
    numbers: np.ndarray
    weekdays: np.ndarray


def load(data_dir: Path) -> History:
    raw = pd.read_csv(data_dir / "xsmb.csv", dtype={"date": str})
    dates, _, values = load_draws(raw)
    numbers = (values[:, 0] % 100).astype(np.int64)
    weekdays = np.array([pd.Timestamp(d).weekday() for d in dates], dtype=np.int64)
    return History(list(dates), numbers, weekdays)


def _prefix(onehot: np.ndarray) -> np.ndarray:
    return np.vstack([np.zeros((1, onehot.shape[1]), dtype=np.int64), np.cumsum(onehot, axis=0, dtype=np.int64)])


def _last_before(onehot: np.ndarray) -> np.ndarray:
    rows = np.arange(len(onehot))[:, None]
    last = np.maximum.accumulate(np.where(onehot > 0, rows, -1), axis=0)
    return np.vstack([np.full((1, onehot.shape[1]), -1, dtype=np.int64), last])


def _onehot(values: np.ndarray, width: int) -> np.ndarray:
    out = np.zeros((len(values), width), dtype=np.int64)
    out[np.arange(len(values)), values] = 1
    return out


class Tables:
    def __init__(self, history: History):
        numbers, weekdays = history.numbers, history.weekdays
        self.size = len(numbers)
        hot = _onehot(numbers, 100)
        self.prefix = _prefix(hot)
        self.day_prefix = np.stack([_prefix((weekdays == w)[:, None].astype(np.int64))[:, 0] for w in range(7)])
        self.prefix_wd = np.stack([_prefix(hot * (weekdays == w)[:, None]) for w in range(7)])
        self.last = _last_before(hot)
        seen = hot.any(axis=0)
        self.first_ever = np.where(seen, hot.argmax(axis=0), self.size)
        gaps = np.full((self.size + 1, 100), -1, dtype=np.int64)
        running = np.full(100, -1, dtype=np.int64)
        for s, n in enumerate(numbers):
            previous = self.last[s, n]
            if previous >= 0:
                running[n] = max(running[n], s - previous - 1)
            gaps[s + 1] = running
        self.max_inner_gap = gaps
        heads, tails = numbers // 10, numbers % 10
        head_hot, tail_hot = _onehot(heads, 10), _onehot(tails, 10)
        self.head_prefix, self.tail_prefix = _prefix(head_hot), _prefix(tail_hot)
        self.head_prefix_wd = np.stack([_prefix(head_hot * (weekdays == w)[:, None]) for w in range(7)])
        self.tail_prefix_wd = np.stack([_prefix(tail_hot * (weekdays == w)[:, None]) for w in range(7)])
        self.head_last = _last_before(head_hot)
        self.tail_last = _last_before(tail_hot)
        self.sum_last = _last_before(_onehot((heads + tails) % 10, 10))


@dataclass(frozen=True)
class Features:
    t: np.ndarray
    weekday: np.ndarray
    gan: np.ndarray
    f30: np.ndarray
    f100: np.ndarray
    f365: np.ndarray
    fall: np.ndarray
    wd: np.ndarray
    wd_days: np.ndarray


def _window(prefix: np.ndarray, t: np.ndarray, width: int) -> np.ndarray:
    return prefix[t] - prefix[np.maximum(t - width, 0)]


def features(tables: Tables, t: np.ndarray, weekday: np.ndarray) -> Features:
    t = np.asarray(t, dtype=np.int64)
    weekday = np.asarray(weekday, dtype=np.int64)
    last = tables.last[t]
    gan = np.where(last >= 0, t[:, None] - 1 - last, t[:, None])
    wd = tables.prefix_wd[weekday, t] - tables.prefix_wd[weekday, np.maximum(t - 365, 0)]
    wd_days = tables.day_prefix[weekday, t] - tables.day_prefix[weekday, np.maximum(t - 365, 0)]
    return Features(t, weekday, gan, _window(tables.prefix, t, 30), _window(tables.prefix, t, 100),
                    _window(tables.prefix, t, 365), tables.prefix[t], wd, wd_days)


def _g1(gan: np.ndarray) -> np.ndarray:
    return np.where(gan >= 100, 50 - 0.1 * (gan - 100), np.where(gan > 10, 0.5 * gan, 0.0))


def _g3(gan: np.ndarray) -> np.ndarray:
    return np.where(gan >= 100, (50 - 0.1 * (gan - 100)) * 2, np.where(gan > 10, gan * 1.0, 0.0))


def score_v1(f: Features) -> np.ndarray:
    return _g1(f.gan) + 5 * f.f30 + 100 * f.fall / f.t[:, None]


def score_v2(f: Features) -> np.ndarray:
    return _g1(f.gan) + 5 * f.f30 + 2 * (f.f100 - f.f30) + 0.5 * (f.f365 - f.f100) + 3 * f.wd


def score_v3(f: Features) -> np.ndarray:
    return _g3(f.gan) + 3 * f.f30 + 4 * (f.f100 - f.f30) + 0.5 * (f.f365 - f.f100) + 1 * f.wd


def score_v7(f: Features) -> np.ndarray:
    penalty = np.where(f.gan >= 30, (f.gan - 29) * 0.8, 0.0) + np.where(f.f30 >= 6, (f.f30 - 5) * 1.0, 0.0)
    return score_v3(f) - penalty


def digit_gans(tables: Tables, t: np.ndarray) -> dict[str, np.ndarray]:
    t = np.asarray(t, dtype=np.int64)

    def gan(last: np.ndarray) -> np.ndarray:
        rows = last[t]
        return np.where(rows >= 0, t[:, None] - 1 - rows, t[:, None])

    head, tail = gan(tables.head_last), gan(tables.tail_last)
    return {"dau": head, "duoi": tail, "tong": gan(tables.sum_last), "cham": np.minimum(head, tail)}


def excluded(gans: dict[str, np.ndarray], mode: int) -> np.ndarray:
    cham, khac = GAN_MODES[mode]
    n = np.arange(100)
    a, b = n // 10, n % 10
    return ((gans["cham"][:, a] > cham) | (gans["cham"][:, b] > cham) | (gans["dau"][:, a] > khac)
            | (gans["duoi"][:, b] > khac) | (gans["tong"][:, (a + b) % 10] > khac))


def score_v4(f: Features, gans: dict[str, np.ndarray], mode: int) -> np.ndarray:
    return np.where(excluded(gans, mode), -5000.0, score_v3(f))


def score_combo(f: Features, combo: tuple) -> np.ndarray:
    w30, w100, w365, wdw, gt, gw = combo
    gan_part = np.where(f.gan >= 100, 100 * gw - 0.1 * (f.gan - 100), np.where(f.gan >= gt, f.gan * gw * 1.0, 0.0))
    return gan_part + w30 * f.f30 + w100 * (f.f100 - f.f30) + w365 * (f.f365 - f.f100) + wdw * f.wd


def v8_max_gap(tables: Tables, f: Features) -> np.ndarray:
    return np.maximum(tables.max_inner_gap[f.t], f.gan)


def score_v8(f: Features, max_gap: np.ndarray) -> np.ndarray:
    base = 1.5 * f.f30 / 0.30 + 3 * f.f100 / 1.00 + 1 * f.f365 / 3.65
    raw = (f.f30 / 30 + EPS) / (f.f100 / 100 + EPS)
    momentum = np.where(raw >= 1.3, 1 + np.minimum((raw - 1) * 0.5, 0.25),
                        np.where(raw <= 0.55, np.maximum(1 - (1 - raw) * 0.3, 0.82), 1.0))
    p = f.gan / np.maximum(max_gap, 35)
    gan_factor = np.where(p <= 0.15, 0.70, 0.70 + 0.90 * np.exp(-((p - 0.6) ** 2) / 0.18))
    bonus = ((f.wd + 0.5) / (f.wd_days[:, None] + 1) / (1 / 100 + EPS) - 1) * 0.15
    return base * momentum * gan_factor * (1 + bonus)


def ranks_of(scores: np.ndarray, actual: np.ndarray) -> np.ndarray:
    q = np.round(scores, DECIMALS)
    mine = q[np.arange(len(q)), actual][:, None]
    return (q > mine).sum(axis=1) + ((q == mine) & (np.arange(100)[None, :] < actual[:, None])).sum(axis=1)


def order_of(scores: np.ndarray) -> np.ndarray:
    return np.argsort(-np.round(scores, DECIMALS), axis=-1, kind="stable")


def v5_hits(tables: Tables, history: History) -> np.ndarray:
    s = np.arange(START, tables.size)
    f = features(tables, s, history.weekdays[s])
    actual = history.numbers[s]
    hits = np.zeros((len(V5_GRID), tables.size), dtype=np.int64)
    for c, combo in enumerate(V5_GRID):
        hits[c, s] = ranks_of(score_combo(f, combo), actual) < V5_TOP
    return hits


def v5_choice(hits: np.ndarray, t: int) -> tuple[int | None, int, int]:
    limit = min(V5_LOOKBACK, t - START)
    if limit <= 0:
        return None, 0, 0
    counts = hits[:, t - limit:t].sum(axis=1)
    best = int(np.argmax(counts))
    return best, int(counts[best]), limit


def score_v5(f: Features, hits: np.ndarray) -> tuple[np.ndarray, list[tuple[int | None, int, int]]]:
    choices = [v5_choice(hits, int(t)) for t in f.t]
    out = score_v3(f)
    for c, combo in enumerate(V5_GRID):
        rows = np.array([best == c for best, _, _ in choices])
        if rows.any():
            out[rows] = score_combo(f, combo)[rows]
    return out, choices


def simple_score(f: Features) -> np.ndarray:
    return (3 * f.f30 + np.where(f.gan > 5, 2, 0)).astype(float)


def simple_hits(tables: Tables, history: History) -> np.ndarray:
    u = np.arange(START - 2, tables.size)
    out = np.zeros(tables.size, dtype=bool)
    out[u] = ranks_of(simple_score(features(tables, u, history.weekdays[u])), history.numbers[u]) < SIMPLE_TOP
    return out


def miss_state(simple: np.ndarray, t: int) -> int:
    return 0 if simple[t - 1] else 1 if simple[t - 2] else 2


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def _msme_parts(tables: Tables, t: int, weekday: int, state: int) -> dict[str, np.ndarray]:
    f = features(tables, np.array([t]), np.array([weekday]))
    gan = f.gan[0].astype(float)
    base = 2 * f.f30[0] / (0.30 + 1e-9) + 3 * f.f100[0] / (1.00 + 1e-9) + 1.5 * f.f365[0] / (3.65 + 1e-9)
    max_gap = np.maximum(30, tables.max_inner_gap[t] + 1).astype(float)
    p = gan / max_gap
    gan_factor = np.where(p < 0.4, 0.6 + 0.75 * p, np.where(p < 0.75, 0.9 + 2 * (p - 0.4),
                          np.where(p < 1.1, 1.6 + 1.5 * (p - 0.75), 2.15 + np.minimum(3.5 * (p - 1.1), 3))))
    count = tables.prefix[t]
    first = tables.first_ever
    last = tables.last[t]
    cycle = np.where(count >= 3, (last - first) / np.maximum(count - 1, 1), 100.0)
    phase = np.mod(gan, np.maximum(cycle, 5)) / cycle
    lag = 0.75 + phase ** 2
    dow_days = int(tables.day_prefix[weekday, t])
    dow_freq = tables.prefix_wd[weekday, t].astype(float)
    ratio = dow_freq / (dow_days / 100)
    dow_factor = 0.85 + np.minimum(0.3 * ratio, 0.3)
    n = np.arange(100)
    a, b = n // 10, n % 10
    head_f, tail_f = tables.head_prefix[t], tables.tail_prefix[t]
    head_dow, tail_dow = tables.head_prefix_wd[weekday, t], tables.tail_prefix_wd[weekday, t]
    pattern = 0.9 + 5 * head_dow[a] / dow_days + 2 * head_f[a] / t + 5 * tail_dow[b] / dow_days + 2 * tail_f[b] / t
    if state == 1:
        boost = (np.where(p > 0.6, (p - 0.6) * 3, 0.0) + np.where(phase > 0.7, (phase - 0.7) * 2, 0.0)
                 + np.where(dow_freq >= 2, ratio * 0.3, 0.0))
        state_factor = 1 + boost
    elif state == 2:
        state_factor = np.where(p >= 1, 4.5 + 5 * (p - 1), np.where(p >= 0.8, 2.5 + 10 * (p - 0.8),
                                np.where(p >= 0.5, 1.2 + 4 * (p - 0.5), 0.5)))
    else:
        state_factor = np.ones(100)
    return {"score": np.round(base * gan_factor * lag * dow_factor * pattern * state_factor, DECIMALS),
            "gan": gan, "max_gap": max_gap, "head_dow": head_dow, "tail_dow": tail_dow}


def msme_score(tables: Tables, t: int, weekday: int, state: int) -> np.ndarray:
    return _msme_parts(tables, t, weekday, state)["score"]


def msme(tables: Tables, t: int, weekday: int, state: int) -> dict:
    parts = _msme_parts(tables, t, weekday, state)
    score = parts["score"]
    order = np.argsort(-score, kind="stable")
    top = score[order]
    confidence = float(np.clip((top[:10].mean() / top[:50].mean() - 1.3) / 1.5, 0, 1))
    size = 50 if state == 2 else round_half_up(44 - 4 * confidence) if state == 1 else round_half_up(36 - 6 * confidence)
    size = int(min(50, max(30, size)))
    must = parts["gan"] >= 0.8 * parts["max_gap"]
    if state == 2:
        top_heads = np.argsort(-parts["head_dow"], kind="stable")[:3]
        top_tails = np.argsort(-parts["tail_dow"], kind="stable")[:4]
        n = np.arange(100)
        must |= np.isin(n // 10, top_heads) & np.isin(n % 10, top_tails)
    ranked_must = [int(x) for x in order if must[x]]
    if len(ranked_must) >= size:
        chosen = ranked_must[:size]
    else:
        chosen = ranked_must + [int(x) for x in order if not must[x]][:size - len(ranked_must)]
    return {"numbers": sorted(chosen), "state": state, "confidence": round(confidence, 6), "size": size}


def consensus_order(ranks: np.ndarray, k: int) -> np.ndarray:
    votes = (ranks < k).sum(axis=0)
    score = votes * 1000 - ranks.sum(axis=0)
    return np.argsort(-score, kind="stable")


def scores_all(tables: Tables, f: Features, hits5: np.ndarray) -> tuple[dict[str, np.ndarray], list]:
    gans = digit_gans(tables, f.t)
    v5, chosen = score_v5(f, hits5)
    return {
        "v1": score_v1(f), "v2": score_v2(f), "v3": score_v3(f),
        "v4_1": score_v4(f, gans, 1), "v4_2": score_v4(f, gans, 2), "v4_3": score_v4(f, gans, 3),
        "v5": v5, "v7": score_v7(f), "v8": score_v8(f, v8_max_gap(tables, f)),
    }, chosen


def pmf_binomial(n: int, p: float) -> np.ndarray:
    k = np.arange(n + 1)
    lg = np.array([math.lgamma(i + 1) for i in range(n + 1)])
    with np.errstate(divide="ignore"):
        logp = lg[n] - lg - lg[::-1] + k * math.log(p) + (n - k) * math.log1p(-p)
    return np.exp(logp)


def pmf_poisson_binomial(probs: np.ndarray) -> np.ndarray:
    pmf = np.zeros(len(probs) + 1)
    pmf[0] = 1.0
    for i, p in enumerate(probs):
        upto = i + 2
        pmf[1:upto] = pmf[1:upto] * (1 - p) + pmf[:upto - 1] * p
        pmf[0] *= 1 - p
    return pmf


def two_sided(pmf: np.ndarray, observed: int) -> float:
    return float(min(1.0, pmf[pmf <= pmf[observed] * (1 + 1e-7)].sum()))


def longest_run(misses: np.ndarray) -> int:
    best = run = 0
    for miss in misses:
        run = run + 1 if miss else 0
        best = max(best, run)
    return best


def current_run(misses: np.ndarray) -> int:
    run = 0
    for miss in misses[::-1]:
        if not miss:
            break
        run += 1
    return run


def p_longest_at_least(q: np.ndarray, length: int) -> float:
    if length <= 0:
        return 1.0
    state = np.zeros(length)
    state[0] = 1.0
    for miss in q:
        moved = np.empty(length)
        moved[0] = state.sum() * (1 - miss)
        moved[1:] = state[:-1] * miss
        state = moved
    return float(min(1.0, max(0.0, 1 - state.sum())))


def _sig(x: float) -> float:
    return float(f"{x:.6g}")


def summarize(hits: np.ndarray, probs: np.ndarray) -> dict:
    n = len(hits)
    misses = hits == 0
    expected = float(probs.sum())
    observed = int(hits.sum())
    fixed = bool(np.all(probs == probs[0]))
    pmf = pmf_binomial(n, float(probs[0])) if fixed else pmf_poisson_binomial(probs)
    longest = longest_run(misses)
    windows = {}
    for w in WINDOWS:
        part, pp = hits[-w:], probs[-w:]
        windows[str(w)] = [int(part.sum()), int(len(part)), round(float(pp.sum()), 6)]
    return {
        "n": n, "hits": observed, "expected": round(expected, 6),
        "p": _sig(two_sided(pmf, observed)),
        "longest_miss": longest, "p_longest": _sig(p_longest_at_least(1 - probs, longest)),
        "current_miss": current_run(misses), "windows": windows,
    }


def codes(numbers) -> str:
    return "".join(f"{int(n):02d}" for n in numbers)


def run(history: History, closed: frozenset[str] | None = None) -> dict:
    tables = Tables(history)
    size = tables.size
    if size <= START + 1:
        raise ValueError(f"cần hơn {START + 1} kỳ để chạy đi tiến, sổ chỉ có {size} kỳ")
    target_date = next_draw_date(history.dates[-1], closed)
    target_weekday = pd.Timestamp(target_date).weekday()
    hits5 = v5_hits(tables, history)
    simple = simple_hits(tables, history)
    t_all = np.arange(START, size + 1)
    weekday_all = np.append(history.weekdays[START:], target_weekday)
    f = features(tables, t_all, weekday_all)
    scores, chosen = scores_all(tables, f, hits5)
    evaluated = len(t_all) - 1
    actual = history.numbers[START:]
    ranks = {key: ranks_of(scores[key][:evaluated], actual) for key in RANKED}
    full_ranks = {key: np.argsort(order_of(scores[key]), axis=1, kind="stable") for key in CONSENSUS_FROM}
    level_hits = {"consensus": {k: [] for k in LEVELS}, "union": {k: [] for k in LEVELS}}
    union_sizes = {k: [] for k in LEVELS}
    next_sets = {"consensus": {}, "union": {}}
    msme_rows = []
    for row, t in enumerate(t_all):
        stack = np.stack([full_ranks[key][row] for key in CONSENSUS_FROM])
        for k in LEVELS:
            top = consensus_order(stack, k)[:k]
            members = (stack < k).any(axis=0)
            if row < evaluated:
                level_hits["consensus"][k].append(int(actual[row] in top))
                level_hits["union"][k].append(int(members[actual[row]]))
                union_sizes[k].append(int(members.sum()))
            else:
                next_sets["consensus"][str(k)] = codes(sorted(top))
                next_sets["union"][str(k)] = codes(np.flatnonzero(members))
        weekday = int(weekday_all[row])
        msme_rows.append(msme(tables, int(t), weekday, miss_state(simple, int(t))))
    msme_hits = np.array([int(actual[i] in msme_rows[i]["numbers"]) for i in range(evaluated)])
    msme_sizes = np.array([msme_rows[i]["size"] for i in range(evaluated)])

    tests = []
    for key in RANKED:
        for k in LEVELS:
            tests.append((key, k, (ranks[key] < k).astype(np.int64), np.full(evaluated, k / 100)))
    for k in LEVELS:
        tests.append(("consensus", k, np.array(level_hits["consensus"][k]), np.full(evaluated, k / 100)))
    for k in LEVELS:
        tests.append(("union", k, np.array(level_hits["union"][k]), np.array(union_sizes[k]) / 100))
    tests.append(("msme", 0, msme_hits, msme_sizes / 100))
    summary = []
    for key, k, hits, probs in tests:
        summary.append({"method": key, "level": k, **summarize(hits, probs)})
    for name, column in (("p", "p_holm"), ("p_longest", "p_longest_holm")):
        adjusted = holm([row[name] for row in summary])
        for row, value in zip(summary, adjusted, strict=True):
            row[column] = _sig(value)

    track = slice(max(0, evaluated - TRACK_DAYS), evaluated)

    def newest(values) -> list[int]:
        return [int(v) for v in list(np.asarray(values)[track])[::-1]]

    best, count, limit = chosen[-1]
    combo = None if best is None else V5_GRID[best]
    return {
        "version": VERSION,
        "as_of": history.dates[-1],
        "target_date": target_date,
        "levels": list(LEVELS),
        "start": history.dates[START],
        "evaluated": evaluated,
        "alpha": ALPHA,
        "methods": [{"key": k, "label": label, "kind": kind, "text": text} for k, label, kind, text in METHODS],
        "next": {
            "rank": {key: codes(order_of(scores[key][-1])[:max(LEVELS)]) for key in RANKED},
            "sets": next_sets,
            "msme": {**msme_rows[-1], "numbers": codes(msme_rows[-1]["numbers"])},
            "v5": None if combo is None else {
                "w30": combo[0], "w100": combo[1], "w365": combo[2], "wd": combo[3], "gt": combo[4], "gw": combo[5],
                "hits": count, "tests": limit,
            },
        },
        "track": {
            "dates": list(reversed(history.dates[START:][track])),
            "actual": [f"{int(v):02d}" for v in list(actual[track])[::-1]],
            "rank": {key: newest(ranks[key]) for key in RANKED},
            "consensus": {str(k): newest(level_hits["consensus"][k]) for k in LEVELS},
            "union": {str(k): newest(level_hits["union"][k]) for k in LEVELS},
            "union_size": {str(k): newest(union_sizes[k]) for k in LEVELS},
            "msme": {"hit": newest(msme_hits), "size": newest(msme_sizes),
                     "state": newest([r["state"] for r in msme_rows[:evaluated]])},
        },
        "summary": summary,
        "verdict": verdict(summary, history.dates[START], history.dates[-1], evaluated),
    }


def next_numbers(report: dict, key: str, level: int) -> list[str]:
    upcoming = report["next"]
    if key == "msme":
        text = upcoming["msme"]["numbers"]
    elif key in upcoming["sets"]:
        text = upcoming["sets"][key][str(level)]
    else:
        text = upcoming["rank"][key][:2 * level]
    return sorted(text[i:i + 2] for i in range(0, len(text), 2))


def label_of(key: str) -> str:
    return next(label for k, label, _, _ in METHODS if k == key)


def _day(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def _int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _dec(x: float, spec: str) -> str:
    return format(x, spec).replace(".", ",")


def _name(row: dict) -> str:
    return label_of(row["method"]) + (f" dàn {row['level']} số" if row["level"] else "")


def verdict(summary: list[dict], start: str, end: str, evaluated: int) -> str:
    head = (f"Đi tiến {_int(evaluated)} kỳ từ {_day(start)} đến {_day(end)}: mỗi kỳ chỉ dùng các kỳ quay trước nó, rồi so "
            f"số lần trúng với chọn bừa cùng cỡ dàn ({len(summary)} phép kiểm, hiệu chỉnh Holm, mức {_dec(ALPHA, '.2f')}).")
    flagged = [row for row in summary if row["p_holm"] < ALPHA]
    if flagged:
        parts = [f"{_name(row)} trúng {'nhiều hơn' if row['hits'] > row['expected'] else 'ít hơn'} chọn bừa "
                 f"(p sau Holm {_dec(row['p_holm'], '.2g')})" for row in flagged]
        hits = " " + "; ".join(parts) + "."
    else:
        hits = (" Không phương pháp nào trúng khác chọn bừa: dàn của chúng chỉ là một cách chọn số, không làm kỳ sau dễ "
                "trúng hơn.")
    streaks = [row for row in summary if row["p_longest_holm"] < ALPHA]
    if streaks:
        tail = " Chuỗi trượt dài bất thường so với chọn bừa: " + "; ".join(
            f"{_name(row)} trượt liền {row['longest_miss']} kỳ (p sau Holm {_dec(row['p_longest_holm'], '.2g')})"
            for row in streaks) + "."
    else:
        tail = " Chuỗi trượt dài nhất của mọi phương pháp cũng nằm trong mức của chọn bừa."
    return head + hits + tail


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data")
    args = parser.parse_args(argv)
    data_dir = Path(args.data_dir)
    if not (data_dir / "xsmb.csv").exists():
        print("Chưa có data/xsmb.csv — bỏ qua phương pháp dàn Đặc Biệt.")
        return 0
    report = run(load(data_dir))
    out = data_dir / OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(out, json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(f"Wrote: {out} ({report['evaluated']} kỳ đi tiến, kỳ tới {report['target_date']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
