from __future__ import annotations

import asyncio
import gzip
import json
from pathlib import Path

import httpx
import pytest

import vietlott_engine.crawler.product_store as product_store
from vietlott_engine.core.products import ProductCode
from vietlott_engine.crawler.http import AsyncHttpClient
from vietlott_engine.crawler.product_store import ProductStore, ProductSyncPipeline
from tests.test_fallback_sources import DRAW_COLS, _csv, _draw

OFFICIAL = 'vietlott.vn/list'
SEED_IDS = range(1, 13)
NEW_IDS = range(13, 21)
CROSS_IDS = range(13, 18)


def digits(did: int) -> list[int]:
    return [did % 6 + 1, (did + 1) % 6 + 1, (did + 3) % 6 + 1]


def day(did: int) -> str:
    return f'2026-01-{did:02d}'


def write_seed(path, src=OFFICIAL):
    path.mkdir(parents=True, exist_ok=True)
    with gzip.open(path / 'bingo18.jsonl.gz', 'wt', encoding='utf-8') as fh:
        for did in SEED_IDS:
            fh.write(json.dumps({'id': did, 'date': day(did), 'result': digits(did), 'src': src}) + '\n')


def write_archive(root, override=None):
    folder = root / 'datasets' / 'draws' / 'bingo18'
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    for did in CROSS_IDS:
        value = (override or {}).get(did, digits(did))
        record = _draw('bingo18', f'{did:07d}', day(did), {'digits': value}, source='xosominhngoc_net_vn',
                       official_verification_status='pending')
        records.append(record)
    (folder / '2026-01.csv').write_text(_csv(records, DRAW_COLS), encoding='utf-8')
    (root / 'datasets' / 'exclusions.csv').write_text('product,draw_id,draw_status\n', encoding='utf-8')
    return root / 'datasets'


def mirror_text(override=None):
    lines = []
    for did in [*SEED_IDS, *NEW_IDS]:
        value = (override or {}).get(did, digits(did))
        lines.append(json.dumps({'date': day(did), 'id': f'{did:07d}', 'result': value}))
    return '\n'.join(lines) + '\n'


def sync(tmp_path, *, seed_src=OFFICIAL, mirror_override=None, archive_override=None, store_rows=False):
    seed = tmp_path / 'seed'
    if store_rows:
        write_seed(seed, src='nhanaz:xoso_com_vn_archive')
    else:
        write_seed(seed, src=seed_src)
    store = ProductStore(tmp_path / 'data', seed_dir=seed)
    if store_rows:
        store.upsert(ProductCode.BINGO18, [{'id': d, 'date': day(d), 'result': digits(d)} for d in SEED_IDS], 'mirror')
    archive = write_archive(tmp_path / 'archive', archive_override)
    text = mirror_text(mirror_override)

    async def run():
        handler = lambda request: httpx.Response(200, text=text)
        async with AsyncHttpClient(transport=httpx.MockTransport(handler), rate_limit_per_s=10000, burst=1000) as client:
            pipe = ProductSyncPipeline(client, store, vietlott_base_url='https://official.test',
                                       mirror_base_url='https://mirror.test', canonical_base_url='https://canonical.test',
                                       nhanaz_dir=archive, fallback_order=['nhanaz', 'mirror'])
            return await pipe.run(ProductCode.BINGO18, 'auto')
    return store, asyncio.run(run())


@pytest.fixture(autouse=True)
def small_thresholds(monkeypatch):
    monkeypatch.setattr(product_store, 'MIRROR_TRACK_RECORD_MIN', 12)
    monkeypatch.setattr(product_store, 'MIRROR_CROSS_CHECK_MIN', 5)


def mirror_attempt(report):
    return next(a for a in report.attempts if a['source'] == 'mirror')


def test_a_mirror_with_a_clean_track_record_and_cross_check_fills_the_missing_draws(tmp_path):
    store, report = sync(tmp_path)
    assert store.max_draw_id(ProductCode.BINGO18) == 20
    assert report.source_used == 'mirror' and report.error is None
    audit = mirror_attempt(report)['audit']
    assert (audit['official_overlap'], audit['official_mismatches']) == (12, 0)
    assert (audit['cross_checked'], audit['cross_mismatches']) == (5, 0)
    loaded = store.load(ProductCode.BINGO18)
    assert loaded.values[-1].tolist() == digits(20)


