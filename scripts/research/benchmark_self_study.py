from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from forecast import self_study as ss
from soi_cau.position_bridges import N_POS, WIDTHS

LAUNCH = 730
PLANTED = {
    "fair": ("", 0.0, "loto"),
    "repeat": ("roi", 0.04, "loto"),
    "absent": ("gan", 0.04, "loto"),
    "special_repeat_digit": ("cham_db", 0.25, "de"),
}


def _draws(two: np.ndarray, rng: np.random.Generator) -> ss.Draws:
    n = len(two)
    values = np.empty((n, len(WIDTHS)), dtype=np.int64)
    digits = np.empty((n, N_POS), dtype=np.int8)
    col = 0
    for j, width in enumerate(WIDTHS):
        lead = rng.integers(0, 10 ** (width - 2), n) if width > 2 else np.zeros(n, dtype=np.int64)
        values[:, j] = lead * 100 + two[:, j]
        for d in range(width):
            digits[:, col] = values[:, j] // 10 ** (width - 1 - d) % 10
            col += 1
    first = date(2015, 1, 1)
    days = [(first + timedelta(days=i)).isoformat() for i in range(n + 1)]
    return ss.Draws(days[:-1], days[-1], digits, values)


def _feature(kind: str, present: np.ndarray, last: np.ndarray, t: int, special: int) -> np.ndarray:
    if kind == "roi":
        raw = present.astype(float)
    elif kind == "gan":
        raw = np.log1p(np.where(last >= 0, t - 1 - last, t))
    else:
        a, b = special // 10, special % 10
        raw = (np.isin(ss.HEAD, (a, b)) | np.isin(ss.TAIL, (a, b))).astype(float)
    return ss.zscore_rows(raw[None])[0]


def simulate(seed: int, draws: int, kind: str, theta: float, mode: str) -> ss.Draws:
    rng = np.random.default_rng(seed)
    two = rng.integers(0, 100, (draws, len(WIDTHS)))
    if kind:
        last = np.full(100, -1)
        last[two[0]] = 0
        for t in range(1, draws):
            present = np.zeros(100, dtype=bool)
            present[two[t - 1]] = True
            weight = np.exp(theta * _feature(kind, present, last, t, int(two[t - 1, 0])))
            columns = slice(None) if mode == "loto" else slice(0, 1)
            two[t, columns] = rng.choice(100, size=len(two[t, columns]), p=weight / weight.sum())
            last[two[t]] = t
    return _draws(two, rng)


def _registry(launched: str) -> dict:
    return {"launched_on": launched, "alpha": ss.launch_alpha(0), "through": None, "found": {m: [] for m in ss.MODES}}


def fair_history(job: tuple[int, int]) -> dict:
    seed, draws = job
    memory = ss.Memory(simulate(seed, draws, "", 0.0, "loto"))
    registry = _registry(memory.draws.dates[LAUNCH - 1])
    out = {}
    for mode in ss.MODES:
        block = ss.study(memory, mode, registry)
        s = block.summary
        rows = [*s["ideas"], *s["found"]]
        path = np.cumsum(block.learned.log_lr)
        out[mode] = {
            "evidence": sum(row["status"] == "co-bang-chung" for row in rows), "ready": s["prospective"]["ready"],
            "found": len(s["found"]), "kept_sign": sum(row["status"] == "con-dau-hieu" for row in s["found"]),
            "tested": sum(row["draws_after"] > 0 for row in s["found"]),
            "covered": sum(row["low"] <= 0 <= row["high"] for row in s["ideas"]), "ideas": len(s["ideas"]),
            "settled": sum(row["settled"] for row in s["ideas"]), "watched": sum(row["status"] == "theo-doi" for row in s["ideas"]),
            "kept": s["experience"]["kept"], "after": s["experience"]["mean_after"], "error": s["experience"]["error_after"],
            "walk": s["walk"]["total"], "z": s["walk"]["z"], "worst": float(path.min()),
            "bound": ss.fixed_share_bound(draws - ss.CONFIG["learn_from"]),
        }
    return out


