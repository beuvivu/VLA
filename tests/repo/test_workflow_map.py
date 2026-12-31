from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("workflow_map", ROOT / "scripts/ops/workflow_map.py")
MAP = importlib.util.module_from_spec(SPEC)
sys.modules["workflow_map"] = MAP
SPEC.loader.exec_module(MAP)


def test_the_published_map_matches_the_workflows():
    text = MAP.DOC.read_text(encoding="utf-8")
    assert MAP.updated_document(text, MAP.load()) == text, "chạy: python3 scripts/ops/workflow_map.py --write"


def test_every_link_between_workflows_points_at_something_real():
    workflows = MAP.load()
    assert set(workflows) == {path.name for path in (ROOT / ".github/workflows").iterdir()}
    assert {(w.file, target) for w in workflows.values() for target in w.dispatches} == {
        ("live-results.yml", "update-data.yml"), ("vlm-results.yml", "vietlott-results.yml")}
    assert MAP.broken_links(workflows) == []


@pytest.mark.parametrize(("crons", "want"), [
    (["17 3 * * 1"], "cron `17 3 * * 1`"),
    (["23 0 * * *", "23 12 * * *"], "cron `23 0 * * *`, `23 12 * * *`"),
    ([f"{m} {h} * * *" for h in range(24) for m in (13, 43)], "48 dòng cron: phút 13 và 43 của mọi giờ"),
    ([f"41 {h} * * *" for h in (2, 5, 8, 11)], "4 dòng cron: phút 41 của giờ 2, 5, 8, 11 (UTC)"),
    (["1 2 * * *", "2 3 * * *", "3 4 * * *", "4 5 * * *"], "cron `1 2 * * *`, `2 3 * * *`, `3 4 * * *`, `4 5 * * *`"),
    (["1 2 * * *", "1 3 * * *", "1 4 * * *", "1 5 * * 1"], "cron `1 2 * * *`, `1 3 * * *`, `1 4 * * *`, `1 5 * * 1`"),
    (["*/5 2 * * *", "1 3 * * *", "1 4 * * *", "1 5 * * *"], "cron `*/5 2 * * *`, `1 3 * * *`, `1 4 * * *`, `1 5 * * *`"),
])
def test_timers_are_summed_up_only_when_the_summary_says_the_same(crons: list[str], want: str):
    assert MAP.timers(crons) == want


def _write(folder: Path, file: str, body: str) -> None:
    (folder / file).write_text(body, encoding="utf-8")


def test_the_link_rules_catch_each_kind_of_break(tmp_path):
    _write(tmp_path, "source.yml", "name: Nguồn\non:\n  workflow_dispatch:\njobs: {}\n")
    _write(tmp_path, "follower.yml", "name: Theo\non:\n  workflow_run:\n    workflows: [Nguồn]\n    types: [completed]\njobs: {}\n")
    _write(tmp_path, "caller.yml", "name: Gọi\non: push\njobs:\n  a:\n    steps:\n"
                                   "      - run: curl -X POST $API/actions/workflows/source.yml/dispatches\n")
    assert MAP.broken_links(MAP.load(tmp_path)) == []

    _write(tmp_path, "typo.yml", "name: Sai\non:\n  workflow_run:\n    workflows: [Nguon]\njobs: {}\n")
    _write(tmp_path, "renamed.yml", "name: Đổi\non: push\njobs:\n  a:\n    steps:\n"
                                    "      - run: python -c \"dispatch('old-name.yml')\"\n")
    _write(tmp_path, "closed.yml", "name: Đóng\non: push\njobs: {}\n")
    _write(tmp_path, "needs-dispatch.yml", "name: Cần\non: push\njobs:\n  a:\n    steps:\n"
                                           "      - run: curl $API/actions/workflows/closed.yml/dispatches\n")
    _write(tmp_path, "ping.yml", "name: Ping\non:\n  workflow_run:\n    workflows: [Pong]\njobs:\n  a:\n    steps:\n"
                                 "      - run: curl $API/actions/workflows/pong.yml/dispatches\n")
    _write(tmp_path, "pong.yml", "name: Pong\non:\n  workflow_dispatch:\njobs: {}\n")
    problems = "\n".join(MAP.broken_links(MAP.load(tmp_path)))
    assert "typo.yml: workflow_run theo 'Nguon'" in problems
    assert "renamed.yml: gọi old-name.yml" in problems
    assert "closed.yml không khai workflow_dispatch" in problems
    assert "vòng kích hoạt" in problems and "ping.yml" in problems and "pong.yml" in problems


def _calls_the_owner_is_told_to_make(text: str) -> dict[str, dict]:
    rows = re.findall(r"^\|[^|\n]*\|[^|\n]*\| `([\w.-]+\.yml)` \| `(\{.*\})` \|$", text, flags=re.MULTILINE)
    assert len(rows) == len(dict(rows))
    return {file: json.loads(body) for file, body in rows}


def test_every_call_the_owner_is_told_to_make_is_one_github_accepts():
    calls = _calls_the_owner_is_told_to_make((ROOT / "documentation/operations/scheduling.md").read_text(encoding="utf-8"))
    assert set(calls) == {"live-results.yml", "update-data.yml", "vlm-results.yml"}
    for file, body in calls.items():
        document = yaml.safe_load((ROOT / ".github/workflows" / file).read_text(encoding="utf-8"))
        assert "workflow_dispatch" in document[True], file
        declared = set(((document[True]["workflow_dispatch"] or {}).get("inputs") or {}))
        assert body.pop("ref") == "main" and set(body) <= {"inputs"} and set(body.get("inputs", {})) <= declared, file


def test_no_workflow_waits_for_an_event_the_documented_token_cannot_send():
    assert [w.file for w in MAP.load().values() if "repository_dispatch" in w.events] == []
