from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path

import pytest
import yaml

from test_python_version import requirement_pins

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "dependency-audit.yml"


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "ops" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


audit = _script("audit_install_set")
report = _script("audit_report")


def _steps(job: str) -> list[dict]:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"][job]["steps"]


def _fake_repo(tmp_path: Path, workflows: dict[str, str], requirements: str = "requests==2.32.5\n") -> Path:
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    for name, text in workflows.items():
        (tmp_path / ".github" / "workflows" / name).write_text(text, encoding="utf-8")
    (tmp_path / "requirements.txt").write_text(requirements, encoding="utf-8")
    return tmp_path


FAKE = """
defaults:
  run:
    working-directory: vietlott
jobs:
  a:
    steps:
      - run: |
          # python -m pip install commented==1.0
          # cũ: cd x; pip install retired==0.1
          python -m pip install --upgrade pip
          python -m pip install -r requirements.txt playwright==1.55.0 requests
          pip install build && python -m build
          python -m pip install -e ".[dev,crawler]"
          python -m pip install \\
            joined==2.0
  b:
    defaults:
      run:
        working-directory: .
    steps:
      - run: python -m pip install -e ".[root]" bare
      - working-directory: vietlott
        run: python -m pip install ".[ml]" "$PKG" ./wheel.whl
"""


def test_the_install_set_follows_what_workflows_really_run(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path, {"x.yml": FAKE})
    assert audit.extra_requirements(root) == ["bare", "build", "joined==2.0", "pip", "playwright==1.55.0"]
    assert audit.engine_extras(root) == ["crawler", "dev", "ml"]


def test_a_pinned_install_wins_over_a_bare_one(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path, {"a.yml": "jobs:\n  a:\n    steps:\n      - run: pip install build\n",
                                 "b.yml": "jobs:\n  b:\n    steps:\n      - run: pip install build==1.3.0\n"})
    assert audit.extra_requirements(root) == ["build==1.3.0"]


def test_the_real_install_set_covers_every_package_codex_found_missing() -> None:
    extra = audit.extra_requirements()
    assert "playwright==1.55.0" in extra
    pins = requirement_pins()
    assert [line for line in extra if line.split("==")[0].lower() in pins] == [], "gói đã có trong requirements"
    extras = audit.engine_extras()
    assert {"dev", "crawler", "ml"} <= set(extras)
    declared = tomllib.loads((ROOT / "vietlott" / "pyproject.toml").read_text(encoding="utf-8"))
    assert set(extras) <= set(declared["project"]["optional-dependencies"]), "phần tuỳ chọn engine không khai"


def test_the_vla_job_installs_the_computed_set_before_auditing() -> None:
    steps = _steps("vla")
    runs = [str(step.get("run", "")) for step in steps]
    extra = next(i for i, run in enumerate(runs) if "scripts/ops/audit_install_set.py > audit-extra.txt" in run)
    assert "python -m pip install --no-cache-dir -r audit-extra.txt" in runs[extra]
    audit_step = next(i for i, run in enumerate(runs) if "pip_audit" in run)
    assert audit_step > extra
    assert "audit_report.py audit.json" in runs[audit_step] and "--strict" in runs[audit_step]


def test_the_engine_job_installs_every_extra_a_workflow_installs() -> None:
    steps = _steps("vietlott")
    runs = [str(step.get("run", "")) for step in steps]
    install = next(i for i, run in enumerate(runs) if "--engine-extras" in run)
    assert 'extras=$(python ../scripts/ops/audit_install_set.py --engine-extras)' in runs[install]
    assert 'pip install --no-cache-dir -e ".[$extras]"' in runs[install]
    audit_step = next(i for i, run in enumerate(runs) if "pip_audit" in run)
    assert audit_step > install
    assert "audit_report.py audit.json" in runs[audit_step] and "--strict" in runs[audit_step]


@pytest.mark.parametrize("argv, expected", [([], "playwright==1.55.0"), (["--engine-extras"], "ml")])
def test_the_script_prints_what_the_workflow_reads(argv: list[str], expected: str,
                                                   capsys: pytest.CaptureFixture[str]) -> None:
    assert audit.main(argv) == 0
    assert expected in capsys.readouterr().out


