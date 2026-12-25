from __future__ import annotations

import argparse
import csv
import io
import json
import math
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.polynomial.chebyshev import chebder, chebinterpolate, chebroots, chebval

from core.atomic_io import atomic_write_text
from core.calendar_alignment import next_draw_date
from core.number_reference import BONG_DUONG, all_bo
from core.xsmb_domain import LOTO_BASELINE_RATE, LOTO_DRAWS_PER_DAY, appear_rate
from soi_cau.position_bridges import bridge_numbers, hit_matrix, load_draws, run_lengths
from stats.statistical_corrections import holm

VERSION = 1
OUT = Path("forecast") / "self_study" / "summary.json"
REGISTRY = Path("research") / "hypotheses" / "self_study.json"
JOURNAL = Path("research") / "hypotheses" / "self_study.csv"
JOURNAL_FIELDS = [
    "date", "version", "phase", "draws",
    *(f"{name}_{mode}" for mode in ("de", "loto")
      for name in ("log_lr", "uniform", "settled", "margin", "lead", "new", "hits", "base")),
]
MODES = ("loto", "de")
BALLS = {"loto": LOTO_DRAWS_PER_DAY, "de": 1}
GRID = {"loto": (0.005, 0.01, 0.02, 0.04, 0.08), "de": (0.025, 0.05, 0.1, 0.2, 0.4)}
CONFIG = {
    "learn_from": 365,
    "discover_from": 730,
    "min_live": 100,
    "min_z": 2.5,
    "share": 5e-4,
    "prior_uniform": 0.5,
    "prior_ideas": 0.25,
    "alpha": 0.01,
    "interval": 0.05,
    "large": 0.05,
}
COHORT_EVERY = 365
COHORT_MIN = 180
COHORT_TOP = 20
TOP = 10
RECENT = 365
JOURNAL_BACK = 60
CURVE_STEP = 14
PROMOTE_Z = 2.326
WATCH = 0.05
SPENDING = 2.109742801
TESTED_PARTS = 3
RATE_DEGREE = 12
RATE_DEGREE_LIMIT = 768
RATE_ERROR = 1e-8
WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")

IDEAS = {
    "loto": (
        ("gan", "Khoảng vắng", "số vắng lâu"),
        ("gan_nhip", "Khoảng vắng", "số vắng quá nhịp riêng của nó"),
        ("gan_dinh", "Khoảng vắng", "số vắng gần bằng quãng vắng dài nhất của nó"),
        ("ts7", "Nóng – lạnh", "số về nhiều trong 7 kỳ"),
        ("ts30", "Nóng – lạnh", "số về nhiều trong 30 kỳ"),
        ("ts90", "Nóng – lạnh", "số về nhiều trong 90 kỳ"),
        ("ts365", "Nóng – lạnh", "số về nhiều trong 365 kỳ"),
        ("ts_all", "Nóng – lạnh", "số về nhiều trên toàn sổ"),
        ("roi", "Kỳ trước", "số vừa về kỳ trước (lô rơi)"),
        ("nhay2", "Kỳ trước", "số vừa về từ hai nháy"),
        ("lag2", "Kỳ trước", "số về cách đây 2 kỳ"),
        ("lag3", "Kỳ trước", "số về cách đây 3 kỳ"),
        ("lag7", "Kỳ trước", "số về cách đây 7 kỳ"),
        ("lon", "Quan hệ số", "số lộn của số vừa về"),
        ("bong", "Quan hệ số", "bóng của số vừa về"),
        ("ke_can", "Quan hệ số", "số liền kề số vừa về"),
        ("bo", "Quan hệ số", "số cùng bộ với số vừa về"),
        ("dau_truoc", "Đầu – đuôi kỳ trước", "đầu ra nhiều ở kỳ trước"),
        ("duoi_truoc", "Đầu – đuôi kỳ trước", "đuôi ra nhiều ở kỳ trước"),
        ("tong_truoc", "Đầu – đuôi kỳ trước", "tổng ra nhiều ở kỳ trước"),
        ("cham_truoc", "Đầu – đuôi kỳ trước", "chữ số ra nhiều ở kỳ trước"),
        ("dau30", "Nhịp đầu – đuôi", "đầu về nhiều trong 30 kỳ"),
        ("duoi30", "Nhịp đầu – đuôi", "đuôi về nhiều trong 30 kỳ"),
        ("tong30", "Nhịp đầu – đuôi", "tổng về nhiều trong 30 kỳ"),
        ("dau90", "Nhịp đầu – đuôi", "đầu về nhiều trong 90 kỳ"),
        ("duoi90", "Nhịp đầu – đuôi", "đuôi về nhiều trong 90 kỳ"),
        ("dau365", "Nhịp đầu – đuôi", "đầu về nhiều trong 365 kỳ"),
        ("duoi365", "Nhịp đầu – đuôi", "đuôi về nhiều trong 365 kỳ"),
        ("cham_db", "Đặc Biệt kỳ trước", "số chạm Đặc Biệt kỳ trước"),
        ("cham_bong_db", "Đặc Biệt kỳ trước", "số chạm bóng của Đặc Biệt kỳ trước"),
        ("cham_tong_db", "Đặc Biệt kỳ trước", "số chạm tổng của Đặc Biệt kỳ trước"),
        ("bo_db", "Đặc Biệt kỳ trước", "số cùng bộ với Đặc Biệt kỳ trước"),
        ("cung_thu", "Lịch", "số về nhiều đúng thứ của kỳ tới"),
        ("ngay_thang", "Lịch", "số trùng ngày, tháng của kỳ tới"),
        ("cau", "Cầu vị trí", "số được nhiều cầu vị trí đang chạy chỉ tới"),
    ),
    "de": (
        ("db_gan", "Khoảng vắng", "số lâu chưa về Đặc Biệt"),
        ("db_gan_dau", "Khoảng vắng", "đầu lâu chưa về Đặc Biệt"),
        ("db_gan_duoi", "Khoảng vắng", "đuôi lâu chưa về Đặc Biệt"),
        ("db_gan_tong", "Khoảng vắng", "tổng lâu chưa về Đặc Biệt"),
        ("db_ts30", "Nóng – lạnh", "số về Đặc Biệt trong 30 kỳ"),
        ("db_ts100", "Nóng – lạnh", "số về Đặc Biệt trong 100 kỳ"),
        ("db_ts365", "Nóng – lạnh", "số về Đặc Biệt nhiều trong 365 kỳ"),
        ("db_all", "Nóng – lạnh", "số về Đặc Biệt nhiều trên toàn sổ"),
        ("db_dau30", "Nhịp đầu – đuôi", "đầu về Đặc Biệt nhiều trong 30 kỳ"),
        ("db_duoi30", "Nhịp đầu – đuôi", "đuôi về Đặc Biệt nhiều trong 30 kỳ"),
        ("db_tong30", "Nhịp đầu – đuôi", "tổng về Đặc Biệt nhiều trong 30 kỳ"),
        ("cham_db", "Đặc Biệt kỳ trước", "số chạm Đặc Biệt kỳ trước"),
        ("cham_bong_db", "Đặc Biệt kỳ trước", "số chạm bóng của Đặc Biệt kỳ trước"),
        ("cham_tong_db", "Đặc Biệt kỳ trước", "số chạm tổng của Đặc Biệt kỳ trước"),
        ("bo_db", "Đặc Biệt kỳ trước", "số cùng bộ với Đặc Biệt kỳ trước"),
        ("cung_dau_db", "Đặc Biệt kỳ trước", "số cùng đầu với Đặc Biệt kỳ trước"),
        ("cung_duoi_db", "Đặc Biệt kỳ trước", "số cùng đuôi với Đặc Biệt kỳ trước"),
        ("cung_tong_db", "Đặc Biệt kỳ trước", "số cùng tổng với Đặc Biệt kỳ trước"),
        ("roi", "LOTO", "số vừa về LOTO kỳ trước"),
        ("gan", "LOTO", "số vắng LOTO lâu"),
        ("ts30", "LOTO", "số về LOTO nhiều trong 30 kỳ"),
        ("dau30", "LOTO", "đầu về LOTO nhiều trong 30 kỳ"),
        ("duoi30", "LOTO", "đuôi về LOTO nhiều trong 30 kỳ"),
        ("duoi90", "LOTO", "đuôi về LOTO nhiều trong 90 kỳ"),
        ("db_cung_thu", "Lịch", "số từng về Đặc Biệt đúng thứ của kỳ tới"),
        ("ngay_thang", "Lịch", "số trùng ngày, tháng của kỳ tới"),
        ("cau_db", "Cầu vị trí", "số được cầu vừa trúng Đặc Biệt chỉ tới"),
    ),
}

