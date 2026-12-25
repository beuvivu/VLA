from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

WINDOWS = (10, 30, 50, 80, 150, 200, 500, 1000, 3000)
DEFAULT_WINDOW = 30
POSITIONS = ("Chục nghìn", "Nghìn", "Trăm", "Chục", "Đơn vị")
GAN_TIERS = (10, 20)


def load(data_dir: Path) -> tuple[list[str], np.ndarray]:
    raw = pd.read_csv(data_dir / "xsmb.csv", dtype={"date": str}).sort_values("date", kind="stable")
    specials = raw["special"].to_numpy().astype(np.int64)
    digits = np.stack([(specials // 10 ** (4 - p)) % 10 for p in range(5)], axis=1)
    dates = [str(x)[:10] for x in raw["date"]]
    return dates[::-1], digits[::-1].copy()


def omissions(digits: np.ndarray) -> np.ndarray:
    oldest = digits[::-1]
    rows = len(oldest)
    order = np.arange(rows)[:, None, None]
    hits = oldest[:, :, None] == np.arange(10)[None, None, :]
    last = np.maximum.accumulate(np.where(hits, order, -1), axis=0)
    values = np.where(last >= 0, order - last, order + 1)
    return values[::-1].copy()


def longest_runs(hits: np.ndarray) -> np.ndarray:
    run = np.zeros(hits.shape[1:], dtype=np.int64)
    best = np.zeros_like(run)
    for row in hits:
        run = (run + 1) * row
        best = np.maximum(best, run)
    return best


def average_gap_tenths(window: int, freq: np.ndarray) -> np.ndarray:
    return (20 * (window - freq) + freq + 1) // (2 * (freq + 1))


def window_stats(omission: np.ndarray, window: int) -> dict[str, np.ndarray]:
    rows = min(window, len(omission))
    part = omission[:rows]
    hits = part == 0
    freq = hits.sum(axis=0)
    return {
        "rows": rows,
        "freq": freq,
        "max_gap": part.max(axis=0),
        "avg_gap_tenths": average_gap_tenths(rows, freq),
        "max_run": longest_runs(hits),
        "gan": omission[0],
    }


def freq_tier(freq: int, rows: int) -> int:
    if 8 * freq >= rows:
        return 2
    if 40 * freq <= 3 * rows:
        return 0
    return 1


def gan_tier(gan: int) -> int:
    return 2 if gan >= GAN_TIERS[1] else 1 if gan >= GAN_TIERS[0] else 0


def tenths(value: int) -> str:
    return f"{value // 10},{value % 10}"


def payload(dates: list[str], digits: np.ndarray) -> dict:
    return {
        "as_of": dates[0],
        "draws": [d.replace("-", "") + "".join(str(int(x)) for x in row) for d, row in zip(dates, digits, strict=True)],
        "windows": list(WINDOWS),
        "default_window": DEFAULT_WINDOW,
        "positions": list(POSITIONS),
    }