FAKE_PYTHON = r"""#!/usr/bin/env bash
echo "$*" >> "$STUB_LOG"
case "$1" in *audit_report.py) exec "$REAL_PYTHON" "$@" ;; esac
if [ "$1 $2 $3" = "-m pip freeze" ]; then
  echo "numpy==2.5.4"
  case " $* " in *" --exclude-editable "*) ;; *) echo "-e /work/vietlott" ;; esac
  exit 0
fi
if [ "$1 $2" = "-m pip_audit" ]; then
  out=""; req=""; prev=""; format=""
  for a in "$@"; do
    [ "$prev" = "--output" ] && out="$a"
    [ "$prev" = "--format" ] && format="$a"
    [ "$prev" = "-r" ] && req="$a"
    prev="$a"
  done
  [ "$format" = json ] || { echo "cần JSON" >&2; exit 97; }
  case " $* " in
    *" --strict "*)
      if [ -n "$req" ] && grep -q "^-e " "$req"; then echo "ERROR: editable" >&2; exit 1; fi
      if [ -z "$req" ] && [ "$STUB_EDITABLE" = 1 ]; then echo "ERROR: distribution marked as editable" >&2; exit 1; fi ;;
  esac
  case "$STUB_OUTCOME" in
    broken) echo "network error" >&2; exit 2 ;;
    *) printf '%s' "$STUB_REPORT" > "$out"; [ "$STUB_OUTCOME" = clean ]; exit $? ;;
  esac
fi
echo "lệnh python không lường trước: $*" >&2
exit 97
"""
HEADINGS = {"vla": "## Gói của pipeline và bộ kiểm", "vietlott": "## Gói của engine Vietlott"}
TODAY = date(2026, 12, 24)
ENTRY = {"package": "Some_Lib", "version": "4.7.0", "id": "CVE-1", "reason": "mã không gọi hàm hỏng", "absent": ["broken_call"],
         "checked": "2026-12-20", "review_by": "2027-01-15"}


def _vuln(id_: str = "CVE-1", aliases: tuple[str, ...] = (), fixes: tuple[str, ...] = (), text: str = "mô tả") -> dict:
    return {"id": id_, "aliases": list(aliases), "fix_versions": list(fixes), "description": text}


def _report(*found: tuple[str, str, list[dict]]) -> dict:
    return {"dependencies": [{"name": name, "version": version, "vulns": vulns} for name, version, vulns in found], "fixes": []}


def _run(tmp_path: Path, content: dict | str | None, today: date = TODAY, accepted: list[dict] | None = None) -> tuple[int, str]:
    source, known, summary = tmp_path / "audit.json", tmp_path / "accepted.json", tmp_path / "summary.md"
    if content is not None:
        source.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    known.write_text(json.dumps([ENTRY] if accepted is None else accepted), encoding="utf-8")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("GITHUB_STEP_SUMMARY", str(summary))
        code = report.main([str(source), "--title", "Thử", "--accepted", str(known), "--today", today.isoformat()])
    return code, summary.read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("bash") is None, reason="cần bash")
@pytest.mark.parametrize("job", ["vla", "vietlott"])
@pytest.mark.parametrize(("outcome", "code", "line"), [
    ("clean", 0, "Không có lỗ hổng đã biết trong 1 gói."),
    ("vulns", 1, "| ĐỎ | urllib3 1.26.0 | PYSEC-2021-108 | đã có bản vá: 1.26.5 |"),
    ("broken", 2, "pip-audit không cho kết quả dùng được"),
])
def test_the_audit_step_turns_red_only_on_findings_and_always_reports(
        tmp_path: Path, job: str, outcome: str, code: int, line: str) -> None:
    step = next(step for step in _steps(job) if "pip_audit" in str(step.get("run", "")))
    assert "shell" not in step, "khối chạy bằng shell mặc định của GitHub: bash -e"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "python"
    fake.write_text(FAKE_PYTHON, encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    script = tmp_path / "step.sh"
    script.write_text(step["run"], encoding="utf-8")
    summary = tmp_path / "summary.md"
    found = [_vuln("PYSEC-2021-108", fixes=("1.26.5",))] if outcome == "vulns" else []
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "GITHUB_STEP_SUMMARY": str(summary),
           "STUB_OUTCOME": outcome, "STUB_EDITABLE": "1" if job == "vietlott" else "0", "REAL_PYTHON": sys.executable,
           "STUB_REPORT": json.dumps(_report(("urllib3", "1.26.0", found))), "STUB_LOG": str(tmp_path / "calls.log")}
    checkout = tmp_path / "checkout"
    work = checkout if job == "vla" else checkout / "vietlott"
    work.mkdir(parents=True)
    (checkout / "scripts").symlink_to(ROOT / "scripts", target_is_directory=True)
    result = subprocess.run(["bash", "-e", str(script)], check=False, cwd=work, env=env, capture_output=True, text=True)
    assert result.returncode == code, result.stdout + result.stderr
    text = summary.read_text(encoding="utf-8")
    assert text.startswith(HEADINGS[job]) and line in text, text
    assert "--strict" in (tmp_path / "calls.log").read_text(encoding="utf-8")


