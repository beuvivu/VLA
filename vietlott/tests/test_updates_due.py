import asyncio
import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'updates_due.py'
SPEC = importlib.util.spec_from_file_location('updates_due', SCRIPT)
due = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(due)
NOW = datetime.fromisoformat('2026-12-31T09:00:00+07:00')


def state(minutes: float = 60, **other) -> dict:
    waits = {product: minutes for product in due.PRODUCTS} | other
    return {'version': 1, 'products': {product: {'next_attempt': (NOW + timedelta(minutes=wait)).isoformat(), 'failures': 2}
                                       for product, wait in waits.items()}}


def test_the_gate_knows_the_same_products_and_the_same_longest_pause_as_the_updater():
    from vlm.updates.schedule import IDLE_POLL_S, LIVE_PRODUCTS
    assert due.PRODUCTS == LIVE_PRODUCTS
    assert due.FARTHEST == timedelta(seconds=IDLE_POLL_S)


@pytest.mark.parametrize('waits,run,named', [
    (state(60), False, 'mega645'), (state(60, keno=1), False, 'keno'), (state(60, keno=0), True, 'keno'),
    (state(60, bingo18=-300), True, 'bingo18'), (state(120), False, 'mega645'), (state(60, max3d=121), True, 'max3d'),
])
def test_a_timer_runs_only_once_a_product_reaches_its_appointment(waits, run, named):
    decision, reason = due.decide(waits, 'schedule', NOW)
    assert decision is run
    assert named in reason


@pytest.mark.parametrize('event', ['push', 'workflow_dispatch', 'repository_dispatch', ''])
def test_every_other_event_runs_whatever_the_appointments_say(event):
    assert due.decide(state(60), event, NOW)[0] is True


@pytest.mark.parametrize('broken', [None, [], {}, {'products': []}, {'products': {}}, {'products': {'keno': 3}}])
def test_a_state_that_cannot_be_read_means_run(broken):
    assert due.decide(broken, 'schedule', NOW)[0] is True


@pytest.mark.parametrize('product', due.PRODUCTS)
@pytest.mark.parametrize('value', [None, 'sắp tới', '2026-12-31T10:00:00', 12, 'thiếu'])
def test_one_product_without_a_usable_appointment_means_run(product, value):
    status = state(60)
    if value == 'thiếu':
        del status['products'][product]['next_attempt']
    else:
        status['products'][product]['next_attempt'] = value
    decision, reason = due.decide(status, 'schedule', NOW)
    assert decision is True and product in reason


@pytest.mark.parametrize('offset,run', [(None, False), (-1, False), (0, True), (1, True)])
def test_the_gate_opens_exactly_when_the_updater_itself_would_poll(tmp_path, offset, run):
    from vlm.updates.runner import UpdateRunner
    asked = []
    async def update(product):
        asked.append(product)
        return {'last_draw_id': 5, 'last_draw_date': '2026-12-30', 'draws_on_last_date': 2, 'inserted': 0, 'source': 'mirror'}
    path = tmp_path / 'status.json'
    asyncio.run(UpdateRunner(path, update, clock=lambda: NOW).tick(force=True))
    status = due.read_status(path)
    first = min(datetime.fromisoformat(entry['next_attempt']) for entry in status['products'].values())
    assert sorted(asked) == sorted(due.PRODUCTS) and NOW < first <= NOW + due.FARTHEST
    moment = NOW if offset is None else first + timedelta(seconds=offset)
    asked.clear()
    asyncio.run(UpdateRunner(path, update, clock=lambda: moment).tick())
    assert (due.decide(status, 'schedule', moment)[0], bool(asked)) == (run, run)


def command(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, '-I', '-S', str(SCRIPT), *args], cwd=cwd, capture_output=True, text=True, timeout=30,
                          check=False)


@pytest.mark.parametrize('raw', [None, '', '{broken', '[]', '{"products": {}}'])
def test_the_command_runs_the_update_when_there_is_nothing_to_go_by(tmp_path, raw):
    if raw is not None:
        (tmp_path / 'data/results').mkdir(parents=True)
        (tmp_path / 'data/results/status.json').write_text(raw, encoding='utf-8')
    result = command(tmp_path, '--event', 'schedule')
    assert (result.returncode, result.stdout) == (0, 'run=true\n'), result.stderr


def test_forgetting_the_appointments_keeps_everything_else_and_opens_the_gate(tmp_path):
    path = tmp_path / 'data/results/status.json'
    path.parent.mkdir(parents=True)
    soon = (datetime.now(NOW.tzinfo) + timedelta(hours=1)).isoformat()
    status = {'version': 1, 'worker_error': 'KeyError', 'products': {
        product: {'next_attempt': soon, 'failures': 3, 'error': 'nguồn chưa đăng'} for product in due.PRODUCTS}}
    path.write_text(json.dumps(status), encoding='utf-8')
    assert command(tmp_path, '--event', 'schedule').stdout == 'run=false\n'
    assert command(tmp_path, '--forget').returncode == 0
    for entry in status['products'].values():
        del entry['next_attempt']
    assert json.loads(path.read_text(encoding='utf-8')) == status
    assert [p.name for p in path.parent.iterdir()] == ['status.json']
    assert command(tmp_path, '--event', 'schedule').stdout == 'run=true\n'


@pytest.mark.parametrize('raw', [None, '{broken', '[]', '{"products": 3}'])
def test_forgetting_leaves_an_unreadable_state_as_it_is(tmp_path, raw):
    path = tmp_path / 'data/results/status.json'
    if raw is not None:
        path.parent.mkdir(parents=True)
        path.write_text(raw, encoding='utf-8')
    result = command(tmp_path, '--forget')
    assert result.returncode == 0, result.stderr
    assert (path.read_text(encoding='utf-8') if path.exists() else None) == raw


@pytest.mark.parametrize('args', [(), ('--forget', '--event', 'schedule')])
def test_the_command_asks_for_exactly_one_action(tmp_path, args):
    assert command(tmp_path, *args).returncode == 2


def test_an_updater_reads_a_state_whose_appointments_were_forgotten(tmp_path):
    from vlm.updates.runner import UpdateRunner
    path = tmp_path / 'status.json'
    path.write_text(json.dumps(state(60)), encoding='utf-8')
    due.forget(path)
    asked = []
    async def update(product):
        asked.append(product)
        return {'last_draw_id': 5, 'last_draw_date': '2026-12-30', 'draws_on_last_date': 1, 'inserted': 0}
    asyncio.run(UpdateRunner(path, update, clock=lambda: NOW).tick())
    assert sorted(asked) == sorted(due.PRODUCTS)