NUMBERS = np.arange(100)
HEAD, TAIL = NUMBERS // 10, NUMBERS % 10
SUM = (HEAD + TAIL) % 10
REVERSE = TAIL * 10 + HEAD
SHADOW_DIGIT = np.array([BONG_DUONG[d] for d in range(10)])
SHADOW = SHADOW_DIGIT[HEAD] * 10 + SHADOW_DIGIT[TAIL]
_FAMILIES = all_bo()
FAMILY = np.array([next(i for i, members in enumerate(_FAMILIES) if f"{n:02d}" in members) for n in NUMBERS])
FAMILY_SIZE = np.bincount(FAMILY)


@dataclass(frozen=True)
class Draws:
    dates: list[str]
    target_date: str
    digits: np.ndarray
    values: np.ndarray

    @property
    def two(self) -> np.ndarray:
        return self.values % 100


def load(data_dir: Path, closed: frozenset[str] | None = None) -> Draws:
    raw = pd.read_csv(data_dir / "xsmb.csv", dtype={"date": str})
    dates, digits, values = load_draws(raw)
    return Draws(list(dates), next_draw_date(dates[-1], closed), digits, values)


def zscore_rows(x: np.ndarray) -> np.ndarray:
    centred = x - x.mean(axis=1, keepdims=True)
    scale = np.sqrt((centred ** 2).mean(axis=1, keepdims=True))
    alive = scale > 1e-9 * np.maximum(1.0, np.abs(x).max(axis=1, keepdims=True))
    return np.where(alive, centred / np.where(alive, scale, 1.0), 0.0)


def _onehot(values: np.ndarray, width: int) -> np.ndarray:
    out = np.zeros((len(values), width))
    out[np.arange(len(values)), values] = 1.0
    return out


def _pool(hits: np.ndarray, label: np.ndarray, width: int) -> np.ndarray:
    out = np.zeros((len(hits), width))
    for k in range(width):
        out[:, k] = hits[:, label == k].sum(axis=1)
    return out


