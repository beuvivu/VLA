from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from install_helpers import AUDIT

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
VERSION_FILE = ".python-version"


def pinned_version(root: Path = ROOT) -> str:
    text = (root / VERSION_FILE).read_text(encoding="utf-8").strip()
    assert re.fullmatch(r"3\.\d+", text), f"{VERSION_FILE} phải là '3.<minor>', không phải {text!r}"
    return text


def setup_python_steps(workflow: dict):
    for job_name, job in (workflow.get("jobs") or {}).items():
        for step in job.get("steps") or []:
            if str(step.get("uses", "")).startswith("actions/setup-python@"):
                yield job_name, job, step


def violations(workflow: dict, version: str) -> list[str]:
    out = []
    for job_name, job, step in setup_python_steps(workflow):
        given = step.get("with") or {}
        if given.get("python-version-file") == VERSION_FILE and "python-version" not in given:
            continue
        if str(given.get("python-version", "")).strip() == "${{ matrix.python }}":
            matrix = (job.get("strategy") or {}).get("matrix") or {}
            listed = [str(v) for v in matrix.get("python") or []]
            listed += [str(extra.get("python")) for extra in matrix.get("include") or [] if "python" in extra]
            if version in listed:
                continue
            out.append(f"{job_name}: ma trận {listed} thiếu {version}")
            continue
        out.append(f"{job_name}: {given}")
    return out


def test_the_version_file_names_a_minor_release():
    pinned_version()


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_setup_python_step_reads_the_version_file(path):
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert violations(workflow, pinned_version()) == []


def test_the_workflow_rule_itself_catches_a_hard_coded_version():
    assert {"ci.yml", "update-data.yml", "vlm-ci.yml", "weekly-checks.yml"} <= {path.name for path in WORKFLOWS}
    good = {"jobs": {"a": {"steps": [{"uses": "actions/setup-python@v7",
                                      "with": {"python-version-file": VERSION_FILE}}]}}}
    pinned = {"jobs": {"a": {"steps": [{"uses": "actions/setup-python@v7", "with": {"python-version": "3.11"}}]}}}
    both = {"jobs": {"a": {"steps": [{"uses": "actions/setup-python@v7",
                                      "with": {"python-version-file": VERSION_FILE, "python-version": "3.11"}}]}}}
    stale_matrix = {"jobs": {"a": {"strategy": {"matrix": {"python": ["3.11", "3.12"]}},
                                   "steps": [{"uses": "actions/setup-python@v7",
                                              "with": {"python-version": "${{ matrix.python }}"}}]}}}
    assert violations(good, "3.15") == []
    assert violations(pinned, "3.15") and violations(both, "3.15") and violations(stale_matrix, "3.15")


def test_ruff_targets_the_pinned_version():
    version = pinned_version()
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^target-version = "py(\d+)"', text, re.M).group(1) == version.replace(".", "")


def test_the_engine_container_runs_the_pinned_version():
    version = pinned_version()
    images = re.findall(r"^FROM python:(\d+\.\d+)", (ROOT / "vietlott" / "Dockerfile").read_text(encoding="utf-8"), re.M)
    assert images and set(images) == {version}


REQUIREMENT_FILES = ("requirements.txt", "requirements-live.txt", "requirements-ml-engine.txt", "requirements-tools.txt",
                     "requirements-dev.txt")


def requirement_pins(root: Path = ROOT) -> dict[str, str]:
    pins: dict[str, str] = {}
    for name in REQUIREMENT_FILES:
        for line in (root / name).read_text(encoding="utf-8").splitlines():
            match = re.match(r"\s*([A-Za-z0-9_.-]+)==([^\s;#]+)", line)
            if match:
                pins[match.group(1).lower()] = match.group(2)
    return pins


def unpinned_requirements(text: str) -> list[str]:
    out = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        if not re.fullmatch(r"[A-Za-z0-9_.\[\],-]+==[^\s;,<>=!~]+(\s*;.*)?", line):
            out.append(line)
    return out


