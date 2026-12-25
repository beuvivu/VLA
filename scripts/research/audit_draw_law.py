from __future__ import annotations

import argparse
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from core import xsmb_domain as domain

BALLS, CHANCE = domain.LOTO_DRAWS_PER_DAY, domain.UNIFORM_TWO_DIGIT_RATE


def repeated_numbers(frame: pd.DataFrame) -> list[tuple[str, int, float]]:
    rows = []
    for group, fields in domain.PRIZE_GROUP_FIELDS.items():
        if len(fields) > 1:
            own = frame[list(fields)].astype(int).to_numpy()
            found = sum(int((own[:, a] == own[:, b]).sum()) for a, b in combinations(range(len(fields)), 2))
            space = 10 ** domain.PRIZE_GROUP_WIDTHS[group]
            rows.append((group, found, math.comb(len(fields), 2) * len(frame) / space))
    return rows


def rates(frame: pd.DataFrame) -> list[tuple[str, float, float, np.ndarray]]:
    endings = frame.astype(int).to_numpy() % 100
    counts = np.zeros((len(endings), 100), dtype=int)
    np.add.at(counts, (np.arange(len(endings))[:, None], endings), 1)
    seen = (counts > 0).sum(axis=1)
    absent, law = (1 - CHANCE) ** BALLS, domain.nhay_law()
    rows = [("một số có về", 1 - absent, domain.LOTO_BASELINE_RATE, seen / 100),
            ("hai số cùng về", 1 - 2 * absent + (1 - 2 * CHANCE) ** BALLS, domain.PAIR_COOCCURRENCE_RATE,
             seen * (seen - 1) / 9900)]
    return rows + [(f"một số về ≥ {need} nháy", float(binom.sf(need - 1, BALLS, CHANCE)), float(1 - law[:need].sum()),
                    (counts >= need).mean(axis=1)) for need in (2, 3)]


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser().parse_args(argv)
    frame = pd.read_csv(ROOT / "data" / "xsmb.csv", dtype=str)[list(domain.PRIZE_FIELDS)].dropna()
    print(f"{len(frame)} kỳ\n\n| Giải | Cặp số trùng nhau trong giải | Kỳ vọng khi rút độc lập |\n| --- | ---: | ---: |")
    repeated = repeated_numbers(frame)
    for group, found, expected in [*repeated, ("cộng", *map(sum, zip(*[row[1:] for row in repeated], strict=True)))]:
        print(f"| {group} | {found} | {expected:.2f} |")
    print("\n| Sự kiện trong một kỳ | 27 lần rút độc lập | Đúng luật quay | Sổ thật | z độc lập | z đúng luật |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for name, independent, exact, per_draw in rates(frame):
        error = per_draw.std(ddof=1) / math.sqrt(len(per_draw))
        print(f"| {name} | {independent:.4%} | {exact:.4%} | {per_draw.mean():.4%} | "
              f"{(per_draw.mean() - independent) / error:+.2f} | {(per_draw.mean() - exact) / error:+.2f} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
