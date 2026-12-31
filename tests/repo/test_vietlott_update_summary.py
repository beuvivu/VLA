import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / '.github/workflows/vlm-results.yml'
SECRET = 'https://private.invalid/?token=DO_NOT_EXPOSE'


def run_summary(tmp_path):
    steps = yaml.safe_load(WORKFLOW.read_text())['jobs']['results']['steps']
    matches = [s for s in steps if s.get('id') == 'update_summary']
    assert matches, 'thiếu bước tóm tắt trạng thái cập nhật'
    step = matches[0]
    assert step['if'] == 'always()'
    summary = tmp_path / 'summary.md'
    result = subprocess.run(['bash', '-eo', 'pipefail', '-c', step['run']],
                            cwd=tmp_path, env={**os.environ, 'GITHUB_STEP_SUMMARY': str(summary)},
                            capture_output=True, text=True, timeout=10, check=False)
    assert result.returncode == 0, result.stderr
    text = summary.read_text()
    assert result.stdout == text
    assert SECRET not in result.stdout + result.stderr + text
    return text


def test_summary_reports_product_health_without_free_form_fields(tmp_path):
    data = {'worker_error': SECRET, 'products': {
        'mega645': {'last_draw_id': 1572, 'last_draw_date': '2026-10-07',
                    'freshness': {'status': 'caught_up', 'note': SECRET}, 'error': None},
        'lotto535': {'last_draw_id': SECRET, 'last_draw_date': SECRET,
                     'freshness': {'status': SECRET}, 'error': SECRET},
        SECRET: {'error': SECRET}}}
    (tmp_path / 'results-status.json').write_text(json.dumps(data))
    text = run_summary(tmp_path)
    assert '| mega645 | 1572 | 2026-10-07 | caught_up | không | — |' in text
    assert '| lotto535 | — | — | unavailable | có | khác |' in text
    assert 'Lỗi worker: có' in text


@pytest.mark.parametrize('raw', [None, '{broken ' + SECRET, '[]', '{"products": []}'])
def test_summary_reports_unavailable_for_missing_or_malformed_status(tmp_path, raw):
    if raw is not None:
        (tmp_path / 'results-status.json').write_text(raw)
    assert 'Trạng thái cập nhật: unavailable' in run_summary(tmp_path)


def test_summary_falls_back_to_checkpoint_when_update_output_is_invalid(tmp_path):
    (tmp_path / 'results-status.json').write_text('{broken')
    checkpoint = tmp_path / 'data/results/status.json'
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_text(json.dumps({'products': {'keno': {
        'last_draw_id': 245, 'last_draw_date': '2026-10-09',
        'freshness': {'status': 'behind_schedule'}, 'error': SECRET}}}))
    text = run_summary(tmp_path)
    assert 'Nguồn tóm tắt: checkpoint' in text
    assert '| keno | 245 | 2026-10-09 | behind_schedule | có |' in text


def test_summary_names_the_kind_of_error_from_a_fixed_list_never_the_message(tmp_path):
    data = {'products': {
        'keno': {'last_draw_id': 301336, 'last_draw_date': '2026-11-01', 'freshness': {'status': 'date_only'},
                 'error': f'{SECRET}; historical verified draw gaps remain: [[1, 2]]'},
        'bingo18': {'last_draw_id': 193999, 'last_draw_date': '2026-11-01', 'freshness': {'status': 'date_only'},
                    'error': f'mirror: unverified fast-game mirror: x; new source rows remain unverified ({SECRET})'}}}
    (tmp_path / 'results-status.json').write_text(json.dumps(data))
    text = run_summary(tmp_path)
    assert '| keno | 301336 | 2026-11-01 | date_only | có | khoảng hở lịch sử |' in text
    assert '| bingo18 | 193999 | 2026-11-01 | date_only | có | kỳ chưa xác minh, bản sao chưa đủ tin |' in text


