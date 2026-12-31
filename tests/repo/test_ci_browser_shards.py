from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import types
from pathlib import Path

import pytest
import yaml

import browser_helpers
import conftest

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github" / "workflows" / "ci.yml"
OLD_STEPS = (
    "tests/web/test_app_shell.py::test_touch_can_reach_every_navigation_link_on_a_phone",
    "scripts/browser/check_ui_browser.py",
    "scripts/browser/check_dashboard_browser.py",
    "scripts/browser/check_vietlott_navigation_browser.py",
    "scripts/browser/check_vietlott_ui_browser.py",
    "scripts/browser/check_stat_tables_browser.py",
    "scripts/browser/check_bridge_workspace_browser.py",
)
BROWSER_MODULES = {"playwright", "pymupdf", "fitz"}
PLAYWRIGHT_RUNNER = "ubuntu-24.04"


def _jobs() -> dict:
    return yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]


def _shard_states():
    source = (ROOT / "scripts" / "browser" / "check_vietlott_ui_browser.py").read_text(encoding="utf-8")
    function = next(node for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name == "shard_states")
    namespace: dict = {}
    exec(compile(ast.Module([function], []), "shard_states", "exec"), namespace)
    return namespace["shard_states"]


def test_every_browser_check_of_the_old_job_still_runs() -> None:
    steps = _jobs()["browser"]["steps"]
    commands = "\n".join(step.get("run", "") for step in steps)
    missing = [script for script in OLD_STEPS if script not in commands]
    assert not missing, f"Nhóm Chromium bỏ sót: {missing}"
    shards = {entry["id"] for entry in _jobs()["browser"]["strategy"]["matrix"]["shard"]}
    for step in steps:
        condition = step.get("if", "")
        if "matrix.shard.id ==" in condition:
            wanted = condition.split("==")[1].strip().strip("'")
            assert wanted in shards, f"bước chạy cho nhóm không tồn tại: {condition}"


def test_the_vietlott_halves_cover_every_state_exactly_once() -> None:
    entries = _jobs()["browser"]["strategy"]["matrix"]["shard"]
    specs = [entry["ui_shard"] for entry in entries if "ui_shard" in entry]
    shard_states = _shard_states()
    covered = [state for spec in specs for state in shard_states(spec)]
    assert sorted(covered) == sorted(shard_states(None)), "hai nửa phải phủ đủ, không trùng, 8 trạng thái"
    vietlott = next(step for step in _jobs()["browser"]["steps"]
                    if "check_vietlott_ui_browser.py" in step.get("run", ""))
    assert vietlott["env"]["UI_SHARD"] == "${{ matrix.shard.ui_shard }}"


def test_the_gate_keeps_the_old_check_name_and_needs_every_shard() -> None:
    gate = _jobs()["browser-gate"]
    assert gate["name"] == "Giao diện Chromium sáng/tối và mobile"
    assert gate["needs"] == ["route", "browser"]
    assert gate["if"].startswith("always() &&")
    assert 'test "${RESULT}" = "success"' in gate["steps"][0]["run"]
    assert gate["steps"][0]["env"]["RESULT"] == "${{ needs.browser.result }}"
    assert _jobs()["browser"]["strategy"]["fail-fast"] is False


def browser_bypasses(tests: Path) -> list[str]:
    bad = []
    for path in sorted(tests.rglob("*.py")):
        if path.name == "browser_helpers.py" or "__pycache__" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            elif (isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant)
                  and getattr(node.func, "attr", getattr(node.func, "id", None)) == "importorskip"):
                names = [str(node.args[0].value)]
            else:
                continue
            if any(name.split(".")[0] in BROWSER_MODULES for name in names):
                bad.append(f"{path.relative_to(tests).as_posix()}:{node.lineno}")
    return bad


def test_browser_tests_reach_chromium_only_through_the_shared_helper(tmp_path: Path) -> None:
    assert browser_bypasses(ROOT / "tests") == []
    (tmp_path / "test_a.py").write_text(
        'import pytest\nplaywright = pytest.importorskip("playwright.sync_api")\n', encoding="utf-8")
    (tmp_path / "test_b.py").write_text("from playwright.sync_api import sync_playwright\nimport fitz\n",
                                        encoding="utf-8")
    (tmp_path / "test_c.py").write_text(
        'from browser_helpers import browser_module\npymupdf = browser_module("pymupdf")\nx = "import playwright"\n',
        encoding="utf-8")
    (tmp_path / "browser_helpers.py").write_text("import playwright.sync_api\n", encoding="utf-8")
    assert browser_bypasses(tmp_path) == ["test_a.py:2", "test_b.py:1", "test_b.py:2"]


def test_the_full_suite_runs_every_browser_test_and_fails_without_chromium() -> None:
    job = _jobs()["test"]
    assert job["env"][browser_helpers.REQUIRED] == "1"
    commands = "\n".join(step.get("run", "") for step in job["steps"])
    installs = "\n".join(re.findall(r"pip install([^\n]*)", commands))
    assert {"playwright", "pymupdf"} <= {name.lower() for name in re.findall(r"([A-Za-z0-9_.-]+)==", installs)}
    assert "playwright install --with-deps chromium" in commands
    assert commands.index("playwright install") < commands.index("release_check.sh")


def python_playwright_runners(workflows: dict[str, dict]) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    for name, workflow in workflows.items():
        for job_id, job in ((workflow or {}).get("jobs") or {}).items():
            commands = "\n".join(step.get("run", "") for step in job.get("steps") or [])
            if re.search(r"python3? -m playwright install", commands):
                found[f"{name}:{job_id}"] = job.get("runs-on")
    return found


