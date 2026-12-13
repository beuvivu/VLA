from __future__ import annotations

from datetime import date, timedelta

from vietlott_engine.core.games import GameSpec
from vietlott_engine.core.models import Draw


def scheduled_days(spec: GameSpec, after: date, through: date) -> int:
    if through <= after:
        return 0
    weekdays = set(spec.draw_weekdays) if spec.draw_weekdays else set(range(7))
    days = (through - after).days
    whole, rest = divmod(days, 7)
    count = whole * len(weekdays)
    start = after + timedelta(days=1)
    count += sum((start + timedelta(days=k)).weekday() in weekdays for k in range(rest))
    return count


def capacity(spec: GameSpec, earlier: Draw, later_date: date) -> int:
    if later_date < earlier.draw_date:
        return -1
    per_day = max(1, spec.draws_per_day)
    return per_day * scheduled_days(spec, earlier.draw_date, later_date) + per_day - 1


def follows(spec: GameSpec, earlier: Draw, later: Draw) -> bool:
    if later.draw_id <= earlier.draw_id:
        return True
    return later.draw_id - earlier.draw_id <= capacity(spec, earlier, later.draw_date)


def implausible(spec: GameSpec, draw: Draw, before: Draw | None, after: Draw | None = None) -> str | None:
    if spec.draw_weekdays and draw.draw_date.weekday() not in spec.draw_weekdays:
        return f"#{draw.draw_id} dated {draw.draw_date} falls on no scheduled draw day"
    if before is not None and not follows(spec, before, draw):
        return (f"#{draw.draw_id} dated {draw.draw_date} cannot follow #{before.draw_id} "
                f"dated {before.draw_date}")
    if after is not None and not follows(spec, draw, after):
        return (f"#{draw.draw_id} dated {draw.draw_date} cannot precede #{after.draw_id} "
                f"dated {after.draw_date}")
    return None
