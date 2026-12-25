from __future__ import annotations


import math
from collections.abc import Callable
from typing import Final

import numpy as np
import pandas as pd

FIELD_WIDTHS: Final[tuple[tuple[str, int], ...]] = (
    ("special", 5),
    ("prize1", 5),
    ("prize2_1", 5),
    ("prize2_2", 5),
    ("prize3_1", 5),
    ("prize3_2", 5),
    ("prize3_3", 5),
    ("prize3_4", 5),
    ("prize3_5", 5),
    ("prize3_6", 5),
    ("prize4_1", 4),
    ("prize4_2", 4),
    ("prize4_3", 4),
    ("prize4_4", 4),
    ("prize5_1", 4),
    ("prize5_2", 4),
    ("prize5_3", 4),
    ("prize5_4", 4),
    ("prize5_5", 4),
    ("prize5_6", 4),
    ("prize6_1", 3),
    ("prize6_2", 3),
    ("prize6_3", 3),
    ("prize7_1", 2),
    ("prize7_2", 2),
    ("prize7_3", 2),
    ("prize7_4", 2),
)

FIELD_WIDTH_MAP: Final[dict[str, int]] = dict(FIELD_WIDTHS)
PRIZE_FIELDS: Final[tuple[str, ...]] = tuple(name for name, _ in FIELD_WIDTHS)

PRIZE_GROUP_FIELDS: Final[dict[str, tuple[str, ...]]] = {
    group: tuple(name for name in PRIZE_FIELDS if name.split("_")[0] == group)
    for group in dict.fromkeys(name.split("_")[0] for name in PRIZE_FIELDS)
}
PRIZE_GROUP_WIDTHS: Final[dict[str, int]] = {
    group: FIELD_WIDTH_MAP[fields[0]] for group, fields in PRIZE_GROUP_FIELDS.items()
}

LOTO_DRAWS_PER_DAY: Final[int] = len(FIELD_WIDTHS)

TOTAL_DIGITS: Final[int] = sum(width for _, width in FIELD_WIDTHS)

UNIFORM_TWO_DIGIT_RATE: Final[float] = 1.0 / 100.0

ENDINGS_LEFT: Final[np.ndarray] = np.array([
    100.0 - drawn * 10.0 ** (2 - PRIZE_GROUP_WIDTHS[group])
    for group, fields in PRIZE_GROUP_FIELDS.items() for drawn in range(len(fields))
])


def absent_rate(size: int = 1) -> float:
    return float(np.prod(1.0 - size / ENDINGS_LEFT))


LOTO_BASELINE_RATE: Final[float] = 1.0 - absent_rate(1)

DE_BASELINE_RATE: Final[float] = UNIFORM_TWO_DIGIT_RATE

PAIR_COOCCURRENCE_RATE: Final[float] = 1.0 - 2.0 * absent_rate(1) + absent_rate(2)

PAIR_COUNT: Final[int] = 100 * 99 // 2

_CROWDING: Final[tuple[float, ...]] = tuple(
    float(((100.0 / ENDINGS_LEFT - 1.0) ** k).sum() / k) for k in (3, 2, 1)
)


def _crowding(share: np.ndarray) -> np.ndarray:
    odds = share / (1.0 - share)
    crowding = _CROWDING[0] * odds
    for coefficient in _CROWDING[1:]:
        crowding += coefficient
        crowding *= odds
    return crowding


def appear_rate(share: np.ndarray) -> np.ndarray:
    share = np.asarray(share, dtype=float)
    return -np.expm1(LOTO_DRAWS_PER_DAY * np.log1p(-share) - _crowding(share))


def appear_share(rate: np.ndarray) -> np.ndarray:
    absent = np.log1p(-np.asarray(rate, dtype=float))
    share = -np.expm1(absent / LOTO_DRAWS_PER_DAY)
    for _ in range(4):
        share = -np.expm1((absent + _crowding(share)) / LOTO_DRAWS_PER_DAY)
    return share


def present_law(size: int) -> np.ndarray:
    law = np.zeros(min(size, LOTO_DRAWS_PER_DAY) + 1)
    law[0] = 1.0
    waiting = size - np.arange(law.size)
    for left in ENDINGS_LEFT:
        moved = law * waiting / left
        law = law - moved
        law[1:] += moved[:-1]
    return law


def nhay_law(size: int = 1) -> np.ndarray:
    law = np.ones(1)
    for group, fields in PRIZE_GROUP_FIELDS.items():
        space, count = 10 ** PRIZE_GROUP_WIDTHS[group], len(fields)
        own = size * space // 100
        law = np.convolve(law, [math.comb(own, k) * math.comb(space - own, count - k) / math.comb(space, count)
                                for k in range(count + 1)])
    return law


