from __future__ import annotations

import asyncio
import copy
import json
import os
import tempfile
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from pathlib import Path

from vietlott_engine.core.exceptions import SourceError
from vietlott_engine.forecast.schedule import VN
from vlm.updates.schedule import IDLE_POLL_S, LIVE_PRODUCTS, freshness, next_poll, poll_interval, slot_key, vietnam_time

MIRROR_GRACE = timedelta(hours=13)
BATCH_SOURCES = frozenset({'mirror', 'mirror_ordered', 'nhanaz_live'})
RETRY_S = 300
LATE = frozenset({'behind_schedule', 'publication_pending', 'not_advancing', 'invalid_schedule'})
SOURCE_ERROR_CHARS = 2000


class SourceResultError(RuntimeError):
    pass


WAITING_ON_SOURCES = (SourceResultError, SourceError, TimeoutError)


class UpdateRunner:
    def __init__(self, path: Path, update: Callable[[str], Awaitable[dict]], *,
                 products: tuple[str, ...] = LIVE_PRODUCTS, clock: Callable[[], datetime] | None = None,
                 timeout_s: float = 180, concurrency: int = 7,
                 learn: Callable[[str], Awaitable[dict]] | None = None) -> None:
        if timeout_s <= 0 or concurrency < 1 or any(p not in LIVE_PRODUCTS for p in products):
            raise ValueError('Invalid updater timeout, concurrency or live product')
        self.path, self.update, self.products = Path(path), update, tuple(dict.fromkeys(products))
        self.clock = clock or (lambda: datetime.now(VN))
        self.timeout_s = timeout_s
        self.learn = learn
        self._slots = asyncio.Semaphore(concurrency)
        self._inflight: dict[str, asyncio.Task] = {}
        self._state = {'version': 1, 'timezone': 'Asia/Ho_Chi_Minh', 'products': {}}
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if data.get('version') != 1 or not isinstance(data.get('products'), dict):
                raise ValueError('Invalid updater checkpoint')
            for product, entry in data['products'].items():
                if product not in LIVE_PRODUCTS or not isinstance(entry, dict):
                    continue
                if entry.get('next_attempt'):
                    vietnam_time(datetime.fromisoformat(entry['next_attempt']))
                self._state['products'][product] = entry

    def status(self) -> dict:
        result = copy.deepcopy(self._state)
        now = vietnam_time(self.clock())
        for product, entry in result['products'].items():
            entry['freshness'] = self._freshness(product, entry, now)
        return result

    @staticmethod
    def _freshness(product: str, entry: dict, now: datetime) -> dict:
        result = freshness(product, now, entry.get('last_draw_date'), entry.get('draws_on_last_date') or 0)
        progress = entry.get('last_draw_advance') or entry.get('first_polled_at')
        minute = now.hour * 60 + now.minute
        if product not in ('keno', 'bingo18') or not progress:
            return result
        advanced_at = vietnam_time(datetime.fromisoformat(progress))
        in_batches = entry.get('last_advance_source') in BATCH_SOURCES
        waiting = in_batches and now - advanced_at < MIRROR_GRACE
        if result['status'] == 'behind_schedule' and waiting:
            result.update(status='date_only', note='Waiting for the next twice-daily verified mirror update.')
        if result['status'] == 'date_only' and 360 <= minute < 1314:
            grace = MIRROR_GRACE if in_batches else timedelta(minutes=20)
            baseline = advanced_at if in_batches else max(advanced_at, now.replace(hour=6, minute=0, second=0, microsecond=0))
            if now - baseline >= grace:
                result.update(status='not_advancing', verified=False,
                              note=f'No observed draw-ID advance for {grace} during selling hours; check source delay.')
        return result

    @staticmethod
    def _delay(product: str, entry: dict, now: datetime) -> timedelta:
        pause = poll_interval(product, now)
        if product in ('keno', 'bingo18') and entry.get('last_advance_source') in BATCH_SOURCES:
            pause = IDLE_POLL_S
        elif entry['freshness']['status'] in LATE:
            pause = min(pause, RETRY_S)
        failures = entry.get('failures', 0)
        return timedelta(seconds=min(max(pause, RETRY_S), 30 * 2 ** min(failures - 1, 8)) if failures else pause)

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        name = None
        try:
            with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=self.path.parent, suffix='.tmp', delete=False) as f:
                name = f.name
                json.dump(self._state, f, ensure_ascii=False, indent=2)
                f.write('\n')
                f.flush()
                os.fsync(f.fileno())
            os.replace(name, self.path)
        finally:
            if name and os.path.exists(name):
                os.unlink(name)

    async def tick(self, *, force: bool = False, wait: bool = True) -> dict:
        now = vietnam_time(self.clock())
        due = []
        for product in self.products:
            if product in self._inflight:
                continue
            entry = self._state['products'].get(product, {})
            next_at = datetime.fromisoformat(entry['next_attempt']) if entry.get('next_attempt') else None
            if force or next_at is None or now >= vietnam_time(next_at) or entry.get('slot') != slot_key(product, now):
                task = asyncio.create_task(self._tracked_attempt(product), name=f'vlm-update-{product}')
                self._inflight[product] = task
                due.append(task)
        if wait and due:
            await asyncio.gather(*due)
        return self.status()

    async def _tracked_attempt(self, product: str) -> None:
        try:
            await self._attempt(product)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._state['worker_error'] = type(exc).__name__
        finally:
            self._inflight.pop(product, None)

    async def stop(self) -> None:
        tasks = list(self._inflight.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _attempt(self, product: str) -> None:
        async with self._slots:
            now = vietnam_time(self.clock())
            entry = self._state['products'].setdefault(product, {})
            entry.setdefault('first_polled_at', now.isoformat())
            entry.update(last_attempt=now.isoformat(), slot=slot_key(product, now))
            grew = False
            try:
                result = await asyncio.wait_for(self.update(product), self.timeout_s)
                grew = bool(result.get('inserted'))
                entry.update({key:result[key] for key in ('source_attempts','continuity') if key in result})
                if result.get('error'):
                    entry.update({key:result[key] for key in ('last_draw_id','last_draw_date',
                        'draws_on_last_date','inserted','source') if key in result})
                if result.get('error'):
                    raise SourceResultError(str(result['error'])[:SOURCE_ERROR_CHARS])
                if result.get('last_draw_date') and result['last_draw_date'][:10] > now.date().isoformat():
                    raise ValueError('Future result date')
                previous_id = entry.get('last_draw_id')
                if result.get('last_draw_id') is not None and (previous_id is None or result['last_draw_id'] > previous_id):
                    entry['last_draw_advance'] = vietnam_time(self.clock()).isoformat()
                    entry['last_advance_source'] = result.get('latest_source') or result.get('source')
                entry.update({key: result.get(key) for key in
                              ('last_draw_id', 'last_draw_date', 'draws_on_last_date', 'inserted', 'source', 'prize_error', 'learning')})
                entry.update(last_success=vietnam_time(self.clock()).isoformat(), failures=0, error=None, fault=False)
                if result.get('inserted', 0) > 0:
                    entry['last_new_result'] = entry['last_success']
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                failures = int(entry.get('failures', 0)) + 1
                entry.update(failures=failures, fault=not isinstance(exc, WAITING_ON_SOURCES),
                             error=str(exc) if isinstance(exc, SourceResultError) else type(exc).__name__)
            done = vietnam_time(self.clock())
            entry['freshness'] = self._freshness(product, entry, done)
            entry['next_attempt'] = next_poll(product, done, self._delay(product, entry, done)).isoformat()
            self._state['updated_at'] = vietnam_time(self.clock()).isoformat()
            self._save()
            if self.learn is not None and (grew or entry.get('error') is None):
                entry['learning'] = {'enabled':True, 'status':'running', 'error':None}
                self._save()
                try:
                    entry['learning'] = await self.learn(product)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    entry['learning'] = {'enabled':True, 'error':type(exc).__name__}
                self._state['updated_at'] = vietnam_time(self.clock()).isoformat()
                self._save()

    async def run_forever(self) -> None:
        try:
            while True:
                await self.tick(wait=False)
                await asyncio.sleep(15)
        finally:
            await self.stop()