@pytest.mark.parametrize(("found", "today", "why"), [
    (("some-lib", "4.7.0", [_vuln()]), TODAY, None),
    (("some-lib", "4.7.0", [_vuln("GHSA-9", aliases=("CVE-1",))]), TODAY, None),
    (("some-lib", "4.7.0", [_vuln()]), date(2027, 1, 15), None),
    (("some-lib", "4.7.0", [_vuln()]), date(2027, 1, 16), "quá hạn xem lại 2027-01-15"),
    (("some-lib", "4.7.0", [_vuln(fixes=("4.7.1", "5.0"))]), TODAY, "đã có bản vá: 4.7.1, 5.0"),
    (("some-lib", "4.8.0", [_vuln()]), TODAY, "chỉ mới xem xét ở bản 4.7.0"),
    (("some-lib", "4.7.0", [_vuln("CVE-2")]), TODAY, "chưa có bản vá và chưa ai xem xét"),
    (("other-lib", "4.7.0", [_vuln()]), TODAY, "chưa có bản vá và chưa ai xem xét"),
])
def test_a_reviewed_flaw_is_tolerated_only_while_every_condition_holds(
        tmp_path: Path, capsys: pytest.CaptureFixture[str], found: tuple, today: date, why: str | None) -> None:
    code, text = _run(tmp_path, _report(("clean-lib", "1.0", []), found), today)
    printed = capsys.readouterr().out
    if why is None:
        assert code == 0 and "| chấp nhận | some-lib 4.7.0 |" in text and ENTRY["reason"] in text, text
        assert "::error" not in printed
    else:
        assert code == 1 and f"| ĐỎ | {found[0]} {found[1]} |" in text and why in text, text
        assert f"::error title={found[0]} {found[1]}::" in printed and why in printed


def test_one_reviewed_flaw_does_not_hide_a_new_one(tmp_path: Path) -> None:
    code, text = _run(tmp_path, _report(("some-lib", "4.7.0", [_vuln(), _vuln("CVE-2")]), ("requests", "2.0", [_vuln("CVE-3")])))
    rows = [line.split(" | ")[0] for line in text.splitlines() if line.startswith(("| ĐỎ", "| chấp nhận"))]
    assert code == 1 and rows == ["| ĐỎ", "| ĐỎ", "| chấp nhận"], text


@pytest.mark.parametrize("content", [
    None, "", "[]", "{}", _report(), {"dependencies": [{"name": "local", "skip_reason": "không có trên PyPI"}], "fixes": []},
])
def test_an_audit_that_checked_nothing_is_never_green(tmp_path: Path, content: dict | str | None) -> None:
    code, text = _run(tmp_path, content)
    assert code == 2 and "pip-audit không cho kết quả dùng được" in text


def test_the_table_survives_the_text_of_an_advisory(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    nasty = "dòng một\n::error::giả | cột thừa\n" + "x" * 900
    code, text = _run(tmp_path, _report(("some-lib", "4.7.0", [_vuln(text=nasty)])))
    row = next(line for line in text.splitlines() if line.startswith("| chấp nhận"))
    assert code == 0 and len(re.findall(r"(?<!\\)\|", row)) == 6 and len(row) < 700
    assert not any(line.lstrip().startswith("::") for line in capsys.readouterr().out.splitlines())


def test_the_shipped_list_says_why_and_until_when() -> None:
    entries = json.loads(report.ACCEPTED.read_text(encoding="utf-8"))
    assert len({(entry["package"], entry["id"]) for entry in entries}) == len(entries)
    pins = requirement_pins()
    code = "\n".join(path.read_text(encoding="utf-8") for folder in ("src", "scripts", "vietlott/src")
                     for path in sorted((ROOT / folder).rglob("*.py")))
    assert "import lightgbm" in code
    for entry in entries:
        assert set(entry) == set(ENTRY) and len(entry["reason"]) > 40 and entry["absent"], entry
        window = date.fromisoformat(entry["review_by"]) - date.fromisoformat(entry["checked"])
        assert 0 < window.days <= 100, f"{entry['package']}: hạn xem lại quá xa"
        assert pins.get(report.normal(entry["package"]), entry["version"]) == entry["version"], f"{entry['package']}: đã đổi bản ghim"
        assert [word for word in entry["absent"] if word in code] == [], f"{entry['package']}: mã nay có chỗ gọi tới phần hỏng"