def test_summary_names_the_kind_of_error_the_updater_actually_records(tmp_path, monkeypatch):
    import asyncio
    from datetime import datetime
    monkeypatch.syspath_prepend(WORKFLOW.parents[2] / 'vietlott/src')
    from vlm.updates.runner import UpdateRunner

    async def update(product):
        return {'last_draw_id': 306803, 'last_draw_date': '2026-12-16', 'draws_on_last_date': 119, 'inserted': 0,
                'source': 'mirror', 'error': 'missing verified draw ranges: [[306804, 306809]]'}

    runner = UpdateRunner(tmp_path / 'data/results/status.json', update, products=('keno',),
                          clock=lambda: datetime.fromisoformat('2026-12-17T20:00:00+07:00'))
    (tmp_path / 'results-status.json').write_text(json.dumps(asyncio.run(runner.tick())))
    row = next(line for line in run_summary(tmp_path).splitlines() if line.startswith('| keno |'))
    assert row.startswith('| keno | 306803 | 2026-12-16 |')
    assert row.endswith('| có | thiếu kỳ |')


def test_summary_shows_every_freshness_status_the_engine_can_report(tmp_path):
    import ast
    import re
    engine = Path(__file__).resolve().parents[2] / 'vietlott/src/vlm/updates'
    reported = set()
    for name in ('schedule.py', 'runner.py'):
        for node in ast.walk(ast.parse((engine / name).read_text(encoding='utf-8'))):
            if isinstance(node, ast.Dict):
                pairs = zip(node.keys, node.values)
            elif isinstance(node, ast.Call):
                pairs = ((ast.Constant(k.arg), k.value) for k in node.keywords if k.arg)
            else:
                continue
            for key, value in pairs:
                if isinstance(key, ast.Constant) and key.value == 'status':
                    for leaf in ast.walk(value):
                        if isinstance(leaf, ast.Constant) and isinstance(leaf.value, str):
                            reported.add(leaf.value)
    assert {'caught_up', 'behind_schedule', 'publication_pending', 'not_advancing'} <= reported
    reported -= {'running'}
    products = ('mega645', 'power655', 'lotto535', 'max3d', 'max3dpro', 'keno', 'bingo18')
    rows = sorted(reported)
    data = {'products': {product: {'last_draw_id': 1, 'last_draw_date': '2026-10-07',
                                   'freshness': {'status': rows[i % len(rows)]}, 'error': None}
                         for i, product in enumerate(products)}}
    for start in range(0, len(rows), len(products)):
        for i, product in enumerate(products):
            data['products'][product]['freshness']['status'] = rows[(start + i) % len(rows)]
        (tmp_path / 'results-status.json').write_text(json.dumps(data))
        text = run_summary(tmp_path)
        for i, product in enumerate(products):
            status = rows[(start + i) % len(rows)]
            assert re.search(rf'\| {product} \| 1 \| 2026-10-07 \| {status} \|', text), status


