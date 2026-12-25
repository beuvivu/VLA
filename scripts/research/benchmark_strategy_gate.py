from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from research.strategy_lab import MIN_EFFECT, MIN_LIFT, RECENT_SHARE, StrategyContext, gate, registry
from stats.statistical_corrections import benjamini_hochberg
from web.ui_locale import strategy_label

WARMUP = 180
DRAWS = 4306
REPLAY_FROM = 1500
OLD_Q = 0.05
SEED = 20261225


def picks_of(values: np.ndarray) -> list[np.ndarray]:
    seen = np.zeros((len(values), 100), dtype=bool)
    seen[np.arange(len(values))[:, None], values] = True
    context, out = StrategyContext(values=values, presence=seen), []
    for strategy in registry():
        chosen = np.zeros((len(values) + 1, 100), dtype=bool)
        for day in range(WARMUP, len(values)):
            chosen[day + 1, list(strategy.predict(context, day))] = True
        out.append(chosen[:-1])
    return out


def verdicts(values: np.ndarray, looks: int) -> tuple[np.ndarray, np.ndarray, list[np.ndarray]]:
    special, draws, picks = values[:, 0], len(values), picks_of(values)
    came = np.zeros((draws + 1, 100))
    came[np.arange(draws) + 1, special] = 1.0
    came = came.cumsum(axis=0)
    chosen = [np.vstack([np.zeros(100), np.cumsum(p, axis=0, dtype=float)]) for p in picks]
    hits = np.array([np.concatenate([[0], np.cumsum(p[np.arange(draws), special])]) for p in picks], dtype=float)
    total = np.array([c.sum(axis=1) for c in chosen])
    old, new = [], []
    for end in range(draws - looks + 1, draws + 1):
        split = WARMUP + int((end - 1 - WARMUP) * (1.0 - RECENT_SHARE)) + 1
        base = (came[split] + 1.0) / (split + 100.0)
        part = np.array([c[end] - c[split] for c in chosen])
        recent_hits, recent_total = hits[:, end] - hits[:, split], total[:, end] - total[:, split]
        expected, spread = part @ base, np.sqrt(part @ (base * (1.0 - base)))
        old.append(
            (benjamini_hochberg(stats.norm.sf((recent_hits - 0.5 - expected) / spread)) <= OLD_Q)
            & (recent_hits / expected >= MIN_LIFT)
            & ((recent_hits - expected) / recent_total >= MIN_EFFECT["de"])
        )
        days = end - WARMUP - 1
        p_whole = stats.binom.sf(hits[:, end] - 1, days, total[:, end] / days / 100.0)
        new.append(gate(pd.DataFrame({
            "full_q_value_fdr": benjamini_hochberg(p_whole),
            "full_lift": 100.0 * hits[:, end] / total[:, end],
            "full_effect": hits[:, end] / total[:, end] - 0.01,
            "recent_lift": 100.0 * recent_hits / recent_total,
        }), "de").to_numpy())
    return np.array(old), np.array(new), picks


def fair_ledger(looks: int, index: int) -> list[bool]:
    values = np.random.default_rng([SEED, index]).integers(0, 100, size=(DRAWS, 27))
    old, new, _ = verdicts(values, looks)
    return [old[-1].any(), old.any(), new[-1].any(), new.any()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(ROOT / "data"))
    parser.add_argument("--ledgers", type=int, default=300)
    parser.add_argument("--looks", type=int, default=365)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args(argv)
    two = pd.read_csv(Path(args.data_dir) / "xsmb-2-digits.csv").sort_values("date", kind="stable")
    values, dates = two.drop(columns=["date"]).to_numpy(dtype=int) % 100, two["date"].astype(str).str[:10].to_numpy()
    looks = len(values) - REPLAY_FROM
    old, new, picks = verdicts(values, looks)
    print(f"Sổ thật, xét lại mỗi ngày từ {dates[REPLAY_FROM]} tới {dates[-1]} ({looks} ngày): có luật «đạt» "
          f"{int(old.any(axis=1).sum())} ngày theo cổng cũ, {int(new.any(axis=1).sum())} ngày theo cổng mới")
    for strategy, chosen, passed in zip(registry(), picks, old.T, strict=True):
        if passed.any():
            start = REPLAY_FROM + int(np.argmax(passed)) + 1
            after = chosen[start:]
            print(f"  {strategy_label(strategy.name)}: «đạt» {int(passed.sum())} ngày, lần đầu {dates[start - 1]}; từ kỳ sau đó trúng "
                  f"{int(after[np.arange(len(after)), values[start:, 0]].sum())}, chọn bừa {after.sum() / 100:.1f}")
    if args.ledgers:
        with ProcessPoolExecutor(args.jobs) as pool:
            share = np.mean(list(pool.map(partial(fair_ledger, args.looks), range(args.ledgers))), axis=0)
        print(f"{args.ledgers} sổ quay công bằng, mỗi sổ {DRAWS} kỳ, xét mỗi ngày trong {args.looks} ngày cuối:")
        for name, last, ever in (("cổng cũ", *share[:2]), ("cổng mới", *share[2:])):
            print(f"  {name}: có luật «đạt» ở ngày cuối {100 * last:.1f}% số sổ, ít nhất một ngày {100 * ever:.1f}% số sổ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
