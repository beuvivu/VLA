from __future__ import annotations

import copy
import importlib
import json
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from core.time_policy import VIETNAM_TZ
from core.xsmb_domain import FIELD_WIDTHS, LOTO_BASELINE_RATE


@pytest.fixture
def online():
    try:
        return importlib.import_module("forecast.online_learning")
    except ModuleNotFoundError:

        class MissingImplementation:
            def __getattr__(self, name):
                pytest.fail(f"Chưa có hành vi học trực tuyến: {name}")

        return MissingImplementation()


def history(n=20, *, signal=False):
    rng = np.random.default_rng(441)
    rows = []
    for i in range(n):
        row = {key: int(rng.integers(0, 10**width)) for key, width in FIELD_WIDTHS}
        row["date"] = (date(2025, 1, 1) + timedelta(days=i)).isoformat()
        if signal:
            row["special"] = 12307
        rows.append(row)
    return pd.DataFrame(rows)


def clock(local):
    return datetime.fromisoformat(local).replace(tzinfo=VIETNAM_TZ)


def before(target):
    return datetime.combine(date.fromisoformat(str(target)), datetime.min.time(), VIETNAM_TZ)


def uniform(mode="de"):
    return np.full(100, 0.01 if mode == "de" else LOTO_BASELINE_RATE)


def issue(online, state, frame, incumbent=None):
    target = (date.fromisoformat(frame.iloc[-1]["date"]) + timedelta(days=1)).isoformat()
    return online.advance(
        state,
        frame,
        uniform(state["mode"]) if incumbent is None else incumbent,
        target,
        now=before(target),
    )


def test_probability_loss_distinguishes_identical_ranks_and_loto_marginals(online):
    p = np.linspace(1, 2, 100)
    p /= p.sum()
    q = p**5 / (p**5).sum()
    y = np.zeros(100)
    y[0] = 1
    assert np.array_equal(np.argsort(p), np.argsort(q))
    assert online.proper_losses("de", p, y)["brier"] == pytest.approx(((p - y) ** 2).sum() / 2)
    assert online.proper_losses("de", p, y)["logloss"] < online.proper_losses("de", q, y)["logloss"]
    assert online.proper_losses("de", p, y)["brier"] < online.proper_losses("de", q, y)["brier"]
    yl = np.zeros(100)
    yl[:23] = 1
    assert online.proper_losses("loto", uniform("loto"), yl)["brier"] == pytest.approx(
        ((uniform("loto") - yl) ** 2).mean()
    )


def test_shadow_keeps_exact_incumbent_and_no_retrospective_learning(online):
    frame = history(40)
    p = np.linspace(1, 2, 100)
    p /= p.sum()
    state, record = issue(online, online.new_state("de"), frame, p)
    assert np.array_equal(record["published"], p)
    assert state["learning"]["n_settled"] == 0
    assert not record["gate"]["active"]
    assert record["target_date"] == "2025-02-10"
    assert datetime.fromisoformat(record["generated_at"]).utcoffset() is not None
    assert set(record["experts"]) >= {
        "incumbent",
        "constant",
        "bayes_30",
        "bayes_180",
        "bayes_all",
        "lag_special",
        "lag_repeat",
    }


def test_repeated_target_restores_frozen_forecast_and_settles_once(online):
    frame = history(22)
    state, record = issue(online, online.new_state("de"), frame.iloc[:20])
    altered = uniform()
    altered[7] += 0.02
    altered[8] -= 0.009
    altered[9] -= 0.009
    altered[10] -= 0.002
    same, restored = issue(online, state, frame.iloc[:20], altered)
    assert same == state
    assert restored == record
    settled, _ = issue(online, same, frame.iloc[:21])
    again, _ = issue(online, settled, frame.iloc[:21], altered)
    assert again == settled
    assert settled["learning"]["n_settled"] == 1
    assert np.any(np.asarray(settled["learning"]["slow_loss"]) > 0)


def test_restart_has_identical_memory_and_probabilities(online, tmp_path):
    frame = history(28)
    continuous = online.new_state("loto")
    resumed = online.new_state("loto")
    for end in range(20, 28):
        continuous, result = issue(online, continuous, frame.iloc[:end])
        resumed, restart_result = issue(online, resumed, frame.iloc[:end])
        path = tmp_path / "state.json"
        online.save_state(path, resumed)
        resumed = online.load_state(path, "loto")
        assert continuous == resumed
        assert result == restart_result
    assert continuous["learning"]["n_settled"] == 7
    assert min(result["weights"].values()) > 0


