from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/update-data.yml"
VN = ZoneInfo("Asia/Ho_Chi_Minh")
SPEC = importlib.util.spec_from_file_location("finalization_due", ROOT / "scripts/ops/finalization_due.py")
due = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(due)

pytestmark = pytest.mark.skipif(shutil.which("bash") is None or shutil.which("git") is None, reason="cần bash và git")


def _jobs() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def _step(job: str, key: str) -> dict:
    for step in _jobs()[job]["steps"]:
        if key in (step.get("id"), step.get("name")):
            return step
    raise AssertionError(f"không thấy bước {key!r} trong job {job!r}")


def _needs(job: dict) -> set[str]:
    needs = job.get("needs") or []
    return {needs} if isinstance(needs, str) else set(needs)


SITECUSTOMIZE = """
import datetime
import os
import time

_real = datetime.datetime
_start = _real.fromisoformat(os.environ["FAKE_NOW"])
_clock = [0.0]
def _sleep(seconds):
    _clock[0] += seconds
time.sleep = _sleep
time.monotonic = lambda: _clock[0]
class _Clock(_real):
    @classmethod
    def now(cls, tz=None):
        return cls.fromtimestamp(_start.timestamp() + _clock[0], tz)
datetime.datetime = _Clock
"""

FAKE_SYNC = """
import json, os, sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

args = sys.argv[1:]
with open("sync_calls.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps(args) + "\\n")
cutoff = args[args.index("--cutoff") + 1]
now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))
latest = now.date() if now.time() >= time.fromisoformat(cutoff) else now.date() - timedelta(days=1)
while latest.isoformat() in os.environ["FAKE_REST_DAYS"].split(","):
    latest -= timedelta(days=1)
Path("data/xsmb.csv").write_text("date,special\\n" + latest.isoformat() + ",12345\\n", encoding="utf-8")
Path("data/source_audit.json").write_text(
    json.dumps({latest.isoformat(): {"accepted": True, "agreement": 1}}), encoding="utf-8"
)
"""


def _at(day: str, hhmm: str) -> datetime:
    return datetime.fromisoformat(f"{day}T{hhmm}:00").replace(tzinfo=VN)


DRAW_NIGHT = _at("2026-12-22", "18:20")
LAST_BEFORE_TET = date(2026, 2, 15)
TET = [date(2026, 2, day) for day in (16, 17, 18, 19)]
FIRST_AFTER_TET = date(2026, 2, 20)


class Runner:

    def __init__(self, tmp: Path, now: datetime = DRAW_NIGHT) -> None:
        self.tmp = tmp
        self.now = now
        (tmp / "data" / "forecast" / "predict").mkdir(parents=True)
        (tmp / "src" / "ingest").mkdir(parents=True)
        (tmp / "src" / "ingest" / "sync.py").write_text(FAKE_SYNC, encoding="utf-8")
        (tmp / "site").mkdir()
        (tmp / "site" / "sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
        (tmp / "bin").mkdir()
        shim = tmp / "bin" / "python"
        shim.write_text(f'#!/usr/bin/env bash\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
        shim.chmod(0o755)
        (tmp / "scripts").symlink_to(ROOT / "scripts", target_is_directory=True)
        self.today = now.date()
        self.stderr = ""

    def git(self, *args: str, cwd: Path | None = None, stdin: str | None = None) -> str:
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                              cwd=cwd or self.tmp, input=stdin, capture_output=True, text=True, check=True).stdout.strip()

    def live(self, payload: str) -> None:
        origin = self.tmp / "origin.git"
        self.git("init", "-q", "--bare", str(origin))
        blob = self.git("hash-object", "-w", "--stdin", cwd=origin, stdin=payload)
        tree = self.git("mktree", cwd=origin, stdin=f"100644 blob {blob}\tlive.json\n")
        self.git("update-ref", "refs/heads/live", self.git("commit-tree", tree, "-m", "live", cwd=origin), cwd=origin)
        self.git("init", "-q")
        self.git("remote", "add", "origin", str(origin))

    def stored(self, day) -> None:
        (self.tmp / "data" / "xsmb.csv").write_text(
            f"date,special\n{day.isoformat()},12345\n", encoding="utf-8"
        )

    def predicted(self, day, modes=("loto", "de")) -> None:
        for mode in modes:
            (self.tmp / "data" / "forecast" / "predict" / f"predict_next_{mode}_all_{day.isoformat()}.csv").write_text(
                "number,prob\n00,0.01\n", encoding="utf-8"
            )

    def run(self, job: str, step_key: str, *, event: str, reason: str = "manual") -> dict[str, str]:
        step = _step(job, step_key)
        script = self.tmp / "step.sh"
        script.write_text(step["run"], encoding="utf-8")
        output = self.tmp / "github_output"
        output.write_text("", encoding="utf-8")
        env = {
            **os.environ,
            "PATH": f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "PYTHONPATH": f"{self.tmp / 'site'}{os.pathsep}{ROOT / 'src'}",
            "FAKE_NOW": self.now.isoformat(),
            "FAKE_REST_DAYS": ",".join(day.isoformat() for day in TET),
            "GITHUB_OUTPUT": str(output),
            "EVENT_NAME": event,
            "DISPATCH_REASON": reason,
            "TZ": "Asia/Ho_Chi_Minh",
        }
        proc = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", str(script)],
            cwd=self.tmp, env=env, capture_output=True, text=True, timeout=120, check=False,
        )
        assert proc.returncode == 0, proc.stderr
        self.stderr = proc.stderr
        return dict(
            line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines() if "=" in line
        )

    def sync_calls(self) -> list[list[str]]:
        path = self.tmp / "sync_calls.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_live_verified_run_fetches_today_at_once(tmp_path: Path) -> None:
    runner = Runner(tmp_path)
    runner.stored(runner.today - timedelta(days=1))
    out = runner.run("canonical", "canonical", event="workflow_dispatch", reason="live_verified")
    assert out["ready"] == "true"
    assert out["target"] == runner.today.isoformat()
    calls = runner.sync_calls()
    assert len(calls) == 1, f"lấy được ngay ở lượt đầu, không quay vòng chờ: {calls}"
    assert calls[0][calls[0].index("--cutoff") + 1] == "00:00"


