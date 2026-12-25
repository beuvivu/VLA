from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from pages.build_research_lab import _crosslag_view
from research import crosslag_positional_lab as lab

SEED = 1225
WARMUP = 180
EPISODE = ("2024-04-20", "2024-11-24")
YEARS = range(2017, 2028)
SPANS = ("trễ 1", "trễ 2", "trễ 1–7", "30 kỳ", "90 kỳ", "365 kỳ")
COLUMNS = (
    "bảng cũ, dòng đầu, giữ lại", "bảng cũ, 10 dòng, giữ lại", "bảng mới, 10 dòng, huấn luyện", "bảng mới, 10 dòng, kiểm định",
    "bảng mới, 10 dòng, giữ lại", "100 quy tắc đầu, kiểm định", "100 quy tắc đầu, giữ lại",
)


def ledger() -> tuple[np.ndarray, pd.DatetimeIndex]:
    two = pd.read_csv(ROOT / "data" / "xsmb-2-digits.csv", parse_dates=["date"]).sort_values("date", kind="stable")
    return two.drop(columns="date").to_numpy(int) % 100, pd.DatetimeIndex(two["date"])


def presence(values: np.ndarray) -> np.ndarray:
    seen = np.zeros((len(values), 100), dtype=int)
    seen[np.arange(len(values))[:, None], values] = 1
    return seen


def columns_of(values: np.ndarray, dates: pd.DatetimeIndex) -> list[float]:
    two = pd.DataFrame(values, columns=["special", *(f"p{i}" for i in range(1, values.shape[1]))])
    sparse = pd.DataFrame(presence(values), columns=[str(i) for i in range(100)])
    for frame in (two, sparse):
        frame.insert(0, "date", dates)
    table, _ = lab.evaluate_lab(two, sparse, warmup=WARMUP)
    old = table.sort_values("holdout_lift", ascending=False, kind="stable").head(10)["holdout_lift"]
    new, top = _crosslag_view(table), table.sort_values("train_p_value", kind="stable").head(100)
    return [old.iloc[0], old.mean(), *(new[f"{part}_lift"].mean() for part in ("train", "validation", "holdout")),
            top["validation_lift"].mean(), top["holdout_lift"].mean()]


def fair_columns(seed: int) -> list[float]:
    values, dates = ledger()
    return columns_of(np.random.default_rng([SEED, seed]).integers(0, 100, size=values.shape), dates)


def z_of(day: np.ndarray) -> float:
    return float(day.sum() / np.sqrt((day ** 2).sum()))


def print_persistence(values: np.ndarray, dates: pd.DatetimeIndex) -> None:
    seen, source = presence(values).astype(bool), {lag: lab._calendar_source_indices(dates, lag) for lag in (1, 2)}
    rules = [r for r in lab.generate_rules()
             if r.op in ("concat", "cham") or r.lag_a != r.lag_b or r.position_a <= r.position_b]
    edge, base = (np.zeros((len(rules), len(values)), np.float32) for _ in range(2))
    for row, rule in enumerate(rules):
        days, hits, level = lab._rule_series(
            rule, eval_idx=np.arange(WARMUP, len(values)), tails=(values % 10).astype(np.int8), source_index=source,
            loto_presence=seen, de_values=values[:, 0].astype(np.int16), distinct_loto=seen.sum(axis=1))
        edge[row, days], base[row, days] = hits - level, level
    special = np.array([r.op in ("cham", "tong") for r in rules])
    starts = [int(np.searchsorted(dates, pd.Timestamp(year=y, month=1, day=1))) for y in YEARS]
    outside = ~np.asarray((dates >= EPISODE[0]) & (dates <= EPISODE[1]))[starts[0]:starts[-1]]
    print(f"\n{len(rules)} quy tắc khác nhau, chọn lại đầu mỗi năm, chấm năm sau ({YEARS[0]}–{YEARS[-2]})")
    for name, rows in (("LOTO", np.flatnonzero(~special)), ("Đặc Biệt", np.flatnonzero(special))):
        for top in (10, 100, 1000, None):
            lifts, days = [], []
            for start, stop in pairwise(starts):
                e, b = edge[rows][:, :start], base[rows][:, :start]
                order = np.argsort(-(e.sum(axis=1) - 0.5) / np.sqrt((b * (1 - b)).sum(axis=1)), kind="stable")
                chosen = rows if top is None else rows[order[:top]]
                day = (edge[chosen][:, start:stop] / base[chosen][:, start:stop].sum(axis=1, keepdims=True)).mean(axis=0)
                lifts.append(1 + day.sum())
                days.append(day)
            day = np.concatenate(days)
            print(f"{name:9s} {'mọi quy tắc' if top is None else f'{top} quy tắc đầu':17s} độ nâng {np.mean(lifts):.4f}, "
                  f"z {z_of(day):+.2f}, bỏ đợt lệch lồng 2024 {z_of(day[outside]):+.2f}")


