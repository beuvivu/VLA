from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from chatbot.analytics import MAX_ITEMS, MAX_WINDOW_DAYS, MAX_WINDOW_DRAWS, Analytics, AnalyticsError, Window

LOG = logging.getLogger("chatbot.tools")

DEFAULT_WINDOW = Window(draws=30)
Lottery = Literal["xsmb", "xsmt", "xsmn"]
Game = Literal["mega645", "power655", "lotto535"]
DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WindowArgs(Args):
    draws: int | None = Field(default=None, ge=1, le=MAX_WINDOW_DRAWS)
    days: int | None = Field(default=None, ge=1, le=MAX_WINDOW_DAYS)
    start: str | None = Field(default=None, pattern=DATE_PATTERN)
    end: str | None = Field(default=None, pattern=DATE_PATTERN)

    def window(self) -> Window | None:
        if self.draws is None and self.days is None and self.start is None and self.end is None:
            return None
        return Window(self.draws, self.days, self.start, self.end)


class Scoped(Args):
    lottery: Lottery = "xsmb"
    province: str | None = Field(default=None, max_length=40)


class Windowed(Scoped):
    window: WindowArgs = Field(default_factory=WindowArgs)


class Ranked(Windowed):
    k: int = Field(default=10, ge=1, le=MAX_ITEMS)


class ResultsArgs(Scoped):
    date: str | None = Field(default=None, pattern=DATE_PATTERN)


class RankArgs(Ranked):
    order: Literal["most", "least"] = "most"


class AbsenceArgs(Scoped):
    k: int = Field(default=10, ge=1, le=MAX_ITEMS)


class ProfileArgs(Windowed):
    numbers: list[int] = Field(min_length=1, max_length=10)


class CompareArgs(Scoped):
    first: WindowArgs
    second: WindowArgs
    k: int = Field(default=10, ge=1, le=MAX_ITEMS)


class VietlottResultsArgs(Args):
    game: Game = "mega645"
    date: str | None = Field(default=None, pattern=DATE_PATTERN)
    draw_id: int | None = Field(default=None, ge=1)


class VietlottFrequencyArgs(Args):
    game: Game = "mega645"
    last_n: int = Field(default=100, ge=1, le=MAX_WINDOW_DRAWS)
    k: int = Field(default=10, ge=1, le=MAX_ITEMS)


class OddsArgs(Args):
    game: Game = "mega645"


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    model: type[Args]
    run: Callable[[Analytics, Any, list[str]], dict]


def _window(args: Windowed, defaults: list[str]) -> Window:
    window = args.window.window()
    if window is None:
        defaults.append(f"khoảng thời gian: {DEFAULT_WINDOW.describe()} (mặc định)")
        return DEFAULT_WINDOW
    return window


def _results(a: Analytics, x: ResultsArgs, defaults: list[str]) -> dict:
    if x.date is None:
        defaults.append("ngày: kỳ mới nhất trong sổ (mặc định)")
    return a.results(x.lottery, x.date, x.province)


def _compare(a: Analytics, x: CompareArgs, _: list[str]) -> dict:
    first, second = x.first.window(), x.second.window()
    if first is None or second is None:
        raise AnalyticsError("so sánh cần hai khoảng thời gian rõ ràng")
    return a.compare_periods(x.lottery, first, second, x.k, x.province)


def _vietlott_results(a: Analytics, x: VietlottResultsArgs, defaults: list[str]) -> dict:
    if x.date is None and x.draw_id is None:
        defaults.append("kỳ: mới nhất trong sổ (mặc định)")
    return a.vietlott_results(x.game, x.date, x.draw_id)


