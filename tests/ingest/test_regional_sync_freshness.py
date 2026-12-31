from __future__ import annotations

import json
import os
import subprocess
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import pytest
import requests
import yaml

from core import atomic_io
from ingest import regional_lottery as regional


ROOT = Path(__file__).resolve().parents[2]


def _rows(region: str, day: date) -> list[regional.RegionalPrize]:
    return [
        regional.RegionalPrize(
            day.isoformat(), region, "Đài mẫu", prize, pos, str((day.toordinal() * 7 + pos) % 10**width).zfill(width)
        )
        for prize, count, width in regional.PRIZE_SPECS
        for pos in range(1, count + 1)
    ]


def _clock(monkeypatch, now: str) -> None:
    instant = datetime.fromisoformat(now)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    monkeypatch.setattr(regional, "datetime", Clock)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(regional, "REPO_ROOT", tmp_path)
    _clock(monkeypatch, "2026-10-09T20:00:00+07:00")
    return tmp_path


@pytest.mark.parametrize("missing_region", ["mt", "mn"])
@pytest.mark.parametrize("failure", ["empty", "request"])
def test_missing_latest_fails_after_saving_the_other_region(repo, monkeypatch, capsys, missing_region, failure):
    previous = date(2026, 10, 8)
    expected = date(2026, 10, 9)
    for region in regional.REGIONS:
        regional.write_dataset(repo / f"data/regions/xs{region}.csv", _rows(region, previous))

    def fetch(region, day, **kwargs):
        if region == missing_region:
            if failure == "request":
                raise requests.Timeout("nguồn chậm")
            return []
        return _rows(region, day)

    monkeypatch.setattr(regional, "fetch_day", fetch)
    assert regional.main(["--require-latest", "--delay", "0"]) == 1
    for region in regional.REGIONS:
        path = repo / f"data/regions/xs{region}.csv"
        saved = regional.load_csv(path)
        expected_days = {previous.isoformat()}
        if region != missing_region:
            expected_days.add(expected.isoformat())
        assert {row.date for row in saved} == expected_days
        assert set(json.loads(path.with_suffix(".json").read_text())["results"]) == expected_days
    output = capsys.readouterr().out
    assert f"XS{missing_region.upper()}" in output
    assert "2026-10-09" in output


@pytest.mark.parametrize(
    "now,expected",
    [
        ("2026-10-09T17:59:59+07:00", date(2026, 10, 8)),
        ("2026-10-09T18:00:00+07:00", date(2026, 10, 9)),
        ("2026-11-01T00:05:00+07:00", date(2026, 10, 31)),
        ("2027-01-01T00:05:00+07:00", date(2026, 12, 31)),
        ("2026-10-09T11:00:00+00:00", date(2026, 10, 9)),
    ],
)
def test_complete_required_day_succeeds_using_the_vietnam_cutoff(repo, monkeypatch, now, expected):
    _clock(monkeypatch, now)
    monkeypatch.setattr(regional, "fetch_day", lambda region, day, **kw: _rows(region, day))
    assert regional.main(["--require-latest", "--delay", "0"]) == 0
    for region in regional.REGIONS:
        saved = regional.load_csv(repo / f"data/regions/xs{region}.csv")
        assert {row.date for row in saved} == {expected.isoformat()}
        assert len(saved) == 18


def test_explicit_end_date_takes_priority_over_the_clock(repo, monkeypatch):
    monkeypatch.setattr(regional, "fetch_day", lambda region, day, **kw: _rows(region, day))
    assert regional.main(["--region", "mt", "--end-date", "2026-09-30", "--require-latest", "--delay", "0"]) == 0
    saved = regional.load_csv(repo / "data/regions/xsmt.csv")
    assert {row.date for row in saved} == {"2026-09-30"}
    assert not (repo / "data/regions/xsmn.csv").exists()


def test_historical_backfill_remains_best_effort_without_freshness_opt_in(repo, monkeypatch):
    monkeypatch.setattr(regional, "fetch_day", lambda *args, **kw: [])
    assert regional.main(["--end-date", "2020-01-01", "--delay", "0"]) == 0


def test_existing_complete_latest_day_does_not_need_the_source(repo, monkeypatch):
    for region in regional.REGIONS:
        regional.write_dataset(repo / f"data/regions/xs{region}.csv", _rows(region, date(2026, 10, 9)))

    def unavailable(*args, **kwargs):
        raise AssertionError("Ngày đủ sẵn phải dùng dữ liệu đã lưu")

    monkeypatch.setattr(regional, "fetch_day", unavailable)
    assert regional.main(["--require-latest", "--delay", "0"]) == 0


def _shown_again(region: str, shown: date, asked: date) -> list[regional.RegionalPrize]:
    return [replace(row, date=asked.isoformat()) for row in _rows(region, shown)]


