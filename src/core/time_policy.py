from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from core.paths import REPO_ROOT


VIETNAM_TIMEZONE = "Asia/Ho_Chi_Minh"
VIETNAM_TZ = ZoneInfo(VIETNAM_TIMEZONE)
VIETNAM_UTC_OFFSET_HOURS = 7
DEFAULT_DRAW_CUTOFF = time(18, 35)
NON_DRAW_DAYS = REPO_ROOT / "data" / "non_draw_days.json"


def now_vietnam() -> datetime:

    return datetime.now(VIETNAM_TZ)


def vietnam_date(now: datetime | None = None) -> date:

    current = now or now_vietnam()
    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return current.astimezone(VIETNAM_TZ).date()


@lru_cache(maxsize=1)
def closed_days() -> frozenset[str]:
    if not NON_DRAW_DAYS.exists():
        return frozenset()
    payload = json.loads(NON_DRAW_DAYS.read_text(encoding="utf-8"))
    return frozenset(payload.get("ngay_khong_quay", ()))


def _nearest_draw_day(day: date, step: int, closed: frozenset[str] | None) -> date:
    skipped = closed_days() if closed is None else closed
    for offset in range(366):
        candidate = day + timedelta(days=step * offset)
        if candidate.isoformat() not in skipped:
            return candidate
    raise ValueError(f"không có kỳ quay nào trong một năm quanh {day}")


def next_draw_day(last: date, closed: frozenset[str] | None = None) -> date:
    return _nearest_draw_day(last + timedelta(days=1), 1, closed)


def latest_draw_day(until: date, closed: frozenset[str] | None = None) -> date:
    return _nearest_draw_day(until, -1, closed)


def missed_draws(last: date, until: date, closed: frozenset[str] | None = None) -> int:
    skipped = closed_days() if closed is None else closed
    return sum((last + timedelta(days=offset)).isoformat() not in skipped
               for offset in range(1, (until - last).days + 1))


def latest_complete_draw_date(
    *, now: datetime, cutoff: time = DEFAULT_DRAW_CUTOFF, closed: frozenset[str] | None = None
) -> date:

    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(VIETNAM_TZ)
    target = local.date()
    if local.time().replace(tzinfo=None) < cutoff:
        target -= timedelta(days=1)
    return latest_draw_day(target, closed)


def utc_cron_for_vietnam(local_hour: int, local_minute: int) -> str:

    if not (0 <= local_hour <= 23 and 0 <= local_minute <= 59):
        raise ValueError("Vietnam local time must be a valid HH:MM")
    total = local_hour * 60 + local_minute - VIETNAM_UTC_OFFSET_HOURS * 60
    total %= 24 * 60
    utc_hour, utc_minute = divmod(total, 60)
    return f"{utc_minute} {utc_hour} * * *"


def iso_local(now: datetime | None = None) -> str:

    current = (now or now_vietnam()).astimezone(VIETNAM_TZ)
    return current.isoformat(timespec="seconds")


def iso_utc(now: datetime | None = None) -> str:

    current = (now or now_vietnam()).astimezone(UTC)
    return current.isoformat(timespec="seconds").replace("+00:00", "Z")