@pytest.mark.parametrize('fault', ['official_mismatch', 'cross_mismatch', 'short_track', 'short_cross',
                                   'unofficial_seed', 'store_rows_self_certify'])
def test_the_mirror_is_refused_when_any_part_of_its_evidence_fails(tmp_path, monkeypatch, fault):
    kwargs = {}
    if fault == 'official_mismatch':
        kwargs['mirror_override'] = {5: [6, 6, 6]}
    elif fault == 'cross_mismatch':
        kwargs['archive_override'] = {15: [6, 6, 6]}
    elif fault == 'short_track':
        monkeypatch.setattr(product_store, 'MIRROR_TRACK_RECORD_MIN', 13)
    elif fault == 'short_cross':
        monkeypatch.setattr(product_store, 'MIRROR_CROSS_CHECK_MIN', 6)
    elif fault == 'unofficial_seed':
        kwargs['seed_src'] = 'nhanaz:xoso_com_vn_archive'
    else:
        kwargs['store_rows'] = True
    store, report = sync(tmp_path, **kwargs)
    assert store.max_draw_id(ProductCode.BINGO18) == 12
    attempt = mirror_attempt(report)
    assert not attempt['ok'] and 'unverified fast-game mirror' in attempt['error']
    assert report.error


@pytest.mark.parametrize('registered, expect_error', [([[6, 7]], False), ([[6, 6]], True), (None, True)])
def test_only_gaps_audited_as_absent_everywhere_stop_counting_as_sync_errors(tmp_path, registered, expect_error):
    seed = tmp_path / 'seed'
    seed.mkdir()
    with gzip.open(seed / 'bingo18.jsonl.gz', 'wt', encoding='utf-8') as fh:
        for did in [*range(1, 6), *range(8, 11)]:
            fh.write(json.dumps({'id': did, 'date': day(did), 'result': digits(did), 'src': OFFICIAL}) + '\n')
    if registered is not None:
        (seed / 'known_gaps.json').write_text(json.dumps({'audited': '2026-11-01', 'products': {'bingo18': registered}}))
    store = ProductStore(tmp_path / 'data', seed_dir=seed)

    class Source(ProductSyncPipeline):
        async def fetch(self, product, source, max_pages, full):
            return [{'id': 11, 'date': day(11), 'result': digits(11)}]

    report = asyncio.run(Source(None, store, vietlott_base_url='https://official.test', mirror_base_url='https://m.test',
                                canonical_base_url='https://c.test').run(ProductCode.BINGO18, 'vietlott'))
    assert store.max_draw_id(ProductCode.BINGO18) == 11
    assert 6 not in store.load(ProductCode.BINGO18).draw_ids.tolist()
    assert bool(report.error) is expect_error
    assert ('historical verified draw gaps remain' in (report.error or '')) is expect_error


@pytest.mark.parametrize('registered, advances', [([[11, 12]], True), ([[9, 13]], True), ([[11, 11]], False),
                                                  ([[12, 14]], False), (None, False)])
