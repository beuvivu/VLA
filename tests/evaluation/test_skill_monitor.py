from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from evaluation import skill_monitor as sm

PRIZES = [f"p{i}" for i in range(27)]


def _write_store(
    root: Path,
    days: int,
    *,
    de_mass_on_winner: float = 0.01,
    loto_winner_prob: float | None = None,
    extra_unplayed_day: bool = False,
    seed: int = 7,
) -> list[str]:
    rng = np.random.default_rng(seed)
    (root / "forecast" / "predict").mkdir(parents=True, exist_ok=True)
    rows, out_days = [], []
    base = sm.baseline_rate("loto")
    start = date(2026, 6, 1)
    for i in range(days + (1 if extra_unplayed_day else 0)):
        day = (start + timedelta(days=i)).isoformat()
        numbers = rng.integers(0, 100, size=28)
        special, loto = int(numbers[0]), numbers[1:]
        de = np.full(100, (1.0 - de_mass_on_winner) / 99)
        de[special] = de_mass_on_winner
        lo = np.full(100, base)
        if loto_winner_prob is not None:
            lo[np.unique(np.r_[special, loto])] = loto_winner_prob
        for mode, prob in (("de", de), ("loto", lo)):
            pd.DataFrame({"number": np.arange(100), "prob": prob}).to_csv(
                root / "forecast" / "predict" / f"predict_next_{mode}_all_{day}.csv", index=False
            )
        if i < days:
            rows.append({"date": day, "special": special, **dict(zip(PRIZES, [special, *loto], strict=False))})
            out_days.append(day)
    pd.DataFrame(rows).to_csv(root / "xsmb-2-digits.csv", index=False)
    return out_days


def test_it_grades_exactly_the_published_vector_against_the_real_draw(tmp_path: Path) -> None:
    days = _write_store(tmp_path, 5, extra_unplayed_day=True)

    graded, probs, labels = sm.published_evaluation(tmp_path, "de")

    assert graded == days, "kỳ chưa quay không được chấm"
    assert probs.shape == labels.shape == (5, 100)
    assert (labels.sum(axis=1) == 1).all(), "Đặc Biệt: đúng một con về mỗi kỳ"
    loto_days, _, loto_labels = sm.published_evaluation(tmp_path, "loto")
    assert loto_days == days
    assert (loto_labels.sum(axis=1) >= 1).all()


def test_the_no_information_forecast_scores_exactly_zero(tmp_path: Path) -> None:
    _write_store(tmp_path, 10)
    for mode in sm.MODES:
        _, probs, labels = sm.published_evaluation(tmp_path, mode)
        assert np.allclose(sm.daily_skill(mode, probs, labels), 0.0, atol=1e-12), mode


@pytest.mark.parametrize(
    ("kwargs", "mode", "expected"),
    [
        ({}, "loto", "vung_0"),
        ({"de_mass_on_winner": 0.002}, "de", "te_hon"),
        ({"de_mass_on_winner": 0.05}, "de", "hon"),
        ({"loto_winner_prob": 0.15}, "loto", "te_hon"),
        ({"loto_winner_prob": 0.40}, "loto", "hon"),
    ],
)
def test_the_monitor_alarms_in_both_directions(
    tmp_path: Path, kwargs: dict, mode: str, expected: str
) -> None:
    _write_store(tmp_path, 40, **kwargs)
    check = {c.mode: c for c in sm.evaluate(tmp_path)}[mode]

    assert check.state == expected, check.describe()
    assert check.alarm is (expected in ("te_hon", "hon"))


def test_too_few_days_is_not_a_verdict(tmp_path: Path) -> None:
    _write_store(tmp_path, sm.MIN_DAYS - 1, de_mass_on_winner=0.002)
    check = {c.mode: c for c in sm.evaluate(tmp_path)}["de"]
    assert check.state == "chua_du"
    assert check.alarm is False