class Memory:

    def __init__(self, draws: Draws):
        self.draws = draws
        self.size = len(draws.dates)
        calendar = pd.DatetimeIndex([*draws.dates, draws.target_date])
        self.weekday = np.asarray(calendar.day_of_week, dtype=np.int64)
        self.day, self.month = np.asarray(calendar.day), np.asarray(calendar.month)
        two = draws.two
        self.special = two[:, 0]
        self.hits = np.zeros((self.size, 100))
        np.add.at(self.hits, (np.arange(self.size)[:, None], two), 1.0)
        self.present = (self.hits > 0).astype(float)
        self.db = _onehot(self.special, 100)
        self._z: dict[str, np.ndarray] = {}

    def outcome(self, mode: str) -> np.ndarray:
        return self.hits if mode == "loto" else self.db

    def _prefix(self, x: np.ndarray) -> np.ndarray:
        return np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, axis=0)])

    def window(self, x: np.ndarray, width: int) -> np.ndarray:
        cum = self._prefix(x)
        t = np.arange(self.size + 1)
        return cum[t] - cum[np.maximum(t - width, 0)]

    def lagged(self, x: np.ndarray, lag: int = 1) -> np.ndarray:
        out = np.zeros((self.size + 1, x.shape[1]))
        out[lag:] = x[: self.size + 1 - lag]
        return out

    def gap(self, x: np.ndarray) -> np.ndarray:
        rows = np.arange(self.size)[:, None]
        last = np.maximum.accumulate(np.where(x > 0, rows, -1), axis=0)
        last = np.vstack([np.full((1, x.shape[1]), -1), last])
        t = np.arange(self.size + 1)[:, None]
        return np.where(last >= 0, t - 1 - last, t).astype(float)

    def same_weekday(self, x: np.ndarray, width: int = 52) -> np.ndarray:
        out = np.zeros((self.size + 1, x.shape[1]))
        for w in range(7):
            rows = np.flatnonzero(self.weekday[: self.size] == w)
            cum = self._prefix(x[rows])
            targets = np.flatnonzero(self.weekday == w)
            seen = np.searchsorted(rows, targets)
            out[targets] = cum[seen] - cum[np.maximum(seen - width, 0)]
        return out

    def _touch(self, *digits: np.ndarray) -> np.ndarray:
        out = np.zeros((self.size + 1, 100), dtype=bool)
        for digit in digits:
            out[1:] |= (HEAD[None] == digit[:, None]) | (TAIL[None] == digit[:, None])
        return out.astype(float)

    def _same(self, label: np.ndarray) -> np.ndarray:
        out = np.zeros((self.size + 1, 100))
        out[1:] = label[self.special][:, None] == label[None]
        return out

    def _record(self) -> np.ndarray:
        gap = self.gap(self.present)
        return gap / np.maximum(np.maximum.accumulate(gap, axis=0), 1.0)

    def _calendar_numbers(self) -> np.ndarray:
        out = np.zeros((self.size + 1, 100))
        rows = np.arange(self.size + 1)
        for value in (self.day, self.month):
            out[rows, value] = 1.0
            out[rows, REVERSE[value]] = 1.0
        return out

    def _votes(self, *, db: bool, streak: int) -> np.ndarray:
        out = np.zeros((self.size + 1, 100))
        if self.size < 2:
            return out
        digits = self.draws.digits
        hits, pa, pb = hit_matrix(digits, self.draws.values, nhay=1, db=db, lon=True)
        runs = run_lengths(hits)
        n1, n2 = bridge_numbers(digits, pa, pb)
        for t in range(2, self.size + 1):
            alive = runs[t - 2] >= streak
            first, second = n1[t - 1][alive], n2[t - 1][alive]
            out[t] = np.bincount(first, minlength=100) + np.bincount(second[second != first], minlength=100)
        return out

    def raw(self, key: str) -> np.ndarray:
        a, b = self.special // 10, self.special % 10
        previous = self.lagged(self.present)
        makers = {
            "gan": lambda: np.log1p(self.gap(self.present)),
            "gan_nhip": lambda: self.gap(self.present) * self._prefix(self.present)
            / np.maximum(np.arange(self.size + 1)[:, None], 1),
            "gan_dinh": self._record,
            "ts7": lambda: self.window(self.hits, 7),
            "ts30": lambda: self.window(self.hits, 30),
            "ts90": lambda: self.window(self.hits, 90),
            "ts365": lambda: self.window(self.hits, 365),
            "ts_all": lambda: self._prefix(self.hits),
            "roi": lambda: previous,
            "nhay2": lambda: self.lagged((self.hits >= 2).astype(float)),
            "lag2": lambda: self.lagged(self.present, 2),
            "lag3": lambda: self.lagged(self.present, 3),
            "lag7": lambda: self.lagged(self.present, 7),
            "lon": lambda: previous[:, REVERSE] * (HEAD != TAIL),
            "bong": lambda: previous[:, SHADOW],
            "ke_can": lambda: previous[:, (NUMBERS + 1) % 100] + previous[:, (NUMBERS - 1) % 100],
            "bo": lambda: (self.lagged(_pool(self.present, FAMILY, len(_FAMILIES)))[:, FAMILY] - previous)
            / (FAMILY_SIZE[FAMILY] - 1),
            "dau_truoc": lambda: self.lagged(_pool(self.hits, HEAD, 10))[:, HEAD],
            "duoi_truoc": lambda: self.lagged(_pool(self.hits, TAIL, 10))[:, TAIL],
            "tong_truoc": lambda: self.lagged(_pool(self.hits, SUM, 10))[:, SUM],
            "cham_truoc": lambda: self._digit_counts()[:, HEAD] + self._digit_counts()[:, TAIL],
            "dau30": lambda: self.window(_pool(self.hits, HEAD, 10), 30)[:, HEAD],
            "duoi30": lambda: self.window(_pool(self.hits, TAIL, 10), 30)[:, TAIL],
            "tong30": lambda: self.window(_pool(self.hits, SUM, 10), 30)[:, SUM],
            "dau90": lambda: self.window(_pool(self.hits, HEAD, 10), 90)[:, HEAD],
            "duoi90": lambda: self.window(_pool(self.hits, TAIL, 10), 90)[:, TAIL],
            "dau365": lambda: self.window(_pool(self.hits, HEAD, 10), 365)[:, HEAD],
            "duoi365": lambda: self.window(_pool(self.hits, TAIL, 10), 365)[:, TAIL],
            "cham_db": lambda: self._touch(a, b),
            "cham_bong_db": lambda: self._touch(SHADOW_DIGIT[a], SHADOW_DIGIT[b]),
            "cham_tong_db": lambda: self._touch((a + b) % 10),
            "bo_db": lambda: self._same(FAMILY),
            "cung_dau_db": lambda: self._same(HEAD),
            "cung_duoi_db": lambda: self._same(TAIL),
            "cung_tong_db": lambda: self._same(SUM),
            "cung_thu": lambda: self.same_weekday(self.hits),
            "ngay_thang": self._calendar_numbers,
            "cau": lambda: self._votes(db=False, streak=3),
            "db_gan": lambda: np.log1p(self.gap(self.db)),
            "db_gan_dau": lambda: np.log1p(self.gap(_pool(self.db, HEAD, 10)))[:, HEAD],
            "db_gan_duoi": lambda: np.log1p(self.gap(_pool(self.db, TAIL, 10)))[:, TAIL],
            "db_gan_tong": lambda: np.log1p(self.gap(_pool(self.db, SUM, 10)))[:, SUM],
            "db_ts30": lambda: self.window(self.db, 30),
            "db_ts100": lambda: self.window(self.db, 100),
            "db_ts365": lambda: self.window(self.db, 365),
            "db_all": lambda: self._prefix(self.db),
            "db_dau30": lambda: self.window(_pool(self.db, HEAD, 10), 30)[:, HEAD],
            "db_duoi30": lambda: self.window(_pool(self.db, TAIL, 10), 30)[:, TAIL],
            "db_tong30": lambda: self.window(_pool(self.db, SUM, 10), 30)[:, SUM],
            "db_cung_thu": lambda: self.same_weekday(self.db),
            "cau_db": lambda: self._votes(db=True, streak=1),
        }
        return makers[key]()

    def _digit_counts(self) -> np.ndarray:
        return self.lagged(_pool(self.hits, HEAD, 10) + _pool(self.hits, TAIL, 10))

    def z(self, key: str) -> np.ndarray:
        if key not in self._z:
            self._z[key] = zscore_rows(self.raw(key))
        return self._z[key]


def group_of(mode: str, key: str) -> str:
    return next(group for name, group, _ in IDEAS[mode] if name == key)


def subject_of(mode: str, key: str) -> str:
    return next(subject for name, _, subject in IDEAS[mode] if name == key)


def candidates(mode: str) -> list[str]:
    ideas = IDEAS[mode]
    out = [f"{a}*{b}" for i, (a, ga, _) in enumerate(ideas) for b, gb, _ in ideas[i + 1:] if ga != gb]
    return out + [f"{key}@{w}" for key, _, _ in ideas for w in range(7)]


def hypothesis_z(memory: Memory, ident: str) -> np.ndarray:
    if "*" in ident:
        a, b = ident.split("*")
        return zscore_rows(memory.z(a) * memory.z(b))
    if "@" in ident:
        key, w = ident.split("@")
        return memory.z(key) * (memory.weekday == int(w))[:, None]
    return memory.z(ident)


def describe(mode: str, ident: str) -> str:
    if "*" in ident:
        a, b = ident.split("*")
        return f"«{subject_of(mode, a)}» gặp «{subject_of(mode, b)}»"
    if "@" in ident:
        key, w = ident.split("@")
        return f"«{subject_of(mode, key)}» riêng {WEEKDAYS[int(w)]}"
    return f"«{subject_of(mode, ident)}»"


def signed_grid(mode: str) -> np.ndarray:
    grid = np.asarray(GRID[mode])
    return np.concatenate([grid, -grid])


def log_ratios(z: np.ndarray, counts: np.ndarray, balls: int, grid: np.ndarray) -> np.ndarray:
    score = (z * counts).sum(axis=1)
    out = np.empty((len(z), len(grid)))
    for g, theta in enumerate(grid):
        out[:, g] = theta * score - balls * np.log(np.exp(theta * z).mean(axis=1))
    return out


