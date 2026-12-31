from __future__ import annotations

import copy
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = {path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
             for path in sorted((ROOT / ".github" / "workflows").glob("*.yml"))}
PACKAGE, DEPLOY = "actions/upload-pages-artifact@", "actions/deploy-pages@"
ON_MAIN = {"github.ref_name": "main", "github.event.repository.default_branch": "main"}
PAGE = "https://trang.example/"
SHORTEST_WAIT = 10


def _uses(step: dict, action: str) -> bool:
    return step.get("uses", "").startswith(action)


def _value(expression: str, context: dict[str, str]):
    names = re.sub(r"'[^']*'", "", expression)
    for name in sorted(set(re.findall(r"(?:steps|github)(?:\.[\w-]+)+", names)), key=len, reverse=True):
        expression = expression.replace(name, repr(context.get(name, "")))
    for theirs, ours in (("always()", "True"), ("&&", " and "), ("||", " or ")):
        expression = expression.replace(theirs, ours)
    return eval(expression, {"__builtins__": {}})


def _play(job: dict, attempts: list[str], window: str = "true") -> tuple[list[dict], bool, str]:
    begin = next(i for i, step in enumerate(job["steps"]) if _uses(step, PACKAGE))
    context = {**ON_MAIN, "steps.window.outputs.deploy": window}
    left, ran, red = list(attempts), [], False
    for step in job["steps"][begin:]:
        condition = str(step.get("if", "")).strip().removeprefix("${{").removesuffix("}}").strip()
        outcome = "skipped"
        if (not red or "always()" in condition) and (not condition or _value(condition, context)):
            ran.append(step)
            outcome = left.pop(0) if _uses(step, DEPLOY) else "success"
        if "id" in step:
            context[f"steps.{step['id']}.outcome"] = outcome
            context[f"steps.{step['id']}.outputs.page_url"] = PAGE if outcome == "success" else ""
        red = red or (outcome == "failure" and step.get("continue-on-error") is not True)
    return ran, red, _value(job["environment"]["url"].removeprefix("${{").removesuffix("}}").strip(), context)


def _seconds(steps: list[dict]) -> int:
    return sum(int(found) for step in steps for found in re.findall(r"\bsleep (\d+)", step.get("run", "")))


def _problems(document: dict) -> list[str]:
    found = []
    jobs = document["jobs"]
    for name, job in jobs.items():
        steps = job.get("steps", [])
        if not all(any(_uses(step, action) for step in steps) for action in (PACKAGE, DEPLOY)):
            continue
        package = next(step for step in steps if _uses(step, PACKAGE))["with"]["name"]
        if any(step["with"]["artifact_name"] != package for step in steps if _uses(step, DEPLOY)):
            found.append(f"{name}: triển khai một gói khác gói vừa tải lên")
        ran, red, url = _play(job, ["success", "success"])
        if red or url != PAGE or sum(_uses(step, DEPLOY) for step in ran) != 1 or _seconds(ran):
            found.append(f"{name}: lần đầu xong mà vẫn chờ, làm lại hoặc mất địa chỉ trang")
        ran, red, url = _play(job, ["failure", "success"])
        tries = [i for i, step in enumerate(ran) if _uses(step, DEPLOY)]
        if red or url != PAGE or len(tries) != 2:
            found.append(f"{name}: lần đầu hỏng mà không thử lại")
        elif _seconds(ran[tries[0]:tries[1]]) < SHORTEST_WAIT:
            found.append(f"{name}: thử lại ngay, GitHub chưa kịp thấy gói")
        if not _play(job, ["failure", "failure"])[1]:
            found.append(f"{name}: hỏng cả hai lần mà job vẫn xanh")
        followers = [other for other, body in jobs.items() if name in body.get("needs", [])
                     and any(_uses(step, DEPLOY) for step in body.get("steps", []))]
        if job.get("continue-on-error") and not followers:
            found.append(f"{name}: lần triển khai cuối của lượt hỏng mà lượt vẫn xanh")
    return found


def _job(workflow: str, name: str) -> dict:
    return WORKFLOWS[workflow]["jobs"][name]


SAME_JOB = [("pages.yml", "deploy"), ("regional-results.yml", "sync"),
            ("update-data.yml", "deploy-pages"), ("update-data.yml", "publish-results")]


def test_every_job_that_packages_and_deploys_the_site_is_covered() -> None:
    assert [(file, name) for file, document in WORKFLOWS.items() for name, job in sorted(document["jobs"].items())
            if all(any(_uses(step, action) for step in job.get("steps", [])) for action in (PACKAGE, DEPLOY))] == SAME_JOB


@pytest.mark.parametrize("workflow", sorted({file for file, _ in SAME_JOB}))
def test_a_deployment_that_fails_is_tried_once_more_and_is_red_when_it_fails_again(workflow: str) -> None:
    assert _problems(WORKFLOWS[workflow]) == []


def test_the_page_of_the_day_does_not_deploy_when_the_window_says_no() -> None:
    ran, red, _ = _play(_job("regional-results.yml", "sync"), [], window="false")
    assert not red and not [step for step in ran if _uses(step, DEPLOY) or _seconds([step])]


def _drop_retry(job: dict) -> None:
    job["steps"] = [step for step in job["steps"] if step.get("id") != "redeployment"]


def _hide_both(job: dict) -> None:
    next(step for step in job["steps"] if step.get("id") == "redeployment")["continue-on-error"] = True


def _no_pause(job: dict) -> None:
    job["steps"] = [step for step in job["steps"] if "sleep" not in step.get("run", "")]


def _always_retry(job: dict) -> None:
    for step in job["steps"]:
        if step.get("if") == "steps.deployment.outcome == 'failure'":
            step["if"] = "always()"


def _stop_at_the_first(job: dict) -> None:
    del next(step for step in job["steps"] if step.get("id") == "deployment")["continue-on-error"]


def _other_package(job: dict) -> None:
    next(step for step in job["steps"] if step.get("id") == "redeployment")["with"]["artifact_name"] = "github-pages"


def _hide_the_job(job: dict) -> None:
    job["continue-on-error"] = True


def _forget_the_address(job: dict) -> None:
    job["environment"]["url"] = "${{ steps.deployment.outputs.page_url }}"


@pytest.mark.parametrize("damage,said", [
    (_drop_retry, "không thử lại"),
    (_hide_both, "hỏng cả hai lần mà job vẫn xanh"),
    (_no_pause, "chưa kịp thấy gói"),
    (_always_retry, "lần đầu xong mà vẫn chờ"),
    (_stop_at_the_first, "không thử lại"),
    (_other_package, "gói khác"),
    (_hide_the_job, "lượt vẫn xanh"),
    (_forget_the_address, "không thử lại"),
])
def test_the_rule_catches_each_way_a_failed_deployment_could_be_lost(damage, said: str) -> None:
    document = copy.deepcopy(WORKFLOWS["update-data.yml"])
    damage(document["jobs"]["deploy-pages"])
    problems = _problems(document)
    assert problems and all(line.startswith("deploy-pages: ") for line in problems)
    assert any(said in line for line in problems), problems
