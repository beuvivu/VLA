from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import draw_law_helpers as law
from soi_cau import bridge_rules
from forecast import multi_hit_forecast as mf
from forecast import multi_hit_vip as m
from ml.ml_train import model_trust
from soi_cau.position_bridges import load_draws

ROOT = Path(__file__).resolve().parents[2]
PLANTED = (7, 38, 68)
SMALL = mf.ForecastConfig(warmup=40, refit=40, min_history_days=20)


@pytest.fixture(scope="module")
def planted_table() -> mf.Table:
    return mf.build_table(*mf.mock_raw_history(200, seed=2026, planted=PLANTED), SMALL)


def _digits(history):
    return load_draws(history[0])


@pytest.mark.parametrize("t", [62, 70, 79])
def test_the_bridge_features_count_what_the_bridge_pages_find(t) -> None:
    history = mf.mock_raw_history(80, seed=12)
    _, digits, values = _digits(history)
    feats = mf.bridge_features(digits, values)
    hai = bridge_rules.find("hai-nhay", digits[: t + 1], values[: t + 1], count=2)
    expected = np.zeros(100, dtype=int)
    for b in hai["bridges"]:
        expected[int(b["number"])] += 1
    assert hai["bridges"] and np.array_equal(feats["cau_hai_nhay"][t], expected)
    loto = bridge_rules.find("loto", digits[: t + 1], values[: t + 1], count=3)
    expected = np.zeros(100, dtype=int)
    for b in loto["bridges"]:
        n = int(b["number"])
        expected[n] += 1
        if n % 10 != n // 10:
            expected[10 * (n % 10) + n // 10] += 1
    assert loto["bridges"] and np.array_equal(feats["cau_loto"][t], expected)
    assert feats["cau_hai_nhay_dai"][t].max() == max(b["streak"] for b in hai["bridges"])


def test_every_row_reads_only_draws_already_drawn() -> None:
    history = mf.mock_raw_history(90, seed=4)
    raw, two = (frame.copy() for frame in history)
    k = 70
    for col in ("special", "prize1", "prize7_1", "prize7_2"):
        raw.loc[k, col] = (int(raw.loc[k, col]) + 37) % (10 ** len(str(int(raw[col].max()))))
        two.loc[k, col] = int(raw.loc[k, col]) % 100
    a, b = mf.build_table(*history, SMALL), mf.build_table(raw, two, SMALL)
    row = int(np.flatnonzero(a.anchors == k)[0])
    assert np.array_equal(a.X[:row], b.X[:row])
    assert not np.array_equal(a.X[row], b.X[row])
    assert np.array_equal(a.y[: row - 1], b.y[: row - 1], equal_nan=True)


def test_the_label_is_the_next_draw_coming_twice(planted_table) -> None:
    t = planted_table
    for a in (0, 10, len(t.anchors) - 2):
        assert np.array_equal(t.y[a], (t.counts[t.anchors[a] + 1] >= 2).astype(float))
    assert np.isnan(t.y[-1]).all() and t.anchors[-1] == len(t.counts) - 1
    assert t.target_date == (pd.Timestamp(t.dates[-1]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def test_the_forecast_skips_registered_non_draw_days() -> None:
    tet = frozenset({"2026-02-16", "2026-02-17", "2026-02-18", "2026-02-19"})
    assert mf.next_draw_date("2026-02-15", tet) == "2026-02-20"
    assert mf.next_draw_date("2026-02-14", tet) == "2026-02-15"
    history = mf.mock_raw_history(80, seed=4)
    last = history[1]["date"].iloc[-1]
    closed = frozenset({(pd.Timestamp(last) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")})
    table = mf.build_table(*history, SMALL, closed=closed)
    assert table.target_date == (pd.Timestamp(last) + pd.Timedelta(days=2)).strftime("%Y-%m-%d")


def test_each_block_is_scored_by_a_model_that_never_saw_it(planted_table, monkeypatch) -> None:
    seen = []
    real_fit = mf.fit

    def spy(X, y):
        seen.append(len(X))
        return real_fit(X, y)

    monkeypatch.setattr(mf, "fit", spy)
    wf = mf.walk_forward(planted_table, SMALL)
    assert seen == [b["start"] for b in wf.blocks] == list(range(SMALL.warmup, len(planted_table.anchors),
                                                                 SMALL.refit))
    assert (wf.rows >= SMALL.warmup).all() and wf.rows[-1] == len(planted_table.anchors) - 2
    for j, r in enumerate(wf.rows):
        assert wf.hits[j] == int(planted_table.y[r, wf.picks[j]].sum())


@pytest.mark.parametrize("n", [130, 141])
def test_the_published_picks_are_the_ones_scored_when_the_draw_arrives(n) -> None:
    raw, two = mf.mock_raw_history(n + 1, seed=21, planted=PLANTED)
    today = mf.walk_forward(mf.build_table(raw.iloc[:n], two.iloc[:n], SMALL), SMALL)
    tomorrow_table = mf.build_table(raw, two, SMALL)
    tomorrow = mf.walk_forward(tomorrow_table, SMALL)
    row = int(np.flatnonzero(tomorrow.rows == len(tomorrow_table.anchors) - 2)[0])
    assert list(tomorrow.picks[row]) == list(today.forecast.picks)
    assert np.allclose(tomorrow.printed[row], today.forecast.printed)


def test_the_forecast_row_uses_the_real_next_draw_date() -> None:
    from ml import cau_keo_ml as ck

    raw, two = mf.mock_raw_history(80, seed=4)
    last = pd.Timestamp(two["date"].iloc[-1])
    closed = frozenset((last + pd.Timedelta(days=d)).strftime("%Y-%m-%d") for d in (1, 2, 3))
    table = mf.build_table(raw, two, SMALL, closed=closed)
    target = (last + pd.Timedelta(days=4)).strftime("%Y-%m-%d")
    assert table.target_date == target
    ck_cfg = ck.CauKeoConfig(min_history_days=SMALL.min_history_days, window_days=10**7)
    frame, _ = ck.build_cau_keo_feature_frame("loto", include_target=False, config=ck_cfg, raw=raw, two=two,
                                              next_date=target)
    assert frame["predict_for_date"].iloc[0] == target
    assert int(frame["weekday_next"].iloc[0]) == pd.Timestamp(target).weekday()
    j = mf.FEATURES.index("same_weekday_freq_364")
    assert np.array_equal(table.X[-1, :, j], frame["same_weekday_freq_364"].to_numpy(dtype=float))
    naive, _ = ck.build_cau_keo_feature_frame("loto", include_target=False, config=ck_cfg, raw=raw, two=two)
    assert not np.array_equal(naive["same_weekday_freq_364"].to_numpy(), frame["same_weekday_freq_364"].to_numpy())
    with pytest.raises(ValueError, match="next_date"):
        ck.build_cau_keo_feature_frame("loto", include_target=True, config=ck_cfg, raw=raw, two=two,
                                       next_date=target)


def test_the_raw_rate_is_calibrated_only_on_earlier_blocks(planted_table, monkeypatch) -> None:
    sizes = []
    real = mf.Calibrator

    class Spy(real):
        def __init__(self, scores, hits):
            sizes.append(scores.size)
            super().__init__(scores, hits)

    monkeypatch.setattr(mf, "Calibrator", Spy)
    wf = mf.walk_forward(planted_table, SMALL)
    k = SMALL.top_k
    blocks = [b["start"] for b in wf.blocks]
    assert sizes == [k * (s - blocks[0]) for s in blocks]
    first = wf.rows < blocks[1]
    assert np.allclose(wf.raw[first], 1 / (1 + np.exp(-wf.scores[first])))


def _plain_trust(raw: np.ndarray, hit: np.ndarray, j: int, cfg: mf.ForecastConfig) -> float:
    seen = range(max(0, j - cfg.trust_draws), j)
    if len(seen) < cfg.min_trust_draws:
        return 0.0
    base = law.TWICE
    own_log = own_sq = flat_log = flat_sq = 0.0
    for t in seen:
        for p, y in zip(raw[t], hit[t], strict=True):
            own_log -= math.log(p if y else 1 - p)
            flat_log -= math.log(base if y else 1 - base)
            own_sq += (p - y) ** 2
            flat_sq += (base - y) ** 2
    return min(1.0, max(0.0, 20 * min(1 - own_log / flat_log, 1 - own_sq / flat_sq)))


@pytest.mark.parametrize("planted", [(), PLANTED])
@pytest.mark.parametrize("window", [(35, 20), (365, 60)])
def test_the_printed_rate_leans_on_the_model_only_as_far_as_past_draws_earned(planted, window) -> None:
    cfg = replace(SMALL, trust_draws=window[0], min_trust_draws=window[1])
    table = mf.build_table(*mf.mock_raw_history(170, seed=2026, planted=planted), cfg)
    wf = mf.walk_forward(table, cfg)
    hit = np.array([table.y[r, picks] for r, picks in zip(wf.rows, wf.picks, strict=True)])
    expected = np.array([_plain_trust(wf.raw, hit, j, cfg) for j in range(len(wf.rows) + 1)])
    assert np.allclose(wf.trust, expected[:-1], rtol=0, atol=1e-9)
    assert wf.forecast.trust.value == pytest.approx(expected[-1], abs=1e-9)
    assert wf.forecast.trust.draws == min(len(wf.rows), window[0])
    assert (wf.trust[: window[1]] == 0).all() and (wf.trust == 0).any()
    base = m.base_rate()
    assert np.allclose(wf.printed, wf.trust[:, None] * wf.raw + (1 - wf.trust[:, None]) * base, rtol=0, atol=1e-15)
    assert (wf.printed[wf.trust == 0] == base).all() and (wf.raw[wf.trust == 0] != base).any()
    if planted:
        assert wf.trust.max() == 1.0 and wf.forecast.trust.value == 1.0
        assert np.array_equal(wf.forecast.printed, wf.forecast.raw)


def test_a_model_without_skill_prints_exactly_the_base_and_keeps_its_order() -> None:
    table = mf.build_table(*mf.mock_raw_history(260, seed=7), SMALL)
    wf = mf.walk_forward(table, SMALL)
    assert wf.forecast.trust.draws >= SMALL.min_trust_draws and wf.forecast.trust.value == 0.0
    assert min(wf.forecast.trust.logloss_skill, wf.forecast.trust.brier_skill) <= 0
    assert (wf.forecast.printed == m.base_rate()).all()
    assert len(set(wf.forecast.raw)) > 1
    scores = wf.forecast.model.score(table.X[-1:])[0]
    assert list(wf.forecast.picks) == list(mf.rank(scores, int(table.anchors[-1]) + 1)[: SMALL.top_k])


def test_trust_needs_both_scores_to_beat_the_base() -> None:
    cfg = replace(SMALL, trust_draws=100, min_trust_draws=10)
    base = m.base_rate()
    hits = np.zeros((100, 5))
    hits[:15, 0] = 1
    honest = np.full((100, 5), base)
    honest[:, 0] = 0.15
    split = honest.copy()
    split[0, 0] = 1e-12
    for raw in (honest, split):
        own = (-np.mean(hits * np.log(raw) + (1 - hits) * np.log(1 - raw)), np.mean((raw - hits) ** 2))
        flat = (-np.mean(hits * np.log(base) + (1 - hits) * np.log(1 - base)), np.mean((base - hits) ** 2))
        trust = mf.measure_trust(raw, hits, cfg)
        assert (trust.logloss_skill, trust.brier_skill) == pytest.approx(
            (1 - own[0] / flat[0], 1 - own[1] / flat[1]))
        assert trust.value == model_trust(trust.logloss_skill, trust.brier_skill)
    assert mf.measure_trust(honest, hits, cfg).value == 1.0
    mixed = mf.measure_trust(split, hits, cfg)
    assert mixed.brier_skill > 0 > mixed.logloss_skill and mixed.value == 0.0
    assert mf.measure_trust(honest[:9], hits[:9], cfg) == mf.Trust(0.0, 9)
    with pytest.raises(ValueError, match="min_trust_draws"):
        replace(SMALL, trust_draws=30, min_trust_draws=31)


def test_a_planted_signal_is_found_and_the_printed_rate_matches_the_real_one(planted_table) -> None:
    wf = mf.walk_forward(planted_table, SMALL)
    realised = wf.hits.sum() / wf.picks.size
    assert realised > 0.15
    late = wf.rows >= wf.blocks[2]["start"]
    n, rate = wf.picks[late].size, wf.hits[late].sum() / wf.picks[late].size
    assert abs(wf.printed[late].mean() - rate) <= 3 * np.sqrt(rate * (1 - rate) / n)
    assert set(PLANTED) <= set(wf.picks[-1]) | set(wf.picks[-2]) | set(wf.picks[-3])


def test_inner_validation_chooses_regularisation_by_held_out_loss() -> None:
    rng = np.random.default_rng(3)
    X = rng.normal(size=(60, 100, 3))
    y = (X[..., 0] > 1.6).astype(float)
    strong = mf.fit(X, y)
    assert strong.C == max(mf.C_GRID) and strong.inner_gain > 0.05
    blind = y.copy()
    blind[48:] = 0
    fallback = mf.fit(X, blind)
    assert (fallback.C, fallback.inner_gain) == (mf.C_GRID[0], 0.0)
    with pytest.raises(ValueError, match="một lớp"):
        mf.fit(X, np.zeros((60, 100)))


def test_every_feature_has_a_reader_facing_reason(planted_table) -> None:
    counted = mf.follow_reasons(planted_table, 12)
    assert set(counted) == {name for name in mf.FEATURES if name.startswith("cond_")}
    for name in set(mf.FEATURES) - set(counted):
        for value in (0.0, 1.0, 3.0):
            text = mf.reason(name, value, 12, 34)
            assert text is None or isinstance(text, str)
    for name in counted:
        with pytest.raises(KeyError):
            mf.reason(name, 0.25, 12, 34)
    assert mf.reason("is_bong_prev_special", 1, 89, 34) == "bóng của Đặc Biệt 34"
    assert mf.reason("cau_hai_nhay", 0, 12, 34) is None
    assert mf.reason("cau_hai_nhay", 4, 12, 34) == "4 cầu hai nháy đang chạy"
    assert mf.reason("ti_le_nhieu_nhay", 0.0312, 12, 34) == "về ≥ 2 nháy 3,1% số kỳ (mức chung 2,9%)"
    assert mf.reason("trend_7_vs_30", 1.25, 12, 34) == "đà 7 kỳ so với 30 kỳ +1,2"


@pytest.mark.parametrize("name", [n for n in mf.FEATURES if not n.startswith("cond_")])
def test_no_reason_reads_like_a_forecast(name) -> None:
    assert "xác suất" not in (mf.reason(name, 0.251, 12, 34) or mf.reason(name, 3.0, 12, 34) or "")


def test_the_quoted_follow_up_rates_are_plain_counts_beside_their_base(planted_table) -> None:
    special, counts, last = planted_table.special % 3, planted_table.counts.copy(), len(planted_table.counts) - 1
    newcomer = int(np.flatnonzero(counts[last])[0])
    counts[:last, newcomer] = 0
    table = replace(planted_table, special=special, counts=counts)
    hit = counts > 0
    same = [t for t in range(last) if special[t] == special[last]]
    latest = [a for a in range(100) if hit[last, a] and a != newcomer]
    for number in (0, 45, 99):
        rates = []
        for a in latest:
            seen = [t for t in range(last) if hit[t, a]]
            rates.append(sum(hit[t + 1, number] for t in seen) / len(seen))
        assert mf.follow_reasons(table, number) == {
            "cond_de_rate": f"về {sum(hit[t + 1, number] for t in same)}/{len(same)} lần sau Đặc Biệt "
                            f"{special[last]:02d} (mức chung 23,8%)",
            "cond_loto_mean_rate": f"từng về trung bình {100 * np.mean(rates):.1f}% số lần sau các lô của kỳ mới nhất "
                                   "(mức chung 23,8%)".replace(".", ","),
            "cond_loto_max_rate": f"từng về {100 * max(rates):.1f}% số lần sau lô có lợi nhất của kỳ mới nhất "
                                  "(mức chung 23,8%)".replace(".", ","),
        }


def test_a_follow_up_that_never_happened_is_not_quoted(planted_table) -> None:
    special = np.where(np.arange(len(planted_table.special)) == len(planted_table.special) - 1, 1, 2)
    assert mf.follow_reasons(replace(planted_table, special=special), 7)["cond_de_rate"] is None


def test_reasons_are_the_largest_positive_contributions(planted_table) -> None:
    model = mf.fit(planted_table.X[:-1], planted_table.y[:-1])
    number, x = PLANTED[0], planted_table.X[-1, PLANTED[0]]
    contrib, special = model.contributions(x), int(planted_table.special[-1])
    counted = mf.follow_reasons(planted_table, number)
    order = [mf.FEATURES[j] for j in np.argsort(-contrib, kind="stable") if contrib[j] > 0]
    texts = [t for t in (counted[n] if n in counted else mf.reason(n, x[mf.FEATURES.index(n)], number, special)
                         for n in order) if t]
    assert mf.reasons(model, planted_table, number, limit=len(mf.FEATURES)) == texts
    assert mf.reasons(model, planted_table, number) == texts[:2] and len(texts) > 2
    assert (contrib <= 0).any() and any(counted[n] in texts for n in counted)


def test_the_bridge_experience_counts_every_labelled_anchor(planted_table) -> None:
    rows = mf.bridge_experience(planted_table)
    assert sum(r["seen"] for r in rows) == (len(planted_table.anchors) - 1) * 100
    assert sum(r["observed"] for r in rows) == int(np.nansum(planted_table.y))
    assert [r["label"] for r in rows] == [label for *_, label in mf.BRIDGE_BUCKETS]


def test_the_published_forecast_is_for_the_draw_after_the_latest() -> None:
    vip = json.loads((ROOT / "data" / "forecast" / "multi_hit" / "vip.json").read_text(encoding="utf-8"))
    frame = pd.read_csv(ROOT / "data" / "xsmb-2-digits.csv", dtype=str)
    draws, labels = m.draws_from_frame(frame)
    counts = m.counts_matrix(draws)
    assert vip["rule"] == mf.RULE and labels[vip["draws"] - 1] == vip["source_date"]
    assert vip["target_date"] == mf.next_draw_date(vip["source_date"])
    assert len(vip["picks"]) == vip["config"]["top_k"]
    assert all(p["reasons"] for p in vip["picks"])
    assert vip["recent"]
    for row in vip["recent"]:
        t = labels.index(row["date"])
        assert [p["hits"] for p in row["picks"]] == [int(counts[t, int(p["number"])]) for p in row["picks"]]