def _logsumexp(x: np.ndarray, axis: int = -1) -> np.ndarray:
    return np.logaddexp.reduce(x, axis=axis)


def evidence_path(ratios: np.ndarray) -> np.ndarray:
    if not len(ratios):
        return np.zeros(0)
    return _logsumexp(np.cumsum(ratios, axis=0) - math.log(ratios.shape[1]), axis=1)


def spending(k: int) -> float:
    return 1.0 / (SPENDING * (k + 1) * math.log(k + 1) ** 2)


def launch_alpha(retired: int, config: dict = CONFIG) -> float:
    return config["alpha"] / 2**retired


def blend_threshold(alpha: float) -> float:
    return len(MODES) * TESTED_PARTS / alpha


def idea_threshold(mode: str, alpha: float) -> float:
    return len(IDEAS[mode]) * blend_threshold(alpha)


def found_threshold(k: int, alpha: float) -> float:
    return blend_threshold(alpha) / spending(k)


@dataclass
class Scores:
    idents: list[str]
    total: np.ndarray
    live: np.ndarray

    def z_at(self, seen: int, balls: int, config: dict = CONFIG) -> np.ndarray:
        if seen <= 0:
            return np.zeros(len(self.idents))
        info = balls * self.live[:, seen - 1]
        ready = self.live[:, seen - 1] >= config["min_live"]
        return np.where(ready, self.total[:, seen - 1] / np.sqrt(np.maximum(info, 1.0)), 0.0)

    def between(self, rows: np.ndarray, start: int, stop: int, balls: int) -> tuple[np.ndarray, np.ndarray]:
        before = self.total[rows, start - 1] if start else 0.0
        seen = self.live[rows, start - 1] if start else 0.0
        return self.total[rows, stop - 1] - before, balls * (self.live[rows, stop - 1] - seen)


def candidate_scores(memory: Memory, mode: str, config: dict = CONFIG) -> Scores:
    counts = memory.outcome(mode)
    idents = candidates(mode)
    total = np.zeros((len(idents), memory.size))
    live = np.zeros((len(idents), memory.size))
    for i, ident in enumerate(idents):
        z = hypothesis_z(memory, ident)[: memory.size]
        total[i] = (z * counts).sum(axis=1)
        live[i] = z.any(axis=1)
    total[:, : config["learn_from"]] = 0.0
    live[:, : config["learn_from"]] = 0.0
    return Scores(idents, np.cumsum(total, axis=1), np.cumsum(live, axis=1))


def discover(memory: Memory, mode: str, scores: Scores, stored: list[dict], through: str | None,
             config: dict = CONFIG) -> list[dict]:
    dates = memory.draws.dates
    found = [dict(row) for row in stored]
    taken = np.isin(scores.idents, [row["id"] for row in found])
    for seen in range(config["discover_from"], memory.size + 1):
        day = dates[seen - 1]
        if through is not None and day <= through:
            continue
        z = np.where(taken, 0.0, np.round(scores.z_at(seen, BALLS[mode], config), 9))
        best = int(np.argmax(np.abs(z)))
        if abs(z[best]) < config["min_z"]:
            continue
        effect, info = scores.between(np.array([best]), 0, seen, BALLS[mode])
        found.append({"id": scores.idents[best], "order": len(found) + 1, "registered_at": day,
                      "z": round(float(z[best]), 6), "effect": round(float(effect[0] / info[0]), 9)})
        taken[best] = True
    return found


@dataclass
class Learned:
    log_lr: np.ndarray
    uniform: np.ndarray
    kept: dict[int, np.ndarray]


def learn(ratios: list[np.ndarray], start: list[int], ideas: int, size: int, *, config: dict = CONFIG,
          keep_from: int | None = None) -> Learned:
    grid = ratios[0].shape[1]
    count = 1 + len(ratios) * grid
    prior = np.zeros(count)
    prior[1: 1 + ideas * grid] = config["prior_ideas"] / (ideas * grid)
    prior[0] = 1.0 - prior[1:].sum()
    reserve = 1.0 - config["prior_uniform"] - config["prior_ideas"]
    joins: dict[int, list[int]] = {}
    for h in range(ideas, len(ratios)):
        joins.setdefault(start[h], []).append(h)
    weight = prior.copy()
    log_lr = np.zeros(size)
    uniform = np.ones(size + 1)
    kept: dict[int, np.ndarray] = {}
    share = config["share"]
    every = np.concatenate([np.zeros((size, 1)), *ratios], axis=1)
    keep_from = size if keep_from is None else keep_from
    for t in range(config["learn_from"], size):
        for h in joins.get(t, []):
            mass = reserve * spending(h - ideas + 1)
            moved = weight[0] * mass / prior[0]
            columns = slice(1 + h * grid, 1 + (h + 1) * grid)
            weight[columns] = moved / grid
            weight[0] -= moved
            prior[columns] = mass / grid
            prior[0] -= mass
        uniform[t] = weight[0]
        if t >= keep_from:
            kept[t] = weight.copy()
        lifted = weight * np.exp(every[t])
        total = lifted.sum()
        log_lr[t] = math.log(total)
        weight = (1.0 - share) * lifted / total + share * prior
    for h in joins.get(size, []):
        mass = reserve * spending(h - ideas + 1)
        moved = weight[0] * mass / prior[0]
        weight[1 + h * grid: 1 + (h + 1) * grid] = moved / grid
        weight[0] -= moved
        prior[0] -= mass
    uniform[size] = weight[0]
    kept[size] = weight.copy()
    return Learned(log_lr, uniform, kept)


def fixed_share_bound(draws: int, config: dict = CONFIG) -> float:
    return -math.log(config["prior_uniform"]) - draws * math.log1p(-config["share"])


def seen_rate(share: np.ndarray | float, balls: int) -> np.ndarray | float:
    return share if balls == 1 else appear_rate(share)


def predictive(rows: np.ndarray, weight: np.ndarray, grid: np.ndarray, balls: int) -> np.ndarray:
    tilt = np.exp(grid[None, :, None] * rows[:, None, :])
    q = tilt / tilt.sum(axis=2, keepdims=True)
    w = weight[1:].reshape(len(rows), len(grid))
    return weight[0] * seen_rate(0.01, balls) + np.einsum("hg,hgn->n", w, seen_rate(q, balls))


def contributions(rows: np.ndarray, weight: np.ndarray, grid: np.ndarray, balls: int) -> np.ndarray:
    tilt = np.exp(grid[None, :, None] * rows[:, None, :])
    q = tilt / tilt.sum(axis=2, keepdims=True)
    gain = seen_rate(q, balls) - seen_rate(0.01, balls)
    return np.einsum("hg,hgn->hn", weight[1:].reshape(len(rows), len(grid)), gain)


def draw_rates(mode: str, ranked: np.ndarray, theta: float) -> np.ndarray:
    tilt = np.exp(theta * ranked)
    q = tilt[:, -TOP:] / tilt.sum(axis=1, keepdims=True)
    return q.sum(axis=1) if mode == "de" else appear_rate(q).mean(axis=1)