def test_a_page_still_showing_an_earlier_draw_is_not_saved_as_the_new_day(repo, monkeypatch, capsys):
    path = repo / "data/regions/xsmt.csv"
    previous, today = date(2026, 10, 8), date(2026, 10, 9)
    regional.write_dataset(path, _rows("mt", previous))
    monkeypatch.setattr(regional, "fetch_day", lambda region, day, **kw: _shown_again(region, previous, day))
    assert regional.main(["--region", "mt", "--require-latest", "--delay", "0"]) == 1
    assert regional.load_csv(path) == _rows("mt", previous)
    assert "trang ngày 2026-10-09 còn hiện kỳ 2026-10-08" in capsys.readouterr().out

    monkeypatch.setattr(regional, "fetch_day", lambda region, day, **kw: _rows(region, day))
    assert regional.main(["--region", "mt", "--require-latest", "--delay", "0"]) == 0
    assert regional.load_csv(path) == [*_rows("mt", previous), *_rows("mt", today)]


def test_a_draw_saved_earlier_in_the_same_run_is_not_saved_twice(repo, monkeypatch):
    first = date(2026, 10, 7)
    monkeypatch.setattr(regional, "fetch_day", lambda region, day, **kw: _shown_again(region, first, day))
    assert regional.main(["--region", "mt", "--backfill-days", "3", "--delay", "0"]) == 0
    assert regional.load_csv(repo / "data/regions/xsmt.csv") == _rows("mt", first)


def test_a_wrong_later_record_does_not_block_the_day_that_was_really_drawn(repo, monkeypatch):
    path = repo / "data/regions/xsmt.csv"
    drawn, wrong = date(2026, 10, 8), date(2026, 10, 9)
    regional.write_dataset(path, _shown_again("mt", drawn, wrong))
    monkeypatch.setattr(regional, "fetch_day", lambda region, day, **kw: _rows(region, day))
    assert regional.main(["--region", "mt", "--backfill-days", "2", "--delay", "0"]) == 0
    assert {row.date for row in regional.load_csv(path)} == {drawn.isoformat(), wrong.isoformat()}


def test_partial_saved_day_cannot_satisfy_freshness(repo, monkeypatch):
    regional.write_dataset(repo / "data/regions/xsmt.csv", _rows("mt", date(2026, 10, 9))[:-1])
    monkeypatch.setattr(regional, "fetch_day", lambda *args, **kw: [])
    assert regional.main(["--region", "mt", "--require-latest", "--delay", "0"]) == 1


def test_failed_csv_replacement_preserves_the_previous_dataset(tmp_path, monkeypatch):
    path = tmp_path / "xsmt.csv"
    regional.write_dataset(path, _rows("mt", date(2026, 10, 8)))
    previous_csv = path.read_bytes()
    previous_json = path.with_suffix(".json").read_bytes()

    def disk_failure(*args):
        raise OSError("không thay được tệp")

    monkeypatch.setattr(atomic_io.os, "replace", disk_failure)
    with pytest.raises(OSError, match="không thay được tệp"):
        regional.write_dataset(path, _rows("mt", date(2026, 10, 9)))
    assert path.read_bytes() == previous_csv
    assert path.with_suffix(".json").read_bytes() == previous_json
    assert sorted(p.name for p in tmp_path.iterdir()) == ["xsmt.csv", "xsmt.json"]


def test_workflow_publishes_valid_partial_results_before_reporting_failure(tmp_path):
    workflow = yaml.safe_load((ROOT / ".github/workflows/regional-results.yml").read_text())
    steps = workflow["jobs"]["sync"]["steps"]
    checkout = next(step for step in steps if step.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"].get("ref") == "main"
    collector = next(step for step in steps if "src/ingest/regional_lottery.py" in step.get("run", ""))
    assert collector.get("id") == "collect"
    assert collector.get("continue-on-error") is True
    build = next(step for step in steps if "src/pages/build_regional_results.py" in step.get("run", ""))
    deployment = next(step for step in steps if step.get("uses", "").startswith("actions/deploy-pages@"))
    final = steps[-1]
    assert steps.index(collector) < steps.index(build) < steps.index(deployment) < steps.index(final)
    assert "always()" in final["if"]
    assert "steps.collect.outcome == 'failure'" in final["if"]

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_python = fake_bin / "python"
    fake_python.write_text('#!/bin/bash\nprintf "%s\\n" "$@" > "$ARGUMENTS"\nexit 1\n')
    fake_python.chmod(0o755)
    arguments = tmp_path / "arguments"
    env = dict(os.environ, PATH=f"{fake_bin}:{os.environ['PATH']}", ARGUMENTS=str(arguments), MANUAL_DAYS="30",
               GITHUB_EVENT_NAME="push")
    result = subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", collector["run"]],
                            env=env, check=False)
    assert result.returncode == 1
    assert "--require-latest" in arguments.read_text().splitlines()
    assert set(final["env"].values()) == {"${{ steps.collect.outcome }}", "${{ steps.analyse.outcome }}"}
    final_env = dict(os.environ, COLLECT_OUTCOME="failure", ANALYSE_OUTCOME="success")
    result = subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", final["run"]],
                            env=final_env, capture_output=True, text=True, check=False)
    assert result.returncode == 1
    assert "Đồng bộ vùng chưa hoàn tất" in result.stdout
    assert "Thống kê/kiểm định" not in result.stdout
