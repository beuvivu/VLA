from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from bs4 import BeautifulSoup

import draw_law_helpers as law
from pages import build_multi_hit_page as page
from forecast import multi_hit_forecast as mf
from forecast import multi_hit_pairs as pairs
from forecast import multi_hit_report as report
from forecast import multi_hit_vip as m
from ml.ml_train import model_trust

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "forecast" / "multi_hit"
PLANTED = (7, 38, 68)


BEFORE_MOCK = "2025-12-31"
SMALL = mf.ForecastConfig(warmup=40, refit=40, min_history_days=20)


def _mock(n: int, seed: int, planted: tuple[int, ...] = ()):
    return mf.mock_raw_history(n, seed=seed, planted=planted)


def _counts(history) -> np.ndarray:
    return m.counts_matrix(m.draws_from_frame(history[1])[0])


def _vip_of(history, after: str = BEFORE_MOCK) -> dict:
    raw, two = history
    return report.vip_section(raw, two, cfg=SMALL, prospective_after=after)


@pytest.fixture(scope="module")
def fair_vip() -> dict:
    return _vip_of(_mock(150, seed=2026))


@pytest.fixture(scope="module")
def planted_vip() -> dict:
    return _vip_of(_mock(150, seed=2026, planted=PLANTED))


@pytest.fixture(scope="module")
def bench() -> dict:
    return json.loads((DATA / "benchmark.json").read_text(encoding="utf-8"))


def _soup(vip: dict, bench: dict | None) -> BeautifulSoup:
    return BeautifulSoup(page.render(vip, bench), "html.parser")


def _verdict(soup: BeautifulSoup) -> str:
    return soup.select_one(".app-vip-verdict")["data-verdict"]


def test_wilson_interval_matches_the_textbook_value() -> None:
    lo, hi = report.wilson(5, 10)
    assert (lo, hi) == pytest.approx((0.2366, 0.7634), abs=1e-4)
    lo, hi = report.wilson(0, 50)
    assert lo == pytest.approx(0.0, abs=1e-12) and hi == pytest.approx(0.0713, abs=1e-4)
    assert all(math.isnan(x) for x in report.wilson(0, 0))


def test_the_interval_is_wilson_on_the_kish_effective_sample() -> None:
    k, n = 5, 400
    hits = np.zeros(n)
    hits[:60] = 1
    (lo, hi), deff = report.draw_level_interval(hits, k)
    p = 60 / (n * k)
    expected_deff = hits.var(ddof=1) / (k * p * (1 - p))
    assert deff == pytest.approx(expected_deff)
    n_eff = n * k / deff
    assert (lo, hi) == pytest.approx(report.wilson(p * n_eff, n_eff))


def test_picks_that_hit_together_widen_the_interval() -> None:
    k, n = 5, 400
    clustered = np.zeros(n)
    clustered[:12] = k
    spread = np.zeros(n)
    spread[:60] = 1
    (c_lo, c_hi), c_deff = report.draw_level_interval(clustered, k)
    (s_lo, s_hi), s_deff = report.draw_level_interval(spread, k)
    assert c_deff > 4 > s_deff
    assert c_hi - c_lo > 1.8 * (s_hi - s_lo)
    naive = report.wilson(60, n * k)
    assert c_hi - c_lo > naive[1] - naive[0]


def _walk(history) -> mf.WalkForward:
    return mf.walk_forward(mf.build_table(*history, SMALL), SMALL)


def test_the_published_interval_is_the_draw_level_one(planted_vip) -> None:
    wf = _walk(_mock(150, seed=2026, planted=PLANTED))
    (lo, hi), deff = report.draw_level_interval(wf.hits, mf.TOP_K)
    assert planted_vip["backtest"]["ci95"] == pytest.approx([lo, hi])
    assert planted_vip["backtest"]["design_effect"] == pytest.approx(deff)


def test_the_recent_rows_count_the_real_nhay_of_each_pick(fair_vip) -> None:
    history = _mock(150, seed=2026)
    _, labels = m.draws_from_frame(history[1])
    counts = _counts(history)
    assert len(fair_vip["recent"]) == report.RECENT_DRAWS
    assert fair_vip["recent"][0]["date"] == labels[-1]
    for row in fair_vip["recent"]:
        t = labels.index(row["date"])
        assert len(row["picks"]) == fair_vip["config"]["top_k"]
        for pick in row["picks"]:
            assert pick["hits"] == counts[t, int(pick["number"])]
        assert row["multi"] == sum(p["hits"] >= 2 for p in row["picks"])
        m_t = int((counts[t] >= 2).sum())
        assert row["numbers_multi"] == m_t
        assert row["expected"] == pytest.approx(fair_vip["config"]["top_k"] * m_t / 100)


def test_the_backtest_block_is_the_model_s_own_numbers(planted_vip) -> None:
    bt = planted_vip["backtest"]
    assert bt["rate"] == pytest.approx(bt["hits"] / bt["picks"])
    wf = _walk(_mock(150, seed=2026, planted=PLANTED))
    assert bt["hits"] == int(wf.hits.sum()) and bt["draws"] == len(wf.rows)
    assert bt["predicted"] == pytest.approx(float(wf.printed.mean()))
    assert bt["ci95"][0] < bt["rate"] < bt["ci95"][1]
    assert bt["lift"] == pytest.approx(bt["hits"] / bt["expected"])
    pro = planted_vip["prospective"]
    assert pro["lift"] == pytest.approx(pro["hits"] / pro["expected"])
    assert planted_vip["confidence"] == m.model_confidence(pro["p_anytime"], pro["lift"])
    for pick in planted_vip["picks"]:
        assert pick["confidence"] == m.number_confidence(planted_vip["confidence"], pick["probability"],
                                                         planted_vip["base_theory"])


def test_the_day_measure_counts_draws_where_any_pick_came_twice(planted_vip) -> None:
    history = _mock(150, seed=2026, planted=PLANTED)
    table = mf.build_table(*history, SMALL)
    wf = mf.walk_forward(table, SMALL)
    k = planted_vip["config"]["top_k"]
    bt, pro = planted_vip["backtest"], planted_vip["prospective"]
    day = (wf.hits > 0)
    assert bt["days_hit"] == int(day.sum()) and 0 < bt["days_hit"] < bt["hits"]
    assert bt["day_rate"] == pytest.approx(day.mean())
    n_multi = (table.counts[table.anchors[wf.rows] + 1] >= 2).sum(axis=1)
    rand = m.random_any_hit(n_multi, k)
    assert bt["day_random_rate"] == pytest.approx(rand.mean())
    assert bt["day_z"] == pytest.approx((day.sum() - rand.sum()) / math.sqrt((rand * (1 - rand)).sum()))
    assert bt["day_fair"] == pytest.approx(m.any_multi_chance(k))
    assert pro["days_hit"] == bt["days_hit"] and pro["days_expected"] == pytest.approx(rand.sum())