def test_a_gap_at_the_frontier_is_crossed_only_once_it_is_registered_as_absent_everywhere(tmp_path, registered,
                                                                                         advances):
    seed = tmp_path / 'seed'
    seed.mkdir()
    with gzip.open(seed / 'bingo18.jsonl.gz', 'wt', encoding='utf-8') as fh:
        for did in range(1, 11):
            fh.write(json.dumps({'id': did, 'date': day(did), 'result': digits(did), 'src': OFFICIAL}) + '\n')
    if registered is not None:
        (seed / 'known_gaps.json').write_text(json.dumps({'audited': '2026-12-17', 'products': {'bingo18': registered}}))
    store = ProductStore(tmp_path / 'data', seed_dir=seed)
    served = [13, 14]

    class Source(ProductSyncPipeline):
        async def fetch(self, product, source, max_pages, full):
            return [{'id': did, 'date': day(did), 'result': digits(did)} for did in served]

    def sync():
        return asyncio.run(Source(None, store, vietlott_base_url='https://official.test', mirror_base_url='https://m.test',
                                  canonical_base_url='https://c.test').run(ProductCode.BINGO18, 'vietlott'))

    report = sync()
    assert store.max_draw_id(ProductCode.BINGO18) == (14 if advances else 10)
    assert report.attempts[0]['stale'] is not advances
    assert report.continuity['crossed_known_gaps'] == ([[11, 12]] if advances else [])
    assert ('missing verified draw ranges: [[11, 12]]' in (report.error or '')) is not advances
    assert bool(report.error) is not advances
    again = sync()
    assert bool(again.error) is not advances
    if advances:
        assert again.continuity['historical_missing_ranges'] == [[11, 12]]
        assert again.continuity['acknowledged_gaps'] == 1
        served[:] = [11]
        late = sync()
        assert 11 in store.load(ProductCode.BINGO18).draw_ids.tolist()
        assert late.continuity['historical_missing_ranges'] == [[12, 12]] and late.error is None


def test_a_registered_gap_behind_an_unregistered_one_is_not_crossed():
    from vietlott_engine.crawler.product_integrity import contiguous_results
    known = {did: (day(did), tuple(digits(did))) for did in range(1, 11)}
    candidates = {did: (day(did), tuple(digits(did))) for did in (13, 14, 17)}
    accepted, continuity = contiguous_results(known, candidates, set(), [(15, 16)])
    assert (accepted, continuity['contiguous_through']) == ([], 10)
    assert (continuity['missing_ranges'], continuity['crossed_known_gaps']) == ([[11, 12]], [])
    accepted, continuity = contiguous_results(known, candidates, set(), [(11, 12), (15, 16)])
    assert [row['id'] for row in accepted] == [13, 14, 17] and continuity['contiguous_through'] == 17
    assert (continuity['missing_ranges'], continuity['crossed_known_gaps']) == ([], [[11, 12], [15, 16]])


def _feb(did: int) -> str:
    return f'2026-01-{did:02d}' if did <= 31 else f'2026-02-{did - 31:02d}'


def _second_run(tmp_path, republished=()):
    seed = tmp_path / 'seed'
    write_seed(seed)
    store = ProductStore(tmp_path / 'data', seed_dir=seed)
    store.upsert(ProductCode.BINGO18, [{'id': d, 'date': _feb(d), 'result': digits(d)} for d in range(13, 39)], 'mirror')
    folder = tmp_path / 'archive' / 'datasets' / 'draws' / 'bingo18'
    folder.mkdir(parents=True)
    def partition(rows):
        return _csv([_draw('bingo18', f'{d:07d}', _feb(d), {'digits': values}, source='xosominhngoc_net_vn',
                           official_verification_status='pending') for d, values in rows], DRAW_COLS)
    (folder / '2026-01.csv').write_text(partition((d, digits(d)) for d in range(13, 31)), encoding='utf-8')
    (folder / '2026-02.csv').write_text(partition([*((d, digits(d)) for d in range(41, 44)), *republished]),
                                        encoding='utf-8')
    (tmp_path / 'archive' / 'datasets' / 'exclusions.csv').write_text('product,draw_id,draw_status\n', encoding='utf-8')
    text = '\n'.join(json.dumps({'date': _feb(d), 'id': f'{d:07d}', 'result': digits(d)}) for d in range(1, 41)) + '\n'

    async def run():
        handler = lambda request: httpx.Response(200, text=text)
        async with AsyncHttpClient(transport=httpx.MockTransport(handler), rate_limit_per_s=10000, burst=1000) as client:
            pipe = ProductSyncPipeline(client, store, vietlott_base_url='https://official.test',
                                       mirror_base_url='https://mirror.test', canonical_base_url='https://canonical.test',
                                       nhanaz_dir=tmp_path / 'archive' / 'datasets', fallback_order=['nhanaz', 'mirror'])
            return await pipe.run(ProductCode.BINGO18, 'auto')
    return store, asyncio.run(run())