def test_candidates_ignore_future_rows(online):
    frame = history(40)
    past = frame.iloc[:20]
    changed = frame.copy()
    changed.loc[changed.index[20:], "special"] = 12307
    one = online.build_experts("de", past, uniform(), "2025-01-21")
    two = online.build_experts("de", changed, uniform(), "2025-01-21")
    for name in one:
        np.testing.assert_array_equal(one[name], two[name])


def test_conditional_loto_respects_twenty_seven_prize_slots(online):
    frame = history(201)
    fields = [name for name, _ in FIELD_WIDTHS]
    for i in range(200):
        frame.loc[i, fields] = np.arange(27) + 27 * (i % 2)
    frame.loc[200, fields] = np.arange(54, 81)
    experts = online.build_experts("loto", frame, uniform("loto"), "2025-07-21")
    assert max(float(p.sum()) for p in experts.values()) <= 27 + 1e-9
    assert experts["lag_repeat"].sum() > 1
    bad = np.full(100, 0.9)
    with pytest.raises(ValueError, match="27|biên|marginal"):
        issue(online, online.new_state("loto"), frame, bad)


def test_known_target_and_after_cutoff_cannot_create_a_forecast(online):
    frame = history(20)
    with pytest.raises(ValueError, match="biết|known|target|đích"):
        online.advance(
            online.new_state("de"), frame, uniform(), "2025-01-20", now=before("2025-01-21")
        )
    with pytest.raises(ValueError, match="cutoff|giờ|hạn"):
        online.advance(
            online.new_state("de"),
            frame,
            uniform(),
            "2025-01-21",
            now=datetime(2025, 1, 21, 18, 20, tzinfo=VIETNAM_TZ),
        )
    with pytest.raises(ValueError, match="timezone|múi"):
        online.advance(
            online.new_state("de"),
            frame,
            uniform(),
            "2025-01-21",
            now=before("2025-01-21").replace(tzinfo=None),
        )


def test_historical_mutation_and_conflicting_duplicate_are_rejected(online):
    frame = history(21)
    state, _ = issue(online, online.new_state("de"), frame.iloc[:20])
    altered = frame.copy()
    altered.loc[0, "prize1"] += 1
    with pytest.raises(ValueError, match="lịch sử|history|prefix"):
        issue(online, state, altered)
    conflict = pd.concat([frame, frame.iloc[[0]].assign(special=99999)])
    with pytest.raises(ValueError, match="trùng|duplicate|conflict"):
        issue(online, state, conflict)


@pytest.mark.parametrize("bad", [np.nan, np.inf, -0.1])
def test_invalid_probability_is_rejected_without_mutating_state(online, bad):
    state = online.new_state("de")
    unchanged = copy.deepcopy(state)
    p = uniform()
    p[0] = bad
    with pytest.raises(ValueError):
        issue(online, state, history(), p)
    assert state == unchanged


def test_corrupt_state_is_rejected(online, tmp_path):
    state, _ = issue(online, online.new_state("de"), history())
    path = tmp_path / "state.json"
    online.save_state(path, state)
    data = json.loads(path.read_text())
    data["learning"]["slow_loss"][0] = 100
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="checksum|toàn vẹn|corrupt"):
        online.load_state(path, "de")
    state["records"][0]["experts"]["constant"][0] = float("nan")
    with pytest.raises(ValueError):
        online.save_state(path, state)


def test_record_requires_valid_anchor_provenance(online, tmp_path):
    state, _ = issue(online, online.new_state("de"), history())
    del state["records"][0]["anchor_fingerprint"]
    with pytest.raises(ValueError, match="corrupt|neo|anchor"):
        online.save_state(tmp_path / "broken.json", state)


