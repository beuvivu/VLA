import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
PRODUCTS = ("mega645", "power655", "lotto535", "max3d", "max3dpro", "keno", "bingo18")
FORGET = "Bỏ giờ hẹn khi lượt này hỏng để lượt sau vẫn chạy thật"
SAVE = "Lưu trạng thái"
CALL_PAGES = "Gọi dựng trang khi vừa ghi dữ liệu mới"


def _workflow(name: str) -> dict:
    return yaml.safe_load((ROOT / ".github/workflows" / name).read_text(encoding="utf-8"))


def _steps(job: str) -> list[dict]:
    return _workflow("vlm-results.yml")["jobs"][job]["steps"]


def _step(job: str, key: str) -> dict:
    (found,) = [step for step in _steps(job) if key in (step.get("id"), step.get("name"))]
    return found


def _runs_when(condition: str, state: str, **values: str) -> bool:
    text = re.sub(r"^\$\{\{(.*)\}\}$", r"\1", condition.strip())
    for name, value in values.items():
        text = text.replace(name.replace("__", "."), repr(value))
    text = re.sub(r"!(?!=)", " not ", text.replace("&&", " and ").replace("||", " or "))
    functions = {"always": lambda: True, "failure": lambda: state == "failure", "cancelled": lambda: state == "cancelled"}
    explicit = any(f"{name}()" in text for name in functions)
    return bool(eval(text, {"__builtins__": {}}, functions)) and (explicit or state == "success")


def _bash(step: dict, cwd: Path, **env: str) -> subprocess.CompletedProcess[str]:
    (cwd / "bin").mkdir(exist_ok=True)
    for name, flags in (("python3", "-I -S"), ("python", "-I -S")):
        shim = cwd / "bin" / name
        shim.write_text(f'#!/bin/bash\nexec "{sys.executable}" {flags} "$@"\n', encoding="utf-8")
        shim.chmod(0o755)
    return subprocess.run(["bash", "-e", "-c", step["run"]], cwd=cwd, capture_output=True, text=True, timeout=60, check=False,
                          env={**os.environ, "PATH": f"{cwd / 'bin'}{os.pathsep}{os.environ['PATH']}", **env})


def test_the_page_build_has_one_daily_timer_and_no_chain_of_its_own() -> None:
    document = _workflow("vietlott-results.yml")
    triggers = document[True]
    assert set(triggers) == {"schedule", "workflow_dispatch", "push"}
    assert len(triggers["schedule"]) == 1
    assert "if" not in document["jobs"]["build"]
    checkout = next(s for s in document["jobs"]["build"]["steps"] if str(s.get("uses", "")).startswith("actions/checkout"))
    assert checkout["with"] == {"ref": "${{ github.ref }}"}


def test_the_page_build_is_called_last_after_the_ledger_and_the_state_are_safe() -> None:
    names = [step.get("name") for step in _steps("results")]
    order = [names.index(name) for name in ("Giữ kết quả đã xác thực trong repo", FORGET, SAVE, CALL_PAGES)]
    assert order == sorted(order)
    assert _step("results", "persist")["run"] == "python scripts/persist_site.py persist"


@pytest.mark.parametrize(("state", "committed", "called"), [
    ("success", "true", True), ("failure", "true", True), ("cancelled", "true", False),
    ("success", "false", False), ("failure", "", False), ("success", "", False),
])
def test_the_pages_are_rebuilt_only_after_new_data_was_committed(state: str, committed: str, called: bool) -> None:
    condition = _step("results", CALL_PAGES)["if"]
    assert _runs_when(condition, state, steps__persist__outputs__committed=committed) is called


@pytest.mark.parametrize(("failures", "code", "calls"), [(0, 0, 1), (2, 0, 3), (9, 1, 3)])
def test_calling_the_page_build_survives_a_passing_error(tmp_path: Path, failures: int, code: int, calls: int) -> None:
    (tmp_path / "bin").mkdir()
    (tmp_path / "failures").write_text(str(failures), encoding="utf-8")
    (tmp_path / "bin/sleep").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    (tmp_path / "bin/gh").write_text(
        '#!/bin/bash\necho "$*" >> calls\nleft=$(cat failures)\n'
        'if (( left > 0 )); then echo $(( left - 1 )) > failures; echo "HTTP 502" >&2; exit 1; fi\n', encoding="utf-8")
    for name in ("sleep", "gh"):
        (tmp_path / "bin" / name).chmod(0o755)
    result = _bash(_step("results", CALL_PAGES), tmp_path, GITHUB_REPOSITORY="chu/kho", GH_TOKEN="khong-phai-token-that")
    assert result.returncode == code, result.stderr
    assert (tmp_path / "calls").read_text(encoding="utf-8").splitlines() == [
        "api -X POST repos/chu/kho/actions/workflows/vietlott-results.yml/dispatches -f ref=main"] * calls
    assert ("::error::" in result.stdout) is (code == 1)


