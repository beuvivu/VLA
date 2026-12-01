from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom

from core.atomic_io import atomic_to_csv, atomic_write_text
from core.calendar_alignment import known_non_draw_days
from core.paths import REPO_ROOT
from core.xsmb_domain import LOTO_BASELINE_RATE
from core.xsmb_schedule import WEEKDAY_NAMES
from ensemble.hierarchical_pooling import fit_shrinkage_to_prior
from stats.statistical_corrections import benjamini_hochberg, holm

SCHEMA_VERSION = 1
STAT_VERSION = 1
SEED = 20261129
SIMULATIONS = 2000
TOP = 5
ALPHA = 0.05
LEDGER = "xsmb-2-digits.csv"
OUT_DIR = Path("stats") / "weekday"
TABLE = "weekday_loto.csv"
SUMMARY = "weekday_loto_summary.json"
TABLE_COLUMNS = ["weekday", "weekday_name", "number", "draws", "hit_draws", "nhay", "rate", "baseline_rate",
                 "posterior_rate", "p_value", "q_value", "rank"]


def load(data_dir: Path) -> tuple[list[date], np.ndarray]:
    frame = pd.read_csv(data_dir / LEDGER, dtype=str)
    frame = frame.sort_values("date", kind="stable").reset_index(drop=True)
    if frame["date"].duplicated().any():
        raise ValueError("sổ hai chữ số có ngày trùng")
    prizes = [c for c in frame.columns if c != "date"]
    if len(prizes) != 27:
        raise ValueError(f"sổ hai chữ số phải có 27 giải, đang có {len(prizes)}")
    values = frame[prizes].astype(int).to_numpy()
    if values.min() < 0 or values.max() > 99:
        raise ValueError("giá trị LOTO ngoài 00–99")
    return [date.fromisoformat(d) for d in frame["date"]], values


