from __future__ import annotations


import argparse
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from collections.abc import Callable

import numpy as np
import pandas as pd

from core.calendar_alignment import require_daily_contiguous
from ingest.lottery import Lottery
from core.number_reference import (
    bo,
    bong,
    dan_cham,
    dan_dau,
    dan_duoi,
    dan_tong_mod10,
    kep_bang,
    kep_lech,
    reverse,
    sat_kep,
)
from core.xsmb_domain import LOTO_DRAWS_PER_DAY, baseline_rate
from stats.statistical_corrections import benjamini_hochberg as bh_fdr

Mode = Literal["loto", "de"]

GATE_Q = 0.01
MIN_LIFT = 1.03
MIN_EFFECT: dict[str, float] = {"loto": 0.005, "de": 0.0007}
RECENT_SHARE = 0.25


@dataclass(frozen=True)
class StrategyContext:
    values: np.ndarray
    presence: np.ndarray


PredictFn = Callable[[StrategyContext, int], set[int]]


@dataclass(frozen=True)
class Strategy:
    name: str
    category: str
    predict: PredictFn
    description: str


def _as_int_set(values) -> set[int]:
    return {int(v) for v in values}


def _rev_num(n: int) -> int:
    return int(reverse(n))


def _bong_num(n: int) -> int:
    return int(bong(n))


def _special(ctx: StrategyContext, t: int) -> int:
    return int(ctx.values[t, 0])


def _special_repeat(ctx: StrategyContext, t: int) -> set[int]:
    return {_special(ctx, t)}


def _special_reverse(ctx: StrategyContext, t: int) -> set[int]:
    return {_rev_num(_special(ctx, t))}


def _special_bong(ctx: StrategyContext, t: int) -> set[int]:
    return {_bong_num(_special(ctx, t))}


def _special_bo(ctx: StrategyContext, t: int) -> set[int]:
    return _as_int_set(bo(_special(ctx, t)))


