import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/live-results.yml"
VN_OFFSET_MIN = 7 * 60
DAY = 24 * 60
OLD_SCHEDULE = ["19 1 * * *", "2 2 * * *", "47 2 * * *", "29 3 * * *", "11 4 * * *",
                "53 4 * * *", "37 5 * * *", "17 6 * * *", "7 11 * * *"]


def _crons() -> list[str]:
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return [entry["cron"] for entry in document[True]["schedule"]]


def _waiting_window_utc() -> tuple[int, int]:
    text = WORKFLOW.read_text(encoding="utf-8")
    start = re.search(r"window_start_min=\$\(\((\d+) \* 60 \+ (\d+)\)\)", text)
    wait = re.search(r"max_wait_seconds=\$\(\((\d+) \* 60\)\)", text)
    assert start and wait
    end_vn = int(start.group(1)) * 60 + int(start.group(2))
    return (end_vn - int(wait.group(1)) - VN_OFFSET_MIN) % DAY, (end_vn - VN_OFFSET_MIN) % DAY


def _slot(cron: str) -> int:
    minute, hour, *rest = cron.split()
    assert minute.isdigit() and hour.isdigit() and rest == ["*", "*", "*"], cron
    return int(hour) * 60 + int(minute)


def _landed(crons: list[str], delay: int, window: tuple[int, int]) -> int:
    start, end = window
    return sum(1 for cron in crons if (_slot(cron) + delay - start) % DAY < (end - start) % DAY)


def _fewest_landing_in_window(crons: list[str], window: tuple[int, int]) -> tuple[int, int]:
    return min((_landed(crons, delay, window), delay) for delay in range(DAY))


def test_the_waiting_window_is_read_from_the_workflow() -> None:
    assert _waiting_window_utc() == (7 * 60 + 8, 11 * 60 + 8)


def test_the_window_rule_catches_a_schedule_with_a_hole() -> None:
    window = _waiting_window_utc()
    assert _landed(OLD_SCHEDULE, 5 * 60, window) >= 4
    assert _landed(OLD_SCHEDULE, 17 * 60, window) == 0
    assert _fewest_landing_in_window(OLD_SCHEDULE, window)[0] == 0


def test_every_line_fires_at_one_fixed_minute_every_day() -> None:
    crons = _crons()
    assert len(crons) == len(set(crons)) >= 24
    assert all(_slot(c) >= 0 for c in crons)
    assert not [c for c in crons if int(c.split()[0]) in (0, 30)]


def test_whatever_the_github_delay_several_runs_land_before_the_draw() -> None:
    landed, delay = _fewest_landing_in_window(_crons(), _waiting_window_utc())
    assert landed >= 4, f"trễ {delay // 60} giờ {delay % 60} phút chỉ còn {landed} lượt chờ khung quay"


@pytest.mark.parametrize("delay_hours", [0, 4, 8, 13, 17, 23])
def test_measured_delays_leave_no_evening_without_a_run(delay_hours: int) -> None:
    after_draw = (18 * 60 + 15 - VN_OFFSET_MIN, DAY - VN_OFFSET_MIN)
    landed = sorted((_slot(c) + delay_hours * 60) % DAY for c in _crons())
    evening = [m for m in landed if after_draw[0] <= m < after_draw[1]]
    gaps = [b - a for a, b in zip([after_draw[0], *evening], [*evening, after_draw[1]], strict=True)]
    assert max(gaps) <= 60