def test_other_runs_keep_the_1835_cutoff(tmp_path: Path) -> None:
    runner = Runner(tmp_path)
    runner.stored(runner.today - timedelta(days=3))
    runner.run("canonical", "canonical", event="schedule")
    calls = runner.sync_calls()
    assert calls, "phải gọi sync"
    assert {c[c.index("--cutoff") + 1] for c in calls} == {"18:35"}


def test_a_repeated_live_verified_call_skips_only_the_pipeline(tmp_path: Path) -> None:
    runner = Runner(tmp_path)
    runner.stored(runner.today)
    runner.predicted(runner.today + timedelta(days=1))
    out = runner.run("canonical", "guard", event="workflow_dispatch", reason="live_verified")
    assert out["run"] == "true"
    assert out["finalized"] == "true"
    assert out["reason"] == "already-finalized"


@pytest.mark.parametrize("missing", ["loto", "de"])
def test_a_live_verified_call_runs_in_full_when_the_pipeline_did_not_finish(
    tmp_path: Path, missing: str
) -> None:
    runner = Runner(tmp_path)
    runner.stored(runner.today)
    runner.predicted(runner.today + timedelta(days=1), modes=[m for m in ("loto", "de") if m != missing])
    out = runner.run("canonical", "guard", event="workflow_dispatch", reason="live_verified")
    assert (out["run"], out["finalized"]) == ("true", "false")


def test_a_live_verified_call_for_a_new_draw_runs_in_full(tmp_path: Path) -> None:
    runner = Runner(tmp_path)
    runner.stored(runner.today - timedelta(days=1))
    runner.predicted(runner.today)
    out = runner.run("canonical", "guard", event="workflow_dispatch", reason="live_verified")
    assert (out["run"], out["finalized"]) == ("true", "false")


@pytest.mark.parametrize(("hhmm", "days_back"), [("18:34", 1), ("18:35", 0)])
def test_a_manual_run_always_runs_in_full(tmp_path: Path, hhmm: str, days_back: int) -> None:
    runner = Runner(tmp_path, _at("2026-12-22", hhmm))
    target = runner.today - timedelta(days=days_back)
    runner.stored(target)
    runner.predicted(target + timedelta(days=1))
    out = runner.run("canonical", "guard", event="workflow_dispatch", reason="manual")
    assert out["target"] == target.isoformat()
    assert (out["run"], out["finalized"]) == ("true", "false")


