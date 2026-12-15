import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/regional-results.yml"
VN_OFFSET_MIN = 7 * 60
DAY = 24 * 60
RESULTS_FINAL_VN = 18 * 60
OLD_SCHEDULE = ["25 13 * * *"]


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _crons() -> list[str]:
    return [entry["cron"] for entry in _workflow()[True]["schedule"]]


def _slot(cron: str) -> int:
    minute, hour, *rest = cron.split()
    assert minute.isdigit() and hour.isdigit() and rest == ["*", "*", "*"], cron
    return int(hour) * 60 + int(minute)


def _wait_after_results(crons: list[str], delay: int) -> int:
    start = (RESULTS_FINAL_VN - VN_OFFSET_MIN) % DAY
    landed = sorted((_slot(c) + delay - start) % DAY for c in crons)
    return landed[0] if landed else DAY


def test_the_wait_rule_catches_the_single_line_that_ran_next_noon() -> None:
    assert _wait_after_results(OLD_SCHEDULE, 0) == 2 * 60 + 25
    assert _wait_after_results(OLD_SCHEDULE, 17 * 60) > 15 * 60


def test_every_line_fires_at_one_fixed_minute_every_day() -> None:
    crons = _crons()
    assert len(crons) == len(set(crons)) >= 24
    assert not [c for c in crons if int(c.split()[0]) in (0, 30)]


@pytest.mark.parametrize("delay_hours", [0, 4, 8, 13, 15, 17, 21, 23])
def test_whatever_the_github_delay_a_run_lands_within_an_hour_of_the_results(delay_hours: int) -> None:
    assert _wait_after_results(_crons(), delay_hours * 60) <= 60


def test_the_sync_job_runs_only_when_the_gate_says_so() -> None:
    jobs = _workflow()["jobs"]
    due = jobs["due"]
    assert due["outputs"] == {"run": "${{ steps.due.outputs.run }}"}
    assert [step.get("id") for step in due["steps"]].count("due") == 1
    assert due["permissions"] == {"contents": "read"}
    assert jobs["sync"]["needs"] == "due"
    assert jobs["sync"]["if"] == "needs.due.outputs.run == 'true'"
    sparse = due["steps"][0]["with"]["sparse-checkout"].split()
    assert sparse == ["src/core", "data/regions"]


def _gate(tmp_path: Path, event: str, latest: dict[str, str | None]) -> tuple[str, str]:
    step = next(s for s in _workflow()["jobs"]["due"]["steps"] if s.get("id") == "due")
    regions = tmp_path / "data" / "regions"
    regions.mkdir(parents=True, exist_ok=True)
    for region, day in latest.items():
        path = regions / f"{region}.csv"
        if day is None:
            path.unlink(missing_ok=True)
            continue
        path.write_text(
            "date,region,province,prize,position,value,source,fetched_at\n"
            f"2001-01-01,{region},A,ĐB,1,123456,x,t\n{day},{region},A,ĐB,1,123456,x,t\n",
            encoding="utf-8",
        )
    output = tmp_path / "output"
    output.write_text("", encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "GITHUB_EVENT_NAME": event,
           "GITHUB_OUTPUT": str(output)}
    result = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=tmp_path, env=env,
                            capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, result.stderr
    return output.read_text(encoding="utf-8").strip(), result.stdout


@pytest.mark.parametrize("event, latest, want", [
    ("schedule", {"xsmt": "2999-12-31", "xsmn": "2999-12-31"}, "run=false"),
    ("schedule", {"xsmt": "2999-12-31", "xsmn": "2000-01-01"}, "run=true"),
    ("schedule", {"xsmt": "2000-01-01", "xsmn": "2999-12-31"}, "run=true"),
    ("schedule", {"xsmt": "2999-12-31", "xsmn": None}, "run=true"),
    ("push", {"xsmt": "2999-12-31", "xsmn": "2999-12-31"}, "run=true"),
    ("workflow_dispatch", {"xsmt": "2999-12-31", "xsmn": "2999-12-31"}, "run=true"),
])
def test_a_scheduled_run_stops_only_when_both_regions_already_have_the_target_day(
    tmp_path: Path, event: str, latest: dict[str, str | None], want: str,
) -> None:
    output, stdout = _gate(tmp_path, event, latest)
    assert output == want
    assert "Ngày đích " in stdout


def test_a_scheduled_run_stops_on_the_target_day_itself(tmp_path: Path) -> None:
    import sys
    from datetime import datetime
    from zoneinfo import ZoneInfo

    sys.path.insert(0, str(ROOT / "src"))
    from core.regional_domain import required_date

    def target() -> str:
        return required_date(datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))).isoformat()

    before = target()
    output, _ = _gate(tmp_path, "schedule", {"xsmt": before, "xsmn": before})
    if target() == before:
        assert output == "run=false"
