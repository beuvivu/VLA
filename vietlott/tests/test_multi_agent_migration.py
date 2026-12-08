from copy import deepcopy
import json

import numpy as np
import pytest

from tests.test_vlm_forecast_pipeline import mega_series
from vlm.forecast.distribution import Law
from vlm.forecast.pipeline import MLConfig, MLForecaster
from vlm.forecast.service import _event, refresh_snapshot


def _config(*, multi_agent=False):
    return MLConfig(bootstrap=8, backends=(), search_nodes=1, multi_agent=multi_agent)


def _old_issue(tmp_path):
    series = mega_series(2)
    series.dates[-1] = '2026-01-04'
    model = MLForecaster('mega645', _config())
    model.update(series.head(1))
    assert model.issue('2026-01-04T18:00:00+07:00', '2026-01-04T17:00:00+07:00')
    model.save(tmp_path / 'ml' / 'mega645.json.gz')
    event = _event(tmp_path, {'event': 'issue', 'product': 'mega645', 'target_id': 2,
                            'history_sha256': model.prefix_hash, 'pending': deepcopy(model.pending)})
    return series, model, event


def test_upgrade_scores_previously_issued_law_before_retraining(tmp_path):
    series, model, event = _old_issue(tmp_path)
    ledger = tmp_path / 'ml-ledger.jsonl'
    original = ledger.read_bytes()
    frozen = event['pending']['laws']['main']
    law = Law(model.components['main'].spec, np.array(frozen['values']), np.array(frozen['mixture']))
    row = series.obs['main']['X'][1]
    expected = law.log_likelihood(row) - law.null_log_likelihood(row)

    upgraded, _, _ = refresh_snapshot('mega645', series, tmp_path,
                                     config=_config(multi_agent=True), issue=False)

    events = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert ledger.read_bytes().startswith(original)
    assert len(events) == 2
    assert events[0] == event
    assert events[1]['event'] == 'score' and events[1]['target_id'] == 2
    assert events[1]['gain_nats'] == pytest.approx(expected, abs=1e-12)
    assert upgraded.config.multi_agent
    assert upgraded.components['main'].multi_agent.knowledge.total_observations == 2


def test_upgrade_keeps_unscored_first_issue_before_its_result(tmp_path):
    series, _, event = _old_issue(tmp_path)
    original = (tmp_path / 'ml-ledger.jsonl').read_bytes()

    upgraded, _, _ = refresh_snapshot('mega645', series.head(1), tmp_path,
                                     config=_config(multi_agent=True), issue=False)

    assert upgraded.config.multi_agent
    assert upgraded.pending == event['pending']
    assert upgraded.pending_valid()
    assert (tmp_path / 'ml-ledger.jsonl').read_bytes() == original


def test_upgrade_ignores_older_snapshot_before_resetting_checkpoint(tmp_path):
    series = mega_series(2)
    model = MLForecaster('mega645', _config())
    model.update(series)
    path = tmp_path / 'ml' / 'mega645.json.gz'
    model.save(path)
    original = path.read_bytes()

    restored, learned, summary = refresh_snapshot('mega645', series.head(1), tmp_path,
                                               config=_config(multi_agent=True), issue=False)

    assert learned == 0 and restored.last_id == model.last_id
    assert summary['note'] == 'stale_snapshot_ignored'
    assert path.read_bytes() == original


def test_only_products_with_the_nested_group_change_their_live_policy():
    import hashlib

    from vlm.forecast.pipeline import VERSION
    from vlm.multi_agent.meta import POLICY

    def expected(recipe, config):
        payload = {'recipe': recipe, 'config': config.model_dump(mode='json')}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

    config = _config(multi_agent=True)
    assert MLForecaster('max3d', config).policy_id() == expected(f'ml-v{VERSION}-patterns-v1', config)
    assert MLForecaster('mega645', config).policy_id() == expected(f'ml-v{VERSION}-patterns-v1-meta-v{POLICY}', config)
    assert MLForecaster('mega645', _config()).policy_id() == expected(f'ml-v{VERSION}-patterns-v1', _config())


def test_a_checkpoint_from_the_retired_meta_policy_is_refused_and_rebuilt(tmp_path):
    import gzip

    series = mega_series(12)
    model = MLForecaster('mega645', _config(multi_agent=True))
    model.update(series.head(10))
    path = tmp_path / 'ml' / 'mega645.json.gz'
    model.save(path)
    data = json.loads(gzip.decompress(path.read_bytes()))
    meta = data['components']['main']['multi_agent']['meta']
    meta.pop('policy')
    path.write_bytes(gzip.compress(json.dumps(data).encode(), mtime=0))
    with pytest.raises(ValueError):
        MLForecaster.load(path)

    rebuilt, _, _ = refresh_snapshot('mega645', series, tmp_path, config=_config(multi_agent=True), issue=False)

    assert 'checkpoint_recovered' in rebuilt.warnings
    assert rebuilt.components['main'].multi_agent.meta.count == _config().bootstrap
    assert list((tmp_path / 'ml').glob('mega645.json.gz.*.invalid'))


def test_a_pending_issue_of_the_retired_policy_is_reused_scored_and_kept_out_of_live_evidence(tmp_path, monkeypatch):
    import gzip
    from datetime import datetime

    import vlm.forecast.service as service

    series = mega_series(11)
    series.dates[-1] = '2026-01-04'
    model = MLForecaster('mega645', _config(multi_agent=True))
    model.update(series.head(10))
    assert model.issue('2026-01-04T18:00:00+07:00', '2026-01-04T17:00:00+07:00')
    path = tmp_path / 'ml' / 'mega645.json.gz'
    model.save(path)
    data = json.loads(gzip.decompress(path.read_bytes()))
    data['components']['main']['multi_agent']['meta'].pop('policy')
    path.write_bytes(gzip.compress(json.dumps(data).encode(), mtime=0))
    old = _event(tmp_path, {'event': 'issue', 'product': 'mega645', 'target_id': 11,
                            'history_sha256': model.prefix_hash,
                            'pending': {**deepcopy(model.pending), 'model_policy': 'retired-meta-policy'}})
    ledger = tmp_path / 'ml-ledger.jsonl'
    before = ledger.read_bytes()
    clock = {'now': datetime.fromisoformat('2026-01-04T17:00:00+07:00')}
    monkeypatch.setattr(service, 'now_vn', lambda: clock['now'])
    monkeypatch.setattr(service, 'record_window',
                        lambda *a: (True, 'test window', datetime.fromisoformat('2026-01-04T18:00:00+07:00')))

    rebuilt, _, summary = refresh_snapshot('mega645', series.head(10), tmp_path, config=_config(multi_agent=True))

    assert 'checkpoint_recovered' in rebuilt.warnings and summary['issued']
    assert rebuilt.policy_id() != 'retired-meta-policy'
    assert rebuilt.pending == old['pending']
    assert ledger.read_bytes() == before

    clock['now'] = datetime.fromisoformat('2026-01-05T09:00:00+07:00')
    scored, _, _ = refresh_snapshot('mega645', series, tmp_path, config=_config(multi_agent=True), issue=False)

    score = json.loads(ledger.read_text().splitlines()[-1])
    assert score['event'] == 'score' and score['target_id'] == 11
    assert score['model_policy'] == 'retired-meta-policy' and score['counts_toward_live'] is False
    assert scored.live_scored == 0 and scored.live_log_e == 0