def test_every_direct_requirement_is_pinned_to_one_version():
    found = {name: unpinned_requirements((ROOT / name).read_text(encoding="utf-8")) for name in REQUIREMENT_FILES}
    assert {name: lines for name, lines in found.items() if lines} == {}
    assert unpinned_requirements("-r requirements.txt\n# chú thích\nnumpy==2.5.4  # ghim\nlightgbm>=4.7.0,<5.0\npytest\n") == [
        "lightgbm>=4.7.0,<5.0", "pytest"]


BOOTSTRAP = {"pip", "wheel", "setuptools"}
FILE_OPTIONS = {"-r": "-r", "--requirement": "-r", "-c": "-c", "--constraint": "-c"}


def declared_versions(root: Path = ROOT) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for path in sorted(root.glob("requirements*.txt")):
        rows = [line.split("#", 1)[0].strip() for line in path.read_text(encoding="utf-8").splitlines()]
        out[path.name] = {name.strip().lower(): version.strip()
                          for name, mark, version in (row.partition("==") for row in rows) if mark}
    return out


def nested_files(name: str, root: Path = ROOT) -> set[str]:
    path = root / name
    if not path.is_file():
        return set()
    rows = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return {row.split(None, 1)[1].strip() for row in rows if row.startswith(("-r ", "-c "))}


def install_problems(commands: list[list[str]], root: Path = ROOT) -> list[str]:
    declared = declared_versions(root)
    homes: dict[str, str] = {}
    for name, rows in declared.items():
        for package in rows:
            homes.setdefault(package, name)
    out: list[str] = []
    by_hand: dict[str, str] = {}
    for words in commands:
        files: list[str] = []
        tokens: list[str] = []
        skip = ""
        for word in words:
            if skip:
                if skip in FILE_OPTIONS:
                    files.append(word)
                    if FILE_OPTIONS[skip] == "-c" and nested_files(word, root):
                        out.append(f"-c {word}: tệp lồng -r nên pip cài hết các gói trong đó")
                skip = ""
            elif word in AUDIT.TAKES_VALUE:
                skip = word
            elif not word.startswith(("-", ".", "/", "$")) and not (root / word / "pyproject.toml").is_file():
                tokens.append(word)
        reachable = {package for name in files for home in {name, *nested_files(name, root)}
                     for package in declared.get(home, {})}
        for token in tokens:
            match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9_.-]*)(\[[^\]]*\])?(.*)", token)
            package, rule = match.group(1).lower(), match.group(3).strip()
            if package in homes:
                if rule:
                    out.append(f"{token}: phiên bản đã khai ở {homes[package]}, đừng ghim lại")
                elif package not in reachable:
                    out.append(f"{token}: thiếu -c {homes[package]}")
            elif package not in BOOTSTRAP:
                if not re.fullmatch(r"==[^\s,;<>=!~*]+", rule):
                    out.append(f"{token}: chưa ghim đúng một phiên bản")
                elif by_hand.setdefault(package, rule) != rule:
                    out.append(f"{token}: nơi khác ghim {by_hand[package]}")
    return out


def workflow_installs(root: Path = ROOT) -> list[list[str]]:
    return [words for _, step in AUDIT.workflow_steps(root) for words in AUDIT.install_commands(str(step["run"]))]


def test_every_version_is_declared_in_one_place_only():
    assert set(declared_versions()) == set(REQUIREMENT_FILES)
    homes: dict[str, set[str]] = {}
    for rows in declared_versions().values():
        for package, version in rows.items():
            homes.setdefault(package, set()).add(version)
    assert {package: versions for package, versions in homes.items() if len(versions) > 1} == {}
    installs = workflow_installs()
    used = {word for words in installs for word in words}
    assert {"numpy", "pytest", "pyyaml", "requests"} <= {word.lower() for word in used}, "tập quét rỗng"
    assert install_problems(installs) == []