def test_a_later_sync_cross_checks_on_the_mirror_window_and_waits_for_newer_republished_draws(tmp_path):
    store, report = _second_run(tmp_path)
    assert store.max_draw_id(ProductCode.BINGO18) == 40
    assert mirror_attempt(report)['audit']['cross_checked'] == 18
    assert report.error is None
    assert report.continuity['awaiting_verification'] == 3


@pytest.mark.parametrize('republished', [
    pytest.param([(44, [7, 1, 1])], id='ngoài-luật-bingo18'),
    pytest.param([(44, digits(44)), (44, digits(45))], id='hai-kết-quả-một-kỳ'),
])
def test_a_republished_draw_the_engine_would_reject_is_an_error_not_awaiting(tmp_path, republished):
    store, report = _second_run(tmp_path, republished)
    assert store.max_draw_id(ProductCode.BINGO18) == 40
    assert report.continuity['awaiting_verification'] == 3
    assert 'new source rows remain unverified or invalid' in (report.error or '')


def test_the_report_names_the_source_of_the_newest_draw_not_every_contributor(tmp_path):
    store = ProductStore(tmp_path / 'data')
    store.upsert(ProductCode.BINGO18, [{'id': d, 'date': day(d), 'result': digits(d)} for d in range(1, 13)], 'seed')

    class Sources(ProductSyncPipeline):
        async def fetch(self, product, source, max_pages, full):
            ids = [*range(13, 16), *range(18, 23)] if source == 'nhanaz' else range(1, 18)
            return [{'id': d, 'date': day(d), 'result': digits(d)} for d in ids]

    report = asyncio.run(Sources(None, store, vietlott_base_url='https://o.test', mirror_base_url='https://m.test',
                                 canonical_base_url='https://c.test', fallback_order=['nhanaz', 'mirror'])
                         .run(ProductCode.BINGO18, 'auto'))
    assert store.max_draw_id(ProductCode.BINGO18) == 22
    assert set(report.source_used.split('+')) == {'nhanaz', 'mirror'}
    assert report.latest_source == 'nhanaz'


def test_a_mirror_that_sorts_the_dice_is_refused_because_the_draw_order_is_lost(tmp_path, monkeypatch):
    monkeypatch.setattr(product_store, 'MIRROR_ORDER_WINDOW', 5)
    store, report = sync(tmp_path, mirror_override={did: sorted(digits(did)) for did in NEW_IDS})
    assert store.max_draw_id(ProductCode.BINGO18) == 12
    attempt = mirror_attempt(report)
    assert not attempt['ok'] and 'lost the draw order' in attempt['error']
    assert attempt['audit']['rule'] == 'fast-mirror-draw-order-v1'


@pytest.mark.parametrize('order, lost', [('ascending', True), ('descending', True), ('one_kept', False),
                                         ('short', False)])
def test_draw_order_is_judged_on_the_newest_draws_with_distinct_dice(monkeypatch, order, lost):
    monkeypatch.setattr(product_store, 'MIRROR_ORDER_WINDOW', 4)
    values = {1: (3, 1, 2), 2: (2, 5, 1), 3: (1, 2, 6), 4: (2, 3, 4), 5: (4, 4, 4), 6: (1, 1, 5), 7: (2, 6, 6)}
    if order == 'descending':
        values = {did: tuple(sorted(v, reverse=True)) for did, v in values.items()}
    elif order == 'one_kept':
        values[6] = (1, 5, 1)
    elif order == 'short':
        values = {did: v for did, v in values.items() if did >= 4}
    draws = {did: (day(did), v) for did, v in values.items()}
    assert (max(draws) in product_store.order_lost_ids(draws)) is lost


