from __future__ import annotations

import ast
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

from core.time_policy import closed_days

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "vietlott"
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("vlm-*.yml"))
PAGES_ACTIONS = ("actions/deploy-pages", "actions/upload-pages-artifact", "actions/configure-pages")


def test_the_engine_is_a_self_contained_project() -> None:
    for rel in ("pyproject.toml", "src/vietlott_engine/__init__.py", "src/vlm/__init__.py",
                "data/seed", "scripts/persist_site.py", "scripts/build_site.py", "tests/conftest.py"):
        assert (ENGINE / rel).exists(), rel
    assert {p.name for p in WORKFLOWS} == {"vlm-ci.yml", "vlm-results.yml"}


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def pages_violations(document: dict) -> list[str]:
    found = []
    if (document.get("permissions") or {}).get("pages"):
        found.append("permissions.pages")
    for name, job in (document.get("jobs") or {}).items():
        if (job.get("permissions") or {}).get("pages") or "environment" in job:
            found.append(f"{name}: quyền/môi trường Pages")
        for step in job.get("steps") or []:
            uses = str(step.get("uses", ""))
            if uses.startswith(PAGES_ACTIONS):
                found.append(f"{name}: {uses}")
    return found


def cache_paths_outside_engine(document: dict) -> list[str]:
    bad = []
    for job in (document.get("jobs") or {}).values():
        for step in job.get("steps") or []:
            if str(step.get("uses", "")).startswith("actions/cache"):
                for line in str((step.get("with") or {}).get("path", "")).splitlines():
                    if line.strip() and not line.strip().startswith("vietlott/"):
                        bad.append(line.strip())
    return bad


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_engine_workflows_run_inside_the_engine_and_never_deploy_pages(workflow: Path) -> None:
    document = _load(workflow)
    assert document["defaults"]["run"]["working-directory"] == "vietlott"
    assert pages_violations(document) == []
    assert cache_paths_outside_engine(document) == []


def _cache_steps(workflow: str, action: str) -> list[tuple[str, dict]]:
    jobs = _load(ROOT / ".github" / "workflows" / workflow)["jobs"]
    return [(f"{workflow}:{name}", step["with"]) for name, job in jobs.items() for step in job.get("steps") or []
            if str(step.get("uses", "")).startswith(action)]


def test_every_reader_of_the_engine_state_asks_for_exactly_what_the_engine_saves() -> None:
    ((writer, saved),) = _cache_steps("vlm-results.yml", "actions/cache/save")
    readers = dict(step for name in ("vlm-results.yml", "vietlott-results.yml")
                   for step in _cache_steps(name, "actions/cache/restore"))
    assert writer == "vlm-results.yml:results"
    assert set(readers) == {"vlm-results.yml:due", "vlm-results.yml:results", "vietlott-results.yml:build"}
    assert len(saved["path"].split()) == 6 and "vietlott/data/results/status.json" in saved["path"].split()
    for name, step in readers.items():
        assert step == {**saved, "restore-keys": "vqe-state-"}, name
    assert saved["key"].startswith("vqe-state-")


def test_the_rules_themselves_catch_violations() -> None:
    deploy = {
        "permissions": {"contents": "write", "pages": "write"},
        "jobs": {"deploy": {"environment": {"name": "github-pages"},
                            "steps": [{"uses": "actions/deploy-pages@v5"}]}},
    }
    assert len(pages_violations(deploy)) == 3
    cache = {"jobs": {"j": {"steps": [{"uses": "actions/cache/save@v6",
                                       "with": {"path": "vietlott/data/products\ndata/parquet\n"}}]}}}
    assert cache_paths_outside_engine(cache) == ["data/parquet"]


def test_installing_the_engine_never_swaps_a_package_vla_pinned() -> None:
    import re
    import tomllib

    from packaging.requirements import Requirement

    pins: dict[str, str] = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?==([^\s;#]+)", line.strip())
        if match:
            pins[match.group(1).lower().replace("_", "-")] = match.group(2)
    project = tomllib.loads((ROOT / "vietlott" / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    shared = {}
    for text in project["dependencies"]:
        requirement = Requirement(text)
        name = requirement.name.lower().replace("_", "-")
        if name in pins:
            shared[name] = (pins[name], requirement.specifier)
    assert {"numpy", "scikit-learn", "scipy"} <= shared.keys(), "phải có gói chung để kiểm, nếu không phép kiểm rỗng"
    excluded = {name: f"VLA ghim {pin}, engine khai {spec}" for name, (pin, spec) in shared.items()
                if not spec.contains(pin, prereleases=True)}
    assert not excluded, excluded


def _engine_new_years(source: str) -> list[str]:
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and [getattr(t, "id", "") for t in node.targets] == ["TET_NEW_YEAR"]:
            return [n.value for n in ast.walk(node.value) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    return []


def test_the_engine_closes_for_the_same_tet_as_the_xsmb_calendar() -> None:
    stated = _engine_new_years((ENGINE / "src/vietlott_engine/forecast/schedule.py").read_text(encoding="utf-8"))
    calendar = json.loads((ROOT / "tests/fixtures/tet_calendar.json").read_text(encoding="utf-8"))["mung_1_tet"]
    assert stated == [day for year, day in sorted(calendar.items()) if int(year) >= 2017]
    for day in stated:
        eve = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
        assert {eve, day} <= closed_days(), day