def repeat_rate(size: int = 1) -> float:
    calm = np.zeros(size + 1)
    calm[0] = 1.0
    for group, fields in PRIZE_GROUP_FIELDS.items():
        space = 10 ** PRIZE_GROUP_WIDTHS[group]
        block = space // 100
        state = np.zeros((size + 1, len(fields) + 1))
        state[:, 0] = calm
        seen, here = np.indices(state.shape)
        for drawn in range(len(fields)):
            fresh = state * (size - seen) * block / (space - drawn)
            state = state * (space - drawn - size * block + here) / (space - drawn)
            state[1:, 1:] += fresh[:-1, :-1]
        calm = state.sum(axis=1)
    return float(1.0 - calm.sum())


def _repeats(whole: np.ndarray) -> np.ndarray:
    seen = np.zeros(whole.shape, dtype=bool)
    for cell in range(1, whole.shape[1]):
        seen[:, cell] = (whole[:, :cell] == whole[:, cell:cell + 1]).any(axis=1)
    return seen


def drawn_endings(rng: np.random.Generator, draws: int, pick: Callable[[np.ndarray, int], np.ndarray]) -> np.ndarray:
    out = pick(np.arange(draws), LOTO_DRAWS_PER_DAY)
    start = 0
    for group, fields in PRIZE_GROUP_FIELDS.items():
        fronts, own = 10 ** (PRIZE_GROUP_WIDTHS[group] - 2), slice(start, start + len(fields))
        start = own.stop
        if len(fields) == 1:
            continue
        rows, whole = np.arange(draws), out[:, own] + 100 * rng.integers(0, fronts, size=(draws, len(fields)))
        while rows.size:
            at, cell = np.nonzero(_repeats(whole))
            whole[at, cell] = pick(rows[at], 1)[:, 0] + 100 * rng.integers(0, fronts, size=at.size)
            out[rows[at], own.start + cell] = whole[at, cell] % 100
            again = np.unique(at)
            rows, whole = rows[again], whole[again]
    return out


def fair_endings(rng: np.random.Generator, *shape: int) -> np.ndarray:
    out = drawn_endings(rng, math.prod(shape), lambda rows, count: rng.integers(0, 100, size=(rows.size, count)))
    return out.reshape(*shape, LOTO_DRAWS_PER_DAY)


def pair_chance_maximum(
    n_draws: int,
    *,
    pair_count: int = PAIR_COUNT,
    rate: float = PAIR_COOCCURRENCE_RATE,
) -> tuple[float, tuple[int, int]]:
    if n_draws <= 0:
        return 0.0, (0, 0)

    ceiling = min(n_draws, int(n_draws * rate + 12.0 * math.sqrt(n_draws * rate * (1.0 - rate))) + 20)
    support = np.arange(ceiling + 1)
    steps = np.log((n_draws - support[:-1]) / support[1:]) + math.log(rate / (1.0 - rate))
    pmf = np.exp(n_draws * math.log1p(-rate) + np.append(0.0, np.cumsum(steps)))
    above = np.append(np.cumsum(pmf[:0:-1])[::-1], 0.0)
    log_cdf_max = pair_count * np.log1p(-np.minimum(above, 1.0 - 1e-15))
    low, high = (int(np.searchsorted(log_cdf_max, math.log(level))) for level in (0.05, 0.95))
    return float(-np.expm1(log_cdf_max).sum()), (low, high)


def baseline_rate(mode: str) -> float:
    if mode == "de":
        return DE_BASELINE_RATE
    if mode == "loto":
        return LOTO_BASELINE_RATE
    raise ValueError("mode must be 'loto' or 'de'")


def build_position_labels() -> list[str]:
    return [f"{field}.d{k}" for field, width in FIELD_WIDTHS for k in range(width)]


def raw_digit_matrix(df_raw: pd.DataFrame) -> np.ndarray:
    missing = [name for name in PRIZE_FIELDS if name not in df_raw.columns]
    if missing:
        raise ValueError(f"raw history missing prize columns: {missing[:5]}")

    n = len(df_raw)
    out = np.empty((n, TOTAL_DIGITS), dtype=np.uint8)
    offset = 0
    for field, width in FIELD_WIDTHS:
        values = pd.to_numeric(df_raw[field], errors="raise").to_numpy(dtype=np.int64)
        if np.any(values < 0) or np.any(values >= 10**width):
            bad = int(values[(values < 0) | (values >= 10**width)][0])
            raise ValueError(f"{field}={bad} outside its {width}-digit range")
        for k in range(width):
            power = 10 ** (width - 1 - k)
            out[:, offset + k] = (values // power % 10).astype(np.uint8)
        offset += width
    return out


def position_pairs(n_positions: int) -> tuple[np.ndarray, np.ndarray]:
    i, j = np.triu_indices(int(n_positions), k=1)
    return i.astype(np.int16), j.astype(np.int16)


def reverse_indices() -> np.ndarray:
    numbers = np.arange(100, dtype=np.int16)
    return (10 * (numbers % 10) + numbers // 10).astype(np.int16)