def test_compressed_journal_keeps_vectors_and_long_memory(online, tmp_path, monkeypatch):
    monkeypatch.setattr(online, "KEEP_FULL_RECORDS", 10)
    monkeypatch.setattr(online, "ARCHIVE_CHUNK", 5)
    frame = history(40)
    state = online.new_state("loto")
    originals = []
    for end in range(20, 39):
        state, record = issue(online, state, frame.iloc[:end])
        originals.append(record)
    assert len(state["records"]) <= 10
    assert state["learning"]["n_settled"] == 18
    assert state["archive"]
    path = tmp_path / "compressed.json"
    online.save_state(path, state)
    restored = online.load_state(path, "loto")
    assert state == restored
    import base64
    import zlib

    archived = json.loads(zlib.decompress(base64.b64decode(state["archive"][0]["zlib_base64"])))
    for original, compact in zip(originals, archived, strict=False):
        assert compact["experts"] == original["experts"]
        assert compact["published"] == original["published"]
        assert compact["settlement"] is not None
    expected, expected_record = issue(online, state, frame.iloc[:39])
    resumed, resumed_record = issue(online, restored, frame.iloc[:39])
    assert expected == resumed
    assert expected_record == resumed_record


def test_declared_holiday_is_archived_without_becoming_an_observation(
    online, tmp_path, monkeypatch
):
    from core.calendar_alignment import known_non_draw_days

    assert "2025-01-28" in known_non_draw_days()
    frame = history(45)
    frame = frame.loc[~frame["date"].isin(known_non_draw_days())].reset_index(drop=True)
    monkeypatch.setattr(online, "KEEP_FULL_RECORDS", 5)
    monkeypatch.setattr(online, "ARCHIVE_CHUNK", 3)
    state, holiday = issue(online, online.new_state("de"), frame.iloc[:27])
    assert holiday["target_date"] == "2025-01-28"
    for end in range(28, 36):
        state, record = issue(online, state, frame.iloc[:end])
    assert state["learning"]["n_settled"] == 7
    assert record["gate"]["n_observations"] == 7
    path = tmp_path / "holiday.json"
    online.save_state(path, state)
    restored = online.load_state(path, "de")
    assert restored == state
    import base64
    import zlib

    archived = json.loads(zlib.decompress(base64.b64decode(state["archive"][0]["zlib_base64"])))
    skipped = archived[0]
    assert skipped["experts"] == holiday["experts"]
    assert skipped["published"] == holiday["published"]
    assert skipped["settlement"]["status"] == "non_draw"
    assert skipped["settlement"]["calendar_date"] == "2025-01-28"
    assert "labels" not in skipped["settlement"]
    assert "scores" not in skipped["settlement"]


def issue_next(online, state, frame):
    from core.calendar_alignment import next_draw_date

    target = next_draw_date(frame.iloc[-1]["date"], online.known_non_draw_days())
    return online.advance(state, frame, uniform(state["mode"]), target, now=before(target))


def drawn(frame, last):
    return frame.loc[frame["date"] <= last].reset_index(drop=True)


def test_a_forecast_made_before_the_break_is_scored_by_the_first_draw_after_it(online, tmp_path):
    frame = history(45)
    frame = frame.loc[~frame["date"].isin(online.known_non_draw_days())].reset_index(drop=True)
    state, forecast = issue_next(online, online.new_state("de"), drawn(frame, "2025-01-27"))
    assert forecast["target_date"] == "2025-02-01"
    assert forecast["anchor_fingerprint"]["last_date"] == "2025-01-27"
    online.save_state(tmp_path / "s.json", state)
    state = online.load_state(tmp_path / "s.json", "de")
    state, following = issue_next(online, state, drawn(frame, "2025-02-01"))
    assert following["target_date"] == "2025-02-02"
    assert state["learning"]["n_settled"] == 1
    assert state["records"][0]["experts"] == forecast["experts"]
    assert state["records"][0]["settlement"]["status"] == "scored"
    online.save_state(tmp_path / "s.json", state)
    assert online.load_state(tmp_path / "s.json", "de") == state