def test_the_cli_turns_the_run_red_only_when_skill_leaves_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calm, bad = tmp_path / "calm", tmp_path / "bad"
    _write_store(calm, 40)
    _write_store(bad, 40, de_mass_on_winner=0.002)

    monkeypatch.setattr("sys.argv", ["skill_monitor", "--data-dir", str(calm)])
    assert sm.main() == 0
    monkeypatch.setattr("sys.argv", ["skill_monitor", "--data-dir", str(bad)])
    assert sm.main() == 1
    assert "::error::" in capsys.readouterr().out


def test_the_quality_report_grades_published_artifacts_once_there_are_enough(
    tmp_path: Path,
) -> None:
    from evaluation import model_quality as mq

    _write_store(tmp_path, sm.MIN_DAYS, de_mass_on_winner=0.012)
    (tmp_path / "evaluation" / "prob_eval").mkdir(parents=True)
    pd.DataFrame(
        {"mode": ["de"], "target_date": ["2026-06-01"], "logloss": [4.6], "brier": [0.99]}
    ).to_csv(tmp_path / "evaluation" / "prob_eval" / "ensemble_history.csv", index=False)

    report = json.loads(mq.build(tmp_path).read_text(encoding="utf-8"))

    for mode in sm.MODES:
        block = report["modes"][mode]
        assert block["source"] == "published", mode
        assert block["days"] == sm.MIN_DAYS
    de_max = report["modes"]["de"]["sharpness"]["max"]
    assert de_max == pytest.approx(0.012), "phải chấm đúng xác suất đã công bố"
    assert {row["mode"] for row in report["monitor"]} == set(sm.MODES)


def test_a_store_without_outcomes_or_artifacts_is_empty_not_a_crash(tmp_path: Path) -> None:
    for mode in sm.MODES:
        days, probs, labels = sm.published_evaluation(tmp_path, mode)
        assert days == [] and probs.shape == labels.shape == (0, 100)
    assert all(check.state == "chua_du" for check in sm.evaluate(tmp_path))


def test_the_real_cleanup_step_keeps_a_full_monitoring_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from evaluation import cleanup_artifacts

    days = _write_store(tmp_path, 70)
    pd.DataFrame({"date": days}).to_csv(tmp_path / "xsmb.csv", index=False)

    monkeypatch.setattr(
        "sys.argv", ["cleanup_artifacts", "--data-dir", str(tmp_path), "--retention-days", "45"]
    )
    cleanup_artifacts.main()

    left = sorted((tmp_path / "forecast" / "predict").glob("predict_next_de_all_*.csv"))
    assert len(left) < 60, "mẫu dựng sẵn phải thật sự bị dọn bớt"
    for check in sm.evaluate(tmp_path):
        assert check.days == sm.DEFAULT_WINDOW, check.describe()
    ledger = pd.read_csv(tmp_path / sm.LEDGER, dtype={"target_date": str})
    assert set(ledger["target_date"]) == set(days)


@pytest.mark.parametrize(("closed", "expected"), [
    ((), "2026-02-16"), (("2026-02-16", "2026-02-17"), "2026-02-18"),
])
def test_a_forecast_beyond_the_next_draw_is_pruned_after_the_calendar_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, closed: tuple[str, ...], expected: str
) -> None:
    from core import time_policy
    from evaluation import cleanup_artifacts

    monkeypatch.setattr(time_policy, "closed_days", lambda: frozenset(closed))
    pd.DataFrame({"date": ["2026-02-14", "2026-02-15"]}).to_csv(tmp_path / "xsmb.csv", index=False)
    days = ["2026-02-15", "2026-02-16", "2026-02-18", "2026-02-20"]
    for folder in cleanup_artifacts.DATED_DIRS:
        (tmp_path / folder).mkdir(parents=True)
        for day in days:
            (tmp_path / folder / f"predict_next_de_all_{day}.csv").write_text("x", encoding="utf-8")
    monkeypatch.setattr(cleanup_artifacts, "update_ledger", lambda _: None)
    monkeypatch.setattr("sys.argv", ["cleanup_artifacts", "--data-dir", str(tmp_path)])
    cleanup_artifacts.main()
    for folder in cleanup_artifacts.DATED_DIRS:
        left = sorted(path.name[-14:-4] for path in (tmp_path / folder).iterdir())
        assert left == [day for day in days if day <= expected], folder


