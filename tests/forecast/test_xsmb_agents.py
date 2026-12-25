from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from forecast import online_learning as online
from core.time_policy import VIETNAM_TZ
from core.xsmb_domain import FIELD_WIDTHS, baseline_rate


def history(n=80, seed=17):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        row = {key: int(rng.integers(10**width)) for key, width in FIELD_WIDTHS}
        row['date'] = (date(2025, 1, 1) + timedelta(days=i)).isoformat()
        rows.append(row)
    return pd.DataFrame(rows)


def clock(frame):
    return datetime.combine(date.fromisoformat(frame.iloc[-1]['date']) + timedelta(days=1),
                            datetime.min.time(), VIETNAM_TZ)


def test_registered_agents_reuse_online_settlement_without_rewriting_legacy():
    frame = history(15)
    state = online.new_state('de', profile='agents')
    p = np.full(100, .01)
    experts = {name: p.copy() for name in ('statistical', 'probabilistic', 'pattern')}
    target = clock(frame).date().isoformat()
    state, record = online.advance(state, frame, p, target, now=clock(frame),
                                   expert_predictions=experts)
    assert set(record['experts']) == {'incumbent', 'constant', *experts}
    assert state['learning']['n_settled'] == 0
    same, frozen = online.advance(state, frame, p, target, now=clock(frame),
                                  expert_predictions={k: p[::-1] for k in experts})
    assert same == state and frozen == record
    extended = history(16)
    state, _ = online.advance(state, extended, p, clock(extended).date().isoformat(),
                              now=clock(extended), expert_predictions=experts)
    assert state['learning']['n_settled'] == 1
    assert state['records'][0]['settlement']['scores']['pattern']['logloss'] > 0
    legacy = online.new_state('de')
    assert legacy['recipe'] == online.RECIPE
    assert len(legacy['learning']['slow_loss']) == len(online.EXPERTS)


@pytest.mark.parametrize('mode', ['de', 'loto'])
def test_agents_preserve_probability_domains_and_do_not_read_target(mode):
    from forecast.xsmb_agents import AlgorithmEnsemble, KnowledgeBaseManager
    frame = history(85)
    target = frame.iloc[-1]['date']
    kb = KnowledgeBaseManager(frame, target_date=target)
    altered = frame.copy()
    altered.loc[84, 'special'] = 99999
    other = KnowledgeBaseManager(altered, target_date=target)
    incumbent = np.full(100, baseline_rate(mode))
    one = AlgorithmEnsemble(kb).predict(mode, incumbent)
    two = AlgorithmEnsemble(other).predict(mode, incumbent)
    assert set(one.probabilities) == {'statistical', 'probabilistic', 'pattern'}
    for name, p in one.probabilities.items():
        assert np.allclose(p, two.probabilities[name])
        assert p.shape == (100,) and np.isfinite(p).all()
        assert np.all((p >= 0) & (p <= 1))
        assert p.sum() == pytest.approx(1) if mode == 'de' else p.sum() <= 27
    retrieved = kb.retrieve('loto')
    assert all(item['date'] < kb.frame.iloc[-30]['date'] for item in retrieved)


def test_memory_rejects_unexplained_gap_and_conflicting_dates():
    from forecast.xsmb_agents import KnowledgeBaseManager
    frame = history()
    with pytest.raises(ValueError, match='Thiếu|gap'):
        KnowledgeBaseManager(frame.drop(index=10))
    bad = pd.concat([frame, frame.iloc[[5]].assign(special=99)])
    with pytest.raises(ValueError, match='xung đột|duplicate'):
        KnowledgeBaseManager(bad)


def test_engine_is_idempotent_preserves_public_vector_and_explains_mixture(tmp_path):
    from forecast.xsmb_agents import PredictiveEngine
    frame = history(40)
    frame.to_csv(tmp_path / 'xsmb.csv', index=False)
    pred = tmp_path / 'forecast' / 'predict'
    pred.mkdir(parents=True)
    target = clock(frame).date().isoformat()
    snapshots = {}
    for mode in ('de', 'loto'):
        p = np.full(100, baseline_rate(mode))
        path = pred / f'predict_next_{mode}_all_{target}.csv'
        pd.DataFrame({'number': np.arange(100), 'prob': p}).to_csv(path, index=False)
        snapshots[path] = path.read_bytes()
    engine = PredictiveEngine()
    report = engine.run(tmp_path, now=clock(frame))
    written = (tmp_path / "forecast" / "agents" / "report.json").read_bytes()
    again = engine.run(tmp_path, now=clock(frame))
    assert report == again
    assert (tmp_path / "forecast" / "agents" / "report.json").read_bytes() == written
    assert engine.run(tmp_path, now=clock(frame).replace(hour=19)) == report
    for path, content in snapshots.items():
        assert path.read_bytes() == content
    for mode, item in report['modes'].items():
        assert item['n_settled'] == 0
        assert len(item['items']) == 100
        for row in item['items']:
            assert row['candidate_probability'] == pytest.approx(
                baseline_rate(mode) + sum(x['delta'] for x in row['contributions']))
            assert row['hit_probability_percent'] == pytest.approx(100 * row['published_probability'])
            assert row['calibration_band'] is None
            assert row['reasoning_path'] and row['risk_factors']
    path = tmp_path / 'forecast' / 'online' / 'agents_de.json'
    path.write_text('{}')
    with pytest.raises(ValueError, match='Checksum|corrupt|đọc'):
        engine.run(tmp_path, now=clock(frame))