TOOLS: dict[str, Tool] = {t.name: t for t in (
    Tool("get_results", "Bảng kết quả XSMB/XSMT/XSMN của một ngày; bỏ trống ngày là kỳ mới nhất.", ResultsArgs, _results),
    Tool("frequency_rank", "Xếp hạng số lô tô 00-99 về nhiều nhất hoặc ít nhất trong một khoảng, kèm kỳ vọng và p.",
         RankArgs, lambda a, x, d: a.frequency_rank(x.lottery, _window(x, d), x.k, x.order, x.province)),
    Tool("frequency_table", "Bảng tần suất đủ 100 số 00-99 trong một khoảng.", Windowed,
         lambda a, x, d: a.frequency_table(x.lottery, _window(x, d), x.province)),
    Tool("absence_rank", "Số lô tô lâu chưa về nhất (gan theo kỳ quay) trên toàn sổ, kèm chu kỳ.", AbsenceArgs,
         lambda a, x, d: a.absence_rank(x.lottery, x.k, x.province)),
    Tool("number_profile", "Hồ sơ 1-10 số: số kỳ về, nháy, gan, chu kỳ, lần về gần nhất, giải đã về.", ProfileArgs,
         lambda a, x, d: a.number_profile(x.lottery, x.numbers, _window(x, d), x.province)),
    Tool("head_tail", "Phân bố đầu và đuôi của lô tô trong một khoảng.", Windowed,
         lambda a, x, d: a.head_tail(x.lottery, _window(x, d), x.province)),
    Tool("pair_cooccurrence", "Các cặp số hay cùng về một kỳ, so với cặp may nhất của kỳ quay công bằng.", Ranked,
         lambda a, x, d: a.pair_cooccurrence(x.lottery, _window(x, d), x.k, x.province)),
    Tool("special_stats", "Thống kê hai số cuối giải Đặc Biệt: về nhiều, đầu, đuôi, lâu chưa về, các kỳ gần nhất.",
         Ranked, lambda a, x, d: a.special_stats(x.lottery, _window(x, d), x.k, x.province)),
    Tool("compare_periods", "So sánh tần suất lô tô giữa hai khoảng rời nhau, p hiệu chỉnh Holm.", CompareArgs,
         _compare),
    Tool("vietlott_results", "Kết quả Vietlott Mega 6/45, Power 6/55, Lotto 5/35 theo ngày hoặc mã kỳ.",
         VietlottResultsArgs, _vietlott_results),
    Tool("vietlott_frequency", "Tần suất từng số, tổng, chẵn/lẻ, thấp/cao của N kỳ Vietlott gần nhất.",
         VietlottFrequencyArgs, lambda a, x, d: a.vietlott_frequency(x.game, x.last_n, x.k)),
    Tool("vietlott_odds", "Xác suất trúng chính xác từng hạng giải Vietlott.", OddsArgs,
         lambda a, x, d: a.vietlott_odds(x.game)),
)}


def schemas() -> list[dict]:
    return [{"name": t.name, "description": t.description, "input_schema": t.model.model_json_schema()}
            for t in TOOLS.values()]


def dispatch(analytics: Analytics, name: str, arguments: dict | None) -> dict:
    started = time.perf_counter()
    tool = TOOLS.get(name)
    if tool is None:
        return {"ok": False, "tool": name, "error": f"không có công cụ {name!r}"}
    try:
        parsed = tool.model.model_validate(arguments or {})
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in error.errors())
        return {"ok": False, "tool": name, "error": f"tham số không hợp lệ: {problems}"}
    defaults: list[str] = []
    try:
        result = tool.run(analytics, parsed, defaults)
    except AnalyticsError as error:
        return {"ok": False, "tool": name, "error": str(error)}
    except Exception:
        LOG.exception("công cụ %s lỗi với %s", name, json.dumps(arguments, ensure_ascii=False))
        return {"ok": False, "tool": name, "error": "lỗi nội bộ khi tính; đã ghi nhật ký"}
    LOG.info("công cụ %s xong trong %.1f ms", name, (time.perf_counter() - started) * 1000)
    return {"ok": True, "tool": name, "arguments": parsed.model_dump(), "defaults": defaults, "result": result}
