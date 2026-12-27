from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property

import numpy as np
from scipy import stats

from core import regional_domain, xsmb_domain
from core.time_policy import closed_days
from stats.statistical_corrections import holm

LOTTERIES = ("xsmb", "xsmt", "xsmn")
GAMES = ("mega645", "power655", "lotto535")
MAX_WINDOW_DRAWS = 5000
MAX_WINDOW_DAYS = 4500
MAX_ITEMS = 100
FISHER_TOLERANCE = 1e-7


class AnalyticsError(ValueError):
    pass


@dataclass(frozen=True)
class Window:
    draws: int | None = None
    days: int | None = None
    start: str | None = None
    end: str | None = None

    def describe(self) -> str:
        parts = []
        if self.draws is not None:
            parts.append(f"{self.draws} kỳ gần nhất")
        if self.days is not None:
            parts.append(f"{self.days} ngày gần nhất")
        if self.start is not None:
            parts.append(f"từ {self.start}")
        if self.end is not None:
            parts.append(f"đến {self.end}")
        return ", ".join(parts) or "toàn bộ lịch sử"

    def check(self) -> None:
        if self.draws is not None and not 1 <= self.draws <= MAX_WINDOW_DRAWS:
            raise AnalyticsError(f"số kỳ phải trong 1..{MAX_WINDOW_DRAWS}")
        if self.days is not None and not 1 <= self.days <= MAX_WINDOW_DAYS:
            raise AnalyticsError(f"số ngày phải trong 1..{MAX_WINDOW_DAYS}")
        for value in (self.start, self.end):
            if value is not None:
                try:
                    date.fromisoformat(value)
                except ValueError as error:
                    raise AnalyticsError(f"ngày {value!r} không đúng dạng YYYY-MM-DD") from error


@dataclass
class Series:
    lottery: str
    province: str
    dates: np.ndarray
    provinces: np.ndarray
    keys: list[str]
    tails: np.ndarray
    special: np.ndarray
    categories: list[str]

    @cached_property
    def nhay(self) -> np.ndarray:
        counts = np.zeros((len(self.keys), 100), dtype=np.int64)
        rows = np.repeat(np.arange(len(self.keys)), self.tails.shape[1])
        np.add.at(counts, (rows, self.tails.ravel()), 1)
        return counts

    @cached_property
    def present(self) -> np.ndarray:
        return self.nhay > 0


def _domain(lottery: str):
    return xsmb_domain if lottery == "xsmb" else regional_domain


def loto_rate(lottery: str) -> float:
    return float(_domain(lottery).LOTO_BASELINE_RATE)


def pair_rate(lottery: str) -> float:
    return float(_domain(lottery).PAIR_COOCCURRENCE_RATE)


def slots(lottery: str) -> int:
    return xsmb_domain.LOTO_DRAWS_PER_DAY if lottery == "xsmb" else regional_domain.LOTO_DRAWS_PER_STATION


def _label(n: int) -> str:
    return f"{n:02d}"


def _round(x: float, digits: int = 4) -> float:
    return float(round(float(x), digits))


