from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "ops"))

import check_overdue as alarm

VN = ZoneInfo("Asia/Ho_Chi_Minh")
WORKFLOW = ROOT / ".github" / "workflows" / alarm.OWN_WORKFLOW
PRODUCTS = {
    "mega645": ("2026-12-23", 1), "power655": ("2026-12-22", 1), "lotto535": ("2026-12-23", 2),
    "max3d": ("2026-12-23", 1), "max3dpro": ("2026-12-22", 1), "keno": ("2026-12-23", 119), "bingo18": ("2026-12-23", 159),
}


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=VN)


def ledgers(root: Path, xsmb: str = "2026-12-23", mt: str = "2026-12-23", mn: str = "2026-12-23", **vietlott) -> Path:
    for path, day in (("data/xsmb.csv", xsmb), ("data/regions/xsmt.csv", mt), ("data/regions/xsmn.csv", mn)):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"date,special\n2026-01-01,1\n{day},2\n2026-02-01,3\n", encoding="utf-8")
    rows = [{"game_type": game, "draw_id": number, "draw_date": f"{day}T00:00:00+07:00"}
            for game, (day, draws) in {**PRODUCTS, **vietlott}.items()
            for number in [*range(draws), 0]]
    rows += [{"game_type": game, "draw_id": -1, "draw_date": "2026-01-01T00:00:00+07:00"} for game in PRODUCTS]
    target = root / "vietlott/data/results/results.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return root


def late(root: Path, now: str) -> list[str]:
    return [item.subject for item in alarm.ledger_findings(root, at(now)) if item.alarm]


def test_every_result_ledger_of_the_project_is_watched(tmp_path: Path) -> None:
    subjects = [item.subject for item in alarm.ledger_findings(ledgers(tmp_path), at("2026-12-24T08:00"))]
    assert subjects == ["Sổ XSMB", "Sổ Miền Trung", "Sổ Miền Nam", *(f"Sổ Vietlott {game}" for game in PRODUCTS)]


def test_a_complete_set_of_ledgers_raises_nothing_all_day(tmp_path: Path) -> None:
    root = ledgers(tmp_path)
    for hour in range(18):
        assert late(root, f"2026-12-24T{hour:02d}:00") == [], hour


@pytest.mark.parametrize("ledger, subject, before, after", [
    ({"xsmb": "2026-12-22"}, "Sổ XSMB", "2026-12-24T06:30", "2026-12-24T06:40"),
    ({"mt": "2026-12-22"}, "Sổ Miền Trung", "2026-12-24T05:59", "2026-12-24T06:01"),
    ({"mn": "2026-12-22"}, "Sổ Miền Nam", "2026-12-24T05:59", "2026-12-24T06:01"),
    ({"mega645": ("2026-12-20", 1)}, "Sổ Vietlott mega645", "2026-12-24T06:29", "2026-12-24T06:31"),
    ({"lotto535": ("2026-12-23", 1)}, "Sổ Vietlott lotto535", "2026-12-24T09:09", "2026-12-24T09:11"),
    ({"keno": ("2026-12-22", 119)}, "Sổ Vietlott keno", "2026-12-23T17:59", "2026-12-23T18:01"),
])
def test_a_ledger_turns_red_twelve_hours_after_its_draw_and_not_before(
    tmp_path: Path, ledger: dict, subject: str, before: str, after: str,
) -> None:
    root = ledgers(tmp_path, **ledger)
    assert subject not in late(root, before)
    assert late(root, after) == [subject]


def test_a_missing_ledger_is_overdue_instead_of_unknown(tmp_path: Path) -> None:
    root = ledgers(tmp_path)
    (root / "data/xsmb.csv").unlink()
    results = root / "vietlott/data/results/results.jsonl"
    kept = [line for line in results.read_text(encoding="utf-8").splitlines() if '"max3d"' not in line]
    results.write_text("\n".join(kept), encoding="utf-8")
    assert late(root, "2026-12-24T08:00") == ["Sổ XSMB", "Sổ Vietlott max3d"]


def test_a_lost_vietlott_file_names_every_product_it_held(tmp_path: Path) -> None:
    root = ledgers(tmp_path)
    (root / "vietlott/data/results/results.jsonl").unlink()
    assert late(root, "2026-12-24T08:00") == [f"Sổ Vietlott {game}" for game in PRODUCTS]


@pytest.mark.parametrize("ledger, subject", [
    ({"xsmb": "2027-01-03"}, "Sổ XSMB"), ({"mn": "2026-12-25"}, "Sổ Miền Nam"), ({"mega645": ("2026-12-25", 1)}, "Sổ Vietlott mega645"),
])
def test_a_ledger_dated_after_today_is_not_taken_for_a_complete_one(tmp_path: Path, ledger: dict, subject: str) -> None:
    root = ledgers(tmp_path, **ledger)
    (finding,) = [item for item in alarm.ledger_findings(root, at("2026-12-24T08:00")) if item.alarm]
    assert finding.subject == subject and "ở sau hôm nay (2026-12-24)" in finding.detail