def rate_range(curve: np.ndarray, low: float, high: float) -> tuple[float, float]:
    turning = chebroots(chebder(curve)).real
    rates = chebval(np.concatenate([[low, high], np.clip(turning, low, high)]), curve)
    return float(rates.min()), float(rates.max())


def mean_rates(mode: str, ranked: np.ndarray, live: np.ndarray, pick: np.ndarray,
               effect: np.ndarray, low: np.ndarray, high: np.ndarray) -> np.ndarray:
    known = np.isfinite(low) & np.isfinite(high)
    ends = np.where(known, np.stack([low, high, effect]), 0.0)
    span = float(np.abs(ends).max()) or 1.0
    seen = np.cumsum(live)[pick]
    drawn = np.maximum(seen, 1.0)

    def at(nodes: np.ndarray) -> np.ndarray:
        return np.stack([np.cumsum(live * draw_rates(mode, ranked, span * node))[pick] for node in nodes]) / drawn

    degree = RATE_DEGREE
    curves = chebinterpolate(at, degree)
    while np.abs(curves[-3:]).max() > RATE_ERROR and degree < RATE_DEGREE_LIMIT:
        degree *= 2
        curves = chebinterpolate(at, degree)
    return np.array([(chebval(best, curve), *rate_range(curve, start, stop)) if sure else (base_rate(mode), 0.0, 1.0)
                     for sure, curve, start, stop, best in zip(known, curves.T, *(ends / span), strict=True)]).T


def base_rate(mode: str, top: int = TOP) -> float:
    return top / 100 if mode == "de" else LOTO_BASELINE_RATE


@dataclass
class Path95:
    mode: str
    effect: np.ndarray
    low: np.ndarray
    high: np.ndarray
    rate: np.ndarray
    rate_low: np.ndarray
    rate_high: np.ndarray

    def margin(self) -> np.ndarray:
        return (self.rate_high - self.rate_low) / (2 * base_rate(self.mode))

    def reach(self) -> np.ndarray:
        return np.maximum(self.rate_high, 2 * base_rate(self.mode) - self.rate_low) / base_rate(self.mode) - 1.0


def interval_path(mode: str, z: np.ndarray, counts: np.ndarray, ratios: np.ndarray, marks: np.ndarray,
                  config: dict = CONFIG) -> Path95:
    first, balls = config["learn_from"], BALLS[mode]
    rows = z[first: len(counts)]
    live = rows.any(axis=1).astype(float)
    square = rows * rows
    cube = square * rows
    parts = np.stack([(rows * counts[first:]).sum(axis=1), balls * live, balls * cube.mean(axis=1),
                      balls * ((square * square).mean(axis=1) - 3.0 * live)])
    pick = np.asarray(marks, dtype=np.int64) - 1 - first
    score, info, third, fourth = np.cumsum(parts, axis=1)[:, pick]
    mix = evidence_path(ratios[first: len(counts)])[pick]
    room = math.log(1.0 / config["interval"])
    size = np.maximum(info, 1.0)
    spread = np.sqrt(np.maximum(score ** 2 - 2 * size * (mix - room), 0.0))
    ends = []
    for side in (-1.0, 1.0):
        theta = (score + side * spread) / size
        for _ in range(8):
            value = mix - room - (theta * score - size * theta ** 2 / 2 - third * theta ** 3 / 6 - fourth * theta ** 4 / 24)
            slope = size * theta + third * theta ** 2 / 2 + fourth * theta ** 3 / 6 - score
            theta = theta - np.where(slope != 0, value / np.where(slope != 0, slope, 1.0), 0.0)
        ends.append(np.where(info > 0, theta, side * math.inf))
    thetas = np.stack([score / size, *ends])
    return Path95(mode, *thetas, *mean_rates(mode, np.sort(rows, axis=1, kind="stable"), live, pick, *thetas))


def _paired(values: np.ndarray) -> dict:
    n = len(values)
    if n < 2:
        return {"draws": n, "total": float(values.sum()), "z": 0.0}
    sd = float(values.std(ddof=1))
    return {"draws": n, "total": float(values.sum()), "z": float(values.mean() / (sd / math.sqrt(n))) if sd > 0 else 0.0}


def _evidence(path: np.ndarray, threshold: float) -> dict:
    return {"draws": len(path), "log10_e": float(path[-1]) / math.log(10) if len(path) else 0.0,
            "log10_peak": max(0.0, float(path.max()) / math.log(10)) if len(path) else 0.0,
            "log10_threshold": math.log10(threshold)}


def study_ideas(memory: Memory, mode: str, ratios: list[np.ndarray], paths: list[Path95], launched: str, alpha: float,
                config: dict = CONFIG) -> list[dict]:
    counts, balls, first = memory.outcome(mode), BALLS[mode], config["learn_from"]
    fresh = np.array([day > launched for day in memory.draws.dates])
    out = []
    for h, (key, group, subject) in enumerate(IDEAS[mode]):
        z = memory.z(key)[first: memory.size]
        info = balls * int(z.any(axis=1).sum())
        path = paths[h]
        effect, low, high, rate, rate_low, rate_high = (
            float(x[-1]) for x in (path.effect, path.low, path.high, path.rate, path.rate_low, path.rate_high))
        reach = float(path.reach()[-1])
        out.append({
            "key": key, "group": group, "subject": subject, "effect": effect, "low": low, "high": high,
            "z": float((z * counts[first:]).sum()) / math.sqrt(info) if info else 0.0,
            "rate": rate, "rate_low": rate_low, "rate_high": rate_high, "reach": reach,
            "log10_e": float(evidence_path(ratios[h][first:])[-1]) / math.log(10),
            "settled": reach < config["large"],
            "prospective": _evidence(evidence_path(ratios[h][fresh]), idea_threshold(mode, alpha)),
        })
    for row, adjusted in zip(out, holm([_normal_two_sided(row["z"]) for row in out]), strict=True):
        row["status"] = idea_status(row, adjusted < WATCH)
    return out


def _normal_two_sided(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2.0))


def idea_status(row: dict, flagged: bool) -> str:
    if row["prospective"]["log10_peak"] >= row["prospective"]["log10_threshold"]:
        return "co-bang-chung"
    if flagged:
        return "theo-doi"
    return "loai" if row["settled"] else "chua-du"


def study_found(memory: Memory, mode: str, found: list[dict], ratios: list[np.ndarray], scores: Scores, launched: str,
                alpha: float) -> list[dict]:
    dates, size, balls = memory.draws.dates, memory.size, BALLS[mode]
    place = {ident: i for i, ident in enumerate(scores.idents)}
    out = []
    for h, row in enumerate(found):
        start = bisect_right(dates, row["registered_at"])
        fresh = np.array([day > max(launched, row["registered_at"]) for day in dates])
        score, info = (float(x[0]) for x in scores.between(np.array([place[row["id"]]]), start, size, balls)) \
            if start < size else (0.0, 0.0)
        side = 1.0 if row["effect"] >= 0 else -1.0
        item = {**row, "text": describe(mode, row["id"]), "draws_after": size - start,
                "z_after": side * score / math.sqrt(info) if info else 0.0,
                "effect_after": score / info if info else 0.0,
                "prospective": _evidence(evidence_path(ratios[h][fresh]), found_threshold(row["order"], alpha))}
        out.append({**item, "status": found_status(item, info)})
    return out