def test_the_heavy_job_runs_only_when_the_gate_says_so() -> None:
    jobs = _workflow("vlm-results.yml")["jobs"]
    assert set(jobs) == {"due", "results"}
    assert jobs["results"]["needs"] == "due"
    assert jobs["results"]["if"] == "needs.due.outputs.run == 'true'"
    assert jobs["due"]["outputs"] == {"run": "${{ steps.due.outputs.run }}"}
    checkout, restore, gate = jobs["due"]["steps"]
    assert checkout["with"]["sparse-checkout"].split() == ["vietlott/scripts"]
    assert restore["uses"].startswith("actions/cache/restore@") and gate["id"] == "due"
    assert "pip install" not in json.dumps(jobs["due"], ensure_ascii=False)
    assert "permissions" not in jobs["due"] and _workflow("vlm-results.yml")["permissions"] == {"contents": "read"}


def _checkout(tmp_path: Path, hours: float | None) -> Path:
    (tmp_path / "scripts").symlink_to(ROOT / "vietlott/scripts", target_is_directory=True)
    if hours is not None:
        status = tmp_path / "data/results/status.json"
        status.parent.mkdir(parents=True)
        at = (datetime.now(timezone(timedelta(hours=7))) + timedelta(hours=hours)).isoformat()
        status.write_text(json.dumps({"products": {name: {"next_attempt": at, "failures": 1} for name in PRODUCTS}}),
                          encoding="utf-8")
    return tmp_path


def _gate(cwd: Path, event: str) -> str:
    output = cwd / "output"
    output.write_text("", encoding="utf-8")
    result = _bash(_step("due", "due"), cwd, EVENT_NAME=event, GITHUB_OUTPUT=str(output))
    assert result.returncode == 0, result.stderr
    return output.read_text(encoding="utf-8")


@pytest.mark.parametrize(("event", "hours", "want"), [
    ("schedule", 1, "false"), ("schedule", -0.01, "true"), ("schedule", None, "true"), ("schedule", 3, "true"),
    ("push", 1, "true"), ("workflow_dispatch", 1, "true"),
])
def test_the_gate_step_reads_the_state_the_last_run_left(tmp_path: Path, event: str, hours: float | None, want: str) -> None:
    assert _gate(_checkout(tmp_path, hours), event) == f"run={want}\n"


@pytest.mark.parametrize(("state", "forgotten"), [("success", False), ("failure", True), ("cancelled", True)])
def test_a_failed_run_makes_the_next_timer_run_for_real(tmp_path: Path, state: str, forgotten: bool) -> None:
    step = _step("results", FORGET)
    assert _runs_when(step["if"], state) is forgotten
    cwd = _checkout(tmp_path, 1)
    assert _gate(cwd, "schedule") == "run=false\n"
    if forgotten:
        result = _bash(step, cwd)
        assert result.returncode == 0, result.stderr
        assert _gate(cwd, "schedule") == "run=true\n"
        kept = json.loads((cwd / "data/results/status.json").read_text(encoding="utf-8"))["products"]
        assert kept == {name: {"failures": 1} for name in PRODUCTS}


def test_the_condition_reader_itself_follows_the_rules_of_actions() -> None:
    assert _runs_when("${{ !cancelled() && steps.a.outputs.b == 'x' }}", "failure", steps__a__outputs__b="x")
    assert not _runs_when("${{ !cancelled() && steps.a.outputs.b == 'x' }}", "cancelled", steps__a__outputs__b="x")
    assert not _runs_when("steps.a.outputs.b != 'x'", "failure", steps__a__outputs__b="y")
    assert _runs_when("steps.a.outputs.b != 'x'", "success", steps__a__outputs__b="y")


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