def test_a_draw_of_today_is_never_called_a_future_one(tmp_path: Path) -> None:
    root = ledgers(tmp_path, xsmb="2026-12-24", mt="2026-12-24", mn="2026-12-24", keno=("2026-12-24", 9), bingo18=("2026-12-24", 9))
    assert [late(root, f"2026-12-24T{clock}") for clock in ("06:10", "07:23", "19:23")] == [[], [], []]


def test_the_tet_break_is_not_an_overdue_draw(tmp_path: Path) -> None:
    def on(day: str) -> Path:
        return ledgers(tmp_path, xsmb="2027-02-04", mt=day, mn=day, mega645=("2027-02-03", 1), power655=("2027-02-04", 1),
                       lotto535=(day, 2), max3d=("2027-02-03", 1), max3dpro=("2027-02-04", 1), keno=(day, 9), bingo18=(day, 9))

    assert late(on("2027-02-07"), "2027-02-07T20:00") == []
    assert late(on("2027-02-09"), "2027-02-09T20:00") == ["Sổ Vietlott mega645", "Sổ Vietlott max3d"]
    assert late(on("2027-02-09"), "2027-02-10T06:40") == [
        "Sổ XSMB", "Sổ Vietlott mega645", "Sổ Vietlott power655", "Sổ Vietlott max3d", "Sổ Vietlott max3dpro"]


NOW = at("2026-12-24T08:00")


def run(hours_ago: float, conclusion: str | None) -> dict:
    ended = NOW - timedelta(hours=hours_ago)
    return {"conclusion": conclusion, "updated_at": ended.isoformat(), "created_at": (ended - timedelta(minutes=10)).isoformat()}


def test_a_streak_counts_reds_since_the_last_green_whatever_the_order() -> None:
    runs = [run(20, "success"), run(1, "failure"), run(15, "startup_failure"), run(9, "timed_out"), run(30, "failure")]
    assert alarm.red_streak(runs, NOW) == (3, timedelta(hours=20))


def test_unfinished_and_cancelled_runs_neither_extend_nor_end_a_streak() -> None:
    runs = [run(0, None), run(1, "cancelled"), run(2, "failure"), run(3, "skipped"), run(4, "failure"), run(5, "success")]
    assert alarm.red_streak(runs, NOW) == (2, timedelta(hours=5))


def test_a_streak_without_any_green_is_measured_from_its_first_red() -> None:
    assert alarm.red_streak([run(2, "failure"), run(40, "failure")], NOW) == (2, timedelta(hours=40, minutes=10))


def test_a_green_or_unused_workflow_has_no_streak() -> None:
    assert alarm.red_streak([run(1, "success"), run(2, "failure")], NOW) == (0, timedelta(0))
    assert alarm.red_streak([], NOW) == (0, timedelta(0))


@pytest.mark.parametrize("runs, red", [
    ([run(1, "failure"), run(5, "failure"), run(11, "failure"), run(12, "success")], True),
    ([run(1, "failure"), run(5, "failure"), run(11, "failure"), run(11.9, "success")], False),
    ([run(1, "failure"), run(30, "failure"), run(60, "success")], False),
])
def test_only_three_reds_over_half_a_day_raise_the_alarm(runs: list[dict], red: bool) -> None:
    (finding,) = alarm.workflow_findings(lambda file: runs, {"a.yml": "Tên A"}, NOW)
    assert (finding.subject, finding.alarm) == ("Workflow a.yml", red)
    assert "Tên A" in finding.detail


def test_every_scheduled_workflow_is_watched_except_the_alarm_itself() -> None:
    folder = ROOT / ".github" / "workflows"
    with_cron = {path.name for path in folder.glob("*.yml") if re.search(r"^\s+- cron:", path.read_text(encoding="utf-8"), re.M)}
    assert {alarm.OWN_WORKFLOW, "live-results.yml", "update-data.yml", "vlm-results.yml", "regional-results.yml"} <= with_cron
    assert set(alarm.scheduled_workflows(folder)) == with_cron - {alarm.OWN_WORKFLOW}


class Reply(io.BytesIO):
    pass