def test_the_tet_days_these_runs_use_are_the_registered_ones() -> None:
    from core.time_policy import closed_days

    assert {day.isoformat() for day in TET} <= closed_days()
    assert LAST_BEFORE_TET.isoformat() not in closed_days()
    assert FIRST_AFTER_TET.isoformat() not in closed_days()


def test_the_last_draw_before_tet_is_finalized_with_the_first_draw_after_it(tmp_path: Path) -> None:
    runner = Runner(tmp_path, _at(LAST_BEFORE_TET.isoformat(), "18:50"))
    runner.stored(LAST_BEFORE_TET)
    runner.predicted(FIRST_AFTER_TET)
    out = runner.run("canonical", "guard", event="workflow_dispatch", reason="live_verified")
    assert (out["target"], out["finalized"]) == (LAST_BEFORE_TET.isoformat(), "true")


@pytest.mark.parametrize("day", [LAST_BEFORE_TET, *TET])
@pytest.mark.parametrize(("event", "reason", "runs"), [
    ("schedule", "manual", "false"), ("workflow_dispatch", "live_verified", "true"),
])
def test_no_evening_of_the_tet_break_waits_for_a_draw(
    tmp_path: Path, day: date, event: str, reason: str, runs: str
) -> None:
    runner = Runner(tmp_path, _at(day.isoformat(), "19:05"))
    runner.stored(LAST_BEFORE_TET)
    runner.predicted(FIRST_AFTER_TET)
    out = runner.run("canonical", "guard", event=event, reason=reason)
    assert out["target"] == LAST_BEFORE_TET.isoformat()
    assert out["run"] == runs


@pytest.mark.parametrize("day", TET)
@pytest.mark.parametrize(("event", "reason"), [
    ("schedule", "manual"), ("push", "manual"), ("workflow_dispatch", "live_verified"),
])
def test_a_run_during_the_tet_break_ends_without_retrying(
    tmp_path: Path, day: date, event: str, reason: str
) -> None:
    runner = Runner(tmp_path, _at(day.isoformat(), "19:05"))
    runner.stored(LAST_BEFORE_TET)
    out = runner.run("canonical", "canonical", event=event, reason=reason)
    assert (out["ready"], out["target"]) == ("true", LAST_BEFORE_TET.isoformat())
    assert len(runner.sync_calls()) <= 1


def test_the_first_draw_after_tet_is_fetched_on_its_own_evening(tmp_path: Path) -> None:
    runner = Runner(tmp_path, _at(FIRST_AFTER_TET.isoformat(), "18:36"))
    runner.stored(LAST_BEFORE_TET)
    guard = runner.run("canonical", "guard", event="schedule")
    out = runner.run("canonical", "canonical", event="schedule")
    assert (guard["run"], guard["target"]) == ("true", FIRST_AFTER_TET.isoformat())
    assert (out["ready"], out["target"]) == ("true", FIRST_AFTER_TET.isoformat())
    assert len(runner.sync_calls()) == 1


RECONCILED = {"draw_date": "2026-12-22", "status": "complete_verified", "verified_complete": True,
              "canonical_reconciled": True}


def _decide(now: datetime, latest: str, *, event: str = "schedule", reason: str = "manual",
            forecasts: tuple[str, ...] = (), live=lambda: pytest.fail("không cần đọc nhánh live")) -> dict[str, str]:
    return due.decide(now=now, event=event, reason=reason, latest=latest, ready=lambda day: day in forecasts, live=live)


@pytest.mark.parametrize(("hhmm", "latest", "forecasts", "target", "why"), [
    ("19:05", "2026-12-21", ("2026-12-22",), "2026-12-22", "missing-draw"),
    ("19:05", "", (), "2026-12-22", "missing-draw"),
    ("18:35", "2026-12-21", ("2026-12-22",), "2026-12-22", "missing-draw"),
    ("19:05", "2026-12-22", ("2026-12-22",), "2026-12-22", "missing-forecast"),
    ("18:34", "2026-12-21", (), "2026-12-21", "missing-forecast"),
    ("18:28", "2026-12-22", ("2026-12-22",), "2026-12-22", "missing-forecast"),
])
def test_a_scheduled_run_starts_for_a_missing_draw_or_forecast(
    hhmm: str, latest: str, forecasts: tuple[str, ...], target: str, why: str
) -> None:
    out = _decide(_at("2026-12-22", hhmm), latest, forecasts=forecasts)
    assert out == {"run": "true", "finalized": "false", "latest": latest, "target": target, "reason": why}