def test_a_sorted_stretch_stays_marked_after_the_draw_order_returns(monkeypatch):
    monkeypatch.setattr(product_store, 'MIRROR_ORDER_WINDOW', 4)
    values = {1: (3, 1, 2), 2: (1, 2, 6), 3: (4, 4, 4), 4: (2, 3, 4), 5: (1, 1, 5), 6: (2, 6, 6), 7: (5, 1, 2),
              8: (1, 2, 3), 9: (6, 5, 1), 10: (6, 4, 2), 11: (3, 3, 3), 12: (5, 4, 1), 13: (6, 6, 1), 14: (2, 6, 1)}
    lost = product_store.order_lost_ids({did: (day(did), v) for did, v in values.items()})
    assert lost == {2, 3, 4, 5, 6} | {9, 10, 11, 12, 13}
    assert product_store.id_ranges(lost) == [(2, 6), (9, 13)] and product_store.id_ranges(set()) == []


def keno(did: int) -> list[int]:
    import random
    return sorted(random.Random(did).sample(range(1, 81), 20))


class FakeArchive:
    def __init__(self, secondary):
        self.secondary = secondary
        self.rejected_exclusions = []
        self.asked_after = []

    async def newest_labels(self, product, after):
        self.asked_after.append(after)
        labels = {row['data_source'] for row in self.secondary if row['id'] > after}
        return [row for row in self.secondary if row['data_source'] in labels]

    async def draws(self, product, since=None, *, verified_only=False):
        from vietlott_engine.crawler.sources.nhanaz import ArchiveDraws
        return ArchiveDraws(product, secondary=list(self.secondary))

    async def exclusions(self, *, verified_only=False):
        return []


KENO_SEED = range(1, 13)
KENO_MIRROR = range(1, 21)
KENO_LIVE = range(13, 31)


def keno_sync(tmp_path, monkeypatch, *, live_override=None, live_ids=KENO_LIVE, extra_live=()):
    monkeypatch.setattr(product_store, 'SECONDARY_TRACK_RECORD_MIN', 8)
    seed = tmp_path / 'seed'
    seed.mkdir(parents=True, exist_ok=True)
    with gzip.open(seed / 'keno.jsonl.gz', 'wt', encoding='utf-8') as fh:
        for did in KENO_SEED:
            fh.write(json.dumps({'id': did, 'date': day(did), 'result': keno(did), 'src': OFFICIAL}) + '\n')
    store = ProductStore(tmp_path / 'data', seed_dir=seed)
    text = '\n'.join(json.dumps({'date': day(d), 'id': f'{d:07d}', 'result': keno(d)}) for d in KENO_MIRROR) + '\n'
    secondary = [{'id': d, 'date': day(d), 'result': (live_override or {}).get(d, keno(d)), 'data_source': 'live_api'}
                 for d in live_ids] + list(extra_live)

    return store, archive_sync(store, ProductCode.KENO, text, secondary)


def archive_sync(store, product, text, secondary, calls=None):
    archive = FakeArchive(secondary)

    class Pipe(ProductSyncPipeline):
        def _archive(self):
            return archive

    def handler(request):
        if calls is not None:
            calls.append(str(request.url))
        return httpx.Response(200, text=text)

    async def run():
        async with AsyncHttpClient(transport=httpx.MockTransport(handler), rate_limit_per_s=10000, burst=1000) as client:
            pipe = Pipe(client, store, vietlott_base_url='https://official.test', mirror_base_url='https://mirror.test',
                        canonical_base_url='https://canonical.test', fallback_order=['mirror'])
            return await pipe.run(product, 'auto')
    return asyncio.run(run())


def live_attempt(report):
    return next(a for a in report.attempts if a['source'] == product_store.SECONDARY_SOURCE)


def test_keno_takes_the_newest_draws_from_a_live_source_with_a_clean_track_record(tmp_path, monkeypatch):
    store, report = keno_sync(tmp_path, monkeypatch)
    assert [a['source'] for a in report.attempts] == ['mirror', product_store.SECONDARY_SOURCE]
    assert store.max_draw_id(ProductCode.KENO) == 30 and report.error is None
    assert store.load(ProductCode.KENO).values[-1].tolist() == keno(30)
    audit = live_attempt(report)['audit']['sources']['live_api']
    assert (audit['overlap'], audit['mismatches'], audit['accepted']) == (8, 0, True)


@pytest.mark.parametrize('fault, kept', [('mismatch', 12), ('short_track', 20), ('conflicting_duplicate', 20),
                                         ('no_recent_overlap', 20)])
