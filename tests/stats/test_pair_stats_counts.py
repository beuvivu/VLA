from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from stats.pair_stats import (
    compute_pair_frequency,
    compute_reversal_pair_cooccurrence,
)


def _two_digit_frame(rows: list[tuple[str, list[int]]]) -> pd.DataFrame:
    width = max(len(values) for _, values in rows)
    records = []
    for day, values in rows:
        padded = list(values) + [values[-1]] * (width - len(values))
        record: dict[str, object] = {"date": pd.Timestamp(day), "special": padded[0]}
        record.update({f"p{i}": v for i, v in enumerate(padded[1:], start=1)})
        records.append(record)
    return pd.DataFrame(records)


def test_reverse_pair_cooccurrence_requires_BOTH_members() -> None:
    frame = _two_digit_frame(
        [
            ("2026-01-01", [12, 21, 34]),
            ("2026-01-02", [12, 55, 66]),
        ]
    )
    out = compute_reversal_pair_cooccurrence(frame).set_index("a")

    assert int(out.loc[12, "cooccur"]) == 1, "chỉ kỳ đầu có cả hai"
    assert int(out.loc[12, "days"]) == 2, "mẫu số là mọi kỳ, không phải số kỳ trúng"
    assert float(out.loc[12, "rate"]) == 0.5, "tỷ lệ là cùng-về / tổng số kỳ"
    assert int(out.loc[34, "cooccur"]) == 0, "43 không hề về"


def test_reverse_pair_table_covers_the_forty_five_non_double_pairs() -> None:
    frame = _two_digit_frame([("2026-01-01", [12, 21])])
    out = compute_reversal_pair_cooccurrence(frame)
    assert len(out) == 45
    assert all(
        a < b for a, b in zip(out["a"], out["b"], strict=True)
    ), "phải là cặp không thứ tự"
    assert all(
        a % 11 != 0 for a in out["a"]
    ), "số kép đảo lại chính nó nên không có mặt"


def test_pair_frequency_counts_each_unordered_pair_once_per_draw() -> None:
    frame = _two_digit_frame(
        [
            ("2026-01-01", [11, 11, 22, 33]),
            ("2026-01-02", [11, 22, 44]),
        ]
    )
    out = compute_pair_frequency(frame)
    counts = {(int(r["x"]), int(r["y"])): int(r["count"]) for _, r in out.iterrows()}

    assert counts[(11, 22)] == 2, "cặp này có ở cả hai kỳ"
    assert counts[(11, 33)] == 1
    assert counts[(22, 44)] == 1
    assert (33, 44) not in counts, "hai con chưa từng cùng một kỳ"
    assert sum(counts.values()) == 6


def test_pairs_tied_on_count_are_listed_by_pair_number() -> None:
    frame = _two_digit_frame(
        [
            ("2026-01-01", [90, 80]),
            ("2026-01-02", [70, 60]),
            ("2026-01-03", [50, 40]),
            ("2026-01-04", [33, 61]),
            ("2026-01-05", [33, 61]),
        ]
    )
    out = compute_pair_frequency(frame)
    assert out["pair"].tolist() == ["33-61", "40-50", "60-70", "80-90"]
