from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from core.time_policy import VIETNAM_TZ
from core.resilience import RetryPolicy, first_available, with_retry
from core.xsmb_domain import FIELD_WIDTHS
from forecast.modeling import run_daily_prediction

ROOT = Path(__file__).resolve().parents[2]


def test_retry_gives_up_after_the_configured_attempts() -> None:
    calls = {"n": 0}

    def always_fails() -> None:
        calls["n"] += 1
        raise OSError("mạng hỏng")

    with pytest.raises(OSError):
        with_retry(always_fails, policy=RetryPolicy(attempts=3), sleep=lambda _: None)
    assert calls["n"] == 3


def test_retry_returns_as_soon_as_it_succeeds() -> None:
    calls = {"n": 0}

    def flaky() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise TimeoutError("chậm")
        return "xong"

    assert with_retry(flaky, sleep=lambda _: None) == "xong"
    assert calls["n"] == 3


def test_retry_does_not_swallow_programming_errors() -> None:
    calls = {"n": 0}

    def broken() -> None:
        calls["n"] += 1
        raise ValueError("lỗi lập trình")

    with pytest.raises(ValueError):
        with_retry(broken, sleep=lambda _: None)
    assert calls["n"] == 1, "không được thử lại lỗi ngoài nhóm đã khai báo"


def test_retry_backoff_grows_exponentially() -> None:
    policy = RetryPolicy(base_delay=2.0)
    assert [policy.delay_for(i) for i in range(4)] == [2.0, 4.0, 8.0, 16.0]


def test_retry_policy_validates_its_arguments() -> None:
    with pytest.raises(ValueError, match="attempts"):
        RetryPolicy(attempts=0)
    with pytest.raises(ValueError, match="base_delay"):
        RetryPolicy(base_delay=-1.0)


def test_first_available_names_the_source_it_used() -> None:

    def broken() -> str:
        raise RuntimeError("nguồn chính hỏng")

    name, value = first_available([("chinh", broken), ("du_phong", lambda: "ok")])
    assert name == "du_phong"
    assert value == "ok"


def test_first_available_reports_every_failure_when_all_sources_die() -> None:
    def fail(label: str):
        def inner() -> str:
            raise RuntimeError(f"hỏng {label}")

        return inner

    with pytest.raises(RuntimeError) as excinfo:
        first_available([("a", fail("a")), ("b", fail("b"))])
    assert "hỏng a" in str(excinfo.value)
    assert "hỏng b" in str(excinfo.value)


def test_first_available_needs_at_least_one_source() -> None:
    with pytest.raises(ValueError, match="ít nhất một nguồn"):
        first_available([])


class _FlatModel:
    baseline = 0.01
    level = 0.01

    def fit(self, _data: object) -> _FlatModel:
        return self

    def predict_day(self, _matrix: object) -> np.ndarray:
        return np.full(100, self.level)


class _NoReasons:
    def group_shares(self, _matrix: object, _number: int) -> dict[str, float]:
        return {}


def _history(days: int, end: str) -> pd.DataFrame:
    rng = np.random.default_rng(4)
    dates = pd.date_range(end=end, periods=days, freq="D")
    frame = {"date": dates}
    for field, width in FIELD_WIDTHS:
        frame[field] = rng.integers(0, 10**width, size=days)
    return pd.DataFrame(frame)