def test_summary_names_a_mirror_that_lost_the_draw_order(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(WORKFLOW.parents[2] / 'vietlott/src')
    from vietlott_engine.core.products import ProductCode
    from vietlott_engine.crawler import product_store
    from vietlott_engine.crawler.product_store import ProductStore, ProductSyncPipeline

    rows = [{'id': did, 'date': '2026-12-25', 'result': [1 + did % 4, 5, 6]}
            for did in range(1, product_store.MIRROR_ORDER_WINDOW + 1)]
    pipe = ProductSyncPipeline(None, ProductStore(tmp_path / 'data'), vietlott_base_url='https://o.test',
                               mirror_base_url='https://m.test', canonical_base_url='https://c.test')
    try:
        pipe._vet_fast_mirror(ProductCode.BINGO18, rows, [])
    except product_store.SourceError as exc:
        message = f'mirror: {exc}'
    else:
        raise AssertionError('a mirror that sorts every draw was accepted')
    data = {'products': {'bingo18': {'last_draw_id': 202546, 'last_draw_date': '2026-12-24',
                                     'freshness': {'status': 'behind_schedule'}, 'error': message}}}
    (tmp_path / 'results-status.json').write_text(json.dumps(data))
    row = next(line for line in run_summary(tmp_path).splitlines() if line.startswith('| bingo18 |'))
    assert row.endswith('| có | bản sao mất thứ tự quay |')


def test_summary_names_a_live_archive_without_a_track_record(tmp_path):
    message = ('nhanaz_live: unverified live archive: no source has a clean track record against verified draws; '
               f'{SECRET}')
    data = {'products': {'keno': {'last_draw_id': 307871, 'last_draw_date': '2026-12-25',
                                  'freshness': {'status': 'behind_schedule'}, 'error': message}}}
    (tmp_path / 'results-status.json').write_text(json.dumps(data))
    row = next(line for line in run_summary(tmp_path).splitlines() if line.startswith('| keno |'))
    assert row.endswith('| có | nguồn trực tiếp chưa đủ tin |')


def test_summary_names_an_archive_that_cannot_vouch_for_the_draw_order(tmp_path):
    message = ('mirror: fast-game mirror lost the draw order: not imported; '
               f'mirror_ordered: unverified draw order: no archive source has a clean record of the draw order; {SECRET}')
    data = {'products': {'bingo18': {'last_draw_id': 203529, 'last_draw_date': '2026-12-30',
                                     'freshness': {'status': 'behind_schedule'}, 'error': message}}}
    (tmp_path / 'results-status.json').write_text(json.dumps(data))
    row = next(line for line in run_summary(tmp_path).splitlines() if line.startswith('| bingo18 |'))
    assert row.endswith('| có | bản sao mất thứ tự quay, thứ tự quay chưa đủ tin |')


def workflow_steps():
    return yaml.safe_load(WORKFLOW.read_text(encoding='utf-8'))['jobs']['results']['steps']


@pytest.mark.parametrize('code,red', [(0, False), (3, False), (1, True), (2, True), (127, True)])
def test_the_update_step_is_red_only_when_the_code_is_broken(tmp_path, code, red):
    step = next(s for s in workflow_steps() if s.get('id') == 'update')
    assert not step.get('continue-on-error')
    command = tmp_path / 'bin' / 'vlm-update'
    command.parent.mkdir()
    command.write_text(f'#!/bin/bash\n[ "$*" = "--once --force" ] || exit 99\necho partial\nexit {code}\n', encoding='utf-8')
    command.chmod(0o755)
    output = tmp_path / 'output'
    result = subprocess.run(['bash', '-e', '-c', step['run']], cwd=tmp_path, capture_output=True, text=True, timeout=10,
                            env={**os.environ, 'PATH': f'{command.parent}:{os.environ["PATH"]}', 'GITHUB_OUTPUT': str(output)},
                            check=False)
    assert result.returncode == (code if red else 0), result.stderr
    assert output.read_text() == f'code={code}\n'
    assert ('::warning' in result.stdout) is (code == 3)
    assert (tmp_path / 'results-status.json').read_text() == 'partial\n'


def test_a_broken_update_still_saves_what_was_fetched_and_no_other_step_hides_its_failure():
    steps = workflow_steps()
    after = steps[next(i for i, s in enumerate(steps) if s.get('id') == 'update') + 1:]
    assert {'persist'} <= {s.get('id') for s in after}
    assert [s['name'] for s in after if not any(status in s.get('if', '') for status in ('always()', '!cancelled()', 'failure()'))] == []
    assert [s['name'] for s in steps if s.get('continue-on-error')] == ['Tóm tắt trạng thái từng sản phẩm', 'Lưu trạng thái']
    report = next(s for s in after if str(s.get('uses', '')).startswith('actions/upload-artifact'))
    assert "steps.update.outputs.code != '0'" in report['if']