def test_profile_never_claims_shadow_vector_was_published(monkeypatch):
    frame = history(15)
    p = np.full(100, .01)
    candidate = p.copy()
    candidate[7] += .5
    candidate /= candidate.sum()
    monkeypatch.setattr(online, 'promotion_gate', lambda _: {'active': True, 'reason': 'test'})
    state, record = online.advance(online.new_state('de', profile='agents'), frame, p,
                                   clock(frame).date().isoformat(), now=clock(frame),
                                   expert_predictions={name: candidate for name in
                                                       ('statistical', 'probabilistic', 'pattern')})
    assert record['gate']['active'] is False
    assert record['gate']['experimental_pass'] is True
    np.testing.assert_array_equal(record['published'], p)
    assert state['records'][0]['published'] == p.tolist()


def test_mlp_is_fitted_on_chronological_prefix_and_target_mutation_cannot_change_it():
    from forecast.xsmb_agents import AlgorithmEnsemble, KnowledgeBaseManager
    frame = history(100)
    target = frame.iloc[-1]['date']
    kb = KnowledgeBaseManager(frame, target_date=target)
    one = AlgorithmEnsemble(kb).pattern('de')
    changed = frame.copy()
    changed.loc[99, 'special'] = 99999
    two = AlgorithmEnsemble(KnowledgeBaseManager(changed, target_date=target)).pattern('de')
    assert one[2]['status'] == 'fitted'
    assert one[2]['hidden_layers'] == [24, 12]
    assert one[2]['validation_draws'] == 30
    assert one[2]['training_until'] < target
    np.testing.assert_array_equal(one[:2], two[:2])


def test_tuning_uses_settled_forecasts_only_and_rewards_lower_proper_loss():
    p = np.full(100, .01)
    strong = p / 2
    strong[7] += .5
    y = np.zeros(100)
    y[7] = 1
    experts = {name: (strong if name == 'pattern' else p) for name in online.AGENT_EXPERTS}
    record = {'experts': experts,
              'settlement': {'status': 'scored', 'labels': y.tolist(), 'scores': {
                  name: online.proper_losses('de', pred, y) for name, pred in experts.items()}}}
    weights, tuned = online.tune_agent_weights([record] * 35, 'de')
    assert tuned['replay_draws'] == 35
    assert tuned['eta'] in (1, 4, 8) and tuned['discount'] in (.9, .97)
    assert weights[-1] > weights[0]
    after, _ = online.tune_agent_weights([record] * 35 + [{'settlement': None}], 'de')
    np.testing.assert_array_equal(weights, after)


def test_tuning_keeps_long_memory_beyond_the_selection_window():
    p = np.full(100, .01)
    strong = p / 2
    strong[7] += .5
    y = np.zeros(100)
    y[8] = 1

    def record(pattern):
        experts = {name: (pattern if name == 'pattern' else p) for name in online.AGENT_EXPERTS}
        return {'experts': experts, 'settlement': {'status': 'scored', 'labels': y.tolist(),
                'scores': {name: online.proper_losses('de', pred, y) for name, pred in experts.items()}}}

    weights, _ = online.tune_agent_weights([record(strong)] * 5 + [record(p)] * 180, 'de')
    assert weights[-1] < weights[0]


def test_pipeline_runs_agents_after_both_online_forecasts_even_without_docs(monkeypatch):
    import sys
    import pipeline
    calls = []
    monkeypatch.setattr(pipeline, '_run', lambda argv, **options: calls.append((argv, options)))
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', '--skip-sync', '--skip-docs', '--strict'])
    pipeline.main()
    agents = [(i, options) for i, (cmd, options) in enumerate(calls)
              if 'src/forecast/xsmb_agents/run_xsmb_agents.py' in cmd]
    assert len(agents) == 1
    at, options = agents[0]
    assert options['allow_fail'] is False
    assert all(i < at for i, (cmd, _) in enumerate(calls) if 'src/forecast/online_learning.py' in cmd)
    for producer in ('src/evaluation/confidence_matrix.py', 'src/forecast/multi_hit_report.py', 'src/forecast/knowledge_base.py'):
        produced = [i for i, (cmd, _) in enumerate(calls) if producer in cmd]
        assert len(produced) == 1 and produced[0] < at


def test_public_agents_card_distinguishes_candidates_and_rejects_old_date():
    from pages.build_confidence_page import agents_card
    mode = {'n_settled': 0, 'weights': dict.fromkeys(online.AGENT_EXPERTS, .2),
            'tuning': {'eta': 4, 'discount': .97}, 'confidence_matrix': {},
            'candidate_top5': [{'number': '<07>', 'published_probability': .01,
                                'candidate_probability': .013, 'reasoning_path': ['Chỉ dùng kỳ trước'],
                                'risk_factors': ['Chưa đủ kỳ'], 'calibration_band': None}],
            'agent_policy': 3, 'first_target': '2026-10-17', 'retired_definitions': [],
            'diagnostics': {name: {'status': 'insufficient_history', 'trust': 0.0}
                            for name in ('statistical', 'probabilistic', 'pattern')},
            'knowledge': {'similar_contexts': []}}
    payload = {'target_date': '2026-10-17', 'modes': {'de': mode, 'loto': mode}}
    text = agents_card(payload, target_date='2026-10-17')
    assert 'ứng viên' in text.lower() and 'công bố' in text.lower()
    assert '1,30%' in text and '&lt;07&gt;' in text
    assert '<07>' not in text and 'Chưa đủ kỳ' in text
    from bs4 import BeautifulSoup
    page = BeautifulSoup(text, 'html.parser')
    table = page.find('table')
    assert len(table.find_all('th')) == 3
    assert 'Chỉ dùng kỳ trước' not in table.get_text()
    assert page.select_one('.app-agent-trust td:nth-child(2)').get_text() == '0,0%'
    assert page.select_one('.app-agent-retired') is None
    assert page.select_one('[data-agent-ledger]').get_text() == 'Bản 3, chấm từ kỳ 17/10/2026.'
    old = agents_card(payload, target_date='2026-10-18')
    assert '1,30%' not in old and 'chờ' in old.lower()