def test_every_job_installing_the_pinned_playwright_runs_on_an_image_it_supports() -> None:
    workflows = {path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
                 for path in sorted((ROOT / ".github" / "workflows").glob("*.yml"))}
    runners = python_playwright_runners(workflows)
    assert {"ci.yml:browser", "ci.yml:test", "inspect-reference.yml:inspect"} <= runners.keys()
    wrong = {job: runner for job, runner in runners.items() if runner != PLAYWRIGHT_RUNNER}
    assert not wrong, f"playwright 1.55 không cài được Chromium trên ubuntu-latest (26.04): {wrong}"
    sample = {
        "a.yml": {"jobs": {
            "x": {"runs-on": "ubuntu-latest", "steps": [{"run": "python -m playwright install --with-deps chromium"}]},
            "y": {"runs-on": "ubuntu-latest", "steps": [{"run": "echo playwright"}]},
            "z": {"runs-on": PLAYWRIGHT_RUNNER, "steps": [{"run": "pip install x\npython3 -m playwright install chromium"}]},
        }},
    }
    assert python_playwright_runners(sample) == {"a.yml:x": "ubuntu-latest", "a.yml:z": PLAYWRIGHT_RUNNER}


def _fake_playwright(monkeypatch: pytest.MonkeyPatch, required: bool) -> None:
    def launch(**options):
        raise RuntimeError("Executable doesn't exist")

    class Session:
        def __enter__(self):
            return types.SimpleNamespace(chromium=types.SimpleNamespace(launch=launch))

        def __exit__(self, *exc):
            return False

    api = types.SimpleNamespace(Error=RuntimeError, sync_playwright=Session)
    monkeypatch.setattr(browser_helpers, "playwright_api", lambda: api)
    monkeypatch.delenv("UI_CHROMIUM_EXECUTABLE", raising=False)
    monkeypatch.setenv(browser_helpers.REQUIRED, "1" if required else "0")


def _outcomes() -> tuple[str, str]:
    def launch() -> None:
        with browser_helpers.chromium():
            pass

    found = []
    for action in (launch, lambda: browser_helpers.browser_module("khong_co_module_nay")):
        try:
            action()
        except pytest.skip.Exception:
            found.append("bỏ qua")
        except (RuntimeError, ModuleNotFoundError):
            found.append("đỏ")
        else:
            found.append("chạy")
    return found[0], found[1]


def test_a_required_browser_that_cannot_launch_is_a_failure_not_a_skip(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_playwright(monkeypatch, required=True)
    assert _outcomes() == ("đỏ", "đỏ")
    _fake_playwright(monkeypatch, required=False)
    assert _outcomes() == ("bỏ qua", "bỏ qua")


PROBES = {
    "test_trong_ham.py": 'import pytest\n\n\ndef test_a():\n    pytest.skip("mẫu")\n',
    "test_ca_tep.py": 'import pytest\n\npytest.importorskip("khong_co_module_nay")\n\n\ndef test_b():\n    pass\n',
    "test_tham_so_rong.py": 'import pytest\n\n\n@pytest.mark.parametrize("x", [])\ndef test_c(x):\n    pass\n',
    "test_xfail.py": 'import pytest\n\n\n@pytest.mark.xfail(strict=True)\ndef test_d():\n    assert False\n',
}


def _suite_options() -> list[str]:
    script = (ROOT / "scripts" / "release" / "release_check.sh").read_text(encoding="utf-8")
    [options] = re.findall(r"^python -m pytest(.*)$", script, re.M)
    return options.split()


def _probe(tmp_path: Path, name: str, forbid: str, options: list[str]) -> int:
    (tmp_path / name).write_text(PROBES[name], encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "tests"), conftest.FORBID_SKIPS: forbid}
    run = subprocess.run([sys.executable, "-m", "pytest", *options, "-p", "no:cacheprovider", "-p", "conftest", name],
                         check=False, cwd=tmp_path, env=env, capture_output=True, text=True)
    return run.returncode


@pytest.mark.parametrize("options", [["-q"], _suite_options()], ids=["tuan-tu", "nhu-ci"])
def test_a_skip_fails_the_run_only_where_ci_forbids_it(tmp_path: Path, options: list[str]) -> None:
    red = {pytest.ExitCode.TESTS_FAILED, pytest.ExitCode.INTERRUPTED}
    forbidden = {name: _probe(tmp_path, name, "1", options) for name in PROBES}
    assert {name for name, code in forbidden.items() if code in red} == set(PROBES) - {"test_xfail.py"}
    assert forbidden["test_xfail.py"] == pytest.ExitCode.OK
    assert {name: _probe(tmp_path, name, "0", options) for name in PROBES} == {
        "test_trong_ham.py": pytest.ExitCode.OK,
        "test_ca_tep.py": pytest.ExitCode.NO_TESTS_COLLECTED,
        "test_tham_so_rong.py": pytest.ExitCode.OK,
        "test_xfail.py": pytest.ExitCode.OK,
    }


def test_the_release_check_runs_the_whole_suite_with_each_file_in_one_process() -> None:
    assert _suite_options() == ["-q", "-n", "auto", "--dist", "loadfile"]


def test_the_ci_suite_treats_every_skip_as_a_failure() -> None:
    assert _jobs()["test"]["env"][conftest.FORBID_SKIPS] == "1"
