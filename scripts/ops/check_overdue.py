from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "vietlott" / "src")]

from core.regional_domain import REGIONS, required_date
from core.time_policy import VIETNAM_TZ, latest_complete_draw_date
from vlm.updates.schedule import LIVE_PRODUCTS, overdue
from workflow_map import load

OWN_WORKFLOW = "overdue-alarm.yml"
GRACE = timedelta(hours=12)
MIN_RED = 3
MIN_RED_SPAN = timedelta(hours=12)
RED = frozenset({"failure", "timed_out", "startup_failure"})
GREEN = "success"
ATTEMPTS = 3


@dataclass(frozen=True)
class Finding:
    subject: str
    alarm: bool
    detail: str


def last_csv_date(path: Path) -> date | None:
    if not path.exists():
        return None
    with path.open(encoding="utf-8", newline="") as handle:
        days = [str(row.get("date") or "")[:10] for row in csv.DictReader(handle)]
    return date.fromisoformat(max(days)) if any(days) else None


def last_vietlott_draws(path: Path) -> dict[str, tuple[str, int]]:
    if not path.exists():
        return {}
    seen: dict[str, tuple[str, set[int]]] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            game, day = str(row["game_type"]), str(row["draw_date"])[:10]
            latest = seen.get(game)
            if latest is None or day > latest[0]:
                seen[game] = (day, {row["draw_id"]})
            elif day == latest[0]:
                latest[1].add(row["draw_id"])
    return {game: (day, len(draws)) for game, (day, draws) in seen.items()}


def ledger_finding(subject: str, last: date | None, late: bool, today: date, have: str, due: str) -> Finding:
    if last is not None and last > today:
        return Finding(subject, True, f"{have}, ở sau hôm nay ({today}): sổ ghi sai ngày")
    return Finding(subject, late, f"{have}, phải có {due}")


def ledger_findings(root: Path, now: datetime, grace: timedelta = GRACE) -> list[Finding]:
    today, then = now.astimezone(VIETNAM_TZ).date(), (now - grace).astimezone(VIETNAM_TZ)
    daily = [("Sổ XSMB", root / "data" / "xsmb.csv", latest_complete_draw_date(now=then))]
    daily += [(f"Sổ {name}", root / "data" / "regions" / f"xs{code}.csv", required_date(then)) for code, name in REGIONS.items()]
    out = []
    for subject, path, due in daily:
        last = last_csv_date(path)
        out.append(ledger_finding(subject, last, last is None or last < due, today,
                                  f"kỳ cuối {last or 'không có'}", f"kỳ {due}"))
    draws = last_vietlott_draws(root / "vietlott" / "data" / "results" / "results.jsonl")
    for product in LIVE_PRODUCTS:
        last_day, count = draws.get(product, (None, 0))
        late, due_slot = overdue(product, then, last_day, count)
        out.append(ledger_finding(f"Sổ Vietlott {product}", date.fromisoformat(last_day) if last_day else None, late, today,
                                  f"ngày cuối {last_day or 'không có'} ({count} kỳ)", due_slot))
    return out


def _at(run: dict, key: str) -> datetime:
    return datetime.fromisoformat(str(run[key]).replace("Z", "+00:00"))


def red_streak(runs: Iterable[dict], now: datetime) -> tuple[int, timedelta]:
    red: list[dict] = []
    for run in sorted(runs, key=lambda run: _at(run, "updated_at"), reverse=True):
        if run.get("conclusion") == GREEN:
            return len(red), now - _at(run, "updated_at") if red else timedelta(0)
        if run.get("conclusion") in RED:
            red.append(run)
    return len(red), now - min(_at(run, "created_at") for run in red) if red else timedelta(0)


def workflow_findings(
    runs_of: Callable[[str], list[dict]], scheduled: dict[str, str], now: datetime,
    *, min_red: int = MIN_RED, min_span: timedelta = MIN_RED_SPAN,
) -> list[Finding]:
    out = []
    for file, name in scheduled.items():
        count, span = red_streak(runs_of(file), now)
        out.append(Finding(f"Workflow {file}", count >= min_red and span >= min_span,
                           f"{name}: {count} lượt đỏ liền, {span.total_seconds() / 3600:.1f} giờ chưa có lượt xanh" if count
                           else f"{name}: lượt gần nhất xanh"))
    return out


def scheduled_workflows(folder: Path) -> dict[str, str]:
    return {file: flow.name for file, flow in load(folder).items() if flow.crons and file != OWN_WORKFLOW}


def fetch_json(url: str, token: str, *, opener=urllib.request.urlopen, sleep=time.sleep) -> dict:
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2022-11-28",
    })
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with opener(request, timeout=30) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == ATTEMPTS or (isinstance(exc, urllib.error.HTTPError) and exc.code < 500):
                raise
        sleep(5 * attempt)
    raise AssertionError("không tới được đây")


def render(findings: Sequence[Finding]) -> str:
    rows = ["| | Đối tượng | Tình trạng |", "|---|---|---|"]
    rows += [f"| {'ĐỎ' if item.alarm else 'ổn'} | {item.subject} | {item.detail} |"
             for item in sorted(findings, key=lambda item: not item.alarm)]
    return "\n".join(rows)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Báo đỏ khi một sổ kết quả quá hạn hoặc một workflow theo lịch đỏ nhiều lượt liền.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--now", type=datetime.fromisoformat, help="thời điểm chấm, có múi giờ; bỏ trống là bây giờ")
    parser.add_argument("--repository", default=os.environ.get("REPOSITORY", ""))
    args = parser.parse_args(argv)
    now = args.now or datetime.now(UTC)
    if now.tzinfo is None:
        parser.error("--now phải có múi giờ")

    findings = ledger_findings(args.root, now)
    token = os.environ.get("GH_TOKEN", "")
    unreachable = None
    if args.repository and token:
        base = f"https://api.github.com/repos/{args.repository}/actions/workflows"
        try:
            findings += workflow_findings(
                lambda file: fetch_json(f"{base}/{file}/runs?branch=main&per_page=100", token)["workflow_runs"],
                scheduled_workflows(args.root / ".github" / "workflows"), now)
        except (urllib.error.URLError, TimeoutError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code < 500:
                raise
            unreachable = repr(exc)
    else:
        unreachable = "thiếu REPOSITORY hoặc GH_TOKEN"

    text = render(findings)
    print(text)
    if unreachable:
        print(f"::warning::Chưa kiểm được các workflow: {unreachable}")
    alarms = [item for item in findings if item.alarm]
    for item in alarms:
        print(f"::error title={item.subject}::{item.detail}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    return 1 if alarms else 0


if __name__ == "__main__":
    sys.exit(main())
