from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from ingest.sources import StalePage, extract_partial_prize_map, received_values

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "tests" / "fixtures" / "prize_pages.json"
RUNNER = ROOT / "worker" / "test" / "run_parser.mjs"
DAYS = [date(2026, 2, 14), date(2026, 2, 15), date(2026, 2, 17), date(2026, 8, 30), date(2026, 9, 2),
        *(date(2026, 12, day) for day in (1, 20, 21, 22, 23, 24)), date(2030, 1, 1)]


def _require_node() -> str:
    import os

    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            raise AssertionError(
                "CI phải có node để chạy phép kiểm đối chiếu Python/JS; "
                "xem bước 'Thiết lập Node' trong .github/workflows/ci.yml"
            )
        pytest.skip("không có node trên máy chạy kiểm")
    return node


def _load_corpus() -> dict[str, str]:
    return json.loads(CORPUS.read_text(encoding="utf-8"))


def _python_results(html: str) -> dict[str, dict]:
    out: dict[str, dict] = {"any": extract_partial_prize_map(html)}
    for day in DAYS:
        try:
            out[day.isoformat()] = extract_partial_prize_map(html, day)
        except StalePage as exc:
            out[day.isoformat()] = {"stale": exc.shown.isoformat()}
    return out


def _javascript_results() -> dict[str, dict[str, dict]]:
    node = _require_node()
    proc = subprocess.run(
        [node, str(RUNNER), str(CORPUS), *(day.isoformat() for day in DAYS)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, f"bản JS hỏng:\n{proc.stderr}"
    return json.loads(proc.stdout)


def test_the_corpus_actually_exercises_the_hard_cases() -> None:
    corpus = _load_corpus()
    for required in (
        "chu_so_toan_phan",
        "so_nhung_trong_ma_dinh_danh",
        "script_style_gia_mao",
        "the_long_tach_so",
        "menu_lap_nhan_truoc_bang_that",
        "hai_bang_bang_sau_day_du_hon",
        "chu_thich_dong_bang_cham_than",
    ):
        assert required in corpus, required
    assert len(corpus) >= 20


def test_python_and_javascript_parsers_agree_on_every_page() -> None:
    corpus = _load_corpus()
    javascript = _javascript_results()

    assert set(javascript) == set(corpus), "hai bản không chạy cùng bộ mẫu"

    lech: list[str] = []
    for name, html in corpus.items():
        python = _python_results(html)
        assert set(python) == set(javascript[name])
        for asked, parsed in python.items():
            left = json.dumps(parsed, sort_keys=True, ensure_ascii=False)
            right = json.dumps(javascript[name][asked], sort_keys=True, ensure_ascii=False)
            if left != right:
                lech.append(f"  {name} [{asked}]\n    python: {left}\n    js    : {right}")

    assert not lech, "hai bản phân tích đã trôi lệch nhau:\n" + "\n".join(lech)


def test_the_corpus_reaches_every_answer_a_dated_page_can_give() -> None:
    seen = {"đúng ngày": 0, "ngày khác": 0, "trống": 0, "không ngày": 0}
    for html in _load_corpus().values():
        answers = [value for asked, value in _python_results(html).items() if asked != "any"]
        stale = [value for value in answers if "stale" in value]
        read = [value for value in answers if "stale" not in value and received_values(value)]
        seen["ngày khác"] += len(stale)
        seen["đúng ngày"] += len(read) if stale else 0
        seen["không ngày"] += len(read) == len(answers)
        seen["trống"] += len(read) == 0
    assert min(seen.values()) >= 5, seen


@pytest.mark.parametrize(
    ("page", "asked", "special"),
    [
        ("ngay_hai_ngay_mot_dong", "2026-12-22", "83772"),
        ("ngay_khong_ton_tai", "2026-12-22", "83772"),
        ("ngay_dinh_so", "2026-12-24", "83772"),
        ("ngay_khong_so_0", "2026-09-02", "83772"),
        ("ngay_khong_so_0", "2026-12-22", None),
        ("ngay_chu_so_toan_phan", "2026-12-24", "83772"),
        ("ngay_sat_bang", "2026-12-24", None),
        ("ngay_xa_bang", "2026-12-24", "83772"),
        ("ngay_hai_nhan_dac_biet", "2026-12-22", "83772"),
        ("ngay_hai_nhan_dac_biet", "2026-12-24", None),
        ("ngay_hai_bang_cu", "2026-12-24", None),
    ],
)
def test_the_worker_reads_the_printed_date_the_same_way(page: str, asked: str, special: str | None) -> None:
    answer = _javascript_results()[page][asked]
    if special is None:
        assert set(answer) == {"stale"}
    else:
        assert answer["special"] == [special]


def test_the_shared_corpus_is_not_silently_all_empty() -> None:
    corpus = _load_corpus()
    full = 0
    for html in corpus.values():
        prize_map = extract_partial_prize_map(html)
        if sum(len(v) for v in prize_map.values()) == 27:
            full += 1
    assert full >= 3, f"chỉ {full} trang bóc đủ 27 ô — bộ mẫu quá yếu"


def test_comment_removal_leaves_no_comment_text_behind() -> None:
    node = _require_node()
    module = (ROOT / "worker" / "src" / "prize_map.js").as_uri()
    script = (f"import {{htmlToLines}} from '{module}';"
              "process.stdout.write(JSON.stringify(htmlToLines('<!-<!-- x -->- a > ĐB 83772 --><div>G7 66</div>')));")
    proc = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=60, check=False)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == ["G7 66"]
