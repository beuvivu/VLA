from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import draw_law_helpers as law
from core import xsmb_domain as d

ROOT = Path(__file__).resolve().parents[2]


def _tally(endings: np.ndarray) -> np.ndarray:
    counts = np.zeros((len(endings), 100), dtype=np.int16)
    np.add.at(counts, (np.repeat(np.arange(len(endings)), endings.shape[1]), endings.ravel()), 1)
    return counts


def _z(values: np.ndarray, mean: float) -> float:
    return float((values.mean() - mean) / (values.std(ddof=1) / np.sqrt(len(values))))


def test_no_prize_of_the_shipped_ledger_repeats_a_number() -> None:
    frame = pd.read_csv(ROOT / "data" / "xsmb.csv", dtype=str).dropna(subset=list(d.PRIZE_FIELDS))
    repeats = {
        group: sum(len({int(v) for v in row}) < len(row) for row in frame[list(fields)].to_numpy().tolist())
        for group, fields in d.PRIZE_GROUP_FIELDS.items()
    }
    expected_if_independent = len(frame) * (1 - 99 * 98 * 97 / 100**3)
    assert expected_if_independent > 200
    assert set(repeats.values()) == {0}, repeats


def test_the_helper_knows_the_prizes_of_the_domain() -> None:
    ours = tuple((len(fields), d.PRIZE_GROUP_WIDTHS[group]) for group, fields in d.PRIZE_GROUP_FIELDS.items())
    assert ours == law.PRIZES and law.BALLS == d.LOTO_DRAWS_PER_DAY


def test_every_fair_rate_is_the_exact_law_of_a_draw_without_repeats() -> None:
    assert d.LOTO_BASELINE_RATE == pytest.approx(law.ONE, abs=1e-14)
    assert d.PAIR_COOCCURRENCE_RATE == pytest.approx(law.BOTH, abs=1e-14)
    assert (round(law.ONE, 6), round(law.BOTH, 6), round(law.TWICE, 6)) == (0.238171, 0.055121, 0.029355)
    for size in (1, 2, 5, 10, 36, 99, 100):
        assert d.absent_rate(size) == pytest.approx(float(law.absent(size)), abs=1e-14)
        assert d.present_law(size) == pytest.approx(np.array(law.seen_law(size)), abs=1e-14)
        assert d.nhay_law(size) == pytest.approx(law.nhay_pmf(size), abs=1e-14)
        assert d.repeat_rate(size) == pytest.approx(law.some_repeat(size), abs=1e-14)
        assert (d.nhay_law(size) * np.arange(28)).sum() == pytest.approx(27 * size / 100)
    assert d.repeat_rate() == pytest.approx(1 - d.nhay_law()[:2].sum(), abs=1e-14)


def test_the_law_matches_drawing_whole_numbers_out_of_each_prize() -> None:
    rng, trials = random.Random(7), 40_000
    endings = np.array([[n % 100 for count, width in law.PRIZES for n in rng.sample(range(10**width), count)]
                        for _ in range(trials)])
    counts = _tally(endings)
    assert abs(_z((counts > 0).sum(axis=1), 100 * d.LOTO_BASELINE_RATE)) < 4
    assert abs(_z((counts >= 2).sum(axis=1), 100 * d.repeat_rate())) < 4
    together = (counts > 0).sum(axis=1)
    assert abs(_z(together * (together - 1) / 2, d.PAIR_COUNT * d.PAIR_COOCCURRENCE_RATE)) < 4
    assert _z((counts > 0).sum(axis=1), 100 * (1 - 0.99**27)) > 4


def test_simulated_draws_follow_the_law_and_never_repeat_a_number() -> None:
    draws = d.fair_endings(np.random.default_rng(20261225), 200_000)
    assert draws.shape == (200_000, 27) and draws.min() == 0 and draws.max() == 99
    counts = _tally(draws)
    assert abs(_z((counts > 0).sum(axis=1), 100 * d.LOTO_BASELINE_RATE)) < 4
    assert abs(_z((counts >= 2).sum(axis=1), 100 * d.repeat_rate())) < 4
    start = 0
    for count, width in law.PRIZES:
        own = draws[:, start:start + count]
        start += count
        same = np.array([(own[:, a] == own[:, b]).mean() for a in range(count) for b in range(a + 1, count)])
        if width == 2:
            assert not same.any()
        elif count > 1:
            block = 10 ** (width - 2)
            share = (block - 1) / (10**width - 1)
            assert abs(same.mean() - share) < 4 * np.sqrt(share / (len(same) * len(draws)))
    assert d.fair_endings(np.random.default_rng(1), 3, 5).shape == (3, 5, 27)


def test_a_repeated_number_is_drawn_again_alone() -> None:
    rng, hot = np.random.default_rng(3), 0.2
    edges = np.cumsum([hot, *[(1 - hot) / 99] * 99])
    edges[-1] = 1.0
    draws = d.drawn_endings(
        rng, 60_000, lambda rows, count: np.searchsorted(edges, rng.random((rows.size, count)), side="right"))
    cold = (1 - hot) / 99
    absent = np.prod([1 - hot / (1 - drawn * cold) for drawn in range(4)])
    seen = (draws[:, -4:] == 0).any(axis=1)
    assert seen.mean() == pytest.approx(1 - absent, abs=4 * np.sqrt(absent * (1 - absent) / len(seen)))
    assert (draws[:, 0] == 0).mean() == pytest.approx(hot, abs=0.008)


def test_the_share_of_a_ball_and_the_chance_of_a_number_undo_each_other() -> None:
    share = np.array([0.0002, 0.004, 0.0095, 0.01, 0.0105, 0.02, 0.05, 0.1])
    assert d.appear_rate(0.01) == pytest.approx(d.LOTO_BASELINE_RATE, abs=1e-14)
    assert d.appear_rate(share) == pytest.approx(law.appears(share), rel=1e-10)
    assert d.appear_share(d.appear_rate(share)) == pytest.approx(share, rel=1e-10)
    assert (np.diff(d.appear_rate(share)) > 0).all()


@pytest.mark.parametrize(("spread", "worst"), [(0.0, 1e-12), (0.1, 5e-6), (0.4, 1e-4)])
def test_unequal_shares_move_a_rate_by_less_than_any_printed_digit(spread: float, worst: float) -> None:
    share = (1 + spread * np.linspace(-1, 1, 100)) / 100
    exact = law.weighted_rates(share)
    assert exact[[0, 50, 99]] == pytest.approx(1 - (1 - share[[0, 50, 99]]) ** 27, abs=2e-3)
    assert np.abs(d.appear_rate(share) - exact).max() < worst