def test_the_first_recorded_skill_is_never_overwritten(tmp_path: Path) -> None:
    days = _write_store(tmp_path, sm.MIN_DAYS)
    sm.update_ledger(tmp_path)
    ledger = pd.read_csv(tmp_path / sm.LEDGER, dtype={"target_date": str})
    ledger.loc[(ledger["mode"] == "de") & (ledger["target_date"] == days[0]), "skill"] = 0.123
    ledger.to_csv(tmp_path / sm.LEDGER, index=False)

    sm.update_ledger(tmp_path)
    graded_days, skills = sm.graded_series(tmp_path, "de")

    assert graded_days[0] == days[0]
    assert skills[0] == pytest.approx(0.123)


def test_updating_the_ledger_twice_changes_nothing(tmp_path: Path) -> None:
    _write_store(tmp_path, sm.MIN_DAYS)
    first = sm.update_ledger(tmp_path).read_bytes()
    assert sm.update_ledger(tmp_path).read_bytes() == first


@pytest.mark.parametrize(("mode", "value"), [("de", 0.0), ("de", np.nan), ("loto", np.inf)])
def test_invalid_published_probabilities_stop_evaluation(
    tmp_path: Path, mode: str, value: float,
) -> None:
    days = _write_store(tmp_path, 1)
    path = tmp_path / "forecast" / "predict" / f"predict_next_{mode}_all_{days[0]}.csv"
    frame = pd.read_csv(path)
    frame["prob"] = value
    frame.to_csv(path, index=False)

    with pytest.raises(ValueError, match=f"{mode}.*{days[0]}"):
        sm.published_evaluation(tmp_path, mode)


def test_a_zero_probability_artifact_turns_the_cli_red_without_poisoning_the_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    days = _write_store(tmp_path, sm.MIN_DAYS + 1, de_mass_on_winner=0.001)
    ledger = sm.update_ledger(tmp_path)
    before = ledger.read_bytes()
    path = tmp_path / "forecast" / "predict" / f"predict_next_de_all_{days[-1]}.csv"
    frame = pd.read_csv(path)
    frame["prob"] = 0.0
    frame.to_csv(path, index=False)

    monkeypatch.setattr("sys.argv", ["skill_monitor", "--data-dir", str(tmp_path)])
    assert sm.main() == 1
    assert "::error::" in capsys.readouterr().out
    with pytest.raises(ValueError):
        sm.update_ledger(tmp_path)
    assert ledger.read_bytes() == before, "sổ cũ phải nguyên vẹn khi lần chấm mới bị hỏng"


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_nonfinite_saved_skill_stops_the_ledger_update(
    tmp_path: Path, value: float,
) -> None:
    path = tmp_path / sm.LEDGER
    path.parent.mkdir(parents=True)
    pd.DataFrame({"mode": ["de"], "target_date": ["2026-06-01"], "skill": [value]}).to_csv(
        path, index=False
    )
    before = path.read_bytes()

    with pytest.raises(ValueError, match="hữu hạn"):
        sm.update_ledger(tmp_path)
    assert path.read_bytes() == before


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_status_rejects_nonfinite_skill_from_direct_callers(value: float) -> None:
    with pytest.raises(ValueError, match="hữu hạn"):
        sm.status(["2026-06-01"], np.array([value]), "de")


@pytest.mark.parametrize(
    ("skills", "z"),
    [
        (np.full(20, -1e308), 3.0),
        (np.full(20, 1e308), 3.0),
        (np.tile([-1e200, 1e200], 10), 3.0),
        (np.tile([-10.0, 10.0], 10), 1e308),
    ],
)
def test_status_rejects_nonfinite_statistics_computed_from_finite_skills(
    skills: np.ndarray, z: float,
) -> None:
    days = pd.date_range("2026-06-01", periods=len(skills)).strftime("%Y-%m-%d").tolist()
    assert np.isfinite(skills).all()

    with np.errstate(over="raise", invalid="raise"), pytest.raises(ValueError, match="hữu hạn"):
        sm.status(days, skills, "de", z=z)