def found_status(item: dict, info: float) -> str:
    if item["prospective"]["log10_peak"] >= item["prospective"]["log10_threshold"]:
        return "co-bang-chung"
    if not info:
        return "dang-kiem"
    half = 1.96 / math.sqrt(info)
    if abs(item["effect"] - item["effect_after"]) > half and item["z_after"] < 1.96:
        return "khong-giu"
    if item["z_after"] >= 1.96:
        return "con-dau-hieu"
    return "dang-kiem"


def experience(memory: Memory, mode: str, scores: Scores, config: dict = CONFIG) -> dict:
    balls = BALLS[mode]
    dates = memory.draws.dates
    cohorts, products, squares = [], 0.0, 0.0
    for seen in range(config["discover_from"], memory.size - COHORT_MIN + 1, COHORT_EVERY):
        z = np.round(scores.z_at(seen, balls, config), 9)
        top = np.argsort(-np.abs(z), kind="stable")[:COHORT_TOP]
        top = top[np.abs(z[top]) > 0]
        if not len(top):
            continue
        stop = min(seen + COHORT_EVERY, memory.size)
        inside, info = scores.between(top, 0, seen, balls)
        later, info_later = scores.between(top, seen, stop, balls)
        usable = info_later > 0
        top, inside, info = top[usable], inside[usable], info[usable]
        later, info_later = later[usable], info_later[usable]
        effect, effect_later = inside / info, later / info_later
        sign = np.sign(effect)
        z_later = sign * later / np.sqrt(info_later)
        products += float((info_later * effect * effect_later).sum())
        squares += float((info_later * effect ** 2).sum())
        cohorts.append({"from": dates[seen - 1], "to": dates[stop - 1], "count": len(top),
                        "z_before": float(np.abs(z[top]).mean()), "z_after": float(z_later.mean()),
                        "same_side": int((z_later > 0).sum()),
                        "effect_before": float(np.abs(effect).mean()),
                        "effect_after": float((sign * effect_later).mean())})
    after = np.array([row["z_after"] for row in cohorts])
    error = float(after.std(ddof=1) / math.sqrt(len(after))) if len(after) > 1 else 0.0
    return {"cohorts": cohorts, "kept": products / squares if squares else 0.0,
            "mean_after": float(after.mean()) if len(after) else 0.0, "error_after": error,
            "candidates": len(scores.idents)}


def recent_top(memory: Memory, mode: str, stack: np.ndarray, learned: Learned, start: int) -> dict[int, tuple[int, float]]:
    grid, balls = signed_grid(mode), BALLS[mode]
    out = {}
    for t in range(start, memory.size):
        p = predictive(stack[:, t], learned.kept[t], grid, balls)
        chosen = np.argsort(-np.round(p, 12), kind="stable")[:TOP]
        if mode == "loto":
            out[t] = int(memory.present[t, chosen].sum()), TOP * float(memory.present[t].sum()) / 100
        else:
            out[t] = int(memory.special[t] in chosen), TOP / 100
    return out


@dataclass
class Study:
    summary: dict
    found: list[dict]
    idents: list[str]
    learned: Learned
    tops: dict[int, tuple[int, float]]
    knowledge: dict[int, tuple[int, float]]


def study(memory: Memory, mode: str, registry: dict, config: dict = CONFIG) -> Study:
    counts, balls, grid = memory.outcome(mode), BALLS[mode], signed_grid(mode)
    dates, size, first = memory.draws.dates, memory.size, config["learn_from"]
    if size <= first + 1:
        raise ValueError(f"cần hơn {first + 1} kỳ để học, sổ chỉ có {size} kỳ")
    launched, alpha = registry["launched_on"], registry["alpha"]
    scores = candidate_scores(memory, mode, config)
    found = discover(memory, mode, scores, registry["found"][mode], registry["through"], config)
    keys = [key for key, _, _ in IDEAS[mode]]
    idents = keys + [row["id"] for row in found]
    stack = np.stack([hypothesis_z(memory, ident) for ident in idents])
    ratios = [log_ratios(z[:size], counts, balls, grid) for z in stack]
    starts = [0] * len(keys) + [bisect_right(dates, row["registered_at"]) for row in found]
    recent_from = max(first, size - RECENT)
    learned = learn(ratios, starts, len(keys), size, config=config, keep_from=recent_from)
    tops = recent_top(memory, mode, stack, learned, recent_from)
    weight = learned.kept[size]
    shares = weight[1:].reshape(len(idents), len(grid)).sum(axis=1)
    lead = np.argsort(-np.round(shares, 12), kind="stable")[:5]
    p = predictive(stack[:, size], weight, grid, balls)
    parts = contributions(stack[:, size], weight, grid, balls)
    order = np.argsort(-np.round(p, 12), kind="stable")[:TOP]
    fresh = np.array([day > launched for day in dates])
    walk = _paired(learned.log_lr[first:])
    prospective = _evidence(np.cumsum(learned.log_lr[fresh]), blend_threshold(alpha))
    gain = np.cumsum(learned.log_lr)
    curve = sorted({*range(config["discover_from"], size + 1, CURVE_STEP), size})
    marks = np.array(sorted({*curve, *range(max(first, size - JOURNAL_BACK) + 1, size + 1)}))
    paths = [interval_path(mode, z, counts, ratios[h], marks, config) for h, z in enumerate(stack[: len(keys)])]
    settled = np.sum([path.reach() < config["large"] for path in paths], axis=0)
    margin = np.median([path.margin() for path in paths], axis=0)
    knowledge = {int(t): (int(settled[i]), float(margin[i])) for i, t in enumerate(marks)}
    deviation = np.array([hits - expected for hits, expected in tops.values()])
    spread = float(np.sqrt((deviation ** 2).sum()))
    summary = {
        "draws": size, "observations": balls * size,
        "base": base_rate(mode), "base_one": base_rate(mode, 1),
        "ideas": study_ideas(memory, mode, ratios[: len(keys)], paths, launched, alpha, config),
        "found": study_found(memory, mode, found, ratios[len(keys):], scores, launched, alpha),
        "experience": experience(memory, mode, scores, config),
        "walk": {**walk, "from": dates[first], "log10_e": walk["total"] / math.log(10),
                 "bound": fixed_share_bound(size - first, config) / math.log(10),
                 "by_year": [{"year": year, **_paired(learned.log_lr[[t for t in range(first, size)
                                                                      if dates[t][:4] == year]])}
                             for year in sorted({day[:4] for day in dates[first:]})]},
        "prospective": {**prospective, "ready": bool(walk["z"] >= PROMOTE_Z
                                                      and prospective["log10_peak"] >= prospective["log10_threshold"])},
        "curve": {"dates": [dates[t - 1] for t in curve], "gain": [round(float(gain[t - 1]), 3) for t in curve],
                  "settled": [knowledge[t][0] for t in curve], "margin": [round(knowledge[t][1], 4) for t in curve],
                  "uniform": [round(float(learned.uniform[t]), 3) for t in curve]},
        "weights": {"uniform": float(weight[0]),
                    "lead": [{"id": idents[i], "text": describe(mode, idents[i]), "weight": float(shares[i])}
                             for i in lead]},
        "recent": {"draws": len(tops), "hits": sum(hits for hits, _ in tops.values()),
                   "expected": sum(expected for _, expected in tops.values()),
                   "z": float(deviation.sum() / spread) if spread > 0 else 0.0},
        "next": [{"number": f"{int(n):02d}", "p": float(p[n]),
                  "reasons": [{"text": describe(mode, idents[i]), "delta": float(parts[i, n])}
                              for i in np.argsort(-np.abs(np.round(parts[:, n], 15)), kind="stable")[:2]]}
                 for n in order],
    }
    return Study(summary, found, idents, learned, tops, knowledge)


