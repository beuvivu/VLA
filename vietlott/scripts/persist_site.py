#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

FILES = ('data/results/results.jsonl', 'data/forecast/ledger.jsonl', 'data/forecast/ml-ledger.jsonl',
         'data/forecast/multi-agent-summary.json', 'data/forecast/transfer.json', 'data/forecast/transfer-ledger.jsonl')


def git(*args: str) -> str:
    return subprocess.run(['git', *args], check=True, text=True, encoding='utf-8',
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


def sync() -> None:
    git('pull', '--rebase', '--autostash', 'origin', 'main')


def persist() -> bool:
    changed = bool(git('status', '--porcelain', '--', *FILES))
    if changed:
        git('config', 'user.name', 'github-actions[bot]')
        git('config', 'user.email', '41898282+github-actions[bot]@users.noreply.github.com')
        present = [p for p in FILES if Path(p).exists()]
        git('add', '--', *present)
        stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y-%m-%d %H:%M')
        git('commit', '-m', f'data: kết quả và sổ dự báo {stamp} [skip ci]')
    for attempt in range(3):
        sync()
        if git('rev-parse', 'HEAD') == git('rev-parse', 'origin/main'):
            return changed
        try:
            git('push', 'origin', 'HEAD:main')
            git('fetch', 'origin', 'main')
            if git('rev-parse', 'HEAD') != git('rev-parse', 'origin/main'):
                raise RuntimeError('Remote advanced during publication; retry required')
            return changed
        except (subprocess.CalledProcessError, RuntimeError):
            if attempt == 2:
                raise
    raise RuntimeError('Unable to synchronize publication branch')


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('sync', 'persist'))
    action = parser.parse_args().action
    try:
        committed = persist() if action == 'persist' else sync()
    except (subprocess.CalledProcessError, RuntimeError) as error:
        print('Publication stopped: ' + (error.stderr if isinstance(error, subprocess.CalledProcessError) else str(error)), file=sys.stderr)
        return 1
    print('Repository synchronized; publication barrier passed.')
    if action == 'persist' and os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write(f'committed={str(committed).lower()}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
