from __future__ import annotations

from fractions import Fraction
from functools import cache
from math import comb, prod

import numpy as np
from scipy.stats import hypergeom

PRIZES = ((1, 5), (1, 5), (2, 5), (6, 5), (4, 4), (6, 4), (3, 3), (4, 2))
BALLS = sum(count for count, _ in PRIZES)


@cache
def absent(size: int) -> Fraction:
    return prod((Fraction(comb(10**width - size * 10 ** (width - 2), count), comb(10**width, count))
                 for count, width in PRIZES), start=Fraction(1))


@cache
def seen_law(size: int) -> tuple[float, ...]:
    return tuple(float(comb(size, j) * sum((-1) ** i * comb(j, i) * absent(size - j + i) for i in range(j + 1)))
                 for j in range(min(size, BALLS) + 1))


@cache
def some_repeat(size: int) -> float:
    calm = {0: Fraction(1)}
    for count, width in PRIZES:
        space, block = 10**width, 10 ** (width - 2)
        after: dict[int, Fraction] = {}
        for used, chance in calm.items():
            for new in range(min(count, size - used) + 1):
                ways = comb(size - used, new) * block**new * comb(space - size * block, count - new)
                after[used + new] = after.get(used + new, Fraction(0)) + chance * Fraction(ways, comb(space, count))
        calm = after
    return float(1 - sum(calm.values()))


def nhay_pmf(size: int) -> np.ndarray:
    law = np.ones(1)
    for count, width in PRIZES:
        law = np.convolve(law, hypergeom.pmf(np.arange(count + 1), 10**width, size * 10 ** (width - 2), count))
    return law


def appears(share: np.ndarray) -> np.ndarray:
    left = np.array([1 - drawn / 10**width for count, width in PRIZES for drawn in range(count)])
    return 1 - np.prod(1 - np.asarray(share, dtype=float)[..., None] / left, axis=-1)


def weighted_rates(share: np.ndarray) -> np.ndarray:
    first, second, third = np.ix_(share, share, share)
    i, j, k = np.ogrid[:100, :100, :100]
    gone = first + second + third
    chain = np.where((i != j) & (j != k) & (i != k), first * second * third / ((1 - first) * (1 - first - second)), 0)
    worn = 0.1 * (first + second)[..., 0]
    pair = (first * second)[..., 0] * (1 - 0.1 * np.eye(100)) / (1 - 0.1 * share[:, None])

    def clear(table: np.ndarray) -> np.ndarray:
        if table.ndim == 2:
            return table.sum() - table.sum(1) - table.sum(0) + np.diag(table)
        return table.sum() - table.sum((1, 2)) - table.sum((0, 2)) - table.sum((0, 1))

    absent_rates = (clear(chain) - share * clear(chain / (1 - gone))) * (clear(pair) - share * clear(pair / (1 - worn)))
    typical = ((share**2).sum() - share**2) / (1 - share)
    for count, width in PRIZES:
        if width > 3:
            for drawn in range(count):
                absent_rates = absent_rates * (1 - share / (1 - 10.0 ** (2 - width) * drawn * typical))
    return 1 - absent_rates


ONE = 1 - float(absent(1))
BOTH = float(1 - 2 * absent(1) + absent(2))
EITHER = 1 - float(absent(2))
TWICE = some_repeat(1)
