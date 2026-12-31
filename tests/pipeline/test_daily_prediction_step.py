from __future__ import annotations

import sys

import pytest

import pipeline
from forecast.modeling import run_daily_prediction

STEP = "src/forecast/modeling/run_daily_prediction.py"


def _steps(monkeypatch: pytest.MonkeyPatch, *flags: str) -> list[tuple[str, dict]]:
    seen: list[tuple[str, dict]] = []
    monkeypatch.setattr(pipeline, "_run", lambda argv, **options: seen.append((argv[1], options)))
    monkeypatch.setattr(sys, "argv", ["pipeline.py", "--skip-sync", *flags])
    pipeline.main()
    return seen


def test_the_daily_prediction_runs_once_after_both_learners(monkeypatch: pytest.MonkeyPatch) -> None:
    steps = _steps(monkeypatch, "--strict")
    names = [name for name, _ in steps]
    learners = [i for i, name in enumerate(names) if name == "src/forecast/online_learning.py"]
    assert len(learners) == 2 and names.count(STEP) == 1 and max(learners) < names.index(STEP)
    assert dict(steps)[STEP] == {"allow_fail": False, "nothing_due": run_daily_prediction.PREDICTION_UNAVAILABLE}
    assert dict(_steps(monkeypatch))[STEP]["allow_fail"] is True
    assert STEP not in dict(_steps(monkeypatch, "--skip-ml"))


def _exits_with(code: int) -> list[str]:
    return [sys.executable, "-c", f"raise SystemExit({code})"]


def test_only_the_announced_code_means_there_was_nothing_to_do(monkeypatch: pytest.MonkeyPatch) -> None:
    restored: list[int] = []
    monkeypatch.setattr(pipeline, "_keep_committed_when_unchanged", lambda: restored.append(1))
    pipeline._run(_exits_with(3), nothing_due=3)
    assert restored == []
    for code, options in ((1, {"nothing_due": 3}), (3, {}), (3, {"nothing_due": 4})):
        with pytest.raises(SystemExit) as stopped:
            pipeline._run(_exits_with(code), **options)
        assert stopped.value.code == code