@pytest.mark.parametrize(("still_closed", "target"), [
    ({"2025-01-29", "2025-01-30", "2025-01-31"}, "2025-02-01"),
    ({"2025-01-30", "2025-01-31"}, "2025-01-29"),
])
def test_a_draw_on_a_registered_closed_day_replaces_the_forecast_made_across_it(
    online, tmp_path, monkeypatch, still_closed, target
):
    everything = history(45)
    before_break = drawn(everything, "2025-01-27")
    state, stale = issue_next(online, online.new_state("de"), before_break)
    online.save_state(tmp_path / "s.json", state)

    monkeypatch.setattr(online, "known_non_draw_days", lambda: frozenset(still_closed))
    state = online.load_state(tmp_path / "s.json", "de")
    with_surprise = drawn(everything, "2025-01-28")
    assert online.issued_forecast(state, "2025-01-27", stale["target_date"]) == stale
    assert online.issued_forecast(state, "2025-01-28", target) is None
    state, fresh = issue_next(online, state, with_surprise)
    assert fresh["target_date"] == target
    assert fresh["anchor_fingerprint"]["last_date"] == "2025-01-28"
    assert [r["target_date"] for r in state["records"]] == [target]
    again, same = issue_next(online, state, with_surprise)
    assert (again, same) == (state, fresh)
    online.save_state(tmp_path / "s.json", state)
    state = online.load_state(tmp_path / "s.json", "de")
    resumed = everything.loc[~everything["date"].isin(still_closed)].reset_index(drop=True)
    state, _ = issue_next(online, state, drawn(resumed, target))
    online.save_state(tmp_path / "s.json", state)
    assert state["learning"]["n_settled"] == 1


LONGER = ("2025-01-28", "2025-01-29", "2025-01-30", "2025-01-31", "2025-02-01")


@pytest.mark.parametrize(("closed", "target", "rerun", "kept"), [
    (LONGER[:3], "2025-01-31", "2025-01-28T08:00", []),
    (LONGER, "2025-02-02", "2025-01-28T08:00", []),
    (LONGER, "2025-02-02", "2025-02-01T18:30", []),
    (LONGER, "2025-02-02", "2025-02-01T18:35", ["2025-02-01"]),
])
def test_a_calendar_corrected_during_the_break_moves_the_open_forecast(
    online, tmp_path, monkeypatch, closed, target, rerun, kept
):
    everything = history(45)
    before_break = drawn(everything, "2025-01-27")
    state, _ = issue_next(online, online.new_state("de"), drawn(everything, "2025-01-26"))
    state, stale = online.advance(state, before_break, uniform(), "2025-02-01", now=clock("2025-01-27T18:40"))
    assert (stale["target_date"], stale["settlement"]) == ("2025-02-01", None)
    online.save_state(tmp_path / "s.json", state)

    monkeypatch.setattr(online, "known_non_draw_days", lambda: frozenset(closed))
    state = online.load_state(tmp_path / "s.json", "de")
    assert online.issued_forecast(state, "2025-01-27", target) is None
    state, fresh = online.advance(state, before_break, uniform(), target, now=clock(rerun))
    assert (fresh["target_date"], fresh["anchor_fingerprint"]["last_date"]) == (target, "2025-01-27")
    assert [r["target_date"] for r in state["records"]] == ["2025-01-27", *kept, target]
    assert [r["settlement"]["status"] for r in state["records"][1:-1]] == ["non_draw"] * len(kept)
    online.save_state(tmp_path / "s.json", state)
    state = online.load_state(tmp_path / "s.json", "de")
    assert online.advance(state, before_break, uniform(), target, now=clock(rerun)) == (state, fresh)
    resumed = everything.loc[~everything["date"].isin(closed)].reset_index(drop=True)
    state, _ = issue_next(online, state, drawn(resumed, target))
    online.save_state(tmp_path / "s.json", state)
    assert state["learning"]["n_settled"] == 2


def test_a_target_that_skips_an_undeclared_day_is_refused(online):
    frame = history(20)
    with pytest.raises(ValueError, match="ngày nghỉ đã khai"):
        online.advance(online.new_state("de"), frame, uniform("de"), "2025-01-22", now=before("2025-01-22"))


