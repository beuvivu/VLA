from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ensemble.hierarchical_pooling import fit_shrinkage_to_prior, fit_shrinkage_to_prior_rows
from stats.conditional_matrices import cell_evidence
from stats.number_dynamics import lag_dependency_table

DRAWS, LOTO = 4306, 27
RULES = ("đặt tay 60", "học theo hàng", "học chung", "đang dùng")
PLANT = (42, 96)


def history(seed: int, repeat: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    drawn = rng.integers(0, 100, (DRAWS, LOTO))
    for t in np.flatnonzero(drawn[:-1, 0] == PLANT[0]) if repeat else ():
        if rng.random() < repeat:
            drawn[t + 1, 0] = PLANT[1]
    loto, special = np.zeros((2, DRAWS, 100), dtype=bool)
    loto[np.arange(DRAWS)[:, None], drawn] = True
    special[np.arange(DRAWS), drawn[:, 0]] = True
    return loto, special


def tables(loto: np.ndarray, special: np.ndarray) -> dict[str, tuple[np.ndarray, ...]]:
    out = {}
    for name, before, after in (("Đặc Biệt → LOTO", special, loto), ("Đặc Biệt → Đặc Biệt", special, special),
                                ("LOTO → LOTO", loto, loto)):
        counts = before[:-1].astype(float).T @ after[1:].astype(float)
        out[name] = tuple(np.array(a, dtype=float) for a in np.broadcast_arrays(
            counts, before[:-1].sum(axis=0)[:, None], after[1:].mean(axis=0)[None, :]))
    for name, hit in (("độ trễ LOTO", loto), ("độ trễ Đặc Biệt", special)):
        lag = lag_dependency_table(hit)
        out[name] = tuple(lag[c].to_numpy(dtype=float).reshape(-1, 100) for c in ("count", "base_count", "baseline_rate"))
    return out


def estimates(counts: np.ndarray, trials: np.ndarray, base: np.ndarray) -> dict[str, np.ndarray]:
    def shrink(kappa: np.ndarray | float) -> np.ndarray:
        return (counts + kappa * base) / (trials + kappa)

    per_row = np.array([fit_shrinkage_to_prior_rows(c[None], n[None], b)[0]
                        for c, n, b in zip(counts, trials, base, strict=True)])
    return dict(zip(RULES, (shrink(60.0), shrink(per_row[:, None]), shrink(fit_shrinkage_to_prior(counts, trials, base)),
                            cell_evidence(counts, trials, base).posterior), strict=True))


def measure(seed: int, repeat: float) -> dict:
    row = {}
    for name, (counts, trials, base) in tables(*history(seed, repeat)).items():
        seen = (trials > 0) & (base > 0)
        row[name] = {rule: float((value[seen] / base[seen]).max())
                     for rule, value in estimates(counts, trials, base).items()}
        if repeat and name == "Đặc Biệt → Đặc Biệt":
            evidence = cell_evidence(counts, trials, base)
            row["planted"] = {"found": bool(evidence.q_value[PLANT] < 0.05),
                              "printed": float(evidence.posterior[PLANT]), "raw": float(counts[PLANT] / trials[PLANT])}
    return row


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--histories", type=int, default=60, help="số sổ giả lập")
    parser.add_argument("--repeat", type=float, default=0.0,
                        help="xác suất Đặc Biệt 42 kéo theo Đặc Biệt 96 ở kỳ sau; 0 là kỳ quay công bằng")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--json", type=Path, default=None, help="ghi kết quả ra tệp JSON")
    args = parser.parse_args(argv)
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(partial(measure, repeat=args.repeat), range(args.histories)))
    result = {name: {rule: [float(q) for q in np.quantile([row[name][rule] for row in rows], (0.05, 0.5, 0.95, 1.0))]
                     for rule in RULES} for name in rows[0] if name != "planted"}
    print(f"{args.histories} sổ giả lập {DRAWS} kỳ: số in cao nhất bảng so với nền (5% · giữa · 95% · cao nhất)")
    for name, by_rule in result.items():
        print(name)
        for rule, quantiles in by_rule.items():
            print(f"  {rule:14s} " + " · ".join(f"{q:.3f}" for q in quantiles))
    if args.repeat:
        planted = [row["planted"] for row in rows]
        result["planted"] = {key: float(np.mean([p[key] for p in planted])) for key in planted[0]}
        print(f"Ô cài sẵn: qua FDR ở {result['planted']['found']:.0%} số sổ, tỉ lệ thô {result['planted']['raw']:.2%}, "
              f"số in {result['planted']['printed']:.2%}")
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
