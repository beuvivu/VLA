from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/inspect-reference.yml").read_text(encoding="utf-8"))
INPUTS = WORKFLOW[True]["workflow_dispatch"]["inputs"]
STEPS = WORKFLOW["jobs"]["inspect"]["steps"]
READ = STEPS[-1]
SCRIPTS = {path.stem.removeprefix("inspect_reference_"): path
           for path in sorted((ROOT / "scripts/reference").glob("inspect_reference_*.py"))}
PACKAGES = {"requests": "requests", "bs4": "beautifulsoup4", "playwright": "playwright"}
LEFT_AT_THE_SCRIPT_DEFAULT = {("articles", "MAX_ROWS"), ("bridge", "MAX_TABLES"), ("pages", "BODY_CHARS"),
                              ("pages", "HTML_CHARS")}


def tools_of(condition: str) -> set[str]:
    return set(json.loads(re.fullmatch(r"contains\(fromJSON\('(\[.*\])'\), inputs\.tool\)", condition).group(1)))


def installed(tool: str) -> set[str]:
    commands = "\n".join(step["run"] for step in STEPS if "if" in step and tool in tools_of(step["if"]))
    return set(re.findall(r"([A-Za-z0-9_-]+)==", commands))


def third_party(tree: ast.AST) -> set[str]:
    names = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    return {name.partition(".")[0] for name in names} - set(sys.stdlib_module_names)


def settings_read(tree: ast.AST) -> set[str]:
    return {node.args[0].value for node in ast.walk(tree)
            if isinstance(node, ast.Call) and ast.unparse(node.func) == "os.environ.get"}


def settings_passed(tool: str) -> dict[str, str]:
    found = {}
    for name, expression in READ["env"].items():
        plain = re.fullmatch(r"\$\{\{ inputs\.(\w+) \}\}", expression)
        limited = re.fullmatch(r"\$\{\{ inputs\.tool == '(\w+)' && inputs\.(\w+) \|\| '' \}\}", expression)
        assert plain or limited, expression
        if plain:
            found[name] = plain.group(1)
        elif limited.group(1) == tool:
            found[name] = limited.group(2)
    return found


def _tree(tool: str) -> ast.AST:
    return ast.parse(SCRIPTS[tool].read_text(encoding="utf-8"))


def test_every_tool_on_the_form_runs_a_script_and_every_script_is_on_the_form(tmp_path: Path) -> None:
    assert set(INPUTS["tool"]["options"]) == set(SCRIPTS) and len(SCRIPTS) == 7
    assert len(INPUTS) <= 10
    python = tmp_path / "python"
    python.write_text('#!/bin/sh\necho "$1"\n', encoding="utf-8")
    python.chmod(0o755)
    for tool in INPUTS["tool"]["options"]:
        env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "TOOL": tool}
        called = subprocess.run(["bash", "-e", "-c", READ["run"]], env=env, capture_output=True, text=True, check=True)
        assert (ROOT / called.stdout.strip()).is_file(), called.stdout


@pytest.mark.parametrize("tool", sorted(SCRIPTS))
def test_each_tool_gets_the_packages_its_script_imports(tool: str) -> None:
    needed = {PACKAGES[name] for name in third_party(_tree(tool))}
    assert needed and needed <= installed(tool)


def test_every_setting_travels_from_the_form_to_a_script_that_reads_it() -> None:
    used = set()
    for tool in SCRIPTS:
        read, passed = settings_read(_tree(tool)), settings_passed(tool)
        assert {(tool, name) for name in read - passed.keys()} == {
            pair for pair in LEFT_AT_THE_SCRIPT_DEFAULT if pair[0] == tool}
        used |= {passed[name] for name in read & passed.keys()}
    assert used == INPUTS.keys() - {"tool"}


@pytest.mark.parametrize("tool", sorted(name for name in SCRIPTS if "playwright" not in third_party(_tree(name))))
def test_a_blank_field_means_the_default_of_the_script(tool: str) -> None:
    blank = {name: "" for name in READ["env"]}
    result = subprocess.run([sys.executable, str(SCRIPTS[tool])], cwd=ROOT, env={**os.environ, **blank},
                            capture_output=True, text=True, check=False)
    assert result.returncode == 2 and "Traceback" not in result.stderr, result.stderr