def test_a_live_source_is_refused_when_its_track_record_fails(tmp_path, monkeypatch, fault, kept):
    kwargs = {}
    if fault == 'mismatch':
        kwargs['live_override'] = {15: keno(99)}
    elif fault == 'short_track':
        kwargs['live_ids'] = range(14, 31)
    elif fault == 'no_recent_overlap':
        monkeypatch.setattr(product_store, 'MIRROR_CROSS_CHECK_DAYS', 0)
    else:
        kwargs['extra_live'] = [{'id': 25, 'date': day(25), 'result': keno(98), 'data_source': 'live_api'}]
    store, report = keno_sync(tmp_path, monkeypatch, **kwargs)
    assert store.max_draw_id(ProductCode.KENO) == kept
    attempt = live_attempt(report)
    assert not attempt['ok'] and 'unverified' in attempt['error']
    if fault != 'mismatch':
        assert 'unverified live archive' in attempt['error']
        assert attempt['audit']['sources']['live_api']['accepted'] is False


def test_an_idle_keno_check_downloads_the_mirror_once_and_asks_the_archive_only_for_newer_draws(tmp_path, monkeypatch):
    store, _ = keno_sync(tmp_path, monkeypatch)
    assert store.max_draw_id(ProductCode.KENO) == 30
    text = '\n'.join(json.dumps({'date': day(d), 'id': f'{d:07d}', 'result': keno(d)}) for d in KENO_MIRROR) + '\n'
    secondary = [{'id': d, 'date': day(d), 'result': keno(d), 'data_source': 'live_api'} for d in KENO_LIVE]
    calls = []
    report = archive_sync(store, ProductCode.KENO, text, secondary, calls)
    assert report.inserted == 0 and report.error is None and len(calls) == 1
    attempt = live_attempt(report)
    assert (attempt['rows'], attempt['error']) == (0, 'no verified results') and 'audit' not in attempt


def test_only_keno_gets_the_live_source():
    pipe = ProductSyncPipeline(None, ProductStore(Path('/nonexistent')), vietlott_base_url='https://o.test',
                               mirror_base_url='https://m.test', canonical_base_url='https://c.test')
    assert pipe.chain(ProductCode.KENO) == ['vietlott', 'nhanaz', 'mirror', product_store.SECONDARY_SOURCE]
    assert pipe.chain(ProductCode.BINGO18) == ['vietlott', 'nhanaz', 'mirror', product_store.ORDERED_SOURCE]
    assert product_store.ORDERED_SOURCE not in pipe.chain(ProductCode.MAX3D)


B_SEED = range(1, 13)
B_SORTED = range(15, 31)


def feb(did: int) -> str:
    return f'2026-01-{did:02d}' if did <= 31 else f'2026-02-{did - 31:02d}'


def ordered_store(tmp_path, monkeypatch):
    monkeypatch.setattr(product_store, 'MIRROR_ORDER_WINDOW', 6)
    monkeypatch.setattr(product_store, 'SECONDARY_TRACK_RECORD_MIN', 4)
    seed = tmp_path / 'seed'
    if not seed.exists():
        write_seed(seed)
    return ProductStore(tmp_path / 'data', seed_dir=seed)


def ordered_mirror(last=30, sorted_ids=B_SORTED, override=None):
    lines = []
    for did in range(1, last + 1):
        value = digits(did) if did not in sorted_ids else sorted(digits(did))
        lines.append(json.dumps({'date': feb(did), 'id': f'{did:07d}', 'result': (override or {}).get(did, value)}))
    return '\n'.join(lines) + '\n'


def archive_rows(ids, name='board_api', override=None):
    return [{'id': did, 'date': feb(did), 'result': (override or {}).get(did, digits(did)), 'data_source': name}
            for did in ids]


def ordered_attempt(report):
    return next(a for a in report.attempts if a['source'] == product_store.ORDERED_SOURCE)


def bingo_rows(store):
    history = store.load(ProductCode.BINGO18)
    return dict(zip(history.draw_ids.tolist(), history.values.tolist()))


