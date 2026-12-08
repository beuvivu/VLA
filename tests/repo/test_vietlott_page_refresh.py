from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def _workflow(name: str) -> dict:
    return yaml.safe_load((ROOT / ".github/workflows" / name).read_text(encoding="utf-8"))


def test_page_refresh_follows_both_engine_workflows_without_a_cycle() -> None:
    document = _workflow("vietlott-results.yml")
    trigger = document[True]["workflow_run"]
    upstream = {_workflow(name)["name"] for name in ("vlm-results.yml", "vlm-update.yml")}
    assert set(trigger["workflows"]) == upstream
    assert document["name"] not in trigger["workflows"]
    assert trigger["types"] == ["completed"]
    assert trigger["branches"] == ["main"]
    checkout = next(s for s in document["jobs"]["build"]["steps"]
                    if str(s.get("uses", "")).startswith("actions/checkout"))
    assert "github.event.repository.default_branch" in checkout["with"]["ref"]


@pytest.mark.parametrize("event,conclusion,branch,repo,allowed", [
    ("workflow_run", "success", "main", "beuvivu/VLA", True),
    ("workflow_run", "failure", "main", "beuvivu/VLA", True),
    ("workflow_run", "cancelled", "main", "beuvivu/VLA", False),
    ("workflow_run", "skipped", "main", "beuvivu/VLA", False),
    ("workflow_run", "success", "feature", "beuvivu/VLA", False),
    ("workflow_run", "failure", "feature", "beuvivu/VLA", False),
    ("workflow_run", "success", "main", "someone/VLA", False),
    ("workflow_run", "failure", "main", "someone/VLA", False),
    ("push", None, None, None, True),
    ("schedule", None, None, None, True),
    ("workflow_dispatch", None, None, None, True),
])
def test_actual_build_guard_accepts_trusted_completed_updates_or_direct_events(
    event: str, conclusion: str | None, branch: str | None, repo: str | None, allowed: bool,
) -> None:
    guard = _workflow("vietlott-results.yml")["jobs"]["build"]["if"]
    expression = guard.replace("&&", " and ").replace("||", " or ")
    github = SimpleNamespace(event_name=event, repository="beuvivu/VLA", event=SimpleNamespace(
        repository=SimpleNamespace(default_branch="main"),
        workflow_run=SimpleNamespace(conclusion=conclusion, head_branch=branch,
                                     head_repository=SimpleNamespace(full_name=repo)),
    ))
    assert eval(expression, {"__builtins__": {}}, {"github": github}) is allowed


def test_results_sync_has_on_time_triggers_that_follow_the_externally_scheduled_xsmb_run() -> None:
    triggers = _workflow("vlm-results.yml")[True]
    assert triggers["repository_dispatch"]["types"] == ["vietlott-results"]
    follow = triggers["workflow_run"]
    assert follow["workflows"] == [_workflow("update-data.yml")["name"]]
    assert follow["types"] == ["completed"] and follow["branches"] == ["main"]
    upstream = (_workflow("update-data.yml")[True].get("workflow_run") or {}).get("workflows", [])
    assert _workflow("vlm-results.yml")["name"] not in upstream


@pytest.mark.parametrize("event,branch,repo,allowed", [
    ("workflow_run", "main", "beuvivu/VLA", True),
    ("workflow_run", "feature", "beuvivu/VLA", False),
    ("workflow_run", "main", "someone/VLA", False),
    ("repository_dispatch", None, None, True),
    ("schedule", None, None, True),
    ("workflow_dispatch", None, None, True),
])
def test_results_sync_only_follows_xsmb_runs_of_this_repository_main(event: str, branch: str | None,
                                                                       repo: str | None, allowed: bool) -> None:
    guard = _workflow("vlm-results.yml")["jobs"]["results"]["if"]
    expression = guard.replace("&&", " and ").replace("||", " or ")
    github = SimpleNamespace(event_name=event, repository="beuvivu/VLA", event=SimpleNamespace(
        repository=SimpleNamespace(default_branch="main"),
        workflow_run=SimpleNamespace(head_branch=branch, head_repository=SimpleNamespace(full_name=repo)),
    ))
    assert eval(expression, {"__builtins__": {}}, {"github": github}) is allowed


def _fires_once_a_day(cron: str) -> bool:
    minute, hour, *rest = cron.split()
    return minute.isdigit() and hour.isdigit() and rest == ["*", "*", "*"]


def _largest_gap_minutes(crons: list[str]) -> int:
    slots = sorted(int(c.split()[1]) * 60 + int(c.split()[0]) for c in crons)
    return max(b - a for a, b in zip(slots, [*slots[1:], slots[0] + 24 * 60]))


@pytest.mark.parametrize("cron,once", [
    ("13 5 * * *", True),
    ("*/10 23,0-15 * * *", False),
    ("17 16-22 * * *", False),
    ("13,43 * * * *", False),
    ("13 5 * * 1-5", False),
])
def test_a_daily_slot_is_one_minute_of_one_hour_every_day(cron: str, once: bool) -> None:
    assert _fires_once_a_day(cron) is once


def test_the_gap_rule_wraps_around_midnight() -> None:
    assert _largest_gap_minutes(["13 0 * * *", "43 23 * * *"]) == 23 * 60 + 30
    assert _largest_gap_minutes([f"{m} {h} * * *" for h in range(24) for m in (13, 43)]) == 30


def test_results_sync_schedule_is_one_daily_line_per_half_hour_slot() -> None:
    crons = [entry["cron"] for entry in _workflow("vlm-results.yml")[True]["schedule"]]
    assert crons and all(_fires_once_a_day(c) for c in crons)
    assert len(set(crons)) == len(crons)
    assert _largest_gap_minutes(crons) <= 30
    assert not [c for c in crons if int(c.split()[0]) in (0, 30)]