def test_engine_checks_real_clock_after_lock_and_training_before_freezing(tmp_path, monkeypatch):
    from forecast.xsmb_agents import engine as engine_module
    from forecast.xsmb_agents import PredictiveEngine
    frame = history(40)
    frame.to_csv(tmp_path / 'xsmb.csv', index=False)
    pred = tmp_path / 'forecast' / 'predict'
    pred.mkdir(parents=True)
    target = clock(frame).date().isoformat()
    for mode in ('de', 'loto'):
        pd.DataFrame({'number': np.arange(100), 'prob': np.full(100, baseline_rate(mode))}).to_csv(
            pred / f'predict_next_{mode}_all_{target}.csv', index=False)
    moments = iter([clock(frame).replace(hour=17, minute=59),
                    clock(frame).replace(hour=18, minute=1)])
    monkeypatch.setattr(engine_module, 'now_vietnam', lambda: next(moments))
    with pytest.raises(ValueError, match='cutoff|18:00|quá giờ'):
        PredictiveEngine().run(tmp_path)
    assert not (tmp_path / 'forecast' / 'online' / 'agents_de.json').exists()


@pytest.mark.parametrize('slow_phase', ['serialization', 'fsync'])
def test_engine_rechecks_cutoff_after_serializing_a_new_journal(tmp_path, monkeypatch, slow_phase):
    from core import atomic_io
    from forecast.xsmb_agents import engine as engine_module
    from forecast.xsmb_agents import PredictiveEngine
    frame = history(40)
    frame.to_csv(tmp_path / 'xsmb.csv', index=False)
    pred = tmp_path / 'forecast' / 'predict'
    pred.mkdir(parents=True)
    target = clock(frame).date().isoformat()
    for mode in ('de', 'loto'):
        pd.DataFrame({'number': np.arange(100), 'prob': np.full(100, baseline_rate(mode))}).to_csv(
            pred / f'predict_next_{mode}_all_{target}.csv', index=False)
    moment = [clock(frame).replace(hour=17, minute=59)]
    monkeypatch.setattr(engine_module, 'now_vietnam', lambda: moment[0])
    real_json = online._json_bytes

    def delayed_json(value):
        result = real_json(value)
        if slow_phase == 'serialization' and isinstance(value, dict) and '_checksum' in value:
            moment[0] = clock(frame).replace(hour=18, minute=1)
        return result

    monkeypatch.setattr(online, '_json_bytes', delayed_json)
    real_fsync = atomic_io.os.fsync

    def delayed_fsync(fd):
        real_fsync(fd)
        if slow_phase == 'fsync':
            moment[0] = clock(frame).replace(hour=18, minute=1)

    monkeypatch.setattr(atomic_io.os, 'fsync', delayed_fsync)
    with pytest.raises(ValueError, match='cutoff|18:00|quá giờ'):
        PredictiveEngine().run(tmp_path)
    assert not (tmp_path / 'forecast' / 'online' / 'agents_de.json').exists()
    assert list((tmp_path / 'forecast' / 'online').glob('.agents_de.json.*')) == []


@pytest.mark.parametrize('mode', ['de', 'loto'])
def test_explanation_decodes_calibration_history_once_and_preserves_intervals(mode, monkeypatch):
    import base64
    import copy
    import hashlib
    import zlib
    from forecast.xsmb_agents.engine import MetaLearner, PredictiveEngine
    frame = history(40)
    p = np.linspace(1, 2, 100)
    p = p / p.sum() if mode == 'de' else p / 7
    predictions = {name: p for name in ('statistical', 'probabilistic', 'pattern')}
    state, record = online.advance(online.new_state(mode, profile='agents'), frame, p,
                                   clock(frame).date().isoformat(), now=clock(frame),
                                   expert_predictions=predictions)
    from forecast.xsmb_agents.algorithms import AGENT_POLICY
    record['agent_policy'], record['agent_picks'] = AGENT_POLICY, []
    record['agent_diagnostics'] = {name: {'status': 'insufficient_history', 'trust': 0.0} for name in predictions}
    record['knowledge_snapshot'] = {}
    settled = []
    for index in range(68):
        item = copy.deepcopy(record)
        if index < 20:
            item['experts']['incumbent'] = np.full(100, baseline_rate(mode)).tolist()
        labels = np.zeros(100)
        labels[index % 100] = 1
        if mode == 'loto':
            labels[(np.arange(23) + index) % 100] = 1
        item['settlement'] = {'status': 'scored', 'labels': labels.tolist(),
                              'scores': online._scores(mode, item, labels)}
        settled.append(item)
    raw = online._json_bytes(settled + [{'settlement': None}, {'settlement': {'status': 'non_draw'}}])
    state['archive'] = [{'count': 70, 'sha256': hashlib.sha256(raw).hexdigest(),
                         'zlib_base64': base64.b64encode(zlib.compress(raw)).decode()}]
    state['records'] = [record]
    learner = MetaLearner.__new__(MetaLearner)
    learner.mode, learner.state = mode, state
    expected = []
    width = .01 if mode == 'de' else .05
    for probability in p:
        residuals = []
        for item in settled:
            historical_p = np.asarray(item['experts']['incumbent'])
            selected = np.floor(historical_p / width) == np.floor(probability / width)
            if selected.any():
                residuals.append(float((np.asarray(item['settlement']['labels'])[selected]
                                        - historical_p[selected]).mean()))
        if len(residuals) < 60:
            expected.append(None)
            continue
        stats = online._gain_stats(residuals)
        center, radius = probability + stats['mean'], 1.96 * stats['se']
        expected.append({'lower': max(0.0, center - radius), 'upper': min(1.0, center + radius),
                         'draws': len(residuals), 'method': 'Xấp xỉ 95% theo nhóm, SE khối 7 kỳ',
                         'per_number_guarantee': False})
    real_decompress = zlib.decompress
    calls = []

    def counted_decompress(*args, **kwargs):
        calls.append(None)
        return real_decompress(*args, **kwargs)

    monkeypatch.setattr(zlib, 'decompress', counted_decompress)
    report = PredictiveEngine.explain(learner, record)
    assert [item['calibration_band'] for item in report['items']] == expected
    assert len(calls) <= 2, 'Chỉ giải mã một lần cho confidence_matrix và một lần cho toàn bộ bands'
    learner.state = {**state, 'archive': [], 'records': settled[:59]}
    assert learner.calibration_bands([float(p[0])]) == [None]


