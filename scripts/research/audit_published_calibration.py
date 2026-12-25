from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from evaluation.prediction_board import base_probability

BOARDS = ROOT / "data" / "evaluation" / "prediction_board"
RESULTS = ROOT / "data" / "xsmb-2-digits.csv"


def draws(path: Path) -> dict[str, list[str]]:
    frame = pd.read_csv(path, dtype=str)
    cols = [c for c in frame.columns if c != "date"]
    return {str(r["date"])[:10]: [str(r[c]).zfill(2) for c in cols] for _, r in frame.iterrows()}


def outcome(rule: dict, result: list[str]) -> int | None:
    on = rule.get("on")
    if on == "special":
        return int(result[0] in set(rule.get("numbers", [])))
    if on == "loto":
        nums = rule.get("numbers", [])
        hits = sum(result.count(n) for n in nums)
        if rule.get("all"):
            return int(all(n in result for n in nums))
        return int(hits >= int(rule.get("need", 1)))
    return None


def audit(boards: Path, results: Path) -> list[dict]:
    known = draws(results)
    rows = []
    for f in sorted(boards.glob("2*.json")):
        board = json.loads(f.read_text(encoding="utf-8"))
        result = known.get(board.get("target_date"))
        if result is None:
            continue
        for source in board.get("lists", []):
            for item in source.get("items", []):
                prob = item.get("prob")
                if prob is None:
                    continue
                y = outcome(item.get("rule", {}), result)
                if y is None:
                    continue
                rows.append({"list": source.get("id"), "date": board["target_date"],
                             "prob": float(prob), "base": base_probability(item["rule"]), "y": y})
    frame = pd.DataFrame(rows)
    out = []
    for name, g in frame.groupby("list", sort=True):
        p = g["prob"].clip(1e-9, 1 - 1e-9).to_numpy()
        b = g["base"].clip(1e-9, 1 - 1e-9).to_numpy()
        y = g["y"].to_numpy(dtype=float)
        ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
        llb = -np.mean(y * np.log(b) + (1 - y) * np.log(1 - b))
        lift = p - b
        spread = float(np.abs(lift).mean())
        slope = float(np.sum(lift * (y - b)) / np.sum(lift ** 2)) if np.sum(lift ** 2) > 0 else math.nan
        out.append({"list": name, "draws": int(g["date"].nunique()), "items": len(g),
                    "mean_prob": float(p.mean()), "mean_base": float(b.mean()), "observed": float(y.mean()),
                    "logloss_skill": float(1 - ll / llb), "mean_abs_shift": spread, "shift_slope": slope})
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--boards", type=Path, default=BOARDS)
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    rows = audit(args.boards, args.results)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    print(f"{'list':18} {'draws':>5} {'items':>6} {'prob':>8} {'base':>8} {'obs':>8} {'skill':>10} {'|shift|':>9} {'slope':>7}")
    for r in rows:
        print(f"{r['list']:18} {r['draws']:5d} {r['items']:6d} {r['mean_prob']:8.4f} {r['mean_base']:8.4f} "
              f"{r['observed']:8.4f} {r['logloss_skill']:10.6f} {r['mean_abs_shift']:9.6f} {r['shift_slope']:7.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