def journal_rows(memory: Memory, studies: dict[str, Study], launched: str, config: dict = CONFIG) -> list[dict]:
    dates, size = memory.draws.dates, memory.size
    rows = []
    for t in range(max(config["learn_from"], size - JOURNAL_BACK), size):
        row = {"date": dates[t], "version": str(VERSION), "draws": str(t + 1),
               "phase": "hang-ngay" if dates[t] > launched else "dung-lai"}
        for mode in MODES:
            block = studies[mode]
            after = block.learned.kept[t + 1]
            shares = after[1:].reshape(len(block.idents), -1).sum(axis=1)
            hits, expected = block.tops[t]
            settled, margin = block.knowledge[t + 1]
            row.update({
                f"log_lr_{mode}": f"{block.learned.log_lr[t]:.9f}", f"uniform_{mode}": f"{after[0]:.6f}",
                f"settled_{mode}": str(settled), f"margin_{mode}": f"{margin:.5f}",
                f"lead_{mode}": block.idents[int(np.argmax(np.round(shares, 12)))],
                f"new_{mode}": next((item["id"] for item in block.found if item["registered_at"] == dates[t]), ""),
                f"hits_{mode}": str(hits), f"base_{mode}": f"{expected:.2f}",
            })
        rows.append(row)
    return rows


