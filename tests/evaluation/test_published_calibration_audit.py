from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

import draw_law_helpers as law

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("audit_published_calibration",
                                              ROOT / "scripts" / "research" / "audit_published_calibration.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def _results(tmp: Path, rows: list[tuple[str, list[str]]]) -> Path:
    cols = ["date", "special"] + [f"g{i}" for i in range(26)]
    lines = [",".join(cols)] + [",".join([d, *nums]) for d, nums in rows]
    path = tmp / "two.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _board(tmp: Path, day: str, items: list[dict]) -> None:
    (tmp / "boards").mkdir(exist_ok=True)
    (tmp / "boards" / f"{day}.json").write_text(json.dumps({"target_date": day, "lists": [
        {"id": "x", "items": items}]}), encoding="utf-8")


def test_rules_are_judged_like_the_live_page() -> None:
    result = ["12"] + ["34"] * 2 + ["56"] * 24
    assert audit.outcome({"on": "special", "numbers": ["12"]}, result) == 1
    assert audit.outcome({"on": "special", "numbers": ["34"]}, result) == 0
    assert audit.outcome({"on": "loto", "numbers": ["34"], "need": 2}, result) == 1
    assert audit.outcome({"on": "loto", "numbers": ["12"], "need": 2}, result) == 0
    assert audit.outcome({"on": "loto", "numbers": ["12", "99"], "all": True}, result) == 0
    assert audit.outcome({"on": "special_digit", "digits": [1]}, result) is None


def test_a_list_that_raises_the_losers_scores_below_its_base(tmp_path) -> None:
    rows = []
    for d in range(40):
        day = f"2026-01-{d + 1:02d}" if d < 31 else f"2026-02-{d - 30:02d}"
        rows.append((day, ["00"] + ["11"] * 26))
        _board(tmp_path, day, [
            {"prob": 0.5, "base": 0.2, "rule": {"on": "loto", "numbers": ["22"], "need": 1}},
            {"prob": 0.05, "base": 0.2, "rule": {"on": "loto", "numbers": ["11"], "need": 1}},
        ])
    out = audit.audit(tmp_path / "boards", _results(tmp_path, rows))
    assert len(out) == 1 and out[0]["draws"] == 40 and out[0]["items"] == 80
    assert out[0]["observed"] == pytest.approx(0.5)
    assert out[0]["logloss_skill"] < 0
    assert out[0]["shift_slope"] < 0


def test_a_list_printed_at_the_fair_rate_has_zero_skill_whatever_base_the_board_kept(tmp_path) -> None:
    rows = [("2026-03-01", ["00"] + ["11"] * 26)]
    _board(tmp_path, "2026-03-01", [{"prob": law.ONE, "base": 0.2,
                                     "rule": {"on": "loto", "numbers": ["11"], "need": 1}}])
    out = audit.audit(tmp_path / "boards", _results(tmp_path, rows))
    assert out[0]["mean_base"] == pytest.approx(law.ONE)
    assert out[0]["logloss_skill"] == pytest.approx(0.0)
