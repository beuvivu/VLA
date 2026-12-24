from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ACCEPTED = ROOT / ".github" / "accepted-vulnerabilities.json"
DESCRIPTION_LIMIT = 300
FOUND = 1
NO_RESULT = 2


@dataclass(frozen=True)
class Flaw:
    package: str
    version: str
    ids: tuple[str, ...]
    refusal: str | None
    note: str
    description: str


def normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def refusal(entry: dict | None, version: str, fixes: Sequence[str], today: date) -> str | None:
    if fixes:
        return f"đã có bản vá: {', '.join(fixes)}"
    if entry is None:
        return "chưa có bản vá và chưa ai xem xét"
    if entry["version"] != version:
        return f"chỉ mới xem xét ở bản {entry['version']}"
    if today > date.fromisoformat(entry["review_by"]):
        return f"quá hạn xem lại {entry['review_by']}"
    return None


def judge(report: dict, accepted: Sequence[dict], today: date) -> list[Flaw]:
    known = {(normal(entry["package"]), entry["id"]): entry for entry in accepted}
    out = []
    for item in report["dependencies"]:
        for vuln in item["vulns"]:
            ids = (vuln["id"], *vuln.get("aliases", []))
            entry = next((known[key] for key in ((normal(item["name"]), name) for name in ids) if key in known), None)
            why = refusal(entry, item["version"], vuln["fix_versions"], today)
            note = why or f"chưa có bản vá, đã xem xét ngày {entry['checked']}, xem lại trước {entry['review_by']}: {entry['reason']}"
            out.append(Flaw(item["name"], item["version"], ids, why, note, " ".join(str(vuln.get("description") or "").split())))
    return sorted(out, key=lambda flaw: flaw.refusal is None)


def cell(text: str) -> str:
    return text.replace("|", "\\|")


def render(flaws: Sequence[Flaw], checked: int) -> str:
    if not flaws:
        return f"Không có lỗ hổng đã biết trong {checked} gói."
    rows = ["| | Gói | Mã | Kết luận | Mô tả |", "|---|---|---|---|---|"]
    for flaw in flaws:
        short = flaw.description if len(flaw.description) <= DESCRIPTION_LIMIT else flaw.description[:DESCRIPTION_LIMIT] + "…"
        rows.append(f"| {'ĐỎ' if flaw.refusal else 'chấp nhận'} | {flaw.package} {flaw.version} | {', '.join(flaw.ids)} "
                    f"| {cell(flaw.note)} | {cell(short)} |")
    return "\n".join(rows)


def load(path: Path) -> dict:
    report = json.loads(path.read_text(encoding="utf-8"))
    skipped = [item["name"] for item in report["dependencies"] if "vulns" not in item]
    if skipped:
        raise ValueError(f"không đối chiếu được {', '.join(skipped)}")
    if not report["dependencies"]:
        raise ValueError("không gói nào được đối chiếu")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Đọc kết quả JSON của pip-audit; đỏ với mọi lỗ hổng trừ lỗ hổng chưa có bản vá đã khai.")
    parser.add_argument("report", type=Path)
    parser.add_argument("--title", default="Kiểm lỗ hổng thư viện")
    parser.add_argument("--accepted", type=Path, default=ACCEPTED)
    parser.add_argument("--today", type=date.fromisoformat, help="ngày chấm hạn xem lại; bỏ trống là hôm nay")
    args = parser.parse_args(argv)
    today = args.today or datetime.now(UTC).date()

    try:
        report = load(args.report)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        code, text = NO_RESULT, f"pip-audit không cho kết quả dùng được ({exc}): xem nhật ký của bước này."
        print(f"::error title={args.title}::{text}")
    else:
        flaws = judge(report, json.loads(args.accepted.read_text(encoding="utf-8")), today)
        code, text = FOUND if any(flaw.refusal for flaw in flaws) else 0, render(flaws, len(report["dependencies"]))
        for flaw in flaws:
            if flaw.refusal:
                print(f"::error title={flaw.package} {flaw.version}::{', '.join(flaw.ids)}: {flaw.refusal}")
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(f"## {args.title}\n\n{text}\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
