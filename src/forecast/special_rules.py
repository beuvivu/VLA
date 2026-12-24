from __future__ import annotations

import argparse
import csv
import io
import json
import math
import multiprocessing
import os
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtri

from core.atomic_io import atomic_write_text
from core.calendar_alignment import next_draw_date
from core.number_reference import BONG_AM
from soi_cau.position_bridges import COLUMNS, N_POS, PRIZE_LABEL, WIDTHS, load_draws, positions

VERSION = 1
LAUNCHED_ON = "2026-12-25"
OUT = Path("forecast") / "special_rules" / "latest.json"
JOURNAL = Path("research") / "hypotheses" / "special_rules.csv"
JOURNAL_FIELDS = ["date", "version", "target_date", "log10_e", "log10_new", "share", "leader", "top"]
CONFIG = {"lags": 30, "block": 100, "birth": 0.002, "alpha": 0.01}
TOP = 10
LEADERS = 5
PER_FAMILY = 3
REACH_POWER = 0.9
REACH_DRAWS = (100, 365)
CHUNK = 40_000
CAP = 1e290

NUMBERS = np.arange(100)
HEAD, TAIL = NUMBERS // 10, NUMBERS % 10
_DIGIT = np.arange(10)[:, None]
COVER = {
    "so": np.eye(100, dtype=bool),
    "dau": HEAD == _DIGIT,
    "duoi": TAIL == _DIGIT,
    "tong": (HEAD + TAIL) % 10 == _DIGIT,
    "cham": (HEAD == _DIGIT) | (TAIL == _DIGIT),
}
BASE = {kind: float(cover[0].sum()) / 100 for kind, cover in COVER.items()}
RATES = {
    "so": (0.025, 0.05, 0.1, 0.25),
    **{kind: (0.06, 0.14, 0.22, 0.4) for kind in ("dau", "duoi", "tong")},
    "cham": (0.12, 0.26, 0.4),
}
DIGIT_KINDS = ("dau", "duoi", "tong", "cham")
KIND_NAME = {"so": "số", "dau": "đầu", "duoi": "đuôi", "tong": "tổng", "cham": "chạm"}

SHIFTS = np.array([[(d + k) % 10 for d in range(10)] for k in range(10)] + [[BONG_AM[d] for d in range(10)]])
SHIFT_WEIGHT = np.array([1 / 2, *[1 / 32] * 4, 1 / 8, *[1 / 32] * 4, 1 / 8])
SHIFT_NAME = ("", *(f"cộng {k}" for k in range(1, 5)), "bóng dương", *(f"cộng {k}" for k in range(6, 10)), "bóng âm")
PLUS_WEIGHT = np.array([1 / 2, *[3 / 64] * 4, 1 / 8, *[3 / 64] * 4])
CELLS = N_POS * len(SHIFTS)
CELL_WEIGHT = np.tile(SHIFT_WEIGHT, N_POS) / N_POS
PAIR_A, PAIR_B = np.triu_indices(N_POS)
SUM_WEIGHT = ((2.0 - (PAIR_A == PAIR_B)) / N_POS**2)[:, None] * PLUS_WEIGHT
_LAST = np.cumsum(WIDTHS) - 1
PRIZE_ENDS = np.concatenate([np.stack([_LAST - 1, _LAST], axis=1), np.stack([_LAST, _LAST - 1], axis=1)])
PRIZE_PLUS = np.array([0.5, *[0.5 / 99] * 99])
WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")
WEEKDAY_WEIGHT = {None: 0.5, **{day: 0.5 / 7 for day in range(7)}}
_TURN = np.exp(2j * np.pi * np.arange(10) / 10).astype(np.complex64)
_ORDER = np.arange(1, 6)
_BACK = np.concatenate([
    [(1 + (k < 5)) * _TURN[k * np.arange(10) % 10].real, -(1 + (k < 5)) * _TURN[k * np.arange(10) % 10].imag]
    for k in _ORDER
]).astype(np.float32)

FAMILIES = {
    "pair": "Cầu hai vị trí",
    "single": "Cầu một vị trí",
    "sum": "Cầu tổng hai vị trí",
    "prize": "Số của một giải kỳ trước",
    "fixed": "Số, đầu, đuôi, tổng, chạm về nhiều",
}