def test_the_page_prints_the_day_measure_from_the_measurement(planted_vip) -> None:
    def line(vip: dict) -> str:
        return " ".join(_soup(vip, None).select_one(".app-vip-days").get_text(" ").split())

    bt = planted_vip["backtest"]
    text = line(planted_vip)
    assert f"{bt['days_hit']}/{bt['draws']}" in text
    assert page._pct(bt["day_rate"], 1) in text and page._pct(bt["day_random_rate"], 1) in text
    assert f"chỉ đạt {page._pct(bt['day_fair'], 1)} số kỳ" in text
    assert f"1 kỳ trong {round(1 / bt['day_fair'])}." in text
    changed = copy.deepcopy(planted_vip)
    changed["backtest"].update(days_hit=bt["days_hit"] + 1, day_fair=0.25)
    other = line(changed)
    assert f"{bt['days_hit'] + 1}/{bt['draws']}" in other and "chỉ đạt 25,0% số kỳ" in other
    assert "1 kỳ trong 4." in other


def test_anytime_p_on_a_hand_computed_path() -> None:
    p, e_max = report.anytime_p([1, 0], [0.5, 0.5], grid=(1.0,))
    assert e_max == pytest.approx(1.5) and p == pytest.approx(1 / 1.5)
    assert report.anytime_p([0, 0, 0], [0.2, 0.3, 0.1]) == (1.0, 1.0)
    with pytest.raises(ValueError):
        report.anytime_p([0], [0.5], grid=(3.0,))


def _null_paths(n_hist: int, n_draws: int, seed: int = 1):
    rng = np.random.default_rng(seed)
    for _ in range(n_hist):
        m_t = rng.binomial(100, 0.0297, size=n_draws)
        yield rng.hypergeometric(m_t, 100 - m_t, 5), 5 * m_t / 100, m_t


def test_looking_every_day_needs_the_anytime_p() -> None:
    from scipy.stats import norm

    naive = anytime = 0
    n_hist = 400
    for hits, mu, m_t in _null_paths(n_hist, 1500):
        var = 5 * (m_t / 100) * (1 - m_t / 100) * 95 / 99
        z = np.cumsum(hits - mu)[200:] / np.sqrt(np.cumsum(var)[200:])
        naive += bool((norm.sf(z) < 0.05).any())
        anytime += report.anytime_p(hits, mu)[0] < 0.05
    assert naive / n_hist > 0.15
    assert anytime / n_hist <= 0.05


def test_every_confidence_on_the_page_follows_the_anytime_p(monkeypatch) -> None:
    monkeypatch.setattr(report, "anytime_p", lambda hits, expected: (1.0, 1.0))
    vip = _vip_of(_mock(150, seed=2026, planted=PLANTED))
    assert vip["confidence"] == "Low"
    assert {p["confidence"] for p in vip["picks"]} == {"Low"}


def test_anytime_p_still_finds_a_real_edge(planted_vip, fair_vip) -> None:
    assert planted_vip["prospective"]["p_anytime"] < 1e-6 and planted_vip["confidence"] == "High"
    assert fair_vip["prospective"]["p_anytime"] > 0.05 and fair_vip["confidence"] == "Low"


def test_a_retrospective_edge_alone_cannot_raise_the_confidence() -> None:
    vip = _vip_of(_mock(150, seed=2026, planted=PLANTED), after="2026-12-31")
    assert vip["backtest"]["p_value"] < 1e-6
    assert vip["prospective"]["draws"] == 0 and vip["prospective"]["lift"] is None
    json.dumps(vip, allow_nan=False)
    assert vip["confidence"] == "Low"
    assert {p["confidence"] for p in vip["picks"]} == {"Low"}
    assert page.verdict(vip, None)["state"] != "hon"


def test_only_draws_after_the_freeze_enter_the_e_process() -> None:
    history = _mock(150, seed=2026, planted=PLANTED)
    _, labels = m.draws_from_frame(history[1])
    vip = _vip_of(history, after=labels[119])
    table = mf.build_table(*history, SMALL)
    wf = mf.walk_forward(table, SMALL)
    later = table.anchors[wf.rows] + 1 > 119
    assert vip["prospective"]["draws"] == int(later.sum()) == 30
    assert vip["prospective"]["hits"] == int(wf.hits[later].sum())


def test_the_rule_is_frozen_on_the_day_it_was_designed() -> None:
    assert mf.FROZEN_AT == "2026-10-15" and report.VIP_FROZEN_AT == "2026-10-12"
    raw, two = _mock(150, seed=2026)
    assert report.vip_section(raw, two, cfg=SMALL)["prospective"]["after"] == mf.FROZEN_AT


def _history(n: int = 100):
    draws, labels = m.draws_from_frame(m.mock_history(n, seed=9))
    return draws, list(labels)


def _cached(draws, labels, measured: int, **extra) -> dict:
    return {"version": report.BENCHMARK_VERSION, "draws": measured,
            "history_sha256": report.history_fingerprint(draws, labels, measured), **extra}


@pytest.fixture
def register_at(monkeypatch):
    def _register(labels, n: int) -> None:
        monkeypatch.setattr(report, "SECOND_ROUND_UNTIL", labels[n - 1])
    return _register


def test_a_missing_or_older_benchmark_is_remeasured(register_at) -> None:
    draws, labels = _history()
    register_at(labels, 70)
    assert report.benchmark_is_stale(None, draws, labels)
    old = _cached(draws, labels, 70, version=report.BENCHMARK_VERSION - 1)
    assert report.benchmark_is_stale(old, draws, labels)
    assert not report.benchmark_is_stale(_cached(draws, labels, 70), draws, labels)


def test_a_new_daily_measurement_format_does_not_reopen_the_one_time_test(register_at, monkeypatch) -> None:
    draws, labels = _history()
    register_at(labels, 70)
    cached = _cached(draws, labels, 70)
    monkeypatch.setattr(report, "MEASURE_VERSION", report.MEASURE_VERSION + 1)
    assert not report.benchmark_is_stale(cached, draws, labels)
    monkeypatch.setattr(report, "BENCHMARK_VERSION", report.BENCHMARK_VERSION + 1)
    assert report.benchmark_is_stale(cached, draws, labels)


@pytest.mark.parametrize("added", [0, 30, 240])
def test_new_draws_never_reopen_the_one_time_test(register_at, added) -> None:
    draws, labels = _history(300)
    register_at(labels, 60)
    cached = _cached(draws, labels, 60)
    now = 60 + added
    assert not report.benchmark_is_stale(cached, draws[:now], labels[:now])