def planted_history(job: tuple[str, int, int]) -> dict:
    name, seed, draws = job
    kind, theta, mode = PLANTED[name]
    memory = ss.Memory(simulate(seed, draws, kind, theta, mode))
    z = memory.z(kind)[:draws]
    ratios = ss.log_ratios(z, memory.outcome(mode), ss.BALLS[mode], ss.signed_grid(mode))
    path = ss.evidence_path(ratios[LAUNCH:])
    crossed = np.flatnonzero(path >= math.log(ss.idea_threshold(mode, ss.launch_alpha(0))))
    marks = np.array([draws])
    interval = ss.interval_path(mode, z, memory.outcome(mode), ratios, marks)
    return {"name": name, "days": int(crossed[0]) + 1 if len(crossed) else None,
            "covered": bool(interval.low[-1] <= theta <= interval.high[-1]),
            "rate": float(ss.draw_rates(mode, np.sort(z[ss.CONFIG["learn_from"]:], axis=1, kind="stable"), theta).mean())}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--histories", type=int, default=24)
    parser.add_argument("--planted", type=int, default=60)
    parser.add_argument("--draws", type=int, default=2920)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261222)
    args = parser.parse_args(argv)
    start = time.time()
    with ProcessPoolExecutor(args.workers) as pool:
        fair = list(pool.map(fair_history, [(args.seed + i, args.draws) for i in range(args.histories)]))
        names = [name for name in PLANTED if name != "fair"]
        planted = list(pool.map(planted_history, [(name, args.seed + 10_000 + i, args.draws)
                                                  for name in names for i in range(args.planted)], chunksize=4))
    report = {"histories": args.histories, "draws": args.draws, "launch": LAUNCH, "fair": {}, "planted": {}}
    for mode in ss.MODES:
        rows = [row[mode] for row in fair]
        report["fair"][mode] = {
            "false_evidence": sum(row["evidence"] > 0 for row in rows), "false_ready": sum(row["ready"] for row in rows),
            "found_mean": round(float(np.mean([row["found"] for row in rows])), 1),
            "found_range": [min(row["found"] for row in rows), max(row["found"] for row in rows)],
            "still_signalling": round(float(np.mean([row["kept_sign"] for row in rows])), 2),
            "still_signalling_histories": {str(k): sum(row["kept_sign"] == k for row in rows)
                                           for k in range(max(row["kept_sign"] for row in rows) + 1)},
            "expected_by_chance": round(float(np.mean([row["tested"] * 0.025 for row in rows])), 2),
            "watched_histories": sum(row["watched"] > 0 for row in rows),
            "coverage": round(sum(row["covered"] for row in rows) / sum(row["ideas"] for row in rows), 4),
            "settled_mean": round(float(np.mean([row["settled"] for row in rows])), 1),
            "kept_mean": round(float(np.mean([row["kept"] for row in rows])), 3),
            "kept_sd": round(float(np.std([row["kept"] for row in rows], ddof=1)), 3) if len(rows) > 1 else None,
            "walk_mean": round(float(np.mean([row["walk"] for row in rows])), 3),
            "walk_worst": round(min(row["worst"] for row in rows), 3), "bound": round(-rows[0]["bound"], 3),
        }
    for name in names if args.planted else ():
        rows = [row for row in planted if row["name"] == name]
        kind, theta, mode = PLANTED[name]
        days = sorted(row["days"] for row in rows if row["days"] is not None)
        report["planted"][name] = {
            "idea": ss.subject_of(mode, kind), "theta": theta, "top10_rate": round(float(np.mean([row["rate"] for row in rows])), 4),
            "base": round(ss.base_rate(mode), 4), "learned": len(days), "of": len(rows),
            "median_draws": days[len(rows) // 2] if len(days) > len(rows) // 2 else None,
            "coverage": round(sum(row["covered"] for row in rows) / len(rows), 3),
        }
    report["seconds"] = round(time.time() - start, 1)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