@dataclass(frozen=True)
class Draws:
    dates: list[str]
    target_date: str
    digits: np.ndarray

    @property
    def size(self) -> int:
        return len(self.dates)

    @cached_property
    def number(self) -> np.ndarray:
        return 10 * self.digits[:, 3] + self.digits[:, 4]

    @cached_property
    def weekday(self) -> np.ndarray:
        return np.array([date.fromisoformat(day).weekday() for day in [*self.dates, self.target_date]])

    def until(self, size: int) -> Draws:
        return Draws(self.dates[:size], self.dates[size], self.digits[:size])


def load(data_dir: Path, closed: frozenset[str] | None = None) -> Draws:
    dates, digits, _ = load_draws(pd.read_csv(data_dir / "xsmb.csv", dtype={"date": str}))
    return Draws(list(dates), next_draw_date(dates[-1], closed), digits.astype(np.int64))


def rule_count(config: dict = CONFIG) -> dict[str, int]:
    lags = config["lags"]
    options = sum(len(cover) for cover in COVER.values())
    return {"pair": lags * CELLS**2, "single": lags * len(DIGIT_KINDS) * CELLS,
            "sum": lags * len(DIGIT_KINDS) * SUM_WEIGHT.size, "prize": lags * len(PRIZE_ENDS) * 100,
            "fixed": len(WEEKDAY_WEIGHT) * options}


def lag_weight(lag: int, config: dict = CONFIG) -> float:
    return 1 / lag / sum(1 / k for k in range(1, config["lags"] + 1))


@dataclass(frozen=True)
class Timeline:
    spans: list[tuple[int, int]]
    births: np.ndarray
    fair: np.ndarray

    @classmethod
    def of(cls, size: int, marks: tuple[int, ...] = (), config: dict = CONFIG) -> Timeline:
        block, birth = config["block"], config["birth"]
        cuts = sorted({*range(0, size, block), *(m for m in marks if 0 < m < size), size})
        spans = list(zip(cuts, cuts[1:], strict=False))
        if size % block == 0:
            spans.append((size, size))
        opens = np.array([start % block == 0 for start, _ in spans])
        opened = np.cumsum(opens)
        return cls(spans, np.where(opens, birth * (1 - birth) ** (opened - 1), 0.0), (1 - birth) ** opened)

    def at(self, size: int) -> int:
        return next(i for i, (_, stop) in enumerate(self.spans) if stop == size)


def likelihood(kind: str, trials: int) -> np.ndarray:
    hits = np.arange(trials + 1)
    rates = np.array(RATES[kind])[:, None]
    return np.exp(hits * np.log(rates / BASE[kind]) + (trials - hits) * np.log((1 - rates) / (1 - BASE[kind])))