def test_correcting_an_old_draw_invalidates_the_benchmark(register_at) -> None:
    draws, labels = _history()
    register_at(labels, 80)
    cached = _cached(draws, labels, 80)
    fixed = draws.copy()
    fixed[10, 3] = (fixed[10, 3] + 1) % 100
    assert report.benchmark_is_stale(cached, fixed, labels)
    relabelled = labels.copy()
    relabelled[5] = "2025-12-31"
    assert report.benchmark_is_stale(cached, draws, relabelled)


def test_a_cut_history_invalidates_the_benchmark(register_at) -> None:
    draws, labels = _history()
    register_at(labels, 80)
    assert report.benchmark_is_stale(_cached(draws, labels, 80), draws[:79], labels[:79])


def test_a_benchmark_measured_past_the_registered_date_is_rejected(register_at) -> None:
    draws, labels = _history()
    register_at(labels, 80)
    assert report.benchmark_is_stale(_cached(draws, labels, 90), draws, labels)


def test_new_draws_after_the_registered_date_do_not_invalidate_it(register_at) -> None:
    draws, labels = _history()
    register_at(labels, 80)
    later = draws.copy()
    later[85, 0] = (later[85, 0] + 1) % 100
    assert not report.benchmark_is_stale(_cached(draws, labels, 80), later, labels)


def test_the_benchmark_reads_only_the_registered_draws(register_at, monkeypatch) -> None:
    from forecast import multi_hit_benchmark as bm

    class Seen(Exception):
        pass

    def spy(draws, weekdays, **_):
        raise Seen(len(draws))

    draws, labels = _history()
    register_at(labels, 80)
    monkeypatch.setattr(bm, "strategy_scores", spy)
    with pytest.raises(Seen) as seen:
        report.benchmark_section(draws, labels)
    assert seen.value.args == (80,)


def test_run_writes_the_filter_daily_and_the_benchmark_only_when_stale(tmp_path, monkeypatch,
                                                                       register_at) -> None:
    history = _mock(120, seed=5)
    _, labels = m.draws_from_frame(history[1])
    register_at(list(labels), 80)
    _write_history(tmp_path, _head(history, 80))
    calls = []

    def fake_benchmark(draws, labels):
        n = report.registered_draws(labels)
        calls.append(n)
        return {"version": report.BENCHMARK_VERSION, "draws": n,
                "history_sha256": report.history_fingerprint(draws, labels, n)}

    monkeypatch.setattr(report, "benchmark_section", fake_benchmark)
    assert set(report.run(tmp_path, cfg=SMALL)) == {"vip", "benchmark"}
    assert set(report.run(tmp_path, cfg=SMALL)) == {"vip"}
    _write_history(tmp_path, history)
    assert set(report.run(tmp_path, cfg=SMALL)) == {"vip"}
    assert set(report.run(tmp_path, force_benchmark=True, cfg=SMALL)) == {"vip", "benchmark"}
    assert calls == [80, 80]
    vip = json.loads((tmp_path / report.OUT_DIR / report.VIP_FILE).read_text(encoding="utf-8"))
    assert vip["draws"] == 120


def test_the_recent_baseline_sums_each_displayed_draw(fair_vip) -> None:
    changed = copy.deepcopy(fair_vip)
    for i, row in enumerate(changed["recent"]):
        row["expected"] = 0.1 * (i + 1)
    text = _soup(changed, None).select_one("#app-vip-recent").get_text(" ", strip=True)
    assert "chọn bừa kỳ vọng 5,50" in text


def _head(history, n: int):
    return tuple(frame.iloc[:n].reset_index(drop=True) for frame in history)


def _write_history(data: Path, history) -> None:
    raw, two = history
    raw.to_csv(data / "xsmb.csv", index=False)
    two.to_csv(data / "xsmb-2-digits.csv", index=False)


def _data_dir(tmp_path, history) -> Path:
    _write_history(tmp_path, history)
    draws, labels = m.draws_from_frame(history[1])
    out = tmp_path / report.OUT_DIR
    out.mkdir(parents=True)
    (out / report.VIP_FILE).write_text(json.dumps(report.vip_section(*history, cfg=SMALL)), encoding="utf-8")
    bench = {"version": report.BENCHMARK_VERSION, "draws": len(draws),
             "history_sha256": report.history_fingerprint(draws, labels)}
    (out / report.BENCHMARK_FILE).write_text(json.dumps(bench), encoding="utf-8")
    return tmp_path


def _write_vip(data: Path, history) -> None:
    path = data / report.OUT_DIR / report.VIP_FILE
    path.write_text(json.dumps(report.vip_section(*history, cfg=SMALL)), encoding="utf-8")


def _corrected(history):
    raw, two = (frame.copy() for frame in history)
    for frame in (raw, two):
        frame.loc[3, "prize7_1"] = (int(frame.loc[3, "prize7_1"]) + 1) % 100
    return raw, two


def test_the_builder_prints_measurements_that_match_the_history(tmp_path) -> None:
    got = page.load(_data_dir(tmp_path, _mock(80, seed=5)))
    assert got.vip is not None and got.bench is not None
    assert (got.vip_state, got.behind_by) == ("current", 0)


def test_the_builder_drops_a_benchmark_of_a_history_that_no_longer_exists(tmp_path) -> None:
    history = _mock(80, seed=5)
    data = _data_dir(tmp_path, history)
    fixed = _corrected(history)
    _write_history(data, fixed)
    _write_vip(data, fixed)
    got = page.load(data)
    assert got.vip_state == "current" and got.bench is None


def test_the_builder_keeps_the_frozen_benchmark_as_new_draws_arrive(tmp_path, register_at) -> None:
    history = _mock(120, seed=5)
    register_at(list(m.draws_from_frame(history[1])[1]), 80)
    data = _data_dir(tmp_path, _head(history, 80))
    _write_history(data, history)
    _write_vip(data, history)
    got = page.load(data)
    assert got.vip_state == "current" and got.bench is not None


def test_a_filter_measurement_behind_the_history_prints_no_picks(tmp_path) -> None:
    history = _mock(126, seed=5)
    data = _data_dir(tmp_path, _head(history, 120))
    _write_history(data, history)
    got = page.load(data)
    assert (got.vip_state, got.behind_by) == ("behind", 6)
    assert got.vip["pairs"]["picks"]
    soup = BeautifulSoup(page.render(got.vip, None, last_date=got.last_date,
                                     behind_by=got.behind_by), "html.parser")
    assert soup.select_one("#app-vip-picks [data-vip-behind]")["data-vip-behind"] == "6"
    assert not soup.select("#app-vip-picks .app-vip-strip li")
    assert not soup.select("#app-vip-pairs .app-vip-strip li")
    assert soup.select_one(".app-vip-verdict") is not None
    assert soup.select_one(".app-vip-pair-verdict") is not None


