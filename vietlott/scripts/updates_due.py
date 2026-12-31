#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PRODUCTS = ('mega645', 'power655', 'lotto535', 'max3d', 'max3dpro', 'keno', 'bingo18')
FARTHEST = timedelta(hours=2)
VN = timezone(timedelta(hours=7))


def decide(status: object, event: str, now: datetime) -> tuple[bool, str]:
    if event != 'schedule':
        return True, f'chạy theo sự kiện {event}'
    waits = {}
    for product in PRODUCTS:
        try:
            waits[product] = datetime.fromisoformat(status['products'][product]['next_attempt']) - now
        except (KeyError, TypeError, ValueError):
            return True, f'{product} chưa có giờ hẹn hợp lệ'
        if waits[product] > FARTHEST:
            return True, f'{product} hẹn xa hơn {FARTHEST}'
    first = min(waits, key=waits.get)
    at = (now + waits[first]).astimezone(VN).strftime('%H:%M %d-%m')
    return waits[first] <= timedelta(0), f'giờ hẹn sớm nhất là {first} lúc {at}'


def read_status(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def forget(path: Path) -> None:
    status = read_status(path)
    entries = status.get('products') if isinstance(status, dict) else None
    if not isinstance(entries, dict):
        return
    for entry in entries.values():
        if isinstance(entry, dict):
            entry.pop('next_attempt', None)
    fresh = path.with_name(path.name + '.tmp')
    fresh.write_text(json.dumps(status, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(fresh, path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--event')
    action.add_argument('--forget', action='store_true')
    parser.add_argument('--status', type=Path, default=Path('data/results/status.json'))
    args = parser.parse_args(argv)
    if args.forget:
        forget(args.status)
        return 0
    due, reason = decide(read_status(args.status), args.event, datetime.now(VN))
    print(f'run={"true" if due else "false"}')
    print(f'{"Cập nhật" if due else "Bỏ lượt hẹn giờ này"}: {reason}.', file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