def read_journal(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def merge_journal(stored: list[dict], rows: list[dict]) -> tuple[list[dict], bool]:
    recorded = {row["date"]: row for row in stored if str(row["version"]) == str(VERSION)}
    consistent = all(
        abs(float(recorded[row["date"]][f"log_lr_{mode}"]) - float(row[f"log_lr_{mode}"])) <= 1e-6
        for row in rows if row["date"] in recorded for mode in MODES
    )
    newest = max((row["date"] for row in stored), default="")
    return [*stored, *(row for row in rows if row["date"] > newest)], consistent


def journal_text(rows: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=JOURNAL_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def definition(config: dict = CONFIG) -> dict:
    return {**config, "grid": {mode: list(GRID[mode]) for mode in MODES},
            "ideas": {mode: [key for key, _, _ in IDEAS[mode]] for mode in MODES}}


def open_registry(stored: dict | None, newest: str, config: dict = CONFIG) -> dict:
    current = definition(config)
    if stored and stored.get("version") == VERSION and stored.get("config") == current:
        return stored
    retired = []
    if stored:
        retired = [*stored.get("retired", []), {key: value for key, value in stored.items() if key != "retired"}]
    return {"version": VERSION, "config": current, "alpha": launch_alpha(len(retired), config), "launched_on": newest,
            "through": None, "found": {mode: [] for mode in MODES}, "retired": retired}


def _num(value: float, digits: int) -> str:
    return f"{abs(value):.{digits}f}".replace(".", ",")


def _signed(value: float, digits: int) -> str:
    return ("+" if value >= 0 else "−") + _num(value, digits)


def _count(value: float) -> str:
    return f"{int(round(value)):,}".replace(",", " ")


def e_text(log10: float) -> str:
    if log10 >= 6:
        return f"10^{_num(log10, 1)}"
    value = 10.0**log10
    return _num(value, 1) if value < 100 else _count(value)


def _day(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


MODE_NAME = {"loto": "LOTO", "de": "Đặc Biệt"}


def reading_conclusion(summary: dict) -> str:
    blocks = [(MODE_NAME[mode], summary["modes"][mode]) for mode in ("de", "loto")]
    proven = [f"{name}: {row.get('text') or '«' + row['subject'] + '»'}" for name, block in blocks
              for row in [*block["ideas"], *block["found"]] if row["status"] == "co-bang-chung"]
    settled = {name: (sum(row["settled"] for row in block["ideas"]), len(block["ideas"])) for name, block in blocks}
    limit = f"{_num(100 * summary['config']['large'], 0)}%"
    known = [f"{n}/{total} căn cứ {name} hơn kém chọn bừa không quá {limit}" for name, (n, total) in settled.items() if n]
    unknown = [name for name, (n, _) in settled.items() if not n]
    text = f"Sau {_count(summary['modes']['loto']['draws'])} kỳ, "
    if proven:
        text += f"bộ học có bằng chứng trên kỳ mới cho {len(proven)} căn cứ — " + "; ".join(proven) + "."
    else:
        text += "bộ học chưa có bằng chứng rằng căn cứ nào giúp chọn số tốt hơn chọn bừa."
    if known:
        text += " Điều đã rõ: " + " và ".join(known) + "."
    if unknown:
        text += f" Với {' và '.join(unknown)}, chưa căn cứ nào đủ dữ liệu để kết luận ở mức ấy."
    return text


def reading_today(summary: dict) -> str:
    loto, de = summary["modes"]["loto"], summary["modes"]["de"]
    tried = loto["experience"]["candidates"] + de["experience"]["candidates"]
    ideas = len(loto["ideas"]) + len(de["ideas"])
    new = [f"{MODE_NAME[mode]}: {item['text']}" for mode in ("de", "loto")
           for item in summary["modes"][mode]["found"] if item["registered_at"] == summary["as_of"]]
    text = (f"Kỳ {_day(summary['as_of'])} vào sổ: bộ học nay đã đọc {_count(loto['observations'])} con LOTO và "
            f"{_count(de['observations'])} giải Đặc Biệt. Nó chấm lại {ideas} căn cứ quen thuộc và thử "
            f"{_count(tried)} giả thuyết ghép.")
    if new:
        return text + " Ghi nhận giả thuyết mới để kiểm bằng các kỳ sau — " + "; ".join(new) + "."
    return text + " Hôm nay không giả thuyết ghép nào đủ mạnh để ghi nhận thêm."


def reading_knowledge(summary: dict, mode: str) -> str:
    block = summary["modes"][mode]
    ideas, large = block["ideas"], summary["config"]["large"]
    settled = sum(row["settled"] for row in ideas)
    name, limit = MODE_NAME[mode], f"{_num(100 * large, 0)}%"
    parts = [f"{name}: {settled}/{len(ideas)} căn cứ đã rõ — tỉ lệ về của {TOP} số đứng đầu theo chúng hơn kém chọn bừa "
             f"không quá {limit}." if settled else f"{name}: chưa căn cứ nào rõ ở mức hơn kém {limit}."]
    if settled < len(ideas):
        margin = block["curve"]["margin"][-1]
        years = block["walk"]["draws"] * ((margin / large) ** 2 - 1) / 365
        tail = f"; muốn xuống {limit} cần thêm khoảng {_count(max(1.0, years))} năm kỳ quay" if years > 0 else ""
        parts.append(f"{len(ideas) - settled} căn cứ chưa đủ dữ liệu: sai số còn khoảng ±{_num(100 * margin, 1)}%{tail}.")
    for status, lead in (("co-bang-chung", "Có bằng chứng trên kỳ mới"),
                         ("theo-doi", "Đáng theo dõi vì lệch rõ trên quá khứ, chưa được kỳ mới xác nhận")):
        rows = [f"«{row['subject']}» ({_signed(100 * (row['rate'] - block['base']), 2)} điểm %)"
                for row in ideas if row["status"] == status]
        if rows:
            parts.append(f"{lead}: " + ", ".join(rows) + ".")
    return " ".join(parts)


def reading_found(summary: dict, mode: str) -> str:
    rows = summary["modes"][mode]["found"]
    if not rows:
        return f"{MODE_NAME[mode]}: bộ học chưa tự ghi nhận giả thuyết ghép nào."
    counts = {status: sum(row["status"] == status for row in rows)
              for status in ("khong-giu", "con-dau-hieu", "dang-kiem", "co-bang-chung")}
    tested = sum(row["draws_after"] > 0 for row in rows)
    text = (f"{MODE_NAME[mode]}: bộ học đã tự ghi nhận {len(rows)} giả thuyết ghép. Trên các kỳ sau ngày ghi nhận, "
            f"{counts['khong-giu']} không giữ được hiệu ứng, {counts['dang-kiem']} còn đang kiểm, {counts['con-dau-hieu']} "
            f"còn dấu hiệu (may rủi cũng cho khoảng {_num(tested * 0.025, 1)}).")
    if counts["co-bang-chung"]:
        return text + f" {counts['co-bang-chung']} có bằng chứng trên kỳ mới."
    return text + " Chưa giả thuyết nào có bằng chứng trên kỳ mới."


def reading_experience(summary: dict, mode: str) -> str:
    block = summary["modes"][mode]["experience"]
    cohorts = block["cohorts"]
    if len(cohorts) < 2:
        return f"{MODE_NAME[mode]}: chưa đủ năm để rút kinh nghiệm."
    before = sum(row["z_before"] for row in cohorts) / len(cohorts)
    lasting = block["error_after"] > 0 and block["mean_after"] / block["error_after"] >= 3
    text = (f"{MODE_NAME[mode]}: mỗi năm lấy {cohorts[0]['count']} giả thuyết ghép đẹp nhất trên quá khứ (|z| trung bình "
            f"{_num(before, 1)}) rồi xem năm sau. Sau {len(cohorts)} lần, chúng {'' if lasting else 'chỉ '}còn giữ "
            f"{_num(100 * max(block['kept'], 0.0), 0)}% hiệu ứng, z trung bình {_signed(block['mean_after'], 2)} ± "
            f"{_num(block['error_after'], 2)}.")
    if lasting:
        return text + " Phần còn giữ khác 0 rõ rệt, nên kết quả đẹp trên quá khứ có mang theo một ít thông tin."
    return text + " Phần còn giữ không khác 0 rõ rệt: đẹp trên quá khứ không phải lý do để tin."


def reading_forecast(summary: dict, mode: str) -> str:
    block = summary["modes"][mode]
    walk, prospective, recent = block["walk"], block["prospective"], block["recent"]
    text = (f"{MODE_NAME[mode]}: đi tiến {_count(walk['draws'])} kỳ, dự báo của bộ học {'hơn' if walk['total'] >= 0 else 'kém'} dự "
            f"báo đều {_num(walk['total'], 2)} nat (z = {_signed(walk['z'], 2)}).")
    best = max(walk["by_year"], key=lambda row: row["total"])
    if best["total"] > 1:
        text += f" Phần học được lớn nhất nằm ở năm {best['year']} ({_signed(best['total'], 2)} nat)."
    text += (f" Trong {recent['draws']} kỳ gần nhất, {TOP} số đứng đầu có {recent['hits']} lần về, chọn bừa kỳ vọng "
             f"{_num(recent['expected'], 1)}.")
    if prospective["ready"]:
        return text + " Bộ học đủ điều kiện xét đưa vào tổ hợp."
    return text + (f" Bộ học chạy bóng, chưa vào tổ hợp: cần z đi tiến từ {_num(PROMOTE_Z, 3)} và bằng chứng trên kỳ mới "
                   f"(nay {_count(prospective['draws'])} kỳ, e cao nhất {e_text(prospective['log10_peak'])}, ngưỡng "
                   f"{e_text(prospective['log10_threshold'])}).")


def _plain(value: object) -> object:
    if isinstance(value, float):
        return float(f"{value:.6g}") if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def run(data_dir: Path, closed: frozenset[str] | None = None) -> Path:
    memory = Memory(load(data_dir, closed))
    newest = memory.draws.dates[-1]
    registry_path, journal_path, out = data_dir / REGISTRY, data_dir / JOURNAL, data_dir / OUT
    stored = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else None
    registry = open_registry(stored, newest)
    launched = registry["launched_on"]
    studies = {mode: study(memory, mode, registry) for mode in MODES}
    registry = {**registry, "through": max(newest, registry["through"] or newest),
                "found": {mode: studies[mode].found for mode in MODES}}
    journal, consistent = merge_journal(read_journal(journal_path), journal_rows(memory, studies, launched))
    summary = {
        "version": VERSION, "as_of": newest, "target_date": memory.draws.target_date, "launched_on": launched,
        "alpha": registry["alpha"],
        "config": definition(), "journal_consistent": consistent,
        "modes": {mode: studies[mode].summary for mode in MODES},
    }
    summary["reading"] = {
        "conclusion": reading_conclusion(summary), "today": reading_today(summary),
        **{f"{name}_{mode}": make(summary, mode) for mode in MODES for name, make in (
            ("knowledge", reading_knowledge), ("found", reading_found), ("experience", reading_experience),
            ("forecast", reading_forecast))},
    }
    for path in (registry_path, out):
        path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(registry_path, json.dumps(registry, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    atomic_write_text(journal_path, journal_text(journal))
    atomic_write_text(out, json.dumps(_plain(summary), ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data")
    args = parser.parse_args(argv)
    data_dir = Path(args.data_dir)
    if not (data_dir / "xsmb.csv").exists():
        print("Chưa có data/xsmb.csv — bỏ qua bước tự học hằng ngày.")
        return 0
    print("Wrote:", run(data_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