@pytest.mark.parametrize(("live", "why"), [
    (RECONCILED, "up-to-date"),
    (None, "up-to-date"),
    ({"draw_date": "2026-12-23", "status": "partial"}, "up-to-date"),
    ({**RECONCILED, "draw_date": "2026-12-21"}, "live-not-reconciled"),
    ({**RECONCILED, "canonical_reconciled": False}, "live-not-reconciled"),
    ({**RECONCILED, "verified_complete": False}, "live-not-reconciled"),
    ({**RECONCILED, "status": "complete_provisional"}, "live-not-reconciled"),
    ({}, "live-not-reconciled"),
])
def test_a_scheduled_run_with_nothing_missing_still_repairs_a_live_board_left_behind(live: dict | None, why: str) -> None:
    out = _decide(_at("2026-12-22", "20:41"), "2026-12-22", forecasts=("2026-12-23",), live=lambda: live)
    assert (out["run"], out["reason"]) == (str(why != "up-to-date").lower(), why)


@pytest.mark.parametrize(("event", "reason"), [
    ("push", "manual"), ("workflow_dispatch", "manual"), ("workflow_dispatch", "live_verified"),
])
def test_an_event_other_than_the_timer_always_runs(event: str, reason: str) -> None:
    out = _decide(_at("2026-12-22", "19:05"), "2026-12-21", event=event, reason=reason)
    assert (out["run"], out["finalized"], out["reason"]) == ("true", "false", f"forced-{reason}")


def test_a_run_with_nothing_to_do_ends_before_anything_is_installed() -> None:
    steps = _jobs()["canonical"]["steps"]
    gate = [step.get("id") for step in steps].index("guard")
    assert not [step["name"] for step in steps[:gate + 1] if "pip install" in step.get("run", "") or "if" in step]
    assert [step.get("if") for step in steps[gate + 1:]] == [
        "steps.guard.outputs.run == 'true'", "steps.guard.outputs.run == 'true'", "steps.canonical.outputs.ready == 'true'"]


@pytest.mark.parametrize("event", ["schedule", "push"])
def test_a_run_between_an_early_result_and_1835_does_not_wait_for_the_cutoff(tmp_path: Path, event: str) -> None:
    runner = Runner(tmp_path, _at("2026-12-22", "18:21"))
    runner.stored(runner.today)
    (tmp_path / "data/source_audit.json").write_text(
        json.dumps({runner.today.isoformat(): {"accepted": True, "agreement": 1}}), encoding="utf-8")
    out = runner.run("canonical", "canonical", event=event)
    assert (out["ready"], out["target"]) == ("true", runner.today.isoformat())
    assert runner.sync_calls() == [], "kỳ hôm nay đã có trong sổ, không việc gì phải chờ tới 18:35"


@pytest.mark.parametrize(("payload", "runs", "why"), [
    (json.dumps(RECONCILED), "false", "up-to-date"),
    (json.dumps({**RECONCILED, "canonical_reconciled": False}), "true", "live-not-reconciled"),
    (json.dumps({**RECONCILED, "draw_date": "2026-12-23"}), "false", "up-to-date"),
    ("{hỏng", "true", "live-not-reconciled"),
])
def test_the_gate_reads_the_real_live_branch(tmp_path: Path, payload: str, runs: str, why: str) -> None:
    runner = Runner(tmp_path, _at("2026-12-22", "20:41"))
    runner.stored(runner.today)
    runner.predicted(runner.today + timedelta(days=1))
    runner.live(payload)
    out = runner.run("canonical", "guard", event="schedule")
    assert (out["run"], out["reason"]) == (runs, why)
    assert "::warning::" not in runner.stderr


def test_an_unreadable_live_branch_is_a_warning_not_a_reason_to_rebuild(tmp_path: Path) -> None:
    runner = Runner(tmp_path, _at("2026-12-22", "20:41"))
    runner.stored(runner.today)
    runner.predicted(runner.today + timedelta(days=1))
    out = runner.run("canonical", "guard", event="schedule")
    assert (out["run"], out["reason"]) == ("false", "up-to-date")
    assert "::warning::Không đọc được nhánh live" in runner.stderr