def test_a_filter_measurement_of_a_corrected_history_prints_nothing(tmp_path) -> None:
    history = _mock(80, seed=5)
    data = _data_dir(tmp_path, history)
    _write_history(data, _corrected(history))
    got = page.load(data)
    assert got.vip_state == "invalid" and got.vip is None and got.bench is None
    docs = tmp_path / "docs"
    docs.mkdir()
    out = page.build(data, docs)
    soup = BeautifulSoup(out.read_text(encoding="utf-8"), "html.parser")
    assert soup.select_one("[data-vip-unavailable]") is not None
    assert soup.select_one(".app-vip-verdict") is None
    assert not soup.select("#app-vip-picks")


def test_a_missing_filter_measurement_replaces_the_old_page(tmp_path) -> None:
    data = _data_dir(tmp_path, _mock(80, seed=5))
    (data / report.OUT_DIR / report.VIP_FILE).unlink()
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / page.PAGE).write_text('<p class="app-vip-verdict" data-verdict="hon">cũ</p>', encoding="utf-8")
    out = page.build(data, docs)
    soup = BeautifulSoup(out.read_text(encoding="utf-8"), "html.parser")
    assert soup.select_one("[data-vip-unavailable]") is not None
    assert soup.select_one(".app-vip-verdict") is None


@pytest.mark.parametrize("garbage", ['{"version": 5, "draws"', "[1, 2, 3]", "\x00\x01"])
def test_unreadable_measurements_replace_the_old_page(tmp_path, garbage) -> None:
    data = _data_dir(tmp_path, _mock(80, seed=5))
    for name in (report.VIP_FILE, report.BENCHMARK_FILE):
        (data / report.OUT_DIR / name).write_text(garbage, encoding="utf-8")
    got = page.load(data)
    assert (got.vip_state, got.vip, got.bench) == ("invalid", None, None)
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / page.PAGE).write_text('<p class="app-vip-verdict" data-verdict="hon">cũ</p>', encoding="utf-8")
    soup = BeautifulSoup(page.build(data, docs).read_text(encoding="utf-8"), "html.parser")
    assert soup.select_one("[data-vip-unavailable]") is not None


def test_the_filter_status_follows_the_history_prefix() -> None:
    draws, labels = _history(90)
    vip = {"version": report.MEASURE_VERSION, "draws": 80,
           "history_sha256": report.history_fingerprint(draws, labels, 80)}
    assert report.vip_status(vip, draws[:80], labels[:80]) == "current"
    assert report.vip_status(vip, draws, labels) == "behind"
    fixed = draws.copy()
    fixed[2, 0] = (fixed[2, 0] + 1) % 100
    assert report.vip_status(vip, fixed, labels) == "invalid"
    assert report.vip_status(vip, draws[:79], labels[:79]) == "invalid"
    assert report.vip_status({**vip, "version": report.MEASURE_VERSION - 1}, draws[:80], labels[:80]) == "invalid"
    written_before_the_trust_rule = {**vip, "version": 10}
    assert report.vip_status(written_before_the_trust_rule, draws[:80], labels[:80]) == "invalid"
    assert report.vip_status(None, draws, labels) == "invalid"


def _scores_for(picks: list[int], n_rows: int) -> np.ndarray:
    scores = np.zeros((n_rows, 100))
    for t, number in enumerate(picks):
        scores[t, number] = 1.0
    return scores


def test_the_any_hit_error_is_paired_on_the_same_draws() -> None:
    counts = np.zeros((6, 100))
    counts[:, 7] = [2, 2, 0, 2, 0, 2]
    counts[:, 9] = [2, 0, 0, 2, 2, 0]
    rows = range(6)
    a, b = _scores_for([7] * 6, 6), _scores_for([9] * 6, 6)
    se = report.paired_any_hit_se(a, b, counts, rows, ks=(1,))["multi"]["1"]
    diff = np.array([0, 1, 0, 0, -1, 1], dtype=float)
    assert se == pytest.approx(diff.std(ddof=1) / math.sqrt(6))
    assert report.paired_any_hit_se(a, a, counts, rows, ks=(1,))["multi"]["1"] == 0.0


def test_the_any_hit_error_uses_the_same_top_k_as_the_rates() -> None:
    from forecast import multi_hit_benchmark as bm

    draws, _ = _history(120)
    counts = m.counts_matrix(draws)
    rng = np.random.default_rng(1)
    a, b = rng.random((121, 100)), rng.random((121, 100))
    rows = range(20, 120)
    rate_a = bm.any_hit_rates(a, counts, rows, ks=(5,))["single"][5]
    picks_a = bm.top_k(a[list(rows)], 5)
    hit_a = (np.take_along_axis(counts[list(rows)], picks_a, axis=1) >= 1).any(axis=1)
    assert hit_a.mean() == pytest.approx(rate_a)
    se = report.paired_any_hit_se(a, b, counts, rows, ks=(5,))["single"]["5"]
    assert 0 < se < 1


def test_the_page_prints_the_measured_paired_error(fair_vip, bench) -> None:
    changed = copy.deepcopy(bench)
    for k in changed["any_hit"]["paired_se"]["multi"]:
        changed["any_hit"]["paired_se"]["multi"][k] = 0.01234
    text = _soup(fair_vip, changed).select_one("#app-vip-any").get_text(" ", strip=True)
    assert "là 1,2 điểm %" in text


def test_a_fair_history_reads_not_better_than_random(fair_vip, bench) -> None:
    assert fair_vip["confidence"] == "Low"
    soup = _soup(fair_vip, bench)
    assert _verdict(soup) == "khong-hon"
    headline = soup.select_one(".app-vip-verdict").get_text(strip=True)
    assert headline.startswith("Không có bằng chứng hơn chọn bừa")
    assert "không loại trừ được một lợi thế nhỏ hơn" in soup.select_one("#app-lab-conclusion").get_text()


def test_a_planted_history_reads_better_than_random(planted_vip, bench) -> None:
    assert planted_vip["confidence"] == "High"
    soup = _soup(planted_vip, bench)
    assert _verdict(soup) == "hon"
    assert "Có bằng chứng hơn chọn bừa" in soup.select_one(".app-vip-verdict").get_text()


def test_a_second_round_that_passes_turns_the_verdict(fair_vip, bench) -> None:
    passed = copy.deepcopy(bench)
    passed["candidate_passes"] = True
    assert page.verdict(fair_vip, passed)["state"] == "hon"
    assert "ĐẠT" in page.verdict_text(fair_vip, passed)[1]