def test_runner_refuses_to_predict_a_draw_that_already_happened(
    tmp_path: Path,
) -> None:
    raw = tmp_path / "xsmb.csv"
    _history(220, "2020-01-01").to_csv(raw, index=False)
    result = subprocess.run(
        [
            sys.executable,
            "src/forecast/modeling/run_daily_prediction.py",
            "--raw",
            str(raw),
            "--out",
            str(tmp_path / "out.json"),
            "--max-staleness-days",
            "1000000",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 3
    assert "hậu đoán" in result.stderr
    assert not (tmp_path / "out.json").exists()


def test_runner_refuses_stale_data(tmp_path: Path) -> None:
    raw = tmp_path / "xsmb.csv"
    _history(220, "2020-01-01").to_csv(raw, index=False)
    result = subprocess.run(
        [
            sys.executable,
            "src/forecast/modeling/run_daily_prediction.py",
            "--raw",
            str(raw),
            "--out",
            str(tmp_path / "out.json"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 3
    assert "cũ hơn" in result.stderr


def _issue(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, local: str, *, last: str, level: float = 0.01) -> tuple[int, Path]:
    now = datetime.fromisoformat(local).replace(tzinfo=VIETNAM_TZ)
    raw, out = tmp_path / "xsmb.csv", tmp_path / "out.json"
    _history(12, last).to_csv(raw, index=False)
    monkeypatch.setattr(_FlatModel, "level", level)
    for name, value in {
        "now_vietnam": lambda: now, "vietnam_date": now.date, "local_stamp": now.isoformat,
        "utc_stamp": lambda: now.astimezone(UTC).isoformat(), "LotoModel": _FlatModel, "DeModel": _FlatModel,
    }.items():
        monkeypatch.setattr(run_daily_prediction, name, value)
    monkeypatch.setattr(run_daily_prediction.Explainer, "from_training", lambda *_: _NoReasons())
    monkeypatch.setattr(sys, "argv", ["x", "--raw", str(raw), "--out", str(out), "--warmup-days", "5",
                                      "--research-dir", str(tmp_path), "--max-staleness-days", "1"])
    return run_daily_prediction.main(), out


@pytest.mark.parametrize(("local", "issued"), [
    ("2026-02-16T07:00", True), ("2026-02-19T23:00", True), ("2026-02-20T18:00", True),
    ("2026-02-20T18:40", False), ("2026-02-21T07:00", False),
])
def test_the_forecast_made_before_tet_stays_ahead_until_the_first_draw_after_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, local: str, issued: bool
) -> None:
    code, out = _issue(tmp_path, monkeypatch, local, last="2026-02-15")
    assert code == (0 if issued else run_daily_prediction.PREDICTION_UNAVAILABLE)
    assert out.exists() is issued
    if issued:
        assert json.loads(out.read_text(encoding="utf-8"))["date"] == "2026-02-20"


def test_a_rerun_keeps_the_published_file_until_the_draw_or_a_number_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def issue(local: str, last: str = "2026-03-01", level: float = 0.01) -> dict:
        code, out = _issue(tmp_path, monkeypatch, local, last=last, level=level)
        assert code == 0
        return json.loads(out.read_text(encoding="utf-8"))

    first = issue("2026-03-02T07:00")
    assert first["date"] == "2026-03-02" and first["generated_at_local"] == "2026-03-02T07:00:00+07:00"
    assert issue("2026-03-02T08:00", level=0.01 + 1.6e-11) == first
    moved = issue("2026-03-02T09:00", level=0.01 + 1e-6)
    assert moved["generated_at_local"] == "2026-03-02T09:00:00+07:00"
    assert moved["top_lo_to"][0]["probability"] == 0.01 + 1e-6
    following = issue("2026-03-02T19:00", last="2026-03-02", level=0.01 + 1e-6)
    assert following["date"] == "2026-03-03"
    (tmp_path / "out.json").write_text("{hỏng", encoding="utf-8")
    assert issue("2026-03-02T20:00", last="2026-03-02", level=0.01 + 1e-6)["date"] == "2026-03-03"


def test_published_bundle_carries_the_evidence_and_the_disclaimer() -> None:
    path = ROOT / "data/predictions_today.json"
    if not path.exists():
        pytest.skip("chưa sinh dự đoán")
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert "đường cơ sở" in payload["disclaimer"]
    assert payload["evidence"]["bridge_scan"]["loto"]["survived_fdr"] == 0
    for pick in payload["top_lo_to"]:
        assert "baseline" in pick and "lift" in pick
        assert pick["lift"] == pytest.approx(pick["probability"] - pick["baseline"])