@pytest.mark.parametrize(("entry", "neo", "holds"), [
    (0, "2025-01-19", True), (0, "2025-01-18", False), (0, "2025-01-20", False),
    (1, "2025-01-20", True), (1, "2025-01-19", True), (1, "2025-01-21", False), (1, "2025-01-22", False),
])
def test_a_stored_forecast_must_come_from_the_draw_before_its_target(online, tmp_path, entry, neo, holds):
    frame = history(20)
    state, _ = issue(online, online.new_state("de"), frame.iloc[:19])
    state, _ = issue(online, state, frame)
    assert [r["target_date"] for r in state["records"]] == ["2025-01-20", "2025-01-21"]
    assert [r["settlement"] is None for r in state["records"]] == [False, True]
    state["records"][entry]["anchor_fingerprint"]["last_date"] = neo
    if holds:
        online.save_state(tmp_path / "s.json", state)
        return
    with pytest.raises(ValueError, match="neo"):
        online.save_state(tmp_path / "s.json", state)


def test_undeclared_missing_result_blocks_without_erasing_forecast(online):
    frame = history(25)
    state, forecast = issue(online, online.new_state("de"), frame.iloc[:20])
    unchanged = copy.deepcopy(state)
    missing = frame.loc[frame["date"] != "2025-01-21"]
    with pytest.raises(ValueError, match="thiếu|missing|kết quả"):
        issue(online, state, missing)
    assert state == unchanged
    assert state["records"][0] == forecast


def test_gate_rejects_null_and_promotes_frozen_stable_signal(online):
    results = []
    for signal in (False, True):
        frame = history(112, signal=signal)
        state = online.new_state("de")
        early = []
        for end in range(25, 112):
            state, record = issue(online, state, frame.iloc[:end])
            if state["learning"]["n_settled"] < 60:
                early.append(record["gate"]["active"])
        assert not any(early)
        results.append((state, record))
    assert not results[0][1]["gate"]["active"]
    signal_state, signal_record = results[1]
    assert signal_record["gate"]["active"]
    assert signal_record["published"][7] > 0.10
    np.testing.assert_array_equal(signal_record["published"], signal_record["blend"])
    assert signal_state["learning"]["slow_loss"] != signal_state["learning"]["fast_loss"]


def test_drift_rolls_back_next_forecast_and_shadow_keeps_learning(online):
    frame = history(150, signal=True)
    frame.loc[115:, "special"] = 12300 + (np.arange(35) * 17 + 9) % 100
    state = online.new_state("de")
    active_before = False
    for end in range(25, 150):
        state, record = issue(online, state, frame.iloc[:end])
        if end == 115:
            active_before = record["gate"]["active"]
    assert active_before
    assert not record["gate"]["active"]
    assert np.array_equal(record["published"], uniform())
    assert state["learning"]["n_settled"] == 124


def test_cli_artifacts_keep_columns_and_restore_original_probability(online, tmp_path):
    data = tmp_path / "data"
    out = data / "forecast" / "predict"
    out.mkdir(parents=True)
    history().to_csv(data / "xsmb.csv", index=False)
    target = "2025-01-21"
    path = out / f"predict_next_de_all_{target}.csv"
    frame = pd.DataFrame(
        {
            "number": np.arange(100),
            "prob": uniform(),
            "custom": np.arange(100) * 2,
            "number_str": [f"{n:02d}" for n in range(100)],
        }
    )
    frame.to_csv(path, index=False)
    original = path.read_bytes()
    (out / "picks_de.json").write_text(
        json.dumps({"mode": "de", "target_date": target, "weights": {"kept": 1}})
    )
    report = online.run_online("de", data, out, now=before(target))
    assert report["status"] == "shadow"
    assert path.read_bytes() == original
    assert (data / "research" / "online_de_report.json").exists()
    picks = json.loads((out / "picks_de.json").read_text())
    assert picks["weights"] == {"kept": 1}
    assert picks["online"]["status"] == "shadow"
    stale_top = out / f"predict_next_de_top4_{target}.csv"
    frame.tail(4).to_csv(stale_top, index=False)
    online.run_online("de", data, out, now=before(target))
    assert pd.read_csv(stale_top)["number"].tolist() == [0, 1, 2, 3]
    assert pd.read_csv(stale_top, dtype=str)["number"].tolist() == ["00", "01", "02", "03"]
    frame["prob"] = np.linspace(1, 2, 100) / 150
    frame.to_csv(path, index=False)
    online.run_online("de", data, out, now=before(target))
    restored = pd.read_csv(path)
    assert pd.read_csv(path, dtype=str)["number"].str.fullmatch(r"[0-9]{2}").all()
    np.testing.assert_array_equal(restored.sort_values("number")["prob"], uniform())
    assert restored["custom"].tolist() == frame["custom"].tolist()
    assert len(pd.read_csv(out / f"predict_next_de_top4_{target}.csv")) == 4


