from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from forecast import special_rules as sr
from soi_cau.position_bridges import N_POS

PAIR = {"family": "pair", "kind": "so", "lag": 1, "a": 36, "shift_a": 0, "b": 98, "shift_b": 0}
PLANTED = {
    "cau-10": (PAIR, 0.10, None),
    "cau-5": (PAIR, 0.05, None),
    "cau-3": (PAIR, 0.03, None),
    "cau-2": (PAIR, 0.02, None),
    "cau-moi": (PAIR, 0.20, 150),
    "so-nong": ({"family": "fixed", "kind": "so", "weekday": None, "value": 37}, 0.04, None),
    "duoi-7": ({"family": "fixed", "kind": "duoi", "weekday": None, "value": 7}, 0.10, None),
    "cong-1": ({"family": "prize", "kind": "so", "lag": 1, "prize": 0, "reverse": False, "plus": 1}, 0.15, None),
}
FAIR = tuple(f"cong-bang-{k}" for k in range(1, 5))


def called(draws: sr.Draws, digits: np.ndarray, t: int, rule: dict) -> int:
    back = rule.get("lag", 1)
    return int(sr.bets(sr.Draws(draws.dates[t - back:t], draws.dates[t], digits[t - back:t]), rule)[-1])


def plant(draws: sr.Draws, rule: dict, rate: float, last: int | None, seed: int = 12) -> sr.Draws:
    digits, chance = draws.digits.copy(), np.random.default_rng(seed).random(draws.size - 1)
    for t in range(max(rule.get("lag", 1), draws.size - last if last else 1), draws.size):
        value = called(draws, digits, t, rule)
        if value >= 0 and chance[t - 1] < rate:
            options = np.flatnonzero(sr.COVER[rule["kind"]][value])
            digits[t, 3:5] = divmod(int(options[digits[t, 3] % len(options)]), 10)
    return sr.Draws(draws.dates, draws.target_date, digits)


def fair(draws: sr.Draws, seed: int) -> sr.Draws:
    return sr.Draws(draws.dates, draws.target_date, np.random.default_rng(seed).integers(0, 10, (draws.size, N_POS)))


def report(name: str, draws: sr.Draws, rule: dict | None, workers: int | None) -> str:
    start = time.time()
    found = sr.scan(draws, workers=workers)
    (share, leader), log10 = found.leaders[0], np.log10(found.evidence)
    run = sr.track(draws, leader, found.line)
    line = (f"{name}: log10 E {log10[-1]:+.4f}, cao nhất {max(0.0, log10.max()):.4f}; mạnh nhất «{sr.describe(leader)}» "
            f"{run.hits}/{run.trials}, khả năng là thật {share:.4f}")
    if rule is not None:
        due = np.flatnonzero(sr.COVER[rule["kind"]][sr.bets(draws, rule)[-1]])
        ahead = int((found.forecast > found.forecast[due].min() + 1e-12).sum()) + 1
        line += (f"; đáp án {', '.join(f'{n:02d}' for n in due)} được {100 * found.forecast[due].sum():.2f}%, "
                 f"đứng trong {ahead} số đầu; đúng quy luật đã cài: {'có' if leader == rule else 'không'}")
    return f"{line} ({time.time() - start:.0f} s)"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(ROOT / "data"))
    parser.add_argument("--only", nargs="+", choices=["so-that", *PLANTED, *FAIR])
    parser.add_argument("--workers", type=int)
    args = parser.parse_args(argv)
    draws = sr.load(Path(args.data_dir))
    wanted = args.only or ["so-that", *PLANTED, *FAIR]
    print(f"{draws.size} kỳ, {sum(sr.rule_count().values()):,} quy luật, ngưỡng log10 E = {-math.log10(sr.alpha()):.2f}")
    for name in wanted:
        if name in PLANTED:
            rule, rate, last = PLANTED[name]
            print(report(name, plant(draws, rule, rate, last), rule, args.workers), flush=True)
        else:
            sample = draws if name == "so-that" else fair(draws, 900 + FAIR.index(name))
            print(report(name, sample, None, args.workers), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
