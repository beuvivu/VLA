from __future__ import annotations

import ast
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEP_CALLS = {"timedelta", "Timedelta", "timedelta64", "DateOffset"}
SHELL_STEP = re.compile(r"(?:days\s*=\s*1\b|Timedelta\(\s*[\"']?1|date\s+[^\n]*-d\s*[\"']?(?:tomorrow|\+?1 day))")

CALENDAR_WALKS = {
    "src/core/time_policy.py": 2,
    "src/forecast/online_learning.py": 1,
    "src/ingest/backfill_history.py": 1,
    "src/ingest/regional_lottery.py": 1,
    "src/ingest/sync.py": 2,
    "src/soi_cau/dynamic_cau.py": 2,
    "src/stats/regional_stats.py": 1,
}
SHELL_WALKS = {"scripts/release/release_check.sh": 1}


def _is_one_day(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
    if name not in STEP_CALLS:
        return False
    if any(k.arg == "days" and isinstance(k.value, ast.Constant) and k.value.value == 1 for k in node.keywords):
        return True
    first = node.args[0].value if node.args and isinstance(node.args[0], ast.Constant) else None
    return first == 1 or str(first).lower().replace(" ", "") in {"1d", "1day", "1days"}


def one_day_steps(source: str) -> list[int]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add | ast.Sub):
            sides = (node.left, node.right)
        elif isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Add | ast.Sub):
            sides = (node.value,)
        else:
            continue
        if any(_is_one_day(side) for side in sides):
            found.append(node.lineno)
    return sorted(found)


def test_the_rule_itself_catches_a_hand_made_next_draw() -> None:
    sample = "\n".join([
        "a = last + timedelta(days=1)",
        "b = pd.Timestamp(day) + pd.Timedelta(days=1)",
        "c = day + pd.Timedelta(1, unit='D')",
        "d = day - datetime.timedelta(1)",
        "e = np.datetime64(day) + np.timedelta64(1, 'D')",
        "f = pd.Timedelta('1D') + day",
        "day += timedelta(days=1)",
        "g = day + pd.DateOffset(days=1)",
        "h = next_draw_day(last)",
        "i = day + timedelta(days=lag)",
        "j = day + timedelta(days=7)",
        "k = timedelta(days=1)",
        "l = later - earlier == pd.Timedelta(days=1)",
    ])
    assert one_day_steps(sample) == [1, 2, 3, 4, 5, 6, 7, 8]


def test_the_shell_rule_itself_catches_a_hand_made_next_draw() -> None:
    for line in ("target = last + dt.timedelta(days=1)", "t=$(date -u -d tomorrow +%F)",
                 'd=$(TZ=Asia/Ho_Chi_Minh date -d "+1 day" +%F)', "x = day + pd.Timedelta(1, unit='D')"):
        assert SHELL_STEP.search(line), line
    for line in ("timedelta(days=10)", "date -d yesterday +%F", "retention-days: 1", "next_draw_day(last)"):
        assert not SHELL_STEP.search(line), line


def test_only_calendar_walks_step_one_day_at_a_time() -> None:
    files = [path for base in ("src", "scripts") for path in sorted((ROOT / base).rglob("*.py"))]
    assert len(files) > 200
    found = Counter({path.relative_to(ROOT).as_posix(): len(one_day_steps(path.read_text(encoding="utf-8")))
                     for path in files})
    assert +found == Counter(CALENDAR_WALKS), (
        "Kỳ quay kế tiếp hay kỳ gần nhất phải lấy từ core.time_policy (next_draw_day, latest_draw_day, missed_draws) "
        "hoặc core.calendar_alignment.next_draw_date: cộng một ngày là sai ngay trước mỗi kỳ nghỉ Tết"
    )


def test_no_workflow_or_shell_script_makes_its_own_next_draw() -> None:
    files = sorted((ROOT / ".github" / "workflows").glob("*.yml")) + sorted((ROOT / "scripts").rglob("*.sh"))
    assert {"live-results.yml", "update-data.yml", "release_check.sh"} <= {path.name for path in files}
    found = Counter({path.relative_to(ROOT).as_posix(): len(SHELL_STEP.findall(path.read_text(encoding="utf-8")))
                     for path in files})
    assert +found == Counter(SHELL_WALKS)