def test_a_blind_protocol_cannot_conclude_not_better(fair_vip, bench) -> None:
    blind = copy.deepcopy(bench)
    blind["power"]["sensitive"] = False
    assert page.verdict(fair_vip, blind)["state"] == "chua-ket-luan"
    assert "chưa đủ căn cứ" in page.verdict_text(fair_vip, blind)[1]


def test_sensitivity_is_the_power_over_many_histories_not_one_lucky_run(fair_vip, bench) -> None:
    lucky = copy.deepcopy(bench)
    lucky["power_check"]["candidate_passes"] = True
    lucky["power"].update(passes=5, rate=0.5, sensitive=False)
    assert page.verdict(fair_vip, lucky)["state"] == "chua-ket-luan"
    unlucky = copy.deepcopy(bench)
    unlucky["power_check"]["candidate_passes"] = False
    unlucky["power"].update(passes=19, rate=0.95, sensitive=True)
    assert page.verdict(fair_vip, unlucky)["state"] == "khong-hon"


@pytest.mark.parametrize(("passing", "sensitive"), [(8, True), (7, False)])
def test_power_is_the_share_of_planted_histories_that_pass(passing, sensitive) -> None:
    seeds = tuple(range(10))
    fake = lambda job: {"candidate_passes": job[1] < passing}
    runs, power = report.power_estimate(1000, seeds=seeds, run=fake, workers=1)
    assert len(runs) == 10 and power["passes"] == passing
    assert power["rate"] == pytest.approx(passing / 10)
    assert power["required"] == report.POWER_REQUIRED == 0.8
    assert power["sensitive"] is sensitive
    assert power["ci95"][0] < power["rate"] < power["ci95"][1]


def test_the_power_check_uses_many_independent_histories() -> None:
    assert len(report.POWER_SEEDS) >= 20 and len(set(report.POWER_SEEDS)) == len(report.POWER_SEEDS)


def test_without_a_benchmark_a_negative_result_is_not_concluded(fair_vip) -> None:
    soup = _soup(fair_vip, None)
    assert _verdict(soup) == "chua-ket-luan"
    headline = soup.select_one(".app-vip-verdict").get_text(strip=True)
    assert headline.startswith("Chưa kết luận được: chưa có số đo của lượt thử thứ hai")
    assert "Chưa có số đo của lượt thử thứ hai" in soup.get_text()


@pytest.mark.parametrize("case", ["fair", "planted", "no-bench"])
def test_the_detailed_conclusion_carries_the_same_headline(case, fair_vip, planted_vip, bench) -> None:
    vip, b = {"fair": (fair_vip, bench), "planted": (planted_vip, bench), "no-bench": (fair_vip, None)}[case]
    soup = _soup(vip, b)
    top = soup.select_one(".app-vip-verdict b").get_text(strip=True)
    detail = soup.select_one("#app-lab-conclusion p b").get_text(strip=True)
    assert top == detail
    v = page.verdict(vip, b)
    assert top == page._HEADLINE[(v["state"], v["reason"])] + "."


def test_without_a_benchmark_a_measured_edge_still_reads_better(planted_vip) -> None:
    assert _verdict(_soup(planted_vip, None)) == "hon"


def test_the_release_check_measures_before_it_builds_the_page() -> None:
    lines = [ln.strip() for ln in (ROOT / "scripts" / "release" / "release_check.sh").read_text(encoding="utf-8").splitlines()]
    build = lines.index("python src/pages/build_multi_hit_page.py")
    assert lines[build - 1] == "python src/forecast/multi_hit_report.py"


def test_the_verdict_prints_the_measured_numbers(planted_vip, bench) -> None:
    text = page.verdict_text(planted_vip, bench)[1]
    bt = planted_vip["backtest"]
    assert f"{bt['hits']}/{bt['picks']}" in text.replace(".", "")
    assert page._pct(bt["rate"]) in text
    assert page._pct(bt["random_rate"]) in text
    assert page._pct(bench["candidate_test"]["rate"]) in text
    assert page.strategy_label(bench["candidate"]) in text


def test_the_confidence_rule_on_the_page_is_the_model_s_rule(fair_vip) -> None:
    text = _soup(fair_vip, None).get_text()
    for level, p in m.CONFIDENCE_P.items():
        assert f"p < {page._num(p, 2)}" in text, level


def _strip(soup: BeautifulSoup, ident: str) -> list[str]:
    return [li.select_one("b").get_text(strip=True) for li in soup.select(f"#{ident} .app-vip-strip li")]


def test_the_picks_strip_lists_the_measured_top_k(planted_vip) -> None:
    soup = _soup(planted_vip, None)
    numbers = _strip(soup, "app-vip-picks")
    assert numbers == [p["number"] for p in planted_vip["picks"]]
    assert {int(n) for n in PLANTED} <= {int(n) for n in numbers}
    probs = [[x.get_text(strip=True) for x in li.select("small")]
             for li in soup.select("#app-vip-picks .app-vip-strip li")]
    assert probs == [[page._pct(p["probability"])] for p in planted_vip["picks"]]


def test_the_report_carries_the_trust_of_the_next_forecast(planted_vip, fair_vip) -> None:
    for vip, planted in ((planted_vip, PLANTED), (fair_vip, ())):
        wf = _walk(_mock(150, seed=2026, planted=planted))
        trust, base = vip["trust"], vip["base_theory"]
        assert trust == {"value": wf.forecast.trust.value, "draws": len(wf.rows), "window": SMALL.trust_draws,
                         "minimum": SMALL.min_trust_draws, "logloss_skill": wf.forecast.trust.logloss_skill,
                         "brier_skill": wf.forecast.trust.brier_skill}
        assert trust["value"] == model_trust(trust["logloss_skill"], trust["brier_skill"])
        for pick, raw in zip(vip["picks"], wf.forecast.raw, strict=True):
            assert pick["raw_probability"] == float(raw)
            assert pick["probability"] == pytest.approx(
                trust["value"] * raw + (1 - trust["value"]) * base, abs=1e-15)
        assert vip["backtest"]["raw_predicted"] == pytest.approx(float(wf.raw.mean()))
    assert planted_vip["trust"]["value"] == 1.0


def _with_trust(vip: dict, value: float, draws: int = 365, skill: float = -0.003) -> dict:
    out = copy.deepcopy(vip)
    out["trust"].update(value=value, draws=draws, window=365, minimum=60, logloss_skill=skill, brier_skill=skill + 0.001)
    for pick in out["picks"]:
        pick["probability"] = value * pick["raw_probability"] + (1 - value) * out["base_theory"]
    return out