def test_backtest_is_prefix_only_diagnostic_and_does_not_fabricate_live_observations():
    from forecast.xsmb_agents.engine import walk_forward
    frame = history(40)
    original = frame.copy(deep=True)
    result = walk_forward(frame, last=4)
    assert result['evidence_type'] == 'retrospective_diagnostic'
    assert result['prospective_draws'] == 0
    for mode in ('de', 'loto'):
        scores = result['modes'][mode]
        assert scores['draws'] == 4
        assert scores['agents']['constant']['logloss'] > 0
        assert set(scores['agents']) == {*online.AGENT_EXPERTS, 'mixture'}
    pd.testing.assert_frame_equal(frame, original)


def _planted_loto_history(n=100):
    frame = history(n)
    frame[FIELD_WIDTHS[-1][0]] = 7
    return frame


@pytest.mark.parametrize('mode', ['de', 'loto'])
def test_pattern_without_validation_skill_publishes_exactly_the_base_rate(mode):
    from forecast.xsmb_agents import AlgorithmEnsemble, KnowledgeBaseManager
    from forecast.xsmb_agents.algorithms import AGENT_POLICY, feasible
    p, _, info = AlgorithmEnsemble(KnowledgeBaseManager(history(100))).pattern(mode)
    assert info['status'] == 'fitted' and info['policy'] == AGENT_POLICY == 4
    assert min(info['validation_skill'].values()) <= 0
    assert info['trust'] == 0.0
    np.testing.assert_array_equal(p, feasible(mode, np.full(100, baseline_rate(mode))))


def test_pattern_trust_is_the_repository_rule_applied_to_validation_skill(monkeypatch):
    from forecast.xsmb_agents import algorithms as algorithms
    from ml.ml_train import model_trust
    from forecast.xsmb_agents import AlgorithmEnsemble, KnowledgeBaseManager
    frame = _planted_loto_history()
    p, raw, info = AlgorithmEnsemble(KnowledgeBaseManager(frame)).pattern('loto')
    skill = info['validation_skill']
    for name in ('logloss', 'brier'):
        reference = info[f'baseline_validation_{name}']
        assert skill[name] == pytest.approx((reference - info[f'validation_{name}']) / reference)
    assert min(skill.values()) > 0
    assert 0 < info['trust'] == pytest.approx(model_trust(skill['logloss'], skill['brier']))
    assert p[7] > baseline_rate('loto')
    monkeypatch.setattr(algorithms, 'model_trust', lambda *_: 1.0)
    whole, again, _ = AlgorithmEnsemble(KnowledgeBaseManager(frame)).pattern('loto')
    np.testing.assert_array_equal(raw, again)
    np.testing.assert_allclose(whole, raw, rtol=0, atol=1e-12)
    base = np.full(100, baseline_rate('loto'))
    expected = algorithms.feasible('loto', info['trust'] * raw + (1 - info['trust']) * base)
    np.testing.assert_allclose(p, expected, rtol=0, atol=1e-12)


def _plain_agents(mode, y, dates):
    from core.calendar_alignment import consecutive_next_pairs
    from forecast.xsmb_agents.algorithms import feasible
    base = np.full(100, baseline_rate(mode))
    prior = np.mean([online._posterior(mode, y[-w:].sum(axis=0), min(w, len(y)), base) for w in (10, 30, 180)], axis=0)
    next_day = np.diff(np.array(dates, dtype='datetime64[D]')).astype(int) == 1
    ngram = prior
    if len(y) >= 3 and next_day[-1]:
        same = (y[:-2] == y[-2]) & (y[1:-1] == y[-1]) & (next_day[:-1] & next_day[1:])[:, None]
        ngram = online._posterior(mode, (y[2:] * same).sum(axis=0), same.sum(axis=0), prior)
    waited, last = np.zeros_like(y), np.full(100, -1)
    for t in range(len(y)):
        waited[t] = t - last - 1
        last[y[t] > 0] = t
    groups = np.digitize(waited, [0, 1, 2, 4, 8, 16, 32]) == np.digitize(len(y) - last - 1, [0, 1, 2, 4, 8, 16, 32])
    hazard = online._posterior(mode, (groups * y).sum(axis=0), groups.sum(axis=0), prior)
    frequency = feasible(mode, .6 * prior + .2 * ngram + .2 * hazard)
    before, after = consecutive_next_pairs(dates)
    if not len(before):
        return frequency, frequency
    x, target = y[before], y[after]
    linked = (x.T @ target + 100 * frequency) / (x.sum(axis=0)[:, None] + 100)
    same = x == y[-1]
    markov = online._posterior(mode, (same * target).sum(axis=0), same.sum(axis=0), frequency)
    return frequency, feasible(mode, .5 * markov + .5 * linked[y[-1] > 0].mean(axis=0))