def test_a_server_error_is_retried_and_a_refusal_is_not() -> None:
    calls, naps = [], []

    def opener(request, timeout):
        calls.append(request.full_url)
        if len(calls) < 3:
            raise urllib.error.HTTPError(request.full_url, 503, "bận", {}, None)
        return Reply(b'{"workflow_runs": []}')

    assert alarm.fetch_json("https://example.test/a", "t", opener=opener, sleep=naps.append) == {"workflow_runs": []}
    assert len(calls) == 3 and naps == [5, 10]

    def refuse(request, timeout):
        calls.append("từ chối")
        raise urllib.error.HTTPError(request.full_url, 403, "cấm", {}, None)

    with pytest.raises(urllib.error.HTTPError):
        alarm.fetch_json("https://example.test/a", "t", opener=refuse, sleep=naps.append)
    assert calls.count("từ chối") == 1


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = ledgers(tmp_path)
    folder = root / ".github" / "workflows"
    folder.mkdir(parents=True)
    (folder / "a.yml").write_text("name: Tên A\non:\n  schedule:\n    - cron: '1 1 * * *'\njobs: {}\n", encoding="utf-8")
    monkeypatch.setenv("GH_TOKEN", "t")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(root / "tom-tat.md"))
    return root


def call(root: Path, now: str = "2026-12-24T08:00:00+07:00") -> int:
    return alarm.main(["--root", str(root), "--now", now, "--repository", "chu/kho"])


def test_the_command_is_red_for_a_stuck_workflow_and_names_it(project: Path, monkeypatch, capsys) -> None:
    asked = []

    def fetch(url, token):
        asked.append(url)
        return {"workflow_runs": [run(h, "failure") for h in (1, 9, 20)]}

    monkeypatch.setattr(alarm, "fetch_json", fetch)
    assert call(project) == 1
    out = capsys.readouterr().out
    assert "::error title=Workflow a.yml::Tên A: 3 lượt đỏ liền, 20.2 giờ" in out
    assert asked == ["https://api.github.com/repos/chu/kho/actions/workflows/a.yml/runs?branch=main&per_page=100"]
    assert "| ĐỎ | Workflow a.yml |" in (project / "tom-tat.md").read_text(encoding="utf-8")


def test_the_command_is_green_when_everything_arrived(project: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(alarm, "fetch_json", lambda url, token: {"workflow_runs": [run(1, "success")]})
    assert call(project) == 0
    assert "::error" not in capsys.readouterr().out


@pytest.mark.parametrize("error", [urllib.error.HTTPError("u", 502, "bận", {}, None), urllib.error.URLError("mất mạng"), TimeoutError()])
def test_an_unreachable_github_still_reports_the_ledgers(project: Path, monkeypatch, capsys, error: Exception) -> None:
    def fail(url, token):
        raise error

    monkeypatch.setattr(alarm, "fetch_json", fail)
    assert call(project) == 0
    assert "::warning::Chưa kiểm được các workflow" in capsys.readouterr().out
    assert call(project, "2026-12-25T08:00:00+07:00") == 1
    assert "::error title=Sổ XSMB::" in capsys.readouterr().out


def test_a_refused_request_is_red_instead_of_a_silent_green(project: Path, monkeypatch) -> None:
    def refuse(url, token):
        raise urllib.error.HTTPError(url, 403, "cấm", {}, None)

    monkeypatch.setattr(alarm, "fetch_json", refuse)
    with pytest.raises(urllib.error.HTTPError):
        call(project)


def test_the_workflow_can_read_runs_change_nothing_and_never_hide_a_red() -> None:
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert document["permissions"] == {"contents": "read", "actions": "read"}
    (job,) = document["jobs"].values()
    assert "permissions" not in job and "continue-on-error" not in WORKFLOW.read_text(encoding="utf-8")
    step = job["steps"][-1]
    assert step["run"] == "python scripts/ops/check_overdue.py" and "if" not in step
    assert set(step["env"]) == {"GH_TOKEN", "REPOSITORY"}


def test_the_workflow_installs_every_package_the_script_loads() -> None:
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    text = "\n".join(step.get("run", "") for step in document["jobs"]["check"]["steps"])
    installed = {name.lower() for name in re.findall(r"([A-Za-z][\w-]*)==", text)}
    assert installed == {"numpy", "pyyaml"}
    probe = (
        "import runpy, sys\n"
        "before = set(sys.modules)\n"
        "runpy.run_path('scripts/ops/check_overdue.py', run_name='kiem')\n"
        "names = {k.split('.')[0] for k in set(sys.modules) - before}\n"
        "import importlib.metadata as m\n"
        "owners = m.packages_distributions()\n"
        "print(sorted({d.lower() for name in names for d in owners.get(name, ())}))\n"
    )
    loaded = subprocess.run([sys.executable, "-c", probe], cwd=ROOT, capture_output=True, text=True, check=True,
                            env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(ROOT / "scripts" / "ops"), "PYTHONDONTWRITEBYTECODE": "1"})
    assert set(json.loads(loaded.stdout.replace("'", '"'))) - {"vietlott-quant-engine"} == installed