@pytest.mark.parametrize(("value", "draws", "skill", "said"), [
    (0.0, 40, -0.003, "Cả 5 con cùng in 2,94%, đúng mức nền khi chọn bừa một con: mới có 40 kỳ đã chấm, cần ít "
                      "nhất 60 kỳ mới đo được độ tin của mô hình."),
    (0.0, 365, -0.003, "Cả 5 con cùng in 2,94%, đúng mức nền khi chọn bừa một con. Trên 365 kỳ đã chấm gần nhất, "
                       "xác suất thô của mô hình không sát kết quả hơn mức nền, nên độ tin của nó bằng 0."),
    (0.35, 365, 0.0175, "Xác suất in cạnh mỗi con gồm 35,0% xác suất thô của mô hình, phần còn lại là mức nền 2,94%: "
                        "trên 365 kỳ đã chấm gần nhất, xác suất thô sát kết quả hơn mức nền 1,8%."),
    (0.0004, 365, 0.00002, "gồm < 0,1% xác suất thô"),
    (1.0, 365, 0.083, "Xác suất in cạnh mỗi con là xác suất thô của mô hình: trên 365 kỳ đã chấm gần nhất, nó sát "
                      "kết quả hơn mức nền 2,94% là 8,3%, đủ để tin hoàn toàn."),
])
def test_the_page_says_how_far_it_trusts_the_model(fair_vip, value, draws, skill, said) -> None:
    changed = _with_trust(fair_vip, value, draws, skill)
    lines = _soup(changed, None).select("#app-vip-picks .app-vip-trust")
    assert len(lines) == 1 and said in lines[0].get_text(" ", strip=True)


@pytest.mark.parametrize(("value", "draws"), [(0.0, 40), (0.0, 365), (0.35, 365), (1.0, 365)])
def test_each_pick_opens_the_sum_behind_its_own_rate(fair_vip, value, draws) -> None:
    changed = _with_trust(fair_vip, value, draws, 0.0175 if value else -0.003)
    changed["picks"][0]["reasons"] = ["4 cầu hai nháy đang chạy"]
    changed["picks"][1]["reasons"] = []
    soup = _soup(changed, None)
    entries = json.loads(soup.select_one("#app-vip-picks [data-app-evidence-values]").string)
    items = soup.select("#app-vip-picks .app-vip-strip li")
    assert len(items) == len(changed["picks"]) == len(entries)
    for li, pick in zip(items, changed["picks"], strict=True):
        ids = {el["data-evidence"] for el in li.select("b, small")}
        assert len(ids) == 1 and len(li.select("[data-evidence]")) == 2
        entry = entries[ids.pop()]
        trace = entry["reasoningTrace"]
        assert entry["title"].startswith(f"Số {pick['number']} ·") and trace["confidenceScore"] == value
        own, flat = {0.0: ("0", "1"), 0.35: ("0,350", "0,650"), 1.0: ("1", "0")}[value]
        assert (f"= {own} × {page._pct(pick['raw_probability'])} + {flat} × "
                f"{page._pct(changed['base_theory'])} = {page._pct(pick['probability'])}.") in trace["steps"][2]
        measured = trace["steps"][1]
        assert ("dưới mức tối thiểu 60 kỳ" in measured) is (draws < 60)
        if draws >= 60:
            assert measured.startswith(f"Độ tin = {own}, đo trên 365 kỳ")
            assert ("xác suất thô tốt hơn 1,75% theo log-loss và tốt hơn 1,85% theo Brier" if value else
                    "xác suất thô kém hơn 0,30% theo log-loss và kém hơn 0,20% theo Brier") in measured
    assert "4 cầu hai nháy đang chạy" in entries[f"vip-{changed['picks'][0]['number']}"]["reasoningTrace"]["steps"][3]
    assert len(entries[f"vip-{changed['picks'][1]['number']}"]["reasoningTrace"]["steps"]) == 3