@pytest.mark.parametrize('mode', ['de', 'loto'])
def test_the_walk_repeats_the_plain_definition_on_every_prefix(mode):
    from forecast.xsmb_agents.algorithms import walk
    frame = history(230, seed=4)
    y = online._outcomes(mode, frame)
    dates = [day if i < 120 else (date.fromisoformat(day) + timedelta(days=4)).isoformat()
             for i, day in enumerate(frame['date'])]
    path = walk(mode, y, dates, 1)
    assert path.statistical.shape == path.probabilistic.shape == (230, 100) and path.transitions == 228
    for t in (1, 2, 3, 4, 40, 119, 120, 121, 122, 181, 229, 230):
        frequency, transition = _plain_agents(mode, y[:t], dates[:t])
        np.testing.assert_allclose(path.statistical[t - 1], frequency, rtol=0, atol=1e-13)
        np.testing.assert_allclose(path.probabilistic[t - 1], transition, rtol=0, atol=1e-13)
    late = walk(mode, y, dates, 200)
    np.testing.assert_array_equal(late.statistical, path.statistical[199:])
    np.testing.assert_array_equal(late.probabilistic, path.probabilistic[199:])
    follows = np.diff(np.array(dates, dtype='datetime64[D]')).astype(int) == 1
    for edge in path.edges:
        a, b = int(edge['from']), int(edge['to'])
        pairs = y[:-1][follows], y[1:][follows]
        assert y[-1, a] and edge['support'] == int(pairs[0][:, a].sum())
        together = (pairs[0][:, a] * pairs[1][:, b]).sum()
        assert edge['probability'] == pytest.approx((together + 100 * path.statistical[-1, b]) / (edge['support'] + 100))
    gains = [edge['probability'] - path.statistical[-1, int(edge['to'])] for edge in path.edges]
    assert len(gains) == 5 and gains == sorted(gains, reverse=True) and gains[0] > 0


def _history_with_a_hot_number(n, share=.35):
    frame = history(n, seed=5)
    hot = np.random.default_rng(6).random(n) < share
    frame.loc[hot, 'special'] = 37
    return frame


def test_a_real_signal_earns_the_trust_the_repository_rule_gives_it():
    from forecast.xsmb_agents import AlgorithmEnsemble, KnowledgeBaseManager
    from forecast.xsmb_agents.algorithms import feasible, walk
    from ml.ml_train import model_trust
    frame = _history_with_a_hot_number(600)
    y, base = online._outcomes('de', frame), np.full(100, .01)
    path = walk('de', y, frame['date'], 235)
    agents = AlgorithmEnsemble(KnowledgeBaseManager(frame)).frequency_and_transition('de')
    for (p, own, info), raw in zip(agents, (path.statistical, path.probabilistic), strict=True):
        np.testing.assert_array_equal(own, raw[-1])
        judged = list(zip(raw[:-1], y[235:], strict=True))
        losses = {name: (np.mean([online.proper_losses('de', q, row)[name] for q, row in judged]),
                         np.mean([online.proper_losses('de', base, row)[name] for _, row in judged]))
                  for name in ('logloss', 'brier')}
        skill = {name: 1 - loss / flat for name, (loss, flat) in losses.items()}
        assert info['status'] == 'fitted' and info['validation_draws'] == 365
        assert info['validation_skill'] == pytest.approx(skill)
        assert 0 < info['trust'] == pytest.approx(model_trust(skill['logloss'], skill['brier']))
        expected = feasible('de', info['trust'] * raw[-1] + (1 - info['trust']) * base)
        np.testing.assert_allclose(p, expected, rtol=0, atol=1e-12)
        assert int(p.argmax()) == 37 and .01 < p[37] < raw[-1][37]


@pytest.mark.parametrize('mode', ['de', 'loto'])
def test_agents_without_skill_publish_exactly_the_base_rate(mode):
    from forecast.xsmb_agents import AlgorithmEnsemble, KnowledgeBaseManager
    from forecast.xsmb_agents.algorithms import AGENT_POLICY, feasible, walk
    frame = history(420, seed=3)
    flat = feasible(mode, np.full(100, baseline_rate(mode)))
    raw = walk(mode, online._outcomes(mode, frame), frame['date'], 420)
    agents = AlgorithmEnsemble(KnowledgeBaseManager(frame)).frequency_and_transition(mode)
    for (p, own, info), expected in zip(agents, (raw.statistical[-1], raw.probabilistic[-1]), strict=True):
        np.testing.assert_array_equal(own, expected)
        assert info['status'] == 'fitted' and info['policy'] == AGENT_POLICY and info['validation_draws'] == 240
        assert min(info['validation_skill'].values()) <= 0 and info['trust'] == 0.0
        assert own.max() > 1.1 * flat.max() if mode == 'de' else own.max() > 1.01 * flat.max()
        np.testing.assert_array_equal(p, flat)


