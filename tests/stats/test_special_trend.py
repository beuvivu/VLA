from fractions import Fraction

import numpy as np
import pytest

from stats import special_trend as st


def _naive_omissions(digits):
    rows = len(digits)
    out = np.zeros((rows, 5, 10), dtype=np.int64)
    for i in range(rows):
        for p in range(5):
            for d in range(10):
                if digits[i, p] == d:
                    continue
                older = [j for j in range(i + 1, rows) if digits[j, p] == d]
                out[i, p, d] = older[0] - i if older else rows - i
    return out


def _history(seed=7, rows=160):
    rng = np.random.default_rng(seed)
    digits = rng.integers(0, 10, size=(rows, 5))
    digits[3:9, 2] = 4
    return digits


def test_omission_is_draws_back_to_the_nearest_older_hit_and_zero_on_a_hit():
    digits = _history()
    assert np.array_equal(st.omissions(digits), _naive_omissions(digits))


def test_a_digit_never_seen_counts_to_the_end_of_the_ledger():
    digits = np.zeros((6, 5), dtype=np.int64)
    om = st.omissions(digits)
    assert om[:, 0, 7].tolist() == [6, 5, 4, 3, 2, 1]
    assert om[:, 0, 0].tolist() == [0] * 6


@pytest.mark.parametrize("window", [10, 30, 50, 80, 150])
def test_window_statistics_match_a_direct_count(window):
    digits = _history(seed=window)
    om = st.omissions(digits)
    stats = st.window_stats(om, window)
    part = om[:window]
    for p in range(5):
        for d in range(10):
            column = part[:, p, d]
            hits = column == 0
            n = int(hits.sum())
            runs = [len(r) for r in "".join("1" if h else "0" for h in hits).split("0") if r]
            exact = Fraction(window - n, n + 1)
            rounded = int(exact * 10 + Fraction(1, 2))
            assert stats["freq"][p, d] == n
            assert stats["max_gap"][p, d] == column.max()
            assert stats["max_run"][p, d] == max(runs, default=0)
            assert stats["avg_gap_tenths"][p, d] == rounded
            assert stats["gan"][p, d] == om[0, p, d]
    assert stats["max_run"][2, 4] >= 6


def test_the_window_never_reads_past_the_ledger():
    digits = _history(rows=12)
    stats = st.window_stats(st.omissions(digits), 3000)
    assert stats["rows"] == 12
    assert stats["freq"].sum() == 12 * 5


def test_average_gap_rounds_half_up_in_integers():
    assert st.average_gap_tenths(10, np.array([1]))[0] == 45
    assert st.average_gap_tenths(30, np.array([5]))[0] == 42
    assert st.average_gap_tenths(3, np.array([0]))[0] == 30
    assert st.tenths(45) == "4,5" and st.tenths(7) == "0,7"


@pytest.mark.parametrize("rows", [10, 30, 50, 80, 150, 200, 500, 1000, 3000])
def test_frequency_tiers_sit_on_one_and_a_quarter_and_three_quarters_of_the_mean(rows):
    mean = Fraction(rows, 10)
    for freq in range(0, rows // 4):
        expected = 2 if freq >= mean * Fraction(5, 4) else 0 if freq <= mean * Fraction(3, 4) else 1
        assert st.freq_tier(freq, rows) == expected, (rows, freq)


def test_gan_tiers():
    assert [st.gan_tier(g) for g in (0, 9, 10, 19, 20, 45)] == [0, 0, 1, 1, 2, 2]


def test_payload_lists_draws_newest_first_as_date_and_five_digits():
    digits = np.array([[1, 2, 3, 4, 5], [0, 0, 0, 0, 9]])
    data = st.payload(["2026-12-20", "2026-12-19"], digits)
    assert data["draws"] == ["2026122012345", "2026121900009"]
    assert data["as_of"] == "2026-12-20"
    assert data["windows"] == [10, 30, 50, 80, 150, 200, 500, 1000, 3000]
    assert data["default_window"] in data["windows"]


def test_load_reads_the_five_digits_of_the_special_prize_in_place_order_newest_first(tmp_path):
    from pathlib import Path

    header = (Path(__file__).resolve().parents[2] / "data" / "xsmb.csv").open(encoding="utf-8").readline().strip()
    rest = ",".join(["11111"] * (header.count(",") - 1))
    (tmp_path / "xsmb.csv").write_text(
        f"{header}\n2026-12-01,98321,{rest}\n2026-12-03,04507,{rest}\n2026-12-02,12345,{rest}\n", encoding="utf-8")
    dates, digits = st.load(tmp_path)
    assert dates == ["2026-12-03", "2026-12-02", "2026-12-01"]
    assert digits.tolist() == [[0, 4, 5, 0, 7], [1, 2, 3, 4, 5], [9, 8, 3, 2, 1]]