def digit_scores(values: np.ndarray, keep: np.ndarray) -> np.ndarray:
    tens, units = (np.stack([(part == k).sum(axis=1) for k in range(10)], axis=1) - values.shape[1] / 10
                   for part in (values // 10, values % 10))
    out = []
    for past, now in ((units, units), (tens, tens), (units, tens), (tens, units)):
        total = np.vstack([np.zeros(10), past.cumsum(axis=0)])
        spans = ((1, 1), (2, 2), (1, 7), (1, 30), (1, 90), (1, 365))
        for near, far in spans:
            end, index = np.maximum(np.arange(len(values)) - near + 1, 0), np.arange(len(values))
            seen = total[end] - total[np.maximum(index - far, 0)]
            seen[index < near] = 0
            out.append(z_of((seen * now).sum(axis=1)[keep]))
    return np.array(out)


def print_digits(values: np.ndarray, dates: pd.DatetimeIndex, ledgers: int) -> None:
    everything = np.ones(len(values), dtype=bool)
    outside = ~np.asarray((dates >= EPISODE[0]) & (dates <= EPISODE[1]))
    real, rest = digit_scores(values, everything), digit_scores(values, outside)
    names = ("đơn vị → đơn vị", "chục → chục", "đơn vị → chục", "chục → đơn vị")
    print("\nz của tích chữ số các kỳ trước × kỳ này (trong ngoặc: bỏ đợt lệch lồng 2024)")
    for row, name in enumerate(names):
        cells = (f"{span} {real[6 * row + k]:+.2f} ({rest[6 * row + k]:+.2f})" for k, span in enumerate(SPANS))
        print(f"{name:16s} " + ", ".join(cells))
    rng = np.random.default_rng(5)
    best = np.array([digit_scores(rng.integers(0, 100, values.shape), everything).max() for _ in range(ledgers)])
    print(f"z lớn nhất trong {len(real)} phép đo: {real.max():.2f}; {int((best >= real.max()).sum())}/{ledgers} sổ công bằng đạt tới")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledgers", type=int, default=160)
    parser.add_argument("--digit-ledgers", type=int, default=400)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    values, dates = ledger()
    real = columns_of(values, dates)
    with ProcessPoolExecutor(args.workers) as pool:
        fair = np.array(list(pool.map(fair_columns, range(args.ledgers))))
    print(f"{len(values)} kỳ; cột phải là {args.ledgers} sổ quay công bằng cùng độ dài")
    for k, name in enumerate(COLUMNS):
        low, high = np.quantile(fair[:, k], [0.025, 0.975])
        print(f"{name:32s} sổ thật {real[k]:.4f}; 95% sổ công bằng {low:.4f}–{high:.4f}; "
              f"{int((fair[:, k] >= real[k]).sum())}/{args.ledgers} sổ đạt tới")
    print_persistence(values, dates)
    print_digits(values, dates, args.digit_ledgers)


if __name__ == "__main__":
    main()
