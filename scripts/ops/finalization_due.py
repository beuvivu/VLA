from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime, time
from pathlib import Path

from core.time_policy import VIETNAM_TZ, latest_complete_draw_date, latest_draw_day, next_draw_day

CUTOFF = time(18, 35)


def latest_stored(root: Path) -> str:
    try:
        with (root / "data/xsmb.csv").open(newline="", encoding="utf-8") as handle:
            return max((row["date"][:10] for row in csv.DictReader(handle) if row.get("date")), default="")
    except (OSError, KeyError):
        return ""


def forecast_ready(root: Path, day: str) -> bool:
    folder = root / "data/forecast/predict"
    return all((folder / f"predict_next_{mode}_all_{day}.csv").is_file() for mode in ("loto", "de"))


def live_snapshot(root: Path) -> dict | None:
    for command in (["fetch", "--quiet", "--no-tags", "--depth=1", "origin", "live"], ["show", "FETCH_HEAD:live.json"]):
        result = subprocess.run(["git", *command], cwd=root, capture_output=True, text=True, check=False)
        if result.returncode:
            print(f"::warning::Không đọc được nhánh live: {result.stderr.strip()[-200:]}", file=sys.stderr)
            return None
    try:
        return json.loads(result.stdout)
    except ValueError:
        return {}


def live_settled(live: dict | None, latest: str) -> bool:
    if live is None or str(live.get("draw_date") or "") > latest:
        return True
    return (live.get("draw_date") == latest and live.get("status") == "complete_verified"
            and bool(live.get("verified_complete")) and bool(live.get("canonical_reconciled")))


def decide(*, now: datetime, event: str, reason: str, latest: str,
           ready: Callable[[str], bool], live: Callable[[], dict | None]) -> dict[str, str]:
    live_verified = event == "workflow_dispatch" and reason == "live_verified"
    today = latest_draw_day(now.date())
    target = today if live_verified or latest == today.isoformat() else latest_complete_draw_date(now=now, cutoff=CUTOFF)
    stored = latest == target.isoformat()
    forecast = ready(next_draw_day(target).isoformat())
    finalized = live_verified and stored and forecast
    if finalized:
        why = "already-finalized"
    elif event != "schedule":
        why = f"forced-{reason}"
    elif not stored:
        why = "missing-draw"
    elif not forecast:
        why = "missing-forecast"
    elif not live_settled(live(), latest):
        why = "live-not-reconciled"
    else:
        why = ""
    return {"run": str(bool(why)).lower(), "finalized": str(finalized).lower(), "latest": latest,
            "target": target.isoformat(), "reason": why or "up-to-date"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--event", required=True)
    parser.add_argument("--reason", default="manual")
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    outcome = decide(now=datetime.now(VIETNAM_TZ), event=args.event, reason=args.reason,
                     latest=latest_stored(args.root), ready=lambda day: forecast_ready(args.root, day),
                     live=lambda: live_snapshot(args.root))
    print(f"Kỳ đích {outcome['target']}, sổ có {outcome['latest'] or 'trống'}: {outcome['reason']}.", file=sys.stderr)
    for key, value in outcome.items():
        print(f"{key}={value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