_TOKEN = re.compile(
    r"\s+|'[^']*'|\b(?:needs|github)(?:\.[A-Za-z0-9_-]+)+|\btrue\b|\bfalse\b"
    r"|always\(\)|&&|\|\||==|!=|[()]"
)
_PYTHON = {"true": "True", "false": "False", "always()": "True", "&&": " and ", "||": " or "}


def _condition(job: str):
    raw = _jobs()[job]["if"].strip()
    assert raw.startswith("${{") and raw.endswith("}}"), raw
    body = raw[3:-2].strip()
    parts: list[str] = []
    pos = 0
    while pos < len(body):
        match = _TOKEN.match(body, pos)
        assert match, f"cú pháp ngoài tập con đã hỗ trợ ở vị trí {pos}: {body[pos:]!r}"
        token = match.group(0)
        if token.startswith(("needs.", "github.")):
            parts.append(f"ctx[{token!r}]")
        else:
            parts.append(_PYTHON.get(token, token))
        pos = match.end()
    expr = "".join(parts)
    needs = _needs(_jobs()[job])
    implicit = "always()" not in body

    def evaluate(ctx: dict) -> bool:
        if implicit and any(ctx[f"needs.{n}.result"] != "success" for n in needs):
            return False
        return bool(eval(expr, {"__builtins__": {}}, {"ctx": ctx}))

    return evaluate


def _ctx(
    *, ready: str, finalized: str, update: str, publish: str = "success", canonical: str = "success"
) -> dict:
    return {
        "github.event.repository.private": False,
        "needs.canonical.result": canonical,
        "needs.canonical.outputs.canonical_ready": ready,
        "needs.canonical.outputs.finalized": finalized,
        "needs.update.result": update,
        "needs.publish-results.result": publish,
    }


SCENARIOS = {
    "kỳ mới": (_ctx(ready="true", finalized="false", update="success"), True, True, True, True),
    "đã xong, chạy lại": (_ctx(ready="true", finalized="true", update="skipped", publish="skipped"),
                          False, False, True, True),
    "pipeline hỏng": (_ctx(ready="true", finalized="false", update="failure"), True, True, False, False),
    "chưa có kết quả": (_ctx(ready="false", finalized="false", update="skipped", publish="skipped"),
                        False, False, False, False),
    "kết quả trước hỏng": (_ctx(ready="true", finalized="false", update="success", publish="failure"),
                           True, True, True, True),
    "canonical hỏng sau guard": (_ctx(ready="", finalized="true", update="skipped", publish="skipped",
                                      canonical="failure"), False, False, False, False),
}


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_each_job_runs_exactly_when_it_should(name: str) -> None:
    ctx, publish, update, deploy, reconcile = SCENARIOS[name]
    got = tuple(
        _condition(job)(ctx)
        for job in ("publish-results", "update", "deploy-pages", "reconcile")
    )
    assert got == (publish, update, deploy, reconcile), name


def test_the_results_pages_do_not_wait_for_the_analytics_pipeline() -> None:
    jobs = _jobs()
    publish = jobs["publish-results"]
    assert _needs(publish) == {"canonical"}, "chờ job update là chờ ~5 phút pipeline"
    assert _needs(jobs["update"]) == {"canonical"}
    build = "\n".join(step.get("run", "") for step in publish["steps"])
    order = [
        "src/soi_cau/position_bridges.py",
        "src/pages/build_landing_page.py",
        "src/pages/build_fun_prediction.py",
        "src/pages/build_traditional_results.py",
    ]
    positions = [build.index(script) for script in order]
    assert positions == sorted(positions), "cầu vị trí → trang chủ → bảng mô phỏng"
    uses = [step.get("uses", "") for step in publish["steps"]]
    assert any(u.startswith("actions/deploy-pages@") for u in uses)
    assert "git push" not in build, "bản kết quả không commit; pipeline commit bản đầy đủ"


def test_the_full_deploy_comes_after_the_results_deploy() -> None:
    assert {"update", "publish-results"} <= _needs(_jobs()["deploy-pages"])


def test_each_job_holds_only_the_permissions_it_needs() -> None:
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    deploy = {"contents": "read", "id-token": "write", "pages": "write"}
    assert document["permissions"] == {"contents": "read"}
    assert {name: job["permissions"] for name, job in document["jobs"].items()} == {
        "canonical": {"contents": "write"}, "update": {"contents": "write"}, "reconcile": {"contents": "write"},
        "publish-results": deploy, "deploy-pages": deploy, "verify-published-pages": {"contents": "read"},
    }