def test_a_mirror_without_the_draw_order_is_completed_from_an_archive_that_kept_it(tmp_path, monkeypatch):
    store = ordered_store(tmp_path, monkeypatch)
    report = archive_sync(store, ProductCode.BINGO18, ordered_mirror(), archive_rows(range(9, 31)))
    assert not mirror_attempt(report)['ok'] and 'lost the draw order' in mirror_attempt(report)['error']
    rows = bingo_rows(store)
    assert max(rows) == 30 and report.error is None and report.source_used == product_store.ORDERED_SOURCE
    assert all(rows[did] == digits(did) for did in range(1, 31))
    assert any(rows[did] != sorted(rows[did]) for did in B_SORTED)
    audit = ordered_attempt(report)['audit']
    assert audit['rule'] == 'fast-mirror-ordered-v1' and audit['official_overlap'] == 12
    assert audit['sources']['board_api']['accepted'] is True


def test_draws_whose_order_no_archive_kept_are_skipped_and_explained(tmp_path, monkeypatch):
    store = ordered_store(tmp_path, monkeypatch)
    secondary = archive_rows([*range(9, 21), *range(25, 31)])
    report = archive_sync(store, ProductCode.BINGO18, ordered_mirror(), secondary)
    rows = bingo_rows(store)
    assert max(rows) == 30 and not set(range(21, 25)) & set(rows) and report.error is None
    assert report.continuity['crossed_known_gaps'] == [[21, 24]]
    assert report.continuity['order_lost_gaps'] == [[21, 24]]
    again = archive_sync(store, ProductCode.BINGO18, ordered_mirror(), secondary)
    assert again.error is None and again.inserted == 0
    assert again.continuity['historical_missing_ranges'] == [[21, 24]] and again.continuity['acknowledged_gaps'] == 1
    late = archive_sync(store, ProductCode.BINGO18, ordered_mirror(), archive_rows(range(9, 31)))
    assert late.error is None and late.inserted == 4 and bingo_rows(store)[22] == digits(22)


def test_an_archive_that_trails_the_mirror_leaves_the_newest_draws_for_later(tmp_path, monkeypatch):
    store = ordered_store(tmp_path, monkeypatch)
    report = archive_sync(store, ProductCode.BINGO18, ordered_mirror(), archive_rows(range(9, 26)))
    assert store.max_draw_id(ProductCode.BINGO18) == 25
    assert report.continuity['missing_ranges'] == [] and report.error is None


def test_a_draw_missing_from_the_archive_is_not_skipped_while_the_mirror_still_has_its_order(tmp_path, monkeypatch):
    store = ordered_store(tmp_path, monkeypatch)
    secondary = archive_rows([*range(9, 17), *range(18, 31)])
    report = archive_sync(store, ProductCode.BINGO18, ordered_mirror(sorted_ids=range(21, 31)), secondary)
    assert store.max_draw_id(ProductCode.BINGO18) == 16
    assert 'missing verified draw ranges: [[17, 17]]' in report.error


@pytest.mark.parametrize('fault', ['face', 'date', 'order', 'order_past_the_seed', 'short_record', 'no_recent',
                                   'duplicate', 'own_order_lost', 'mirror_official', 'mirror_short',
                                   'archives_disagree', 'rejected'])