def _db_g1_cross(ctx: StrategyContext, t: int) -> set[int]:
    db = _special(ctx, t)
    g1 = int(ctx.values[t, 1])
    a = (db // 10) * 10 + (g1 % 10)
    return {a, _rev_num(a)}


def _touch_head(ctx: StrategyContext, t: int) -> set[int]:
    return _as_int_set(dan_cham(_special(ctx, t) // 10))


def _touch_tail(ctx: StrategyContext, t: int) -> set[int]:
    return _as_int_set(dan_cham(_special(ctx, t) % 10))


def _same_head(ctx: StrategyContext, t: int) -> set[int]:
    return _as_int_set(dan_dau(_special(ctx, t) // 10))


def _same_tail(ctx: StrategyContext, t: int) -> set[int]:
    return _as_int_set(dan_duoi(_special(ctx, t) % 10))


def _same_sum(ctx: StrategyContext, t: int) -> set[int]:
    db = _special(ctx, t)
    return _as_int_set(dan_tong_mod10((db // 10 + db % 10) % 10))


def _kep_family(ctx: StrategyContext, t: int) -> set[int]:
    del ctx, t
    return _as_int_set(kep_bang()) | _as_int_set(kep_lech())


def _sat_kep(ctx: StrategyContext, t: int) -> set[int]:
    del ctx, t
    return _as_int_set(sat_kep())


def _lo_roi(ctx: StrategyContext, t: int) -> set[int]:
    return set(np.flatnonzero(ctx.presence[t]).astype(int).tolist())


def _lo_reverse(ctx: StrategyContext, t: int) -> set[int]:
    return {_rev_num(int(n)) for n in np.flatnonzero(ctx.presence[t])}


def _hot(window: int, k: int) -> PredictFn:
    def predict(ctx: StrategyContext, t: int) -> set[int]:
        start = max(0, t - window + 1)
        counts = ctx.presence[start : t + 1].sum(axis=0)
        order = np.lexsort((np.arange(100), -counts))
        return set(order[:k].astype(int).tolist())

    return predict


def _cold(window: int, k: int) -> PredictFn:
    def predict(ctx: StrategyContext, t: int) -> set[int]:
        start = max(0, t - window + 1)
        counts = ctx.presence[start : t + 1].sum(axis=0)
        order = np.lexsort((np.arange(100), counts))
        return set(order[:k].astype(int).tolist())

    return predict


def _gan(k: int) -> PredictFn:
    cache: dict[int, np.ndarray] = {}

    def last_seen_matrix(ctx: StrategyContext) -> np.ndarray:
        key = id(ctx)
        cached = cache.get(key)
        if cached is None:
            index = np.arange(len(ctx.presence), dtype=np.int64)[:, None]
            cached = np.maximum.accumulate(
                np.where(ctx.presence, index, np.int64(-1)), axis=0
            )
            cache.clear()
            cache[key] = cached
        return cached

    def predict(ctx: StrategyContext, t: int) -> set[int]:
        last = last_seen_matrix(ctx)[t]
        gaps = np.where(last >= 0, t - last, t + 1)
        order = np.lexsort((np.arange(100), -gaps))
        return set(order[:k].astype(int).tolist())

    return predict


def _position_plurality(rule: str) -> PredictFn:
    def predict(ctx: StrategyContext, t: int) -> set[int]:
        vals = ctx.values[t]
        tails = vals % 10
        heads = vals // 10
        if rule == "tail_tail":
            candidates = (tails[:, None] * 10 + tails[None, :]).ravel()
        else:
            candidates = (heads[:, None] * 10 + tails[None, :]).ravel()
        counts = np.bincount(candidates.astype(int), minlength=100)
        order = np.lexsort((np.arange(100), -counts))
        return set(order[:3].astype(int).tolist())

    return predict


def registry() -> list[Strategy]:
    return [
        Strategy("Đặc Biệt lặp lại", "special", _special_repeat, "Hai số cuối Đặc Biệt hôm nay."),
        Strategy("Đặc Biệt lộn", "special", _special_reverse, "Đảo hai số cuối Đặc Biệt."),
        Strategy("Bóng Đặc Biệt", "bong", _special_bong, "Bóng 0↔5,1↔6,2↔7,3↔8,4↔9."),
        Strategy("Bộ Đặc Biệt", "bong", _special_bo, "Họ số bóng/lộn của Đặc Biệt."),
        Strategy("Ghép ĐB×G1", "cross_prize", _db_g1_cross, "Đầu Đặc Biệt ghép đuôi G1 và số đảo."),
        Strategy("Chạm đầu Đặc Biệt", "touch", _touch_head, "Mọi số chứa chữ số đầu Đặc Biệt."),
        Strategy("Chạm đuôi Đặc Biệt", "touch", _touch_tail, "Mọi số chứa chữ số đuôi Đặc Biệt."),
        Strategy("Dàn đầu Đặc Biệt", "head_tail", _same_head, "10 số cùng đầu Đặc Biệt."),
        Strategy("Dàn đuôi Đặc Biệt", "head_tail", _same_tail, "10 số cùng đuôi Đặc Biệt."),
        Strategy("Dàn tổng Đặc Biệt", "sum", _same_sum, "10 số cùng tổng mod 10 với Đặc Biệt."),
        Strategy("Kép bằng + lệch", "kep", _kep_family, "Kép bằng và cặp bóng."),
        Strategy("Sát kép", "kep", _sat_kep, "Hai chữ số kề nhau."),
        Strategy("Lô rơi", "repeat", _lo_roi, "Toàn bộ số đã xuất hiện hôm nay."),
        Strategy("Lô lộn", "repeat", _lo_reverse, "Đảo toàn bộ số đã xuất hiện hôm nay."),
        Strategy("Hot 30d top5", "recency", _hot(30, 5), "5 số xuất hiện nhiều ngày nhất trong 30 ngày."),
        Strategy("Cold 30d top5", "recency", _cold(30, 5), "5 số xuất hiện ít ngày nhất trong 30 ngày."),
        Strategy("Hot 90d top5", "recency", _hot(90, 5), "5 số xuất hiện nhiều ngày nhất trong 90 ngày."),
        Strategy("Gan top5", "recency", _gan(5), "5 số lâu chưa xuất hiện nhất."),
        Strategy("Vị trí tail-tail plurality", "position", _position_plurality("tail_tail"), "Top3 số được nhiều cặp đuôi vị trí trỏ tới."),
        Strategy("Vị trí head-tail plurality", "position", _position_plurality("head_tail"), "Top3 số được nhiều cặp đầu-đuôi trỏ tới."),
    ]


def _day_hits(size: int, mode: Mode) -> np.ndarray:
    draws = 1 if mode == "de" else LOTO_DRAWS_PER_DAY
    law = np.zeros(min(size, draws) + 1)
    law[0] = 1.0
    still_out = (size - np.arange(law.size)) / 100.0
    for _ in range(draws):
        moved = law * still_out
        law = law - moved
        law[1:] += moved[:-1]
    return law


def fair_tail(hits: int, sizes: np.ndarray, mode: Mode) -> float:
    kinds, days = np.unique(np.asarray(sizes, dtype=int), return_counts=True)
    laws = [_day_hits(int(size), mode) for size in kinds]
    most = int(sum(int(d) * (law.size - 1) for law, d in zip(laws, days, strict=True)))
    width = 1 << int(most + 1).bit_length()
    spectrum = np.ones(width // 2 + 1, dtype=complex)
    for law, d in zip(laws, days, strict=True):
        spectrum *= np.fft.rfft(law, width) ** int(d)
    total = np.fft.irfft(spectrum, width)[: most + 1]
    return float(np.clip(total[max(0, hits):].sum(), 0.0, 1.0))


def _wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return float("nan"), float("nan")
    p = k / n
    denom = 1.0 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return float((centre - margin) / denom), float((centre + margin) / denom)


def _evaluate_events(
    events: list[tuple[int, set[int]]],
    target: np.ndarray,
    mode: Mode,
) -> dict[str, float | int]:
    rate = baseline_rate(mode)
    hits = day_hits = 0
    sizes: list[int] = []
    for t, picks in events:
        valid = np.array(sorted(n for n in picks if 0 <= n <= 99), dtype=int)
        if valid.size == 0:
            continue
        seen = int(target[t, valid].sum())
        sizes.append(int(valid.size))
        hits += seen
        day_hits += int(seen > 0)
    n_pred = sum(sizes)
    active_days = len(sizes)
    precision = hits / n_pred if n_pred else float("nan")
    ci_low, ci_high = _wilson(hits, n_pred)
    return {
        "active_days": active_days,
        "predicted_numbers": n_pred,
        "hits": hits,
        "expected": n_pred * rate,
        "precision": precision,
        "baseline_rate": rate,
        "lift": precision / rate,
        "effect": precision - rate,
        "p_value": fair_tail(hits, np.array(sizes), mode) if sizes else float("nan"),
        "wilson_ci_low": ci_low,
        "wilson_ci_high": ci_high,
        "day_hit_rate": day_hits / active_days if active_days else float("nan"),
        "avg_picks_per_active_day": n_pred / active_days if active_days else 0.0,
    }


def _target_matrix(two: pd.DataFrame, sparse: pd.DataFrame, mode: Mode) -> np.ndarray:
    if mode == "loto":
        return sparse.drop(columns=["date"]).to_numpy(dtype=int) > 0
    de = (two["special"].to_numpy(dtype=int) % 100).astype(int)
    target = np.zeros((len(two), 100), dtype=bool)
    target[np.arange(len(two)), de] = True
    return target


def gate(table: pd.DataFrame, mode: Mode) -> pd.Series:
    return (
        (table["full_q_value_fdr"] <= GATE_Q)
        & (table["full_lift"] >= MIN_LIFT)
        & (table["full_effect"] >= MIN_EFFECT[mode])
        & (table["recent_lift"] > 1.0)
    )


def evaluate_lab(
    two: pd.DataFrame,
    sparse: pd.DataFrame,
    *,
    mode: Mode,
    warmup: int = 180,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if two.empty or sparse.empty:
        raise ValueError("strategy lab requires non-empty two-digit and sparse histories")
    if "date" not in two.columns or "date" not in sparse.columns:
        raise ValueError("strategy lab histories must contain date columns")

    two_calendar = require_daily_contiguous(
        two["date"], context="strategy lab two-digit history"
    )
    sparse_calendar = require_daily_contiguous(
        sparse["date"], context="strategy lab sparse history"
    )
    if not two_calendar.equals(sparse_calendar):
        raise ValueError("strategy lab two-digit and sparse histories are not date-aligned")

    values = two.drop(columns=["date"]).to_numpy(dtype=int) % 100
    presence = sparse.drop(columns=["date"]).to_numpy(dtype=int) > 0
    if len(values) != len(presence):
        raise ValueError("strategy lab value/presence row count mismatch")

    ctx = StrategyContext(values=values, presence=presence)
    target = _target_matrix(two, sparse, mode)
    strategies = registry()
    last_source_day = len(two) - 2
    first = min(max(30, warmup), max(30, last_source_day - 30))
    split = first + int((last_source_day - first + 1) * (1.0 - RECENT_SHARE))
    split = min(max(first + 20, split), last_source_day - 10)
    rate = baseline_rate(mode)

    all_events: dict[str, list[tuple[int, set[int]]]] = {}
    masks: dict[str, np.ndarray] = {}
    rows: list[dict[str, object]] = []
    for strat in strategies:
        events: list[tuple[int, set[int]]] = []
        mask = np.zeros((len(two), 100), dtype=bool)
        for source_t in range(first, last_source_day + 1):
            picks = strat.predict(ctx, source_t)
            target_t = source_t + 1
            events.append((target_t, picks))
            if target_t >= split + 1:
                valid = [n for n in picks if 0 <= n <= 99]
                if valid:
                    mask[target_t, valid] = True
        all_events[strat.name] = events
        masks[strat.name] = mask
        full = _evaluate_events(events, target, mode)
        recent = _evaluate_events([(t, p) for t, p in events if t >= split + 1], target, mode)
        rows.append(
            {
                "mode": mode,
                "strategy": strat.name,
                "category": strat.category,
                "description": strat.description,
                "warmup_days": first,
                "recent_start_index": split + 1,
                "calendar_start": two_calendar[0].date().isoformat(),
                "calendar_end": two_calendar[-1].date().isoformat(),
                "calendar_contiguous": True,
                **{f"full_{k}": v for k, v in full.items()},
                **{f"recent_{k}": v for k, v in recent.items()},
            }
        )

    table = pd.DataFrame(rows)
    table["full_q_value_fdr"] = bh_fdr(table["full_p_value"].to_numpy(dtype=float))
    table["research_gate_pass"] = gate(table, mode)
    table = table.sort_values(["full_p_value", "strategy"], ignore_index=True, kind="stable")

    agreement_rows: list[dict[str, object]] = []
    for k in range(1, 6):
        n_pred = hits = days = 0
        for target_t in range(split + 1, len(two)):
            votes = np.zeros(100, dtype=int)
            for strat in strategies:
                events = all_events[strat.name]
                pos = target_t - (first + 1)
                if 0 <= pos < len(events):
                    picks = events[pos][1]
                    if 0 < len(picks) <= 10:
                        votes[list(picks)] += 1
            chosen = np.flatnonzero(votes >= k)
            if chosen.size == 0:
                continue
            days += 1
            n_pred += int(chosen.size)
            hits += int(target[target_t, chosen].sum())
        precision = hits / n_pred if n_pred else float("nan")
        agreement_rows.append(
            {
                "mode": mode,
                "min_votes": k,
                "active_days": days,
                "predicted_numbers": n_pred,
                "hits": hits,
                "precision": precision,
                "baseline_rate": rate,
                "lift": precision / rate,
            }
        )
    agreement = pd.DataFrame(agreement_rows)

    div_rows: list[dict[str, object]] = []
    names = [s.name for s in strategies]
    sl = slice(split + 1, len(two))
    for i, a in enumerate(names):
        x = masks[a][sl].ravel()
        for b in names[i + 1 :]:
            y = masks[b][sl].ravel()
            union = int(np.logical_or(x, y).sum())
            inter = int(np.logical_and(x, y).sum())
            jaccard = inter / union if union else 0.0
            if x.std() > 0 and y.std() > 0:
                corr = float(
                    np.corrcoef(x.astype(float), y.astype(float))[0, 1]
                )
            else:
                corr = 0.0
            div_rows.append(
                {
                    "mode": mode,
                    "strategy_a": a,
                    "strategy_b": b,
                    "jaccard": jaccard,
                    "phi_correlation": corr,
                }
            )
    diversity = pd.DataFrame(div_rows).sort_values(
        "phi_correlation", ascending=False, ignore_index=True, kind="stable"
    )
    return table, agreement, diversity


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Standardized deterministic strategy research lab."
    )
    ap.add_argument("--out-dir", default="data/research")
    ap.add_argument("--mode", choices=["loto", "de", "both"], default="both")
    ap.add_argument("--warmup", type=int, default=180)
    args = ap.parse_args()

    lot = Lottery()
    lot.load()
    two = lot.get_2_digits_data().sort_values("date", kind="stable").reset_index(drop=True)
    sparse = lot.get_sparse_data().sort_values("date", kind="stable").reset_index(drop=True)
    if two.empty or sparse.empty:
        raise SystemExit("No data loaded")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    modes = ("loto", "de") if args.mode == "both" else (args.mode,)
    manifest: dict[str, object] = {
        "schema_version": 3,
        "generated_at_utc": datetime.now(UTC)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "anchor_date": pd.to_datetime(two["date"]).max().date().isoformat(),
        "strategy_count": len(registry()),
        "modes": {},
        "production_integration": False,
        "calendar_contract": "daily-contiguous and identical two-digit/sparse date axes",
    }
    for mode in modes:
        table, agreement, diversity = evaluate_lab(
            two,
            sparse,
            mode=mode,
            warmup=max(30, args.warmup),
        )
        table.to_csv(out / f"strategy_lab_{mode}.csv", index=False)
        agreement.to_csv(out / f"strategy_agreement_{mode}.csv", index=False)
        diversity.to_csv(out / f"strategy_diversity_{mode}.csv", index=False)
        manifest["modes"][mode] = {
            "research_gate_pass_count": int(table["research_gate_pass"].sum()),
            "smallest_p_value": float(table["full_p_value"].min()),
            "smallest_q_value_fdr": float(table["full_q_value_fdr"].min()),
        }
    (out / "strategy_lab_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] strategy lab -> {out}")


if __name__ == "__main__":
    main()