def test_agents_wait_for_enough_validated_draws_before_any_trust():
    from forecast.xsmb_agents import AlgorithmEnsemble, KnowledgeBaseManager
    from forecast.xsmb_agents.algorithms import feasible
    flat = feasible('de', np.full(100, .01))
    for n, status, validated in ((100, 'insufficient_history', 0), (239, 'insufficient_history', 59), (240, 'fitted', 60)):
        agents = AlgorithmEnsemble(KnowledgeBaseManager(_history_with_a_hot_number(n))).frequency_and_transition('de')
        for p, _, info in agents:
            assert (info['status'], info['validation_draws']) == (status, validated)
            assert (info['trust'] > 0) == (status == 'fitted') == (not np.array_equal(p, flat))


def _scored(mode, probabilities, raw):
    from forecast.xsmb_agents.algorithms import LAYERS, EnsembleResult
    weights = {'incumbent': .3, 'constant': .1, 'statistical': .1, 'probabilistic': .2, 'pattern': .3}
    result = EnsembleResult(dict(zip(LAYERS, probabilities, strict=True)), dict(zip(LAYERS, raw, strict=True)), {})
    return result.picks(mode, weights)


def test_untrusted_agents_are_ranked_by_their_own_raw_scores():
    flat, up = np.full(100, .01), np.arange(100) / 4950
    lone = np.full(100, .01)
    lone[7] += .008
    picks = _scored('de', (flat, flat, flat), (up, flat, lone))
    assert [pick['number'] for pick in picks] == [7, 99, 98, 97, 96]
    assert picks[0]['raw'] == {'statistical': up[7], 'probabilistic': .01, 'pattern': lone[7]}


def test_a_trusted_agent_leads_whatever_the_raw_scores_of_the_others_say():
    flat, up = np.full(100, .01), np.arange(100) / 4950
    trusted = np.full(100, .01)
    trusted[[3, 58]] += (2e-6, 1e-6)
    picks = _scored('de', (flat, trusted, flat), (up, up[::-1], up))
    assert [pick['number'] for pick in picks] == [3, 58, 99, 98, 97]


def test_loto_picks_hold_at_most_three_numbers_of_one_tail():
    flat, raw = np.full(100, .2377), np.full(100, .2377)
    raw[[4, 14, 24, 34, 44, 50, 61]] += (.07, .06, .05, .04, .03, .02, .01)
    assert [pick['number'] for pick in _scored('loto', (flat,) * 3, (raw,) * 3)] == [4, 14, 24, 50, 61]


def test_the_five_agent_numbers_do_not_echo_the_published_vector(tmp_path):
    from forecast.xsmb_agents import PredictiveEngine
    frame, published = history(420, seed=3), {'11', '22', '33', '44', '55'}
    _engine_inputs(tmp_path, frame)
    for mode, flat, extra in (('de', .0099, .002), ('loto', .2377, .02)):
        p = np.full(100, flat)
        p[[int(number) for number in published]] += extra
        pd.DataFrame({'number': np.arange(100), 'prob': p}).to_csv(
            tmp_path / 'forecast' / 'predict' / f'predict_next_{mode}_all_{clock(frame).date()}.csv', index=False)
    report = PredictiveEngine().run(tmp_path, now=clock(frame))
    for mode, item in report['modes'].items():
        picks = [row['number'] for row in item['candidate_top5']]
        assert {row['number'] for row in item['top5']} == published
        assert len(picks) == 5 and not set(picks) & published
        ledger = online.load_state(tmp_path / 'forecast' / 'online' / f'agents_{mode}.json', mode, profile='agents')
        assert [f"{pick['number']:02d}" for pick in ledger['records'][-1]['agent_picks']] == picks


def _engine_inputs(tmp_path, frame):
    frame.to_csv(tmp_path / 'xsmb.csv', index=False)
    pred = tmp_path / 'forecast' / 'predict'
    pred.mkdir(parents=True, exist_ok=True)
    target = clock(frame).date().isoformat()
    for mode in ('de', 'loto'):
        pd.DataFrame({'number': np.arange(100), 'prob': np.full(100, baseline_rate(mode))}).to_csv(
            pred / f'predict_next_{mode}_all_{target}.csv', index=False)


def _write_ledger_of_family(path, mode, family, frame):
    state, _ = online.advance(online.new_state(mode, profile='agents'), frame,
                              np.full(100, baseline_rate(mode)), clock(frame).date().isoformat(),
                              now=clock(frame),
                              expert_predictions={name: np.full(100, baseline_rate(mode))
                                                  for name in ('statistical', 'probabilistic', 'pattern')})
    state['recipe'] = {**state['recipe'], 'family': family}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(online._json_bytes({**state, '_checksum': online._digest(state)}))


def test_the_ledger_family_follows_the_agent_definition():
    from forecast.xsmb_agents.algorithms import AGENT_POLICY
    assert online.AGENT_RECIPE['family'] == f'xsmb_three_agents_v{AGENT_POLICY}'
    assert f'xsmb_three_agents_v{AGENT_POLICY - 1}' in online.RETIRED_AGENT_FAMILIES
    assert online.new_state('de', profile='agents')['recipe'] == online.AGENT_RECIPE