def presence_and_nhay(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    nhay = np.zeros((values.shape[0], 100), dtype=np.int64)
    rows = np.repeat(np.arange(values.shape[0]), values.shape[1])
    np.add.at(nhay, (rows, values.ravel()), 1)
    return nhay > 0, nhay


def weekday_counts(weekdays: np.ndarray, presence: np.ndarray, nhay: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    draws = np.bincount(weekdays, minlength=7)
    hits = np.zeros((7, 100), dtype=np.int64)
    total = np.zeros((7, 100), dtype=np.int64)
    np.add.at(hits, weekdays, presence.astype(np.int64))
    np.add.at(total, weekdays, nhay)
    return draws, hits, total


def cell_table(weekdays: np.ndarray, values: np.ndarray) -> pd.DataFrame:
    presence, nhay = presence_and_nhay(values)
    draws, hits, total = weekday_counts(weekdays, presence, nhay)
    n = np.broadcast_to(draws[:, None], hits.shape).astype(float)
    base = np.full(hits.shape, LOTO_BASELINE_RATE)
    tested = n > 0
    kappa = fit_shrinkage_to_prior(hits[tested], n[tested], base[tested])
    posterior = (hits + kappa * base) / (n + kappa)
    p_values = np.where(tested, binom.sf(hits - 1.0, n, base), 1.0)
    q_values = np.ones(hits.shape)
    q_values[tested] = benjamini_hochberg(p_values[tested].ravel()).reshape(p_values[tested].shape)
    rows = []
    for w in range(7):
        order = np.lexsort((np.arange(100), -total[w], -hits[w]))
        rank = np.empty(100, dtype=np.int64)
        rank[order] = np.arange(1, 101)
        for number in range(100):
            rows.append({
                "weekday": w,
                "weekday_name": WEEKDAY_NAMES[w],
                "number": f"{number:02d}",
                "draws": int(draws[w]),
                "hit_draws": int(hits[w, number]),
                "nhay": int(total[w, number]),
                "rate": float(hits[w, number] / draws[w]) if draws[w] else float("nan"),
                "baseline_rate": float(LOTO_BASELINE_RATE),
                "posterior_rate": float(posterior[w, number]),
                "p_value": float(p_values[w, number]),
                "q_value": float(q_values[w, number]),
                "rank": int(rank[number]),
            })
    table = pd.DataFrame(rows, columns=TABLE_COLUMNS)
    table.attrs["kappa"] = float(kappa)
    return table


def fair_top_rates(draws: np.ndarray, *, simulations: int = SIMULATIONS, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    weekdays = np.repeat(np.arange(7), draws)
    top = np.zeros((simulations, 7))
    family = np.zeros(simulations)
    safe = np.where(draws > 0, draws, 1)
    for s in range(simulations):
        values = np.sort(rng.integers(0, 100, size=(weekdays.size, 27)), axis=1)
        first = np.ones(values.shape, dtype=bool)
        first[:, 1:] = values[:, 1:] != values[:, :-1]
        cells = (weekdays[:, None] * 100 + values)[first]
        hits = np.bincount(cells, minlength=700).reshape(7, 100)
        rates = hits / safe[:, None]
        top[s] = rates.max(axis=1)
        family[s] = top[s][draws > 0].max() if (draws > 0).any() else 0.0
    return top, family


def next_draw(last: date, closed: frozenset[str]) -> date:
    day = last + timedelta(days=1)
    for _ in range(366):
        if day.isoformat() not in closed:
            return day
        day += timedelta(days=1)
    raise ValueError(f"không có kỳ quay nào trong một năm sau {last}")


def _empirical_p(null: np.ndarray, observed: float) -> float:
    return float((1 + np.count_nonzero(null >= observed - 1e-12)) / (null.size + 1))


def verdict(family_p: float, min_q: float, alpha: float = ALPHA) -> str:
    p_text = f"{family_p:.3f}".replace(".", ",")
    q_text = f"{min_q:.2f}".replace(".", ",")
    if family_p < alpha or min_q < alpha:
        return (f"Có ô lệch khỏi mức chọn bừa sau hiệu chỉnh (p gộp = {p_text}, q nhỏ nhất = {q_text}); "
                "cần một phép kiểm tiến cứu trên các kỳ sau trước khi tin.")
    return (f"Chưa thứ nào có con số khác chọn bừa: con về nhiều nhất của mỗi thứ nằm trong dải mà kỳ quay "
            f"công bằng vẫn tạo ra (p gộp = {p_text}, q nhỏ nhất = {q_text}).")


def _pct(value: float) -> str:
    return f"{100 * value:.1f}".replace(".", ",") + "%"


def _day(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _count(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def note(dates: list[date], posterior_range: tuple[float, float], simulations: int) -> str:
    low, high = posterior_range
    shrunk = _pct(low) if _pct(low) == _pct(high) else f"{_pct(low)}–{_pct(high)}"
    return (
        "Tỉ lệ = số kỳ con ấy có mặt ít nhất một lần ÷ số kỳ quay rơi vào thứ ấy, đếm trên "
        f"{_count(len(dates))} kỳ từ {_day(dates[0])} đến {_day(dates[-1])}; thứ lấy theo ngày quay. "
        f"Mức nền khi quay công bằng: {_pct(LOTO_BASELINE_RATE)} (1 − 0,99²⁷). "
        "Chọn con cao nhất trong 100 con thì con ấy thường cao hơn nền ngay cả khi quay công bằng: "
        f"cột «Con đầu khi quay công bằng» là trung vị và mức 95% trên {_count(simulations)} lịch sử giả lập. "
        "Cột p là xác suất con đầu cao như thế nếu quay công bằng, đã hiệu chỉnh Holm cho 7 thứ. "
        f"Ước lượng sau khi co về nền: {shrunk}."
    )


def summarize(dates: list[date], table: pd.DataFrame, top_null: np.ndarray, family_null: np.ndarray,
              closed: frozenset[str], *, top: int = TOP, simulations: int = SIMULATIONS, seed: int = SEED) -> dict:
    weekdays = []
    observed_family = 0.0
    for w in range(7):
        cells = table[table["weekday"] == w].sort_values("rank", kind="stable")
        draws = int(cells["draws"].iloc[0])
        top_rate = float(cells["rate"].iloc[0]) if draws else 0.0
        observed_family = max(observed_family, top_rate)
        days = [d for d in dates if d.weekday() == w]
        weekdays.append({
            "index": w,
            "name": WEEKDAY_NAMES[w],
            "draws": draws,
            "first": days[0].isoformat() if days else None,
            "last": days[-1].isoformat() if days else None,
            "top": [{
                "number": row.number,
                "hit_draws": int(row.hit_draws),
                "nhay": int(row.nhay),
                "rate": float(row.rate),
                "posterior_rate": float(row.posterior_rate),
                "p_value": float(row.p_value),
                "q_value": float(row.q_value),
            } for row in cells.head(top).itertuples()],
            "fair_top_median": float(np.median(top_null[:, w])),
            "fair_top_p95": float(np.quantile(top_null[:, w], 0.95)),
            "top_p": _empirical_p(top_null[:, w], top_rate),
        })
    family_p = _empirical_p(family_null, observed_family)
    for entry, adjusted in zip(weekdays, holm([entry["top_p"] for entry in weekdays]), strict=True):
        entry["top_p_holm"] = float(adjusted)
    min_q = float(table["q_value"].min())
    upcoming = next_draw(dates[-1], closed)
    return {
        "schema_version": SCHEMA_VERSION,
        "stat_version": STAT_VERSION,
        "first": dates[0].isoformat(),
        "through": dates[-1].isoformat(),
        "draws": len(dates),
        "baseline_rate": float(LOTO_BASELINE_RATE),
        "kappa": float(table.attrs.get("kappa", float("nan"))),
        "simulations": simulations,
        "seed": seed,
        "alpha": ALPHA,
        "family_p": family_p,
        "min_q": min_q,
        "posterior_range": [float(table["posterior_rate"].min()), float(table["posterior_rate"].max())],
        "verdict": verdict(family_p, min_q),
        "note": note(dates, (float(table["posterior_rate"].min()), float(table["posterior_rate"].max())), simulations),
        "next_draw": {"date": upcoming.isoformat(), "weekday": upcoming.weekday()},
        "weekdays": weekdays,
    }


def _rounded(value: object) -> object:
    if isinstance(value, float):
        return round(value, 10)
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_rounded(v) for v in value]
    return value


def write(data_dir: Path, *, simulations: int = SIMULATIONS, seed: int = SEED) -> tuple[Path, Path]:
    dates, values = load(data_dir)
    weekdays = np.array([d.weekday() for d in dates], dtype=np.int64)
    table = cell_table(weekdays, values)
    draws = np.bincount(weekdays, minlength=7)
    top_null, family_null = fair_top_rates(draws, simulations=simulations, seed=seed)
    summary = summarize(dates, table, top_null, family_null, known_non_draw_days(),
                        simulations=simulations, seed=seed)
    out = data_dir / OUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    atomic_to_csv(table.round({"rate": 10, "baseline_rate": 10, "posterior_rate": 10, "p_value": 12, "q_value": 12}),
                  out / TABLE, index=False)
    atomic_write_text(out / SUMMARY, json.dumps(_rounded(summary), ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return out / TABLE, out / SUMMARY


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--simulations", type=int, default=SIMULATIONS)
    args = parser.parse_args(argv)
    table, summary = write(args.data_dir, simulations=args.simulations)
    print(f"đã ghi {table} và {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
