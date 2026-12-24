from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from core.xsmb_domain import baseline_rate
from forecast.online_learning import proper_losses
from forecast.xsmb_agents.algorithms import LABELS, WINDOWS, trusted, walk
from forecast.xsmb_agents.engine import KnowledgeBaseManager
from ml.ml_train import model_trust

MODES = {"de": "Đặc Biệt", "loto": "LOTO"}
SPANS = (30, 180, 365, 730)
METRICS = ("logloss", "brier")


def losses(mode: str, forecasts, outcomes) -> np.ndarray:
    rows = (proper_losses(mode, p, y) for p, y in zip(forecasts, outcomes, strict=True))
    return np.array([[row[name] for name in METRICS] for row in rows])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(ROOT / "data"))
    parser.add_argument("--draws", type=int, default=3000)
    args = parser.parse_args(argv)
    knowledge = KnowledgeBaseManager(pd.read_csv(Path(args.data_dir) / "xsmb.csv", dtype=str))
    n, burn = len(knowledge.frame), max(SPANS)
    draws = min(args.draws, n - WINDOWS[-1])
    if draws <= burn:
        parser.error(f"cần hơn {burn} kỳ sau {WINDOWS[-1]} kỳ khởi động")
    for mode, title in MODES.items():
        y, flat = knowledge.outcomes[mode][n - draws:], np.full(100, baseline_rate(mode))
        path = walk(mode, knowledge.outcomes[mode], knowledge.frame["date"], n - draws)
        reference = losses(mode, np.tile(flat, (draws, 1)), y)
        for name, raw in (("statistical", path.statistical), ("probabilistic", path.probabilistic)):
            gain = reference - losses(mode, raw[:-1], y)
            z = gain[:, 0].mean() / gain[:, 0].std(ddof=1) * draws ** 0.5
            print(f"{title} · {LABELS[name]}: {draws} kỳ, trước khi co {gain[:, 0].mean():+.6f} nat/kỳ so với nền "
                  f"(z {z:+.2f}); số đứng đầu kỳ tới {100 * raw[-1].max():.2f}% (nền {100 * flat[0]:.2f}%)")
            for span in SPANS:
                skill = [gain[t - span:t].mean(axis=0) / reference[t - span:t].mean(axis=0) for t in range(burn, draws + 1)]
                trusts = np.array([model_trust(*s) for s in skill])
                published = [trusted(mode, raw[burn + k], trust) for k, trust in enumerate(trusts)]
                left = reference[burn:, 0] - losses(mode, published[:-1], y[burn:])[:, 0]
                print(f"  thẩm định {span:3d} kỳ: độ tin > 0 ở {100 * (trusts > 0).mean():4.1f}% số kỳ, "
                      f"lớn nhất {trusts.max():.3f}; sau khi co {left.mean():+.7f} nat/kỳ; "
                      f"số đứng đầu kỳ tới {100 * published[-1].max():.3f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