@pytest.mark.parametrize("command, problems", [
    ("-c requirements.txt numpy pandas", []),
    ("-c requirements.txt -c requirements-tools.txt numpy pytest", []),
    ("--no-cache-dir -r requirements-dev.txt numpy pytest", []),
    ("--upgrade pip wheel setuptools", []),
    ("-e vietlott", []),
    ("-r requirements.txt playwright==1.55.0", []),
    ("-c requirements.txt numpy==2.5.4", ["numpy==2.5.4: phiên bản đã khai ở requirements.txt, đừng ghim lại"]),
    ("'pandas>=3.1,<4' -c requirements.txt", ["pandas>=3.1,<4: phiên bản đã khai ở requirements.txt, đừng ghim lại"]),
    ("numpy", ["numpy: thiếu -c requirements.txt"]),
    ("-c requirements.txt numpy pytest", ["pytest: thiếu -c requirements-tools.txt"]),
    ("-c requirements-dev.txt pytest", ["-c requirements-dev.txt: tệp lồng -r nên pip cài hết các gói trong đó"]),
    ("playwright", ["playwright: chưa ghim đúng một phiên bản"]),
    ("'playwright>=1.55'", ["playwright>=1.55: chưa ghim đúng một phiên bản"]),
    ("playwright==1.55.0 && pip install playwright==1.56.0", ["playwright==1.56.0: nơi khác ghim ==1.55.0"]),
    ("vietlott numpy", ["numpy: thiếu -c requirements.txt"]),
])
def test_the_one_place_rule_itself_catches_a_second_declaration(tmp_path, command, problems):
    for name, text in {"requirements.txt": "numpy==2.5.4\npandas==3.1.2\n", "requirements-tools.txt": "pytest==9.2.0\n",
                       "requirements-dev.txt": "-r requirements.txt\n-r requirements-tools.txt\n"}.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    (tmp_path / "vietlott").mkdir()
    (tmp_path / "vietlott" / "pyproject.toml").write_text("", encoding="utf-8")
    assert install_problems(list(AUDIT.install_commands(f"python -m pip install {command}")), tmp_path) == problems


def dependabot_problems(document: dict) -> list[str]:
    entries = {(entry["package-ecosystem"], entry["directory"]): entry for entry in document["updates"]}
    out = [f"thiếu mục {key}" for key in (("pip", "/"), ("pip", "/vietlott"), ("github-actions", "/")) if key not in entries]
    for key, kinds in ((("pip", "/"), {"minor", "patch"}), (("github-actions", "/"), None)):
        groups = list((entries.get(key, {}).get("groups") or {}).values())
        if len(groups) != 1 or groups[0].get("patterns") != ["*"] or "exclude-patterns" in groups[0]:
            out.append(f"{key}: phải gom mọi gói vào một nhóm")
        elif (set(groups[0]["update-types"]) if "update-types" in groups[0] else None) != kinds:
            out.append(f"{key}: nhóm phải gồm {sorted(kinds) if kinds else 'mọi loại bản nâng'}")
    return out


def test_dependabot_opens_one_pull_request_for_all_small_upgrades():
    document = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    assert dependabot_problems(document) == []
    small = {"patterns": ["*"], "update-types": ["minor", "patch"]}
    good = {"updates": [{"package-ecosystem": "pip", "directory": "/", "groups": {"a": small}},
                        {"package-ecosystem": "pip", "directory": "/vietlott"},
                        {"package-ecosystem": "github-actions", "directory": "/", "groups": {"b": {"patterns": ["*"]}}}]}
    assert dependabot_problems(good) == []
    for broken in (good["updates"][1:], good["updates"][:1] + good["updates"][2:], good["updates"][:2],
                   [{**good["updates"][0], "groups": {}}, *good["updates"][1:]],
                   [{**good["updates"][0], "groups": {"a": {**small, "patterns": ["numpy"]}}}, *good["updates"][1:]],
                   [{**good["updates"][0], "groups": {"a": {"patterns": ["*"]}}}, *good["updates"][1:]]):
        assert dependabot_problems({"updates": broken})