@pytest.mark.parametrize("slow_phase", ["lock", "advance", "serialization", "fsync"])
def test_cli_rechecks_cutoff_before_saving_a_new_forecast(online, tmp_path, monkeypatch, slow_phase):
    from core import atomic_io
    data, out = tmp_path / "data", tmp_path / "data/forecast/predict"
    out.mkdir(parents=True)
    history().to_csv(data / "xsmb.csv", index=False)
    target = "2025-01-21"
    pd.DataFrame({"number": range(100), "prob": uniform()}).to_csv(
        out / f"predict_next_de_all_{target}.csv", index=False
    )
    moment = [before(target).replace(hour=17, minute=59)]
    monkeypatch.setattr(online, "now_vietnam", lambda: moment[0])

    def expire():
        moment[0] = before(target).replace(hour=18, minute=1)

    real_lock = online._locked

    @contextmanager
    def delayed_lock(path):
        with real_lock(path):
            if slow_phase == "lock":
                expire()
            yield

    monkeypatch.setattr(online, "_locked", delayed_lock)
    real_experts = online.build_experts

    def delayed_experts(*args, **kwargs):
        result = real_experts(*args, **kwargs)
        if slow_phase == "advance":
            expire()
        return result

    monkeypatch.setattr(online, "build_experts", delayed_experts)
    real_json = online._json_bytes

    def delayed_json(value):
        result = real_json(value)
        if slow_phase == "serialization" and isinstance(value, dict) and "_checksum" in value:
            expire()
        return result

    monkeypatch.setattr(online, "_json_bytes", delayed_json)
    real_fsync = atomic_io.os.fsync

    def delayed_fsync(fd):
        result = real_fsync(fd)
        if slow_phase == "fsync":
            expire()
        return result

    monkeypatch.setattr(atomic_io.os, "fsync", delayed_fsync)
    with pytest.raises(ValueError, match="cutoff|18:00|quá giờ"):
        online.run_online("de", data, out)
    assert not (data / "forecast" / "online/de.json").exists()
    assert list((data / "forecast" / "online").glob(".de.json.*")) == []


def test_slow_fsync_keeps_the_previous_journal_and_removes_temporary(online, tmp_path, monkeypatch):
    from core import atomic_io
    frame = history(21)
    state, _ = issue(online, online.new_state("de"), frame.iloc[:20])
    path = tmp_path / "de.json"
    online.save_state(path, state)
    original = path.read_bytes()
    updated, record = issue(online, state, frame)
    target = record["target_date"]
    moment = [before(target).replace(hour=17, minute=59, second=59)]
    real_fsync = atomic_io.os.fsync

    def delayed_fsync(fd):
        real_fsync(fd)
        moment[0] = before(target).replace(hour=18, second=1)

    monkeypatch.setattr(atomic_io.os, "fsync", delayed_fsync)
    with pytest.raises(ValueError, match="cutoff|18:00|quá giờ"):
        online.save_state(path, updated, forecast_target=target, clock=lambda: moment[0])
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


def test_slow_fsync_uses_the_fixed_clock_when_now_is_injected(online, tmp_path, monkeypatch):
    from core import atomic_io
    data, out = tmp_path / "data", tmp_path / "data/forecast/predict"
    out.mkdir(parents=True)
    history().to_csv(data / "xsmb.csv", index=False)
    target = "2025-01-21"
    pd.DataFrame({"number": range(100), "prob": uniform()}).to_csv(
        out / f"predict_next_de_all_{target}.csv", index=False
    )
    fixed = before(target).replace(hour=17, minute=59, second=59)
    wall_clock = [fixed]
    monkeypatch.setattr(online, "now_vietnam", lambda: wall_clock[0])
    real_fsync = atomic_io.os.fsync

    def delayed_fsync(fd):
        real_fsync(fd)
        wall_clock[0] = before(target).replace(hour=18, second=1)

    monkeypatch.setattr(atomic_io.os, "fsync", delayed_fsync)
    report = online.run_online("de", data, out, now=fixed)
    assert wall_clock[0] > fixed
    assert report["generated_at"] == fixed.isoformat()
    assert online.load_state(data / "forecast" / "online/de.json", "de")["records"][0]["generated_at"] == fixed.isoformat()