def evolve(hits: np.ndarray, trials: np.ndarray, kind: str, births: np.ndarray, rows: np.ndarray,
           columns: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    grid = len(RATES[kind])
    tables = [likelihood(kind, int(m)) for m in trials]
    mass = np.empty((grid, *hits.shape[1:]))
    curve = np.zeros(len(hits))
    step = max(1, CHUNK // hits.shape[2])
    for first in range(0, hits.shape[1], step):
        part = slice(first, min(first + step, hits.shape[1]))
        state = np.zeros((grid, part.stop - first, hits.shape[2]))
        factor = np.empty_like(state)
        for block in range(len(hits)):
            state += births[block] / grid
            if trials[block]:
                index = hits[block, part].astype(np.intp)
                for table, out in zip(tables[block], factor, strict=True):
                    np.take(table, index, out=out, mode="clip")
                with np.errstate(over="ignore"):
                    state *= factor
            total = float((state @ columns @ rows[part]).sum())
            if not total < CAP:
                np.minimum(state, CAP, out=state)
                total = float((state @ columns @ rows[part]).sum())
            curve[block] += total
        mass[:, part] = state
    return mass, curve


def spread(weight: np.ndarray, kind: str) -> np.ndarray:
    rates, base = np.array(RATES[kind]), BASE[kind]
    inside, outside = rates / (100 * base), (1 - rates) / (100 * (1 - base))
    return ((inside - outside) @ weight) @ COVER[kind] + float((outside @ weight).sum())


def largest(mass: np.ndarray, count: int = PER_FAMILY) -> list[tuple[float, tuple[int, ...]]]:
    flat = mass.ravel()
    if flat.size > count:
        chosen = np.flatnonzero(flat >= np.partition(flat, flat.size - count)[flat.size - count])
    else:
        chosen = np.arange(flat.size)
    chosen = chosen[np.argsort(-flat[chosen], kind="stable")][:count]
    return [(float(flat[i]), tuple(int(x) for x in np.unravel_index(int(i), mass.shape))) for i in chosen]


@dataclass
class Part:
    curve: np.ndarray
    forecast: np.ndarray
    leaders: list[tuple[float, dict]]


def _match(shifted: np.ndarray, target: np.ndarray) -> np.ndarray:
    return (shifted == target[:, None, None]).reshape(len(target), -1).astype(np.float32)


def _pair_part(head: np.ndarray, tail: np.ndarray, line: Timeline, spans: list, trials: np.ndarray, last: np.ndarray,
               lag: int, weight: float) -> Part:
    hits = np.empty((len(spans), CELLS, CELLS), dtype=np.uint8)
    for k, (a, b) in enumerate(spans):
        hits[k] = head[a:b].T @ tail[a:b]
    mass, curve = evolve(hits, trials, "so", line.births, CELL_WEIGHT, CELL_WEIGHT)
    told = np.zeros((CELLS, 10))
    told[np.arange(CELLS), last] = CELL_WEIGHT
    numbers = np.stack([told.T @ layer @ told for layer in mass]).reshape(len(mass), 100)
    total = mass.sum(axis=0) * CELL_WEIGHT[:, None] * CELL_WEIGHT
    leaders = [(weight * m, {"family": "pair", "kind": "so", "lag": lag, "a": i // 11, "shift_a": i % 11,
                             "b": j // 11, "shift_b": j % 11}) for m, (i, j) in largest(total)]
    return Part(weight * curve, weight * spread(numbers, "so"), leaders)


def _single_part(seen: dict[str, np.ndarray], line: Timeline, spans: list, trials: np.ndarray, last: np.ndarray,
                 lag: int, weight: float) -> Part:
    hits = {kind: np.stack([seen[kind][a:b].sum(axis=0) for a, b in spans]) for kind in ("dau", "duoi", "tong")}
    both = np.stack([(seen["dau"][a:b] * seen["duoi"][a:b]).sum(axis=0) for a, b in spans])
    hits["cham"] = hits["dau"] + hits["duoi"] - both
    curve, forecast, leaders = np.zeros(len(spans)), np.zeros(100), []
    unit = np.ones(1) / len(DIGIT_KINDS)
    for kind in DIGIT_KINDS:
        mass, grown = evolve(hits[kind][:, None, :].astype(np.uint8), trials, kind, line.births, unit, CELL_WEIGHT)
        curve += grown
        shares = mass[:, 0] * CELL_WEIGHT * unit
        digits = np.stack([np.bincount(last, weights=row, minlength=10) for row in shares])
        forecast += spread(digits, kind)
        leaders += [(weight * m, {"family": "single", "kind": kind, "lag": lag, "a": i // 11, "shift_a": i % 11})
                    for m, (i,) in largest(shares.sum(axis=0))]
    return Part(weight * curve, weight * forecast, leaders)


def _sum_hits(waves: np.ndarray, target: np.ndarray, rows: np.ndarray | slice) -> np.ndarray:
    x, turned = waves[:, rows], _TURN[-_ORDER[:, None] * target[rows] % 10]
    moments = (np.swapaxes(x * turned[:, :, None], 1, 2) @ x)[:, PAIR_A, PAIR_B]
    parts = np.stack([moments.real, moments.imag], axis=1).reshape(len(_BACK), -1)
    return np.rint((parts.T @ _BACK + x.shape[1]) / 10)


def _sum_part(source: np.ndarray, digits: dict[str, np.ndarray], line: Timeline, spans: list, trials: np.ndarray,
              last: np.ndarray, lag: int, weight: float) -> Part:
    waves = _TURN[_ORDER[:, None, None] * source % 10]
    double = np.flatnonzero(digits["dau"] == digits["duoi"])
    hits = {kind: np.empty((len(spans), 1, SUM_WEIGHT.size), dtype=np.uint8) for kind in DIGIT_KINDS}
    for k, (a, b) in enumerate(spans):
        found = {kind: _sum_hits(waves, digits[kind], slice(a, b)) for kind in ("dau", "duoi", "tong")}
        both = _sum_hits(waves, digits["dau"], double[(double >= a) & (double < b)])
        found["cham"] = found["dau"] + found["duoi"] - both
        for kind, values in found.items():
            hits[kind][k, 0] = values.ravel()
    said = ((last[PAIR_A] + last[PAIR_B])[:, None] + np.arange(10)) % 10
    unit, flat = np.ones(1) / len(DIGIT_KINDS), SUM_WEIGHT.ravel()
    curve, forecast, leaders = np.zeros(len(spans)), np.zeros(100), []
    for kind in DIGIT_KINDS:
        mass, grown = evolve(hits[kind], trials, kind, line.births, unit, flat)
        curve += grown
        shares = mass[:, 0] * flat * unit
        forecast += spread(np.stack([np.bincount(said.ravel(), weights=row, minlength=10) for row in shares]), kind)
        leaders += [(weight * m, {"family": "sum", "kind": kind, "lag": lag, "a": int(PAIR_A[i // 10]),
                                  "b": int(PAIR_B[i // 10]), "plus": i % 10})
                    for m, (i,) in largest(shares.sum(axis=0))]
    return Part(weight * curve, weight * forecast, leaders)


def _prize_part(digits: np.ndarray, number: np.ndarray, line: Timeline, spans: list, trials: np.ndarray, lag: int,
                weight: float) -> Part:
    told = 10 * digits[:, PRIZE_ENDS[:, 0]] + digits[:, PRIZE_ENDS[:, 1]]
    rows = len(PRIZE_ENDS)
    gap = (number[lag:, None] - told[: len(digits) - lag]) % 100 + 100 * np.arange(rows)
    hits = np.stack([np.bincount(gap[a:b].ravel(), minlength=100 * rows).reshape(rows, 100) for a, b in spans])
    mass, curve = evolve(hits.astype(np.uint8), trials, "so", line.births, np.ones(rows) / rows, PRIZE_PLUS)
    shares = mass * PRIZE_PLUS / rows
    said = (told[len(digits) - lag][:, None] + np.arange(100)) % 100
    forecast = spread(np.stack([np.bincount(said.ravel(), weights=row.ravel(), minlength=100) for row in shares]), "so")
    leaders = [(weight * m, {"family": "prize", "kind": "so", "lag": lag, "prize": i % 27, "reverse": i >= 27,
                             "plus": k}) for m, (i, k) in largest(shares.sum(axis=0))]
    return Part(weight * curve, weight * forecast, leaders)


def lag_parts(draws: Draws, lag: int, line: Timeline, config: dict = CONFIG) -> dict[str, Part]:
    size, weight = draws.size, lag_weight(lag, config)
    spans = [(max(a - lag, 0), max(b - lag, 0)) for a, b in line.spans]
    trials = np.array([b - a for a, b in spans])
    source, last = draws.digits[: size - lag], draws.digits[size - lag]
    head, tail = draws.digits[lag:, 3], draws.digits[lag:, 4]
    digits = {"dau": head, "duoi": tail, "tong": (head + tail) % 10}
    shifted = SHIFTS.T[source]
    seen = {kind: _match(shifted, digit) for kind, digit in digits.items()}
    told = SHIFTS.T[last].ravel()
    return {
        "pair": _pair_part(seen["dau"], seen["duoi"], line, spans, trials, told, lag, weight),
        "single": _single_part(seen, line, spans, trials, told, lag, weight),
        "sum": _sum_part(source, digits, line, spans, trials, last, lag, weight),
        "prize": _prize_part(draws.digits, draws.number, line, spans, trials, lag, weight),
    }


def fixed_part(draws: Draws, line: Timeline) -> Part:
    size = draws.size
    curve, forecast, leaders = np.zeros(len(line.spans)), np.zeros(100), []
    for day, day_weight in WEEKDAY_WEIGHT.items():
        plays = np.ones(size + 1, dtype=bool) if day is None else draws.weekday == day
        trials = np.array([plays[a:b].sum() for a, b in line.spans])
        for kind, cover in COVER.items():
            covered = cover[:, draws.number] & plays[:size]
            hits = np.stack([covered[:, a:b].sum(axis=1) for a, b in line.spans])[:, None, :].astype(np.uint8)
            unit = np.full(len(cover), day_weight / len(COVER) / len(cover))
            mass, grown = evolve(hits, trials, kind, line.births, np.ones(1), unit)
            curve += grown
            shares = mass[:, 0] * unit
            forecast += spread(shares, kind) if plays[size] else shares.sum() / 100
            leaders += [(m, {"family": "fixed", "kind": kind, "weekday": day, "value": i})
                        for m, (i,) in largest(shares.sum(axis=0))]
    return Part(curve, forecast, leaders)


@dataclass
class Scan:
    line: Timeline
    evidence: np.ndarray
    share: dict[str, float]
    forecast: np.ndarray
    leaders: list[tuple[float, dict]]


_SHARED: dict = {}


def _share(draws: Draws, line: Timeline, config: dict) -> None:
    _SHARED.update(draws=draws, line=line, config=config)


def _lag_job(lag: int) -> dict[str, Part]:
    return lag_parts(_SHARED["draws"], lag, _SHARED["line"], _SHARED["config"])


def every_lag(draws: Draws, line: Timeline, config: dict, workers: int) -> list[dict[str, Part]]:
    lags = range(1, config["lags"] + 1)
    if workers == 1:
        return [lag_parts(draws, lag, line, config) for lag in lags]
    saved = os.environ.get("OMP_NUM_THREADS")
    os.environ["OMP_NUM_THREADS"] = "1"
    try:
        with ProcessPoolExecutor(workers, multiprocessing.get_context("spawn"), _share, (draws, line, config)) as pool:
            return list(pool.map(_lag_job, lags))
    finally:
        if saved is None:
            del os.environ["OMP_NUM_THREADS"]
        else:
            os.environ["OMP_NUM_THREADS"] = saved


def scan(draws: Draws, marks: tuple[int, ...] = (), config: dict = CONFIG, workers: int | None = None) -> Scan:
    if draws.size <= config["lags"]:
        raise ValueError(f"cần hơn {config['lags']} kỳ để dò, sổ chỉ có {draws.size} kỳ")
    line = Timeline.of(draws.size, marks, config)
    found = every_lag(draws, line, config, workers or min(4, os.cpu_count() or 1))
    parts = {name: [row[name] for row in found] for name in ("pair", "single", "sum", "prize")}
    parts["fixed"] = [fixed_part(draws, line)]
    weight = 1 / len(FAMILIES)
    curves = {name: weight * sum(part.curve for part in parts[name]) for name in FAMILIES}
    evidence = line.fair + sum(curves.values())
    forecast = line.fair[-1] / 100 + weight * sum(part.forecast for name in FAMILIES for part in parts[name])
    leaders = sorted(((weight * m / evidence[-1], rule) for name in FAMILIES for part in parts[name]
                      for m, rule in part.leaders), key=lambda row: -row[0])[:LEADERS]
    return Scan(line, evidence, {name: float(curves[name][-1] / evidence[-1]) for name in FAMILIES},
                forecast / evidence[-1], leaders)


def bets(draws: Draws, rule: dict) -> np.ndarray:
    size = draws.size
    out = np.full(size + 1, -1, dtype=np.int64)
    if rule["family"] == "fixed":
        plays = np.ones(size + 1, dtype=bool) if rule["weekday"] is None else draws.weekday == rule["weekday"]
        out[plays] = rule["value"]
        return out
    lag, source = rule["lag"], draws.digits[: size + 1 - rule["lag"]]
    if rule["family"] == "prize":
        tens, units = PRIZE_ENDS[rule["prize"] + 27 * rule["reverse"]]
        out[lag:] = (10 * source[:, tens] + source[:, units] + rule["plus"]) % 100
    elif rule["family"] == "sum":
        out[lag:] = (source[:, rule["a"]] + source[:, rule["b"]] + rule["plus"]) % 10
    elif rule["family"] == "single":
        out[lag:] = SHIFTS[rule["shift_a"]][source[:, rule["a"]]]
    else:
        out[lag:] = 10 * SHIFTS[rule["shift_a"]][source[:, rule["a"]]] + SHIFTS[rule["shift_b"]][source[:, rule["b"]]]
    return out


@dataclass(frozen=True)
class Track:
    log_mass: float
    since: int
    trials: int
    hits: int
    rate: float
    says: int


def track(draws: Draws, rule: dict, line: Timeline) -> Track:
    said, kind = bets(draws, rule), rule["kind"]
    plays = said[: draws.size] >= 0
    hit = plays & COVER[kind][said[: draws.size], draws.number]
    rates, base = np.array(RATES[kind]), BASE[kind]
    gain = np.log(rates / base)[:, None] * hit + np.log((1 - rates) / (1 - base))[:, None] * (plays & ~hit)
    after = np.concatenate([np.cumsum(gain[:, ::-1], axis=1)[:, ::-1], np.zeros((len(rates), 1))], axis=1)
    starts = [(a, birth) for (a, _), birth in zip(line.spans, line.births, strict=True) if birth > 0]
    grown = np.stack([math.log(birth / len(rates)) + after[:, a] for a, birth in starts], axis=1)
    played = np.array([plays[a:].any() for a, _ in starts])
    rate, start = np.unravel_index(int(np.argmax(np.where(played, np.round(grown, 9), -np.inf))), grown.shape)
    since = starts[start][0]
    return Track(float(np.logaddexp.reduce(grown, axis=None)), since, int(plays[since:].sum()), int(hit[since:].sum()),
                 float(rates[rate]), int(said[draws.size]))


def rule_weight(rule: dict, config: dict = CONFIG) -> float:
    family, weight = rule["family"], 1 / len(FAMILIES)
    if family == "fixed":
        return weight * WEEKDAY_WEIGHT[rule["weekday"]] / len(COVER) / len(COVER[rule["kind"]])
    weight *= lag_weight(rule["lag"], config)
    if family == "prize":
        return weight / len(PRIZE_ENDS) * float(PRIZE_PLUS[rule["plus"]])
    if family == "pair":
        return weight * float(SHIFT_WEIGHT[rule["shift_a"]] * SHIFT_WEIGHT[rule["shift_b"]]) / N_POS**2
    weight /= len(DIGIT_KINDS)
    if family == "single":
        return weight * float(SHIFT_WEIGHT[rule["shift_a"]]) / N_POS
    return weight * (2 - (rule["a"] == rule["b"])) / N_POS**2 * float(PLUS_WEIGHT[rule["plus"]])


_PLACES = positions()


def _place(index: int, shift: int = 0) -> str:
    prize, digit = _PLACES[index]["label"].split(" · ")
    text, change = f"{digit} của {prize}", SHIFT_NAME[shift]
    return f"{change} {text}" if change.startswith("bóng") else f"{text} {change}".strip()


def _ago(lag: int) -> str:
    return "kỳ trước" if lag == 1 else f"cách {lag} kỳ"


def describe(rule: dict) -> str:
    family, kind = rule["family"], KIND_NAME[rule["kind"]]
    if family == "fixed":
        day = "" if rule["weekday"] is None else f" vào {WEEKDAYS[rule['weekday']]}"
        return f"luôn chọn {says(rule, rule['value'])}{day}"
    if family == "pair":
        first, second = _place(rule["a"], rule["shift_a"]), _place(rule["b"], rule["shift_b"])
        return f"ghép {first} với {second}, {_ago(rule['lag'])}"
    if family == "prize":
        column = COLUMNS[rule["prize"]].split("_")
        name = PRIZE_LABEL[column[0]] + (f".{column[1]}" if len(column) > 1 else "")
        return (f"hai số cuối {name}{' đảo lại' if rule['reverse'] else ''}"
                f"{f' cộng {rule['plus']}' if rule['plus'] else ''}, {_ago(rule['lag'])}")
    if family == "single":
        return f"{kind} bằng {_place(rule['a'], rule['shift_a'])}, {_ago(rule['lag'])}"
    plus = f" cộng {rule['plus']}" if rule["plus"] else ""
    return f"{kind} bằng {_place(rule['a'])} cộng {_place(rule['b'])}{plus}, {_ago(rule['lag'])}"


def says(rule: dict, value: int) -> str:
    if value < 0:
        return "không báo"
    return f"{value:02d}" if rule["kind"] == "so" else f"{KIND_NAME[rule['kind']]} {value}"


def code(rule: dict) -> str:
    return ":".join(str(int(value) if isinstance(value, bool) else "moi" if value is None else value)
                    for value in rule.values())


def reach(trials: int, config: dict = CONFIG) -> float | None:
    rule = {"family": "pair", "kind": "so", "lag": 1, "a": 0, "shift_a": 0, "b": 0, "shift_b": 0}
    rates, base = np.array(RATES["so"]), BASE["so"]
    need = math.log(len(rates) / (alpha(config) * config["birth"] * rule_weight(rule, config)))
    up, down = np.log(rates / base), np.log((1 - rates) / (1 - base))
    true = np.arange(base, 1.0, 0.001)[:, None]
    slack = float(ndtri(REACH_POWER)) * np.sqrt(trials * true * (1 - true)) * (up - down)
    seen = np.flatnonzero((trials * (true * up + (1 - true) * down) - slack).max(axis=1) >= need)
    return round(float(true[seen[0], 0]), 3) if len(seen) else None


def alpha(config: dict = CONFIG) -> float:
    return config["alpha"] / 2 ** (VERSION - 1)


def read_journal(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def journal_text(rows: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=JOURNAL_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def study(draws: Draws, stored: list[dict], launched_on: str = LAUNCHED_ON, config: dict = CONFIG,
          workers: int | None = None) -> tuple[dict, dict]:
    size = draws.size
    launch = bisect_right(draws.dates, launched_on)
    kept = [row for row in stored if row["version"] == str(VERSION)]
    seen = bisect_right(draws.dates, kept[-1]["date"]) if kept else 0
    found = scan(draws, (launch, seen), config, workers)
    line, log10 = found.line, np.log10(found.evidence)

    def at(count: int) -> float:
        return float(log10[line.at(count)]) if count else 0.0

    now, fresh = at(size), at(size) - at(launch)
    consistent = not kept or abs(at(seen) - float(kept[-1]["log10_e"])) <= 1e-5
    peak = max([0.0, fresh, *(float(row["log10_new"]) for row in kept)])
    limit = -math.log10(alpha(config))
    order = np.argsort(-np.round(found.forecast, 12), kind="stable")[:TOP]
    counts = rule_count(config)
    leaders = []
    for share, rule in found.leaders:
        run = track(draws, rule, line)
        leaders.append({"code": code(rule), "family": rule["family"], "text": describe(rule), "share": share,
                        "since": draws.dates[run.since], "draws": run.trials, "hits": run.hits,
                        "expected": BASE[rule["kind"]] * run.trials, "base": BASE[rule["kind"]], "rate": run.rate,
                        "says": says(rule, run.says)})
    summary = {
        "version": VERSION, "as_of": draws.dates[-1], "target_date": draws.target_date, "launched_on": launched_on,
        "draws": size, "config": {**config, "rates": {kind: list(rates) for kind, rates in RATES.items()}},
        "rules": sum(counts.values()),
        "families": [{"key": key, "name": name, "rules": counts[key], "share": found.share[key]}
                     for key, name in FAMILIES.items()],
        "state": "co-quy-luat" if peak >= limit and consistent else "dau-hieu" if now >= limit else "chua-co",
        "evidence": {"log10_e": now, "log10_peak": max(0.0, float(log10.max())), "log10_threshold": limit,
                     "any_rule": 1.0 - float(line.fair[-1] / found.evidence[-1]),
                     "any_rule_before": 1.0 - float(line.fair[-1])},
        "prospective": {"draws": size - launch, "log10_e": fresh, "log10_peak": peak, "consistent": consistent},
        "leaders": leaders,
        "next": [{"number": f"{int(v):02d}", "p": float(found.forecast[v])} for v in order],
        "reach": [{"draws": count, "rate": reach(count, config)} for count in (size, *reversed(REACH_DRAWS))],
    }
    row = {"date": draws.dates[-1], "version": str(VERSION), "target_date": draws.target_date,
           "log10_e": f"{now:.6f}", "log10_new": f"{fresh:.6f}", "share": f"{leaders[0]['share']:.6f}",
           "leader": leaders[0]["code"], "top": " ".join(item["number"] for item in summary["next"])}
    return summary, row


def _plain(value: object) -> object:
    if isinstance(value, float):
        return float(f"{value:.6g}")
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def run(data_dir: Path, closed: frozenset[str] | None = None, workers: int | None = None) -> Path:
    journal, out = data_dir / JOURNAL, data_dir / OUT
    stored = read_journal(journal)
    summary, row = study(load(data_dir, closed), stored, workers=workers)
    if row["date"] > max((old["date"] for old in stored), default=""):
        stored.append(row)
    for path in (journal, out):
        path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(journal, journal_text(stored))
    atomic_write_text(out, json.dumps(_plain(summary), ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data")
    args = parser.parse_args(argv)
    data_dir = Path(args.data_dir)
    if not (data_dir / "xsmb.csv").exists():
        print("Chưa có data/xsmb.csv — bỏ qua máy dò quy luật Đặc Biệt.")
        return 0
    print("Wrote:", run(data_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