def test_the_card_names_the_draw_it_forecasts(planted_vip) -> None:
    history = _mock(150, seed=2026, planted=PLANTED)
    last = m.draws_from_frame(history[1])[1][-1]
    assert planted_vip["source_date"] == last
    assert planted_vip["target_date"] == (pd.Timestamp(last) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    title = _soup(planted_vip, None).select_one("#app-vip-picks .ui-card-head h2").get_text(strip=True)
    assert title == f"Lô VIP ≥ 2 nháy · dự báo kỳ {page._date(planted_vip['target_date'])}"


def test_every_pick_prints_its_reasons(planted_vip) -> None:
    changed = copy.deepcopy(planted_vip)
    changed["picks"][0]["reasons"] = ["bóng của Đặc Biệt 66", "3 cầu hai nháy đang chạy"]
    changed["picks"][1]["reasons"] = []
    rows = _soup(changed, None).select("#app-vip-picks .app-vip-reasons li")
    assert [r.select_one("b").get_text(strip=True) for r in rows] == [p["number"] for p in changed["picks"]]
    assert rows[0].get_text(" ", strip=True).endswith("bóng của Đặc Biệt 66 · 3 cầu hai nháy đang chạy")
    assert "không có tín hiệu nổi bật" in rows[1].get_text()


def test_the_bridge_experience_line_prints_the_counted_rates(fair_vip) -> None:
    changed = copy.deepcopy(fair_vip)
    changed["experience"][2].update(observed=123, seen=4567, rate=123 / 4567)
    text = _soup(changed, None).select_one("#app-vip-picks .app-vip-experience").get_text(" ", strip=True)
    assert f"từ 5 cầu → {page._pct(123 / 4567)} (123/4.567 lần)" in text
    for row in changed["experience"][:2]:
        assert f"{row['label']} → {page._pct(row['rate'])}" in text
    assert text.index("từ 5 cầu") < text.index("1–4 cầu") < text.index("không có cầu")


def test_the_conclusion_sets_the_printed_rate_beside_the_real_one(planted_vip) -> None:
    changed = copy.deepcopy(planted_vip)
    changed["backtest"].update(predicted=0.0777, raw_predicted=0.0555)
    soup = _soup(changed, None)
    text = soup.select_one("#app-lab-conclusion p").get_text()
    assert "xác suất trung bình 7,77%, xác suất thô của mô hình trung bình 5,55%" in text
    cards = {t.select_one(".ui-kpi-label").get_text(strip=True): t for t in soup.select("#app-lab-conclusion .ui-kpi")}
    ours = cards["Xác suất theo luật tin · trung bình"]
    assert ours.select_one(".ui-kpi-value").get_text(strip=True) == "7,77%"
    assert "xác suất thô của mô hình: 5,55%" in ours.select_one(".ui-kpi-sub").get_text()
    assert cards["Lô VIP · hồi cứu"].select_one(".ui-kpi-value").get_text(strip=True) == page._pct(
        changed["backtest"]["rate"])


def test_every_strategy_of_the_benchmark_has_a_reader_facing_label(bench) -> None:
    names = [s["name"] for s in bench["strategies"]]
    assert len(names) >= 20
    missing = [n for n in names if n not in page.STRATEGY_LABELS]
    assert not missing, missing


def test_the_candidate_row_is_marked_and_only_that_row(bench, fair_vip) -> None:
    rows = _soup(fair_vip, bench).select("#app-vip-benchmark tbody tr")
    marked = [r.select_one("td").get_text(" ", strip=True) for r in rows if "ứng viên" in r.get_text()]
    assert marked == [f"{page.strategy_label(bench['candidate'])} ứng viên"]


def test_the_evidence_drawer_describes_the_methods_the_page_uses() -> None:
    from web import evidence_catalog

    _, sections = evidence_catalog._catalog({})[page.PAGE]
    steps = {sec["heading"]: " ".join(sec["reasoningTrace"]["steps"]) for sec in sections}
    assert "hiệu từng kỳ" in steps["Ít nhất một con về"]
    assert "2·p·(1 − p)" not in steps["Ít nhất một con về"]
    assert "cụm kỳ" in steps["Kết luận từ phép đo"] and "deff" in steps["Kết luận từ phép đo"]
    assert "C(d, 2)" in steps["Xiên 2"] and "chưa có bằng chứng" in steps["Xiên 2"]
    picks = steps["Lô VIP ≥ 2 nháy"]
    assert "kỳ sau" in picks and "kinh nghiệm cầu kèo" in picks
    assert "số cầu hai nháy và cầu LOTO đang chạy" in picks and "Kinh nghiệm cầu hai nháy =" in picks
    assert "VIP Score" not in picks and "Nhóm = số nháy" not in picks
    assert "Xác suất in ra = độ tin × xác suất thô + (1 − độ tin) × mức nền" in picks


def test_the_method_states_the_trust_rule_with_its_own_numbers(fair_vip) -> None:
    changed = _with_trust(fair_vip, 0.0)
    changed["trust"].update(window=321, minimum=45)
    text = _soup(changed, None).select_one("#app-vip-method").get_text(" ", strip=True)
    assert "Xác suất in cạnh mỗi con = độ tin × xác suất thô + (1 − độ tin) × mức nền 2,94%" in text
    assert "đo trên 321 kỳ đã chấm gần nhất" in text and "dưới 45 kỳ đã chấm thì bằng 0" in text
    assert "xác suất chuyển" not in text


def test_every_evidence_section_names_a_card_the_page_has(fair_vip, bench) -> None:
    from web import evidence_catalog

    vip = _vip_of(_pair_history(160, pair=(12, 34)))
    titles = [h.get_text(strip=True) for h in _soup(vip, bench).select(".ui-card-head h2")]
    _, sections = evidence_catalog._catalog({})[page.PAGE]
    assert len(sections) >= 7
    for sec in sections:
        assert any(title.startswith(sec["heading"]) for title in titles), sec["heading"]


def _pair_frame(n: int, pair: tuple[int, int] | None = None, rate: float = 0.4, seed: int = 11):
    frame = m.mock_history(n, seed=seed)
    if pair is not None:
        rng = np.random.default_rng(seed + 1)
        cols = [c for c in frame.columns if c != "date"]
        for t in np.flatnonzero(rng.random(n) < rate):
            a, b = rng.choice(len(cols), size=2, replace=False)
            frame.loc[t, cols[a]], frame.loc[t, cols[b]] = pair
    return frame


def _pair_history(n: int, pair: tuple[int, int], rate: float = 0.4, seed: int = 11):
    raw, two = mf.mock_raw_history(n, seed=seed)
    rng = np.random.default_rng(seed + 1)
    cols = [c for c in two.columns if c != "date"]
    for t in np.flatnonzero(rng.random(n) < rate):
        a, b = rng.choice(len(cols), size=2, replace=False)
        for col, number in ((cols[a], pair[0]), (cols[b], pair[1])):
            raw.loc[t, col] = int(raw.loc[t, col]) // 100 * 100 + number
            two.loc[t, col] = number
    return raw, two


def _pairs_of(frame, after: str = BEFORE_MOCK) -> dict:
    draws, labels = m.draws_from_frame(frame)
    return report.pairs_section(draws, labels, prospective_after=after)


def _present(frame) -> np.ndarray:
    return m.counts_matrix(m.draws_from_frame(frame)[0]) >= 1


def test_the_pair_baseline_is_two_fixed_numbers_both_coming() -> None:
    assert pairs.base_rate() == pytest.approx(law.BOTH)
    present = _present(m.mock_history(4000, seed=3))
    assert (present[:, 12] & present[:, 34]).mean() == pytest.approx(pairs.base_rate(), abs=0.012)


def test_pair_picks_read_only_earlier_draws() -> None:
    present = _present(m.mock_history(260, seed=4))
    before = pairs.walk_forward(present)
    t = 200
    changed = present.copy()
    changed[t:] = ~changed[t:]
    after = pairs.walk_forward(changed)
    upto = t - pairs.WINDOW + 1
    assert (before["picks"][:upto] == after["picks"][:upto]).all()
    assert not (before["picks"][upto:] == after["picks"][upto:]).all()


def test_pair_hits_and_the_same_draw_baseline() -> None:
    present = _present(m.mock_history(180, seed=6))
    wf = pairs.walk_forward(present)
    for j, t in enumerate(wf["rows"]):
        row = present[t]
        chosen = wf["picks"][j]
        assert wf["hits"][j] == sum(bool(row[pairs.PAIR_A[i]] and row[pairs.PAIR_B[i]]) for i in chosen)
        d = int(row.sum())
        assert wf["expected"][j] == pytest.approx(pairs.TOP_K * math.comb(d, 2) / 4950)


def test_the_pair_score_counts_draws_together_in_the_window() -> None:
    present = _present(m.mock_history(150, seed=7))
    wf = pairs.walk_forward(present)
    window = present[-pairs.WINDOW:]
    for i, together, last in zip(wf["picks"][-1], wf["together"], wf["last"], strict=True):
        a, b = pairs.PAIR_A[i], pairs.PAIR_B[i]
        both = window[:, a] & window[:, b]
        assert together == int(both.sum())
        assert last == len(present) - pairs.WINDOW + int(np.flatnonzero(both)[-1])


def test_the_measurement_prints_each_pair_s_own_window_count() -> None:
    frame = _pair_frame(300, pair=(12, 34))
    section = _pairs_of(frame)
    present, labels = _present(frame), list(frame["date"])
    window = present[-pairs.WINDOW:]
    assert section["picks"][0]["together"] > section["picks"][-1]["together"]
    for pick in section["picks"]:
        a, b = (int(x) for x in pick["pair"])
        both = window[:, a] & window[:, b]
        assert pick["together"] == int(both.sum())
        assert pick["last_date"] == labels[len(labels) - pairs.WINDOW + int(np.flatnonzero(both)[-1])]


def test_ties_go_to_the_pair_that_came_together_more_recently() -> None:
    together = np.zeros(pairs.N_PAIRS, dtype=int)
    last = np.full(pairs.N_PAIRS, -1)
    old, recent = 10, 4000
    together[[old, recent]] = 9
    last[old], last[recent] = 50, 90
    assert pairs.pick_pairs(together, last, t=100, k=2) == [recent, old]


def test_a_number_sits_in_at_most_two_pairs() -> None:
    present = _present(m.mock_history(150, seed=8))
    present[:, 5] = True
    picks = pairs.walk_forward(present)["picks"]
    for row in picks:
        used = np.bincount(np.concatenate([pairs.PAIR_A[row], pairs.PAIR_B[row]]), minlength=100)
        assert used.max() <= pairs.MAX_PER_NUMBER
    assert (np.bincount(np.concatenate([pairs.PAIR_A[picks[-1]], pairs.PAIR_B[picks[-1]]]),
                        minlength=100)[5] == pairs.MAX_PER_NUMBER)


def test_the_pair_rule_finds_a_planted_pair_and_the_page_says_so() -> None:
    section = _pairs_of(_pair_frame(400, pair=(12, 34)))
    assert section["picks"][0]["pair"] == ["12", "34"]
    assert section["backtest"]["lift"] > 2 and section["backtest"]["p_value"] < 1e-6
    assert section["prospective"]["p_anytime"] < 0.01 and section["confidence"] == "High"
    assert page.pair_verdict(section) == "hon"
    text = BeautifulSoup(page.pairs_card(section), "html.parser").get_text(" ", strip=True)
    assert "Có bằng chứng hơn chọn bừa" in text


def test_a_fair_history_has_no_pair_evidence_and_never_reads_not_better() -> None:
    section = _pairs_of(_pair_frame(400))
    assert section["confidence"] == "Low" and page.pair_verdict(section) == "chua-co-bang-chung"
    soup = BeautifulSoup(page.pairs_card(section), "html.parser")
    assert soup.select_one(".app-vip-pair-verdict").get_text(strip=True) == "Chưa có bằng chứng hơn chọn bừa."
    assert "không hơn" not in soup.get_text().lower()


def test_a_retrospective_pair_edge_alone_cannot_raise_the_confidence() -> None:
    frame = _pair_frame(400, pair=(12, 34))
    section = _pairs_of(frame, after=frame["date"].iloc[-1])
    assert section["backtest"]["p_value"] < 1e-6
    assert section["prospective"]["draws"] == 0 and section["prospective"]["lift"] is None
    assert section["confidence"] == "Low"


def test_only_draws_after_the_pair_freeze_are_prospective() -> None:
    frame = _pair_frame(220)
    labels = list(frame["date"])
    section = _pairs_of(frame, after=labels[189])
    assert section["prospective"]["draws"] == 30
    wf = pairs.walk_forward(_present(frame))
    assert section["prospective"]["hits"] == int(wf["hits"][-30:].sum())


def test_the_pair_measurement_is_strict_json_even_when_short() -> None:
    assert _pairs_of(m.mock_history(pairs.WINDOW, seed=1)) is None
    section = _pairs_of(m.mock_history(pairs.WINDOW + 1, seed=1))
    assert section["backtest"]["draws"] == 1
    json.dumps(section, allow_nan=False)
    assert "Chưa đủ lịch sử" in page.pairs_card(None)


def test_the_pairs_strip_lists_the_measured_pairs() -> None:
    vip = _vip_of(_pair_history(160, pair=(12, 34)))
    soup = _soup(vip, None)
    assert _strip(soup, "app-vip-pairs") == [" · ".join(p["pair"]) for p in vip["pairs"]["picks"]]
    window = vip["pairs"]["config"]["window"]
    counts = [li.select_one("small").get_text(strip=True) for li in soup.select("#app-vip-pairs .app-vip-strip li")]
    assert counts == [f"{p['together']}/{window} kỳ" for p in vip["pairs"]["picks"]]


def test_the_recent_table_shows_each_draw_s_pairs(tmp_path) -> None:
    vip = _vip_of(_pair_history(160, pair=(12, 34)))
    rows = _soup(vip, None).select("#app-vip-recent tbody tr")
    by_date = {r["date"]: r for r in vip["pairs"]["recent"]}
    assert len(rows) == len(vip["recent"])
    for tr, r in zip(rows, vip["recent"], strict=True):
        cells = tr.select("td")
        shown = by_date[r["date"]]
        assert [c.get_text(strip=True) for c in cells[3].select(".ui-badge")] == [
            " · ".join(x["pair"]) for x in shown["picks"]]
        assert [int(c["data-hit"]) for c in cells[3].select(".ui-badge")] == [int(x["hit"]) for x in shown["picks"]]
        assert cells[4].get_text(strip=True) == str(shown["hits"])


def test_the_published_page_agrees_with_the_published_measurement() -> None:
    vip = json.loads((DATA / "vip.json").read_text(encoding="utf-8"))
    bench = json.loads((DATA / "benchmark.json").read_text(encoding="utf-8"))
    soup = BeautifulSoup((ROOT / "docs" / page.PAGE).read_text(encoding="utf-8"), "html.parser")
    assert _verdict(soup) == page.verdict(vip, bench)["state"]
    assert _strip(soup, "app-vip-picks") == [p["number"] for p in vip["picks"]]
    assert _strip(soup, "app-vip-pairs") == [" · ".join(p["pair"]) for p in vip["pairs"]["picks"]]
    assert soup.select_one(".app-vip-pair-verdict")["data-verdict"] == page.pair_verdict(vip["pairs"])
    assert soup.select_one(".app-vip-trust").get_text(strip=True) == BeautifulSoup(
        page.trust_line(vip), "html.parser").get_text(strip=True)


def test_the_published_rates_follow_the_trust_rule() -> None:
    vip = json.loads((DATA / "vip.json").read_text(encoding="utf-8"))
    trust, base = vip["trust"], vip["base_theory"]
    default = mf.ForecastConfig()
    assert (trust["window"], trust["minimum"]) == (default.trust_draws, default.min_trust_draws) == (365, 60)
    assert trust["draws"] == min(trust["window"], vip["backtest"]["draws"]) == 365
    assert trust["value"] == model_trust(trust["logloss_skill"], trust["brier_skill"])
    assert len(vip["picks"]) == 5
    for pick in vip["picks"]:
        assert pick["probability"] == pytest.approx(
            trust["value"] * pick["raw_probability"] + (1 - trust["value"]) * base, abs=1e-12)