def test_cli_can_restore_existing_forecast_after_cutoff_with_an_injected_clock(online, tmp_path, monkeypatch):
    data, out = tmp_path / "data", tmp_path / "data/forecast/predict"
    out.mkdir(parents=True)
    history().to_csv(data / "xsmb.csv", index=False)
    target = "2025-01-21"
    path = out / f"predict_next_de_all_{target}.csv"
    pd.DataFrame({"number": range(100), "prob": uniform()}).to_csv(path, index=False)
    monkeypatch.setattr(online, "now_vietnam", lambda: pytest.fail("Phải dùng đồng hồ được tiêm"))
    online.run_online("de", data, out, now=before(target))
    original = (data / "forecast" / "online/de.json").read_bytes()
    pd.DataFrame({"number": range(100), "prob": np.linspace(1, 2, 100) / 150}).to_csv(path, index=False)
    online.run_online("de", data, out, now=before(target).replace(hour=19))
    assert (data / "forecast" / "online/de.json").read_bytes() == original
    np.testing.assert_array_equal(pd.read_csv(path).sort_values("number")["prob"], uniform())


def test_cli_timestamps_a_new_forecast_after_waiting_for_the_lock(online, tmp_path, monkeypatch):
    data, out = tmp_path / "data", tmp_path / "data/forecast/predict"
    out.mkdir(parents=True)
    history().to_csv(data / "xsmb.csv", index=False)
    target = "2025-01-21"
    pd.DataFrame({"number": range(100), "prob": uniform()}).to_csv(
        out / f"predict_next_de_all_{target}.csv", index=False
    )
    moment = [before(target).replace(hour=17, minute=58)]
    monkeypatch.setattr(online, "now_vietnam", lambda: moment[0])
    real_lock = online._locked

    @contextmanager
    def delayed_lock(path):
        with real_lock(path):
            moment[0] = before(target).replace(hour=17, minute=59)
            yield

    monkeypatch.setattr(online, "_locked", delayed_lock)
    report = online.run_online("de", data, out)
    assert report["generated_at"] == moment[0].isoformat()


@pytest.mark.parametrize("active", [False, True])
def test_online_loto_tops_keep_diversity_and_identical_prefixes(online, tmp_path, monkeypatch, active):
    from ensemble.pick_diversity import diversified_order

    data, out = tmp_path / "data", tmp_path / "data/forecast/predict"
    out.mkdir(parents=True)
    frame = history()
    frame.to_csv(data / "xsmb.csv", index=False)
    target = "2025-01-21"
    p = np.full(100, 0.15)
    p[np.arange(4, 100, 10)] = np.linspace(0.9, 0.8, 10)
    prediction = pd.DataFrame({"number": range(100), "prob": p})
    path = out / f"predict_next_loto_all_{target}.csv"
    prediction.to_csv(path, index=False)
    original = path.read_bytes()
    final = p.copy()
    if active:
        final[0], final[1] = 0.19, 0.11
        updated, record = online.advance(online.new_state("loto"), frame, p, target, now=before(target))
        record["published"] = final.tolist()
        record["gate"]["active"] = True
        monkeypatch.setattr(online, "advance", lambda *args, **kwargs: (updated, record))
    online.run_online("loto", data, out, now=before(target))
    expected = diversified_order(final, 10)
    picks = json.loads((out / "picks_loto.json").read_text())
    for k in (4, 8, 10):
        top = pd.read_csv(out / f"predict_next_loto_top{k}_{target}.csv")
        assert top["number"].tolist() == expected[:k]
        assert picks[f"top{k}"] == [f"{n:02d}" for n in expected[:k]]
        np.testing.assert_allclose(top["prob"], final[expected[:k]])
    assert max(np.bincount(np.array(expected) % 10)) <= 3
    if not active:
        assert path.read_bytes() == original


def _settled_state(online):
    frame = history(24)
    state = online.new_state("loto")
    for end in (21, 22):
        state, _ = issue(online, state, frame.iloc[:end])
    scored = [r for r in state["records"] if r["settlement"] is not None]
    assert scored, "phải có ít nhất một kỳ đã chốt để kiểm phép so điểm"
    return state, scored[0]["settlement"]["scores"]