def test_the_draw_order_is_refused_when_any_part_of_its_evidence_fails(tmp_path, monkeypatch, fault):
    store = ordered_store(tmp_path, monkeypatch)
    text, secondary = ordered_mirror(), archive_rows(range(9, 31))
    if fault == 'face':
        secondary = archive_rows(range(9, 31), override={20: [6, 6, 6]})
    elif fault == 'date':
        secondary[8]['date'] = feb(31)
    elif fault == 'order':
        secondary = archive_rows(range(9, 31), override={10: digits(10)[::-1]})
    elif fault == 'order_past_the_seed':
        text = ordered_mirror(sorted_ids=range(21, 31))
        secondary = archive_rows(range(9, 31), override={16: digits(16)[::-1]})
    elif fault == 'short_record':
        secondary = archive_rows(range(12, 31))
    elif fault == 'no_recent':
        monkeypatch.setattr(product_store, 'MIRROR_CROSS_CHECK_DAYS', 3)
    elif fault == 'duplicate':
        secondary += archive_rows([20], override={20: digits(20)[::-1]})
    elif fault == 'own_order_lost':
        secondary = archive_rows(range(9, 31), override={did: sorted(digits(did)) for did in B_SORTED})
    elif fault == 'mirror_official':
        text = ordered_mirror(override={5: [6, 6, 6]})
    elif fault == 'mirror_short':
        monkeypatch.setattr(product_store, 'MIRROR_TRACK_RECORD_MIN', 13)
    elif fault == 'archives_disagree':
        secondary += archive_rows(range(9, 31), 'other_api', override={20: digits(20)[::-1]})
    else:
        secondary += [{'id': 31, 'date': feb(31), 'result': [7, 1, 1], 'data_source': 'board_api'}]
    report = archive_sync(store, ProductCode.BINGO18, text, secondary)
    assert store.max_draw_id(ProductCode.BINGO18) == 12
    attempt = ordered_attempt(report)
    assert not attempt['ok'] and 'unverified draw order' in attempt['error']
    assert report.error


def test_an_archive_that_sorted_its_dice_does_not_block_the_one_that_kept_the_order(tmp_path, monkeypatch):
    store = ordered_store(tmp_path, monkeypatch)
    secondary = archive_rows(range(9, 31)) + archive_rows(range(9, 31), 'sorted_api',
                                                          override={did: sorted(digits(did)) for did in range(9, 31)})
    report = archive_sync(store, ProductCode.BINGO18, ordered_mirror(), secondary)
    assert store.max_draw_id(ProductCode.BINGO18) == 30 and report.error is None
    sources = ordered_attempt(report)['audit']['sources']
    assert {name: entry['accepted'] for name, entry in sources.items()} == {'board_api': True, 'sorted_api': False}


def test_a_mirror_that_regains_the_draw_order_never_hands_over_its_sorted_stretch(tmp_path, monkeypatch):
    monkeypatch.setattr(product_store, 'MIRROR_CROSS_CHECK_MIN', 4)
    store = ordered_store(tmp_path, monkeypatch)
    text = ordered_mirror(last=40)
    secondary = archive_rows([*range(9, 21), *range(25, 41)])
    report = archive_sync(store, ProductCode.BINGO18, text, secondary)
    rows = bingo_rows(store)
    assert mirror_attempt(report)['error'] is None
    assert max(rows) == 40 and report.error is None and not set(range(21, 25)) & set(rows)
    assert all(rows[did] == digits(did) for did in rows)


def test_the_archive_is_read_backwards_only_as_far_as_the_labels_with_new_draws_go():
    from vietlott_engine.crawler.sources.nhanaz import NhanAZArchive
    names = {'2026-04': ((41, 'fresh'), (42, 'fresh')), '2026-03': ((31, 'fresh'), (32, 'old')),
             '2026-02': ((21, 'old'),), '2026-01': ((11, 'fresh'),)}
    read = []

    class Archive(NhanAZArchive):
        def __init__(self):
            super().__init__(client=object())

        def _months(self, product, since):
            return ['2025-12', *sorted(names)]

        async def _read(self, path, missing_ok=False):
            read.append(path)
            rows = names.get(path.rsplit('/', 1)[-1][:7], ())
            return _csv([_draw('bingo18', f'{did:07d}', '2026-01-05', {'digits': digits(did)}, source=label,
                               official_verification_status='pending') for did, label in rows], DRAW_COLS)

    archive = Archive()
    rows = asyncio.run(archive.newest_labels(ProductCode.BINGO18, 40))
    assert sorted((row['id'], row['data_source']) for row in rows) == [(31, 'fresh'), (41, 'fresh'), (42, 'fresh')]
    assert [path[-11:-4] for path in read] == ['2026-04', '2026-03', '2026-02']
    assert asyncio.run(archive.newest_labels(ProductCode.BINGO18, 42)) == []
    assert len(read) == 3