class Analytics:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._series: dict[tuple[str, str], Series] = {}

    @cached_property
    def info(self) -> dict:
        rows = dict(self.connection.execute("SELECT key, value FROM build_info").fetchall())
        return {
            "source_commit": rows.get("source_commit", "unknown"),
            "built_at": rows.get("built_at", ""),
            "counts": json.loads(rows.get("counts", "{}")),
            "last_dates": json.loads(rows.get("last_dates", "{}")),
        }

    @cached_property
    def provinces(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        query = "SELECT DISTINCT lottery_type, province FROM draw WHERE province != '' ORDER BY 1, 2"
        for lottery, province in self.connection.execute(query):
            out.setdefault(lottery, []).append(province)
        return out

    def _check_lottery(self, lottery: str, province: str | None) -> str:
        if lottery not in LOTTERIES:
            raise AnalyticsError(f"loại xổ số {lottery!r} không có; chọn một trong {LOTTERIES}")
        if province:
            if lottery == "xsmb":
                raise AnalyticsError("XSMB quay một kỳ chung cho cả miền, không chọn đài")
            if province not in self.provinces.get(lottery, []):
                raise AnalyticsError(f"đài {province!r} không có trong sổ {lottery}")
        return province or ""

    def series(self, lottery: str, province: str | None = None) -> Series:
        province = self._check_lottery(lottery, province)
        key = (lottery, province)
        if key in self._series:
            return self._series[key]
        where = "d.lottery_type = ?" + (" AND d.province = ?" if province else "")
        args = (lottery, province) if province else (lottery,)
        draws = self.connection.execute(
            f"SELECT draw_key, draw_date, province FROM draw d WHERE {where} ORDER BY draw_date, province", args
        ).fetchall()
        if not draws:
            raise AnalyticsError(f"chưa có kỳ nào của {lottery} {province}".strip())
        position = {row[0]: i for i, row in enumerate(draws)}
        width = slots(lottery)
        tails = np.full((len(draws), width), -1, dtype=np.int64)
        special = np.full(len(draws), -1, dtype=np.int64)
        filled = np.zeros(len(draws), dtype=np.int64)
        categories: list[str] = []
        rows = self.connection.execute(
            f"SELECT p.draw_key, p.prize_category, p.position, p.two_digit_tail FROM prize_result p "
            f"JOIN draw d ON d.draw_key = p.draw_key WHERE {where} ORDER BY p.draw_key, p.prize_category, p.position",
            args,
        )
        for draw_key, category, pos, tail in rows:
            i = position[draw_key]
            if filled[i] >= width:
                raise AnalyticsError(f"{draw_key} có quá {width} giải")
            tails[i, filled[i]] = tail
            filled[i] += 1
            if category == "DB":
                special[i] = tail
            if len(categories) < width and i == 0:
                categories.append(f"{category}.{pos}")
        if (filled != width).any():
            bad = draws[int(np.flatnonzero(filled != width)[0])][0]
            raise AnalyticsError(f"{bad} không đủ {width} giải")
        series = Series(lottery, province, np.array([r[1] for r in draws]), np.array([r[2] for r in draws]),
                        [r[0] for r in draws], tails, special, categories)
        self._series[key] = series
        return series

    def _mask(self, series: Series, window: Window) -> np.ndarray:
        window.check()
        mask = np.ones(len(series.dates), dtype=bool)
        end = window.end or str(series.dates[-1])
        mask &= series.dates <= end
        if window.start is not None:
            mask &= series.dates >= window.start
        if window.days is not None:
            first = (date.fromisoformat(end) - timedelta(days=window.days - 1)).isoformat()
            mask &= series.dates >= first
        if window.draws is not None:
            chosen = np.flatnonzero(mask)[-window.draws:]
            mask = np.zeros_like(mask)
            mask[chosen] = True
        if not mask.any():
            raise AnalyticsError(f"không có kỳ nào trong khoảng {window.describe()}")
        return mask

    def _meta(self, series: Series, mask: np.ndarray, window: Window) -> dict:
        chosen = series.dates[mask]
        unit = "kỳ" if series.lottery == "xsmb" or series.province else "kỳ đài"
        return {
            "lottery": series.lottery,
            "province": series.province or None,
            "window": window.describe(),
            "draws": int(mask.sum()),
            "unit": unit,
            "first_date": str(chosen[0]),
            "last_date": str(chosen[-1]),
            "data_last_date": str(series.dates[-1]),
            "source_commit": self.info["source_commit"],
        }

    def _frequency_rows(self, series: Series, mask: np.ndarray) -> list[dict]:
        n = int(mask.sum())
        rate = loto_rate(series.lottery)
        hits = series.present[mask].sum(axis=0)
        nhay = series.nhay[mask].sum(axis=0)
        low, high = stats.binom.ppf([0.025, 0.975], n, rate)
        p_values = [float(stats.binomtest(int(h), n, rate).pvalue) for h in hits]
        adjusted = holm(p_values)
        return [
            {
                "number": _label(k),
                "draws_hit": int(hits[k]),
                "nhay": int(nhay[k]),
                "rate": _round(hits[k] / n),
                "expected_draws_hit": _round(n * rate, 2),
                "fair_range_95": [int(low), int(high)],
                "p_value": _round(p_values[k], 6),
                "p_holm": _round(adjusted[k], 6),
            }
            for k in range(100)
        ]

    def frequency_table(self, lottery: str, window: Window, province: str | None = None) -> dict:
        series = self.series(lottery, province)
        mask = self._mask(series, window)
        rows = self._frequency_rows(series, mask)
        return {"meta": self._meta(series, mask, window), "baseline_rate": _round(loto_rate(lottery), 6),
                "rows": rows, "significant_after_holm": [r["number"] for r in rows if r["p_holm"] < 0.05]}

    def frequency_rank(self, lottery: str, window: Window, k: int = 10, order: str = "most",
                       province: str | None = None) -> dict:
        if order not in ("most", "least"):
            raise AnalyticsError("order phải là 'most' hoặc 'least'")
        k = _check_k(k)
        table = self.frequency_table(lottery, window, province)
        sign = -1 if order == "most" else 1
        ranked = sorted(table["rows"], key=lambda r: (sign * r["draws_hit"], sign * r["nhay"], r["number"]))
        return {**{key: table[key] for key in ("meta", "baseline_rate", "significant_after_holm")},
                "order": order, "items": ranked[:k]}

    def _gap_rows(self, series: Series) -> list[dict]:
        n = len(series.dates)
        rate = loto_rate(series.lottery)
        out = []
        for k in range(100):
            where = np.flatnonzero(series.present[:, k])
            if where.size == 0:
                out.append({"number": _label(k), "current_gap": n, "last_date": None, "max_gap": n,
                            "mean_gap": None, "median_gap": None, "appearances": 0})
                continue
            gaps = np.diff(where)
            between = gaps - 1
            current = n - 1 - int(where[-1])
            longest = max(int(between.max()) if between.size else 0, int(where[0]), current)
            chance = (1.0 - rate) ** current
            out.append({
                "number": _label(k),
                "current_gap": current,
                "last_date": str(series.dates[where[-1]]),
                "max_gap": longest,
                "mean_cycle": _round(gaps.mean(), 2) if gaps.size else None,
                "median_cycle": _round(float(np.median(gaps)), 2) if gaps.size else None,
                "min_cycle": int(gaps.min()) if gaps.size else None,
                "appearances": int(where.size),
                "fair_chance_of_this_gap": _round(chance, 6),
                "fair_chance_any_of_100": _round(1.0 - (1.0 - chance) ** 100, 6),
            })
        return out

    def absence_rank(self, lottery: str, k: int = 10, province: str | None = None) -> dict:
        k = _check_k(k)
        series = self.series(lottery, province)
        mask = np.ones(len(series.dates), dtype=bool)
        rows = sorted(self._gap_rows(series), key=lambda r: (-r["current_gap"], r["number"]))
        return {"meta": self._meta(series, mask, Window()), "gap_unit": "kỳ",
                "expected_cycle": _round(1.0 / loto_rate(lottery), 2), "items": rows[:k]}

    def number_profile(self, lottery: str, numbers: list[int], window: Window,
                       province: str | None = None) -> dict:
        wanted = _check_numbers(numbers)
        series = self.series(lottery, province)
        mask = self._mask(series, window)
        table = self._frequency_rows(series, mask)
        gaps = self._gap_rows(series)
        idx = np.flatnonzero(mask)
        items = []
        for n in wanted:
            seen = idx[series.present[idx, n]]
            positions: dict[str, int] = {}
            for i in seen:
                for slot in np.flatnonzero(series.tails[i] == n):
                    name = series.categories[slot].split(".")[0]
                    positions[name] = positions.get(name, 0) + 1
            items.append({
                **table[n],
                **{key: gaps[n][key] for key in gaps[n] if key != "number"},
                "recent_dates": [str(series.dates[i]) for i in seen[-5:][::-1]],
                "by_prize": dict(sorted(positions.items())),
            })
        out = {"meta": self._meta(series, mask, window), "baseline_rate": _round(loto_rate(lottery), 6),
               "items": items}
        if len(wanted) == 2:
            a, b = wanted
            both = int((series.present[mask, a] & series.present[mask, b]).sum())
            out["together"] = {"draws_both": both,
                               "expected_draws_both": _round(int(mask.sum()) * pair_rate(lottery), 2)}
        return out

    def head_tail(self, lottery: str, window: Window, province: str | None = None) -> dict:
        series = self.series(lottery, province)
        mask = self._mask(series, window)
        tails = series.tails[mask].ravel()
        total = int(tails.size)
        out = {"meta": self._meta(series, mask, window), "loto_count": total}
        for name, digits in (("head", tails // 10), ("tail", tails % 10)):
            counts = np.bincount(digits, minlength=10)
            p = float(stats.chisquare(counts).pvalue)
            out[name] = {"counts": {str(d): int(counts[d]) for d in range(10)}, "expected_each": _round(total / 10, 2),
                         "chi_square_p_approx": _round(p, 6)}
        return out

    def pair_cooccurrence(self, lottery: str, window: Window, k: int = 10, province: str | None = None) -> dict:
        k = _check_k(k)
        series = self.series(lottery, province)
        mask = self._mask(series, window)
        present = series.present[mask].astype(np.int64)
        together = present.T @ present
        n = int(mask.sum())
        a, b = np.triu_indices(100, 1)
        counts = together[a, b]
        order = np.lexsort((b, a, -counts))[:k]
        expected = n * pair_rate(lottery)
        luckiest, band = xsmb_domain.pair_chance_maximum(n, rate=pair_rate(lottery))
        return {
            "meta": self._meta(series, mask, window),
            "expected_draws_both": _round(expected, 2),
            "fair_luckiest_pair_mean": _round(luckiest, 2),
            "fair_luckiest_pair_90": list(band),
            "items": [{"pair": [_label(int(a[i])), _label(int(b[i]))], "draws_both": int(counts[i])} for i in order],
        }

    def special_stats(self, lottery: str, window: Window, k: int = 10, province: str | None = None) -> dict:
        k = _check_k(k)
        series = self.series(lottery, province)
        if lottery != "xsmb" and not province:
            raise AnalyticsError("Đặc Biệt miền Trung/Nam phải chọn một đài")
        mask = self._mask(series, window)
        special = series.special[mask]
        n = int(special.size)
        counts = np.bincount(special, minlength=100)
        order = sorted(range(100), key=lambda x: (-counts[x], x))[:k]
        last_seen = {}
        for i, value in enumerate(series.special):
            last_seen[int(value)] = i
        total = len(series.special)
        gaps = sorted(((total - 1 - last_seen.get(x, -1)), x) for x in range(100))[::-1][:k]
        heads = np.bincount(special // 10, minlength=10)
        tails = np.bincount(special % 10, minlength=10)
        recent = [{"date": str(d), "special_tail": _label(int(v))} for d, v in
                  zip(series.dates[mask][-k:][::-1], special[-k:][::-1], strict=True)]
        return {
            "meta": self._meta(series, mask, window),
            "baseline_rate": xsmb_domain.DE_BASELINE_RATE,
            "expected_each": _round(n / 100, 3),
            "top": [{"number": _label(x), "count": int(counts[x])} for x in order],
            "head_counts": {str(d): int(heads[d]) for d in range(10)},
            "tail_counts": {str(d): int(tails[d]) for d in range(10)},
            "longest_absent": [{"number": _label(x), "current_gap": int(g)} for g, x in gaps],
            "recent": recent,
        }

    def compare_periods(self, lottery: str, first: Window, second: Window, k: int = 10,
                        province: str | None = None) -> dict:
        k = _check_k(k)
        series = self.series(lottery, province)
        mask_a, mask_b = self._mask(series, first), self._mask(series, second)
        if (mask_a & mask_b).any():
            raise AnalyticsError("hai giai đoạn chồng lên nhau; chọn hai khoảng rời nhau")
        n_a, n_b = int(mask_a.sum()), int(mask_b.sum())
        hit_a, hit_b = series.present[mask_a].sum(axis=0), series.present[mask_b].sum(axis=0)
        p_values = [fisher_two_sided(int(hit_a[x]), n_a, int(hit_b[x]), n_b) for x in range(100)]
        adjusted = holm(p_values)
        change = hit_b / n_b - hit_a / n_a
        order = sorted(range(100), key=lambda x: (-abs(change[x]), x))[:k]
        return {
            "first": self._meta(series, mask_a, first),
            "second": self._meta(series, mask_b, second),
            "items": [{"number": _label(x), "rate_first": _round(hit_a[x] / n_a), "rate_second": _round(hit_b[x] / n_b),
                       "change": _round(change[x]), "p_value": _round(p_values[x], 6), "p_holm": _round(adjusted[x], 6)}
                      for x in order],
            "significant_after_holm": [_label(x) for x in range(100) if adjusted[x] < 0.05],
        }

    def results(self, lottery: str, day: str | None = None, province: str | None = None) -> dict:
        province = self._check_lottery(lottery, province) if lottery in LOTTERIES else None
        if lottery in GAMES:
            return self.vietlott_results(lottery, day)
        if day is None:
            day = self.info["last_dates"].get(lottery)
        Window(start=day).check()
        where = "lottery_type = ? AND draw_date = ?" + (" AND province = ?" if province else "")
        args = (lottery, day, province) if province else (lottery, day)
        draws = self.connection.execute(f"SELECT draw_key, province, station FROM draw WHERE {where} ORDER BY province",
                                        args).fetchall()
        if not draws:
            if lottery == "xsmb" and day in closed_days():
                raise AnalyticsError(f"ngày {day} XSMB nghỉ quay (Tết), không có kết quả")
            raise AnalyticsError(f"không có kỳ {lottery} ngày {day} trong sổ")
        boards = []
        for draw_key, prov, station in draws:
            prizes: dict[str, list[str]] = {}
            loto = []
            for category, number, tail in self.connection.execute(
                "SELECT prize_category, prize_number, two_digit_tail FROM prize_result WHERE draw_key = ? "
                "ORDER BY CASE prize_category WHEN 'DB' THEN 0 ELSE 1 END, prize_category, position", (draw_key,)
            ):
                prizes.setdefault(category, []).append(number)
                loto.append(_label(tail))
            boards.append({"province": prov or None, "station": station or None, "prizes": prizes,
                           "loto": sorted(loto)})
        return {"lottery": lottery, "date": day, "boards": boards, "source_commit": self.info["source_commit"]}

    def _vietlott(self, game: str) -> tuple[list[tuple[int, str]], np.ndarray, np.ndarray]:
        if game not in GAMES:
            raise AnalyticsError(f"sản phẩm {game!r} không có; chọn một trong {GAMES}")
        draws = self.connection.execute(
            "SELECT draw_key, draw_id, draw_date FROM draw WHERE lottery_type = ? ORDER BY draw_id", (game,)
        ).fetchall()
        position = {row[0]: i for i, row in enumerate(draws)}
        width = 5 if game == "lotto535" else 6
        main = np.zeros((len(draws), width), dtype=np.int64)
        bonus = np.zeros(len(draws), dtype=np.int64)
        for draw_key, ord_, number, is_bonus in self.connection.execute(
            "SELECT n.draw_key, n.ord, n.number, n.is_bonus FROM vietlott_numbers n JOIN draw d USING (draw_key) "
            "WHERE d.lottery_type = ?", (game,)
        ):
            if is_bonus:
                bonus[position[draw_key]] = number
            else:
                main[position[draw_key], ord_] = number
        return [(r[1], r[2]) for r in draws], main, bonus

    def vietlott_results(self, game: str, day: str | None = None, draw_id: int | None = None) -> dict:
        meta, main, bonus = self._vietlott(game)
        if draw_id is not None:
            chosen = [i for i, (d, _) in enumerate(meta) if d == draw_id]
        elif day is not None:
            chosen = [i for i, (_, when) in enumerate(meta) if when == day]
        else:
            chosen = [len(meta) - 1]
        if not chosen:
            raise AnalyticsError(f"không có kỳ {game} như đã hỏi trong sổ")
        out = []
        for i in chosen:
            key = f"{game}:{meta[i][0]}"
            prizes = {tier: {"winners": w, "value": v} for tier, w, v in self.connection.execute(
                "SELECT prize_tier, winner_count, prize_value FROM vietlott_prize WHERE draw_key = ? ORDER BY prize_tier",
                (key,))}
            out.append({"draw_id": meta[i][0], "date": meta[i][1], "numbers": [int(x) for x in main[i]],
                        "bonus": int(bonus[i]) if bonus[i] else None, "prizes": prizes})
        return {"game": game, "draws": out, "source_commit": self.info["source_commit"]}

    def vietlott_frequency(self, game: str, last_n: int | None = 100, k: int = 10) -> dict:
        from vietlott_engine.core.games import get_game
        k = _check_k(k)
        meta, main, bonus = self._vietlott(game)
        if last_n is not None and last_n < 1:
            raise AnalyticsError("số kỳ phải từ 1 trở lên")
        note = None
        if last_n is not None and last_n > len(meta):
            note = f"sổ chỉ có {len(meta)} kỳ; dùng cả {len(meta)} kỳ"
            last_n = len(meta)
        rows = slice(-last_n, None) if last_n else slice(None)
        spec = get_game(game)
        pool, width = spec.pool_size, spec.pick
        chosen, chosen_bonus = main[rows], bonus[rows]
        n = len(chosen)
        counts = np.bincount(chosen.ravel(), minlength=pool + 1)[1:]
        expected = n * width / pool
        order_most = sorted(range(pool), key=lambda x: (-counts[x], x))[:k]
        order_least = sorted(range(pool), key=lambda x: (counts[x], x))[:k]
        p = float(stats.chisquare(counts).pvalue)
        sums = chosen.sum(axis=1)
        odd = (chosen % 2 == 1).sum(axis=1)
        low = (chosen <= pool // 2).sum(axis=1)
        odd_pool = (pool + 1) // 2
        low_pool = pool // 2
        combos: dict[tuple[int, ...], int] = {}
        for row in main:
            combos[tuple(int(x) for x in row)] = combos.get(tuple(int(x) for x in row), 0) + 1
        out = {
            "game": game,
            "draws": n,
            "first": {"draw_id": meta[-n][0], "date": meta[-n][1]},
            "last": {"draw_id": meta[-1][0], "date": meta[-1][1]},
            "expected_each": _round(expected, 2),
            "most": [{"number": x + 1, "count": int(counts[x])} for x in order_most],
            "least": [{"number": x + 1, "count": int(counts[x])} for x in order_least],
            "uniformity_chi_square_p": _round(p, 6),
            "sum": {"mean": _round(sums.mean(), 2), "theory_mean": _round(width * (pool + 1) / 2, 2),
                    "min": int(sums.min()), "max": int(sums.max())},
            "odd_count": {"observed": {str(j): int((odd == j).sum()) for j in range(width + 1)},
                          "theory": {str(j): _round(stats.hypergeom.pmf(j, pool, odd_pool, width) * n, 2)
                                     for j in range(width + 1)}},
            "low_count": {"low_is": f"1..{low_pool}",
                          "observed": {str(j): int((low == j).sum()) for j in range(width + 1)},
                          "theory": {str(j): _round(stats.hypergeom.pmf(j, pool, low_pool, width) * n, 2)
                                     for j in range(width + 1)}},
            "repeated_combinations_all_history": sum(1 for c in combos.values() if c > 1),
            "note": note,
        }
        if spec.has_bonus:
            bonus_pool = spec.bonus_pool_size or pool
            bcounts = np.bincount(chosen_bonus, minlength=bonus_pool + 1)[1:]
            out["bonus"] = {"expected_each": _round(n / bonus_pool, 2),
                            "most": [{"number": x + 1, "count": int(bcounts[x])}
                                     for x in sorted(range(bonus_pool), key=lambda x: (-bcounts[x], x))[:k]]}
        return out

    def vietlott_odds(self, game: str) -> dict:
        from vietlott_engine.core.games import get_game
        if game not in GAMES:
            raise AnalyticsError(f"sản phẩm {game!r} không có; chọn một trong {GAMES}")
        spec = get_game(game)
        tiers = spec.tier_probabilities
        return {"game": game, "combinations": int(spec.total_combinations),
                "tiers": [{"tier": name, "probability": float(p), "one_in": _round(1.0 / p, 1) if p > 0 else None}
                          for name, p in tiers.items()],
                "any_prize": float(spec.p_any_prize)}


def _log_choose(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def fisher_two_sided(a: int, n_a: int, b: int, n_b: int) -> float:
    total, hits = n_a + n_b, a + b
    if hits in (0, total):
        return 1.0
    low, high = max(0, hits - n_b), min(hits, n_a)
    whole = _log_choose(total, hits)
    logs = [_log_choose(n_a, x) + _log_choose(n_b, hits - x) - whole for x in range(low, high + 1)]
    limit = logs[a - low] + FISHER_TOLERANCE
    return min(1.0, sum(math.exp(v) for v in logs if v <= limit))


def _check_k(k: int) -> int:
    if not isinstance(k, int) or not 1 <= k <= MAX_ITEMS:
        raise AnalyticsError(f"số dòng trả về phải trong 1..{MAX_ITEMS}")
    return k


def _check_numbers(numbers: list[int]) -> list[int]:
    if not numbers or len(numbers) > 10:
        raise AnalyticsError("hỏi từ 1 đến 10 số")
    out = []
    for n in numbers:
        if not isinstance(n, int) or not 0 <= n <= 99:
            raise AnalyticsError(f"số {n!r} phải trong 00..99")
        if n not in out:
            out.append(n)
    return out