@pytest.mark.parametrize('family', online.RETIRED_AGENT_FAMILIES)
def test_a_retired_ledger_is_archived_byte_for_byte_and_the_new_one_starts_empty(tmp_path, family):
    import json
    from forecast.xsmb_agents import PredictiveEngine
    from forecast.xsmb_agents.algorithms import AGENT_POLICY
    previous, frame = history(40), history(41)
    online_dir = tmp_path / 'forecast' / 'online'
    for mode in ('de', 'loto'):
        _write_ledger_of_family(online_dir / f'agents_{mode}.json', mode, family, previous)
    before = {mode: (online_dir / f'agents_{mode}.json').read_bytes() for mode in ('de', 'loto')}
    _engine_inputs(tmp_path, frame)
    report = PredictiveEngine().run(tmp_path, now=clock(frame))
    for mode in ('de', 'loto'):
        assert (online_dir / f'agents_{mode}.{family}.json').read_bytes() == before[mode]
        state = json.loads((online_dir / f'agents_{mode}.json').read_text(encoding='utf-8'))
        assert state['recipe'] == online.AGENT_RECIPE
        assert [r['target_date'] for r in state['records']] == [clock(frame).date().isoformat()]
        assert state['records'][0]['agent_policy'] == AGENT_POLICY
        assert state['learning']['n_settled'] == 0
        assert report['modes'][mode]['agent_policy'] == AGENT_POLICY
        assert report['modes'][mode]['n_settled'] == 0


@pytest.mark.parametrize('case', ['unregistered_family', 'archive_exists'])
def test_ledgers_are_refused_before_anything_is_written(tmp_path, case):
    from forecast.xsmb_agents import PredictiveEngine
    previous, frame = history(40), history(41)
    online_dir = tmp_path / 'forecast' / 'online'
    _write_ledger_of_family(online_dir / 'agents_de.json', 'de', 'xsmb_three_agents_v1', previous)
    family = 'xsmb_three_agents_v99' if case == 'unregistered_family' else 'xsmb_three_agents_v1'
    _write_ledger_of_family(online_dir / 'agents_loto.json', 'loto', family, previous)
    if case == 'archive_exists':
        (online_dir / 'agents_loto.xsmb_three_agents_v1.json').write_text('cũ', encoding='utf-8')
    before = {path.name: path.read_bytes() for path in online_dir.iterdir()}
    _engine_inputs(tmp_path, frame)
    with pytest.raises(ValueError, match='không được đăng ký|bản cất'):
        PredictiveEngine().run(tmp_path, now=clock(frame))
    assert {path.name: path.read_bytes() for path in online_dir.iterdir()} == before
    assert not (tmp_path / 'forecast' / 'agents' / 'report.json').exists()


def test_a_ledger_of_the_running_family_must_hold_only_running_definition_records(tmp_path):
    from forecast.xsmb_agents.engine import MetaLearner
    frame = history(40)
    state, _ = online.advance(online.new_state('de', profile='agents'), frame, np.full(100, .01),
                              clock(frame).date().isoformat(), now=clock(frame),
                              expert_predictions={name: np.full(100, .01)
                                                  for name in ('statistical', 'probabilistic', 'pattern')})
    online.save_state(tmp_path / 'agents_de.json', state)
    with pytest.raises(ValueError, match='không khớp họ sổ'):
        MetaLearner('de', tmp_path / 'agents_de.json')


@pytest.mark.parametrize('mode', ['de', 'loto'])
@pytest.mark.parametrize('family', ['xsmb_three_agents_v1', 'xsmb_three_agents_v2'])
def test_an_archived_ledger_counts_only_while_its_seal_holds(tmp_path, family, mode):
    import json
    from forecast.xsmb_agents.engine import retired_definitions
    name = f'agents_{mode}.{family}.json'
    shipped = (Path(__file__).resolve().parents[2] / 'data' / 'forecast' / 'online' / name).read_bytes()
    (tmp_path / name).write_bytes(shipped)
    row, = retired_definitions(tmp_path, mode)
    document = json.loads(shipped)
    scored = [record for record in document['records'] if online._is_scored(record)]
    assert row['family'] == family and row['draws'] >= len(scored) > 0
    scored[0]['settlement']['scores']['statistical']['logloss'] -= 1
    (tmp_path / name).write_text(json.dumps(document), encoding='utf-8')
    with pytest.raises(ValueError, match='toàn vẹn'):
        retired_definitions(tmp_path, mode)


def test_the_report_keeps_the_record_of_retired_definitions(tmp_path):
    from forecast.xsmb_agents import PredictiveEngine
    from forecast.xsmb_agents.engine import retired_definitions
    online_dir, whole, forecasts = tmp_path / 'forecast' / 'online', history(43), {}
    assert retired_definitions(online_dir, 'de') == []
    for mode, seed in (('de', 1), ('loto', 2)):
        state = online.new_state(mode, profile='agents')
        weights = np.random.default_rng(seed).random((3, 100)) + 1
        forecasts[mode] = weights / weights.sum(axis=1, keepdims=True) * (1 if mode == 'de' else 23)
        for n in (40, 41, 42):
            frame = whole.iloc[:n]
            state, _ = online.advance(state, frame, np.full(100, baseline_rate(mode)), clock(frame).date().isoformat(),
                                      now=clock(frame), expert_predictions=dict(zip(
                                          ('statistical', 'probabilistic', 'pattern'), forecasts[mode], strict=True)))
        state['recipe'] = {**state['recipe'], 'family': 'xsmb_three_agents_v2'}
        path = online_dir / f'agents_{mode}.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(online._json_bytes({**state, '_checksum': online._digest(state)}))
    frame = whole.iloc[:42]
    _engine_inputs(tmp_path, frame)
    report = PredictiveEngine().run(tmp_path, now=clock(frame))
    for mode in ('de', 'loto'):
        row, = report['modes'][mode]['retired_definitions']
        settled = whole.iloc[40:42]
        assert (row['family'], row['draws'], row['first'], row['last']) == (
            'xsmb_three_agents_v2', 2, *settled['date'])
        assert report['modes'][mode]['first_target'] == clock(frame).date().isoformat()
        labels = online._outcomes(mode, settled)
        for name, p in zip(('statistical', 'probabilistic', 'pattern', 'constant'),
                           (*forecasts[mode], np.full(100, baseline_rate(mode))), strict=True):
            assert row['logloss'][name] == pytest.approx(
                np.mean([online.proper_losses(mode, p, y)['logloss'] for y in labels]))