def test_rounding_noise_in_a_settled_score_does_not_reject_the_journal(online, tmp_path):
    state, scores = _settled_state(online)
    value = scores["bayes_30"]["logloss"]
    scores["bayes_30"]["logloss"] = float(np.nextafter(value, np.inf))
    assert scores["bayes_30"]["logloss"] != value
    path = tmp_path / "ulp.json"
    online.save_state(path, state)
    assert online.load_state(path, "loto")["learning"] == state["learning"]


def test_a_real_change_to_a_settled_score_is_still_rejected(online, tmp_path):
    state, scores = _settled_state(online)
    scores["mixture"]["logloss"] *= 1 + 1e-9
    with pytest.raises(ValueError, match="lệch khỏi vector đóng băng"):
        online.save_state(tmp_path / "tampered.json", state)


ROOT = Path(__file__).resolve().parents[2]
SHIPPED_LEARNERS = (
    ("de.json", "de", "legacy"),
    ("loto.json", "loto", "legacy"),
    ("agents_de.json", "de", "agents"),
    ("agents_loto.json", "loto", "agents"),
)


def _moved_history():
    drawn = history(21)
    drawn = drawn.loc[~drawn["date"].isin(["2025-01-05", "2025-01-06", "2025-01-07"])].reset_index(drop=True)
    wrong = drawn.assign(date=drawn["date"].replace({"2025-01-04": "2025-01-07"}))
    return wrong, drawn


@pytest.mark.parametrize(
    ("moves", "accepted"),
    [
        ({"2025-01-04": "2025-01-07"}, True),
        ({}, False),
        ({"2025-01-04": "2025-01-06"}, False),
        ({"2025-01-07": "2025-01-04"}, False),
    ],
    ids=["đã đăng ký", "chưa đăng ký", "sai ngày cũ", "ngược chiều"],
)
def test_only_a_registered_date_move_may_change_the_history_prefix(online, monkeypatch, moves, accepted):
    wrong, fixed = _moved_history()
    state, _ = issue(online, online.new_state("de"), wrong.iloc[:10])
    monkeypatch.setattr(online, "registered_date_moves", lambda: moves)
    if not accepted:
        with pytest.raises(ValueError, match="prefix"):
            issue(online, state, fixed.iloc[:11])
        return
    state, record = issue(online, state, fixed.iloc[:11])
    anchored = online._fingerprint(online._history(fixed.iloc[:11]))
    assert record["anchor_fingerprint"] == state["history"] == anchored
    monkeypatch.setattr(online, "registered_date_moves", lambda: {})
    issue(online, state, fixed.iloc[:12])


def test_a_registered_date_move_does_not_let_a_changed_cell_through(online, monkeypatch):
    wrong, fixed = _moved_history()
    state, _ = issue(online, online.new_state("de"), wrong.iloc[:10])
    monkeypatch.setattr(online, "registered_date_moves", lambda: {"2025-01-04": "2025-01-07"})
    moved = fixed["date"] == "2025-01-04"
    fixed.loc[moved, "prize1"] = (fixed.loc[moved, "prize1"] + 1) % 10**5
    with pytest.raises(ValueError, match="prefix"):
        issue(online, state, fixed.iloc[:11])


@pytest.mark.parametrize(("name", "mode", "profile"), SHIPPED_LEARNERS)
def test_every_shipped_learner_accepts_the_shipped_history(online, name, mode, profile):
    folder = ROOT / "data" / "forecast" / "online"
    active = {path.name for path in folder.glob("*.json") if "." not in path.stem}
    assert active == {learner[0] for learner in SHIPPED_LEARNERS}
    state = online.load_state(folder / name, mode, profile=profile)
    frame = online._history(pd.read_csv(ROOT / "data" / "xsmb.csv", dtype={"date": str}))
    assert state["history"] is not None
    assert online._prefix_holds(state["history"], frame), (
        f"{name}: tiền tố lịch sử trong sổ khác data/xsmb.csv, lượt pipeline kế tiếp sẽ dừng ở bộ học trực "
        "tuyến. Dời ngày một kỳ đã lưu thì đăng ký vào data/date_corrections.json."
    )
