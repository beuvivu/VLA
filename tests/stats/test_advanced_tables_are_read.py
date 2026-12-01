from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADVANCED = ROOT / "data" / "stats" / "advanced"
WRITERS = {
    "src/stats/statistical_matrices.py",
    "src/stats/conditional_matrices.py",
    "src/stats/statistics_ai_overlay.py",
}


def unread_tables(folder: Path, readers: dict[str, str]) -> list[str]:
    return sorted(
        path.name for path in folder.iterdir()
        if path.is_file() and not any(path.name in text for text in readers.values())
    )


def _reader_texts() -> dict[str, str]:
    listed = subprocess.run(
        ["git", "ls-files", "--", "src", "scripts", ".github"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.split()
    return {
        rel: (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
        for rel in listed
        if rel not in WRITERS and rel.endswith((".py", ".sh", ".yml", ".yaml", ".js"))
    }


def test_the_rule_flags_a_table_no_reader_names(tmp_path: Path) -> None:
    for name in ("doc.csv", "bo_quen.csv", "ghi_chu.json"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    readers = {"src/pages/a.py": 'read_csv(ADV / "doc.csv")', "scripts/b.sh": "cat ghi_chu.json"}
    assert unread_tables(tmp_path, readers) == ["bo_quen.csv"]


def test_every_committed_advanced_table_has_a_reader() -> None:
    readers = _reader_texts()
    assert len(readers) > 200, "tập trình đọc rỗng thì phép kiểm không thể đỏ"
    assert any(ADVANCED.iterdir()), "thư mục rỗng thì phép kiểm không thể đỏ"
    assert unread_tables(ADVANCED, readers) == []