def test_the_explanation_says_which_agent_is_not_trusted_and_why():
    from forecast.xsmb_agents.algorithms import AGENT_POLICY, LABELS
    from forecast.xsmb_agents.engine import MetaLearner, PredictiveEngine
    frame, flat = history(40), np.full(100, .01)
    learner = MetaLearner.__new__(MetaLearner)
    learner.mode = 'de'
    learner.state, record = online.advance(
        online.new_state('de', profile='agents'), frame, flat, clock(frame).date().isoformat(), now=clock(frame),
        expert_predictions={name: flat for name in ('statistical', 'probabilistic', 'pattern')})
    picks = [{'number': 79, 'raw': {'statistical': .017, 'probabilistic': .02158, 'pattern': .01}}]
    record.update(agent_policy=AGENT_POLICY, agent_picks=picks, knowledge_snapshot={}, agent_diagnostics={
        'statistical': {'status': 'fitted', 'trust': 0.0, 'validation_draws': 365},
        'probabilistic': {'status': 'fitted', 'trust': .0312, 'validation_draws': 365},
        'pattern': {'status': 'insufficient_history', 'trust': 0.0}})
    explained = PredictiveEngine.explain(learner, record)
    assert [row['number'] for row in explained['candidate_top5']] == ['79']
    assert (f"Điểm thô trước khi xét độ tin: {LABELS['statistical']} 1,70%; {LABELS['probabilistic']} 2,16%; "
            f"{LABELS['pattern']} 1,00%.") in explained['candidate_top5'][0]['reasoning_path']
    item = explained['items'][0]
    assert not any('Điểm thô' in step for step in item['reasoning_path'])
    assert (f"Độ tin theo kỹ năng thẩm định so với mức nền: {LABELS['statistical']} 0,0%; {LABELS['probabilistic']} 3,1%; "
            f"{LABELS['pattern']} 0,0%.") in item['reasoning_path']
    named = [risk for risk in item['risk_factors'] if 'độ tin bằng 0' in risk]
    assert named == [f"{LABELS['statistical']}: chưa hơn mức nền trên 365 kỳ thẩm định nên độ tin bằng 0, "
                     'tác tử này phát đúng mức nền.',
                     f"{LABELS['pattern']}: chưa đủ kỳ để thẩm định nên độ tin bằng 0, tác tử này phát đúng mức nền."]


def test_agents_card_prints_every_trust_and_the_record_of_older_definitions():
    from bs4 import BeautifulSoup
    from pages.build_confidence_page import agents_card
    diagnostics = {
        'pattern': {'status': 'insufficient_history', 'trust': 0.0},
        'probabilistic': {'status': 'fitted', 'validation_draws': 365, 'trust': .025,
                          'validation_skill': {'logloss': .002, 'brier': .00125}},
        'statistical': {'status': 'fitted', 'validation_draws': 365, 'trust': 0.0,
                        'validation_skill': {'logloss': -.00103, 'brier': -.00015}}}
    past = {'family': 'xsmb_three_agents_v2', 'draws': 66, 'first': '2026-10-20', 'last': '2026-12-24',
            'logloss': {'incumbent': 4.60567, 'constant': 4.60517, 'statistical': 4.61239, 'probabilistic': 4.63837,
                        'pattern': 4.60521}}
    mode = {'n_settled': 0, 'agent_policy': 3, 'weights': dict.fromkeys(online.AGENT_EXPERTS, .2),
            'tuning': {'eta': 4, 'discount': .97}, 'confidence_matrix': {}, 'candidate_top5': [],
            'diagnostics': diagnostics, 'first_target': '2026-12-25', 'knowledge': {'similar_contexts': []},
            'retired_definitions': [{**past, 'family': 'xsmb_three_agents_v1', 'draws': 3}, past]}
    page = BeautifulSoup(agents_card({'target_date': '2026-12-25', 'modes': {'de': mode, 'loto': mode}},
                                     target_date='2026-12-25'), 'html.parser')

    def rows(selector):
        return [[cell.get_text() for cell in row.find_all('td')] for row in page.select_one(selector).select('tbody tr')]

    assert rows('.app-agent-trust') == [
        ['Tần suất · n-gram · nhịp', '0,0%', '365', '-0,103%', '-0,015%'],
        ['Bayes · Markov · đồ thị trễ', '2,5%', '365', '0,200%', '0,125%'],
        ['Mạng chuỗi hai tầng · ngữ cảnh', '0,0%', '0', '—', '—']]
    assert rows('.app-agent-retired') == [[name, draws, '4,61239', '4,63837', '4,60521', '4,60517']
                                          for name, draws in (('Bản 1', '3'), ('Bản 2', '66'))]
    assert page.select_one('[data-agent-ledger]').get_text() == (
        'Bản 3, chấm từ kỳ 25/12/2026. Bản 2 đã chấm 66 kỳ; kết quả nằm trong phần chi tiết.')
