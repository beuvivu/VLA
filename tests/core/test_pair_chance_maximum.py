from __future__ import annotations

import numpy as np
import pytest
from scipy.stats import binom

from core.xsmb_domain import PAIR_COOCCURRENCE_RATE, PAIR_COUNT, pair_chance_maximum


@pytest.mark.parametrize(("pairs", "rate"), [
    (PAIR_COUNT, PAIR_COOCCURRENCE_RATE), (PAIR_COUNT, 0.0276), (10, 0.5), (1, 0.02),
])
def test_the_luckiest_pair_matches_the_exact_binomial_tables(pairs: int, rate: float) -> None:
    for draws in (1, 2, 30, 393, 1500, 4306):
        luckiest = binom.cdf(np.arange(draws + 1), draws, rate) ** pairs
        mean, band = pair_chance_maximum(draws, pair_count=pairs, rate=rate)
        assert mean == pytest.approx(float((1 - luckiest).sum()), abs=1e-6)
        assert band == (int(np.argmax(luckiest >= 0.05)), int(np.argmax(luckiest >= 0.95)))


def test_a_ledger_without_draws_has_no_luckiest_pair() -> None:
    assert pair_chance_maximum(0) == (0.0, (0, 0))
