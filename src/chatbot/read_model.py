from __future__ import annotations

import argparse
import csv
import gzip
import json
import logging
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator

from core.paths import REPO_ROOT
from core.xsmb_domain import PRIZE_FIELDS
from core.xsmb_schedule import venue_for

LOG = logging.getLogger("chatbot.read_model")

SCHEMA_VERSION = 1
TRADITIONAL = ("xsmb", "xsmt", "xsmn")
VIETLOTT_GAMES = ("mega645", "power655", "lotto535")
VIETLOTT_SEEDS = {"mega645": "power645.jsonl", "power655": "power655.jsonl", "lotto535": "power535.jsonl"}
REGION_FILES = {"xsmn": "xsmn.csv", "xsmt": "xsmt.csv"}
REGION_NAMES = {"xsmb": "Miền Bắc", "xsmt": "Miền Trung", "xsmn": "Miền Nam"}
REGIONAL_PRIZES = {"ĐB": "DB", "G.1": "G1", "G.2": "G2", "G.3": "G3", "G.4": "G4", "G.5": "G5", "G.6": "G6",
                   "G.7": "G7", "G.8": "G8"}

SCHEMA = """
CREATE TABLE draw (
  draw_key TEXT PRIMARY KEY,
  lottery_type TEXT NOT NULL,
  region TEXT NOT NULL,
  province TEXT NOT NULL,
  station TEXT NOT NULL,
  draw_id INTEGER,
  draw_date TEXT NOT NULL,
  weekday INTEGER NOT NULL,
  draw_index INTEGER NOT NULL,
  draw_status TEXT NOT NULL,
  source TEXT NOT NULL,
  source_file TEXT NOT NULL
);
CREATE INDEX draw_by_type_date ON draw (lottery_type, province, draw_date);
CREATE TABLE prize_result (
  draw_key TEXT NOT NULL REFERENCES draw(draw_key),
  prize_category TEXT NOT NULL,
  position INTEGER NOT NULL,
  prize_number TEXT NOT NULL,
  prize_length INTEGER NOT NULL,
  two_digit_tail INTEGER NOT NULL,
  three_digit_tail INTEGER,
  head_digit INTEGER NOT NULL,
  tail_digit INTEGER NOT NULL,
  PRIMARY KEY (draw_key, prize_category, position)
);
CREATE INDEX loto_lookup ON prize_result (two_digit_tail, draw_key);
CREATE TABLE vietlott_numbers (
  draw_key TEXT NOT NULL REFERENCES draw(draw_key),
  ord INTEGER NOT NULL,
  number INTEGER NOT NULL,
  is_bonus INTEGER NOT NULL,
  PRIMARY KEY (draw_key, ord)
);
CREATE TABLE vietlott_prize (
  draw_key TEXT NOT NULL REFERENCES draw(draw_key),
  prize_tier TEXT NOT NULL,
  winner_count INTEGER,
  prize_value INTEGER,
  PRIMARY KEY (draw_key, prize_tier)
);
CREATE TABLE number_ref (
  number INTEGER PRIMARY KEY,
  label TEXT NOT NULL,
  head_digit INTEGER NOT NULL,
  tail_digit INTEGER NOT NULL,
  digit_sum INTEGER NOT NULL,
  sum_mod10 INTEGER NOT NULL,
  is_odd INTEGER NOT NULL,
  is_high INTEGER NOT NULL,
  is_double INTEGER NOT NULL,
  is_near_double INTEGER NOT NULL,
  reverse_of INTEGER NOT NULL
);
CREATE TABLE build_info (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class ReadModelError(RuntimeError):
    pass


@dataclass
class TraditionalDraw:
    lottery_type: str
    province: str
    draw_date: str
    source: str
    source_file: str
    prizes: list[tuple[str, int, str]] = field(default_factory=list)


@dataclass
class VietlottDraw:
    game: str
    draw_id: int
    draw_date: str
    numbers: tuple[int, ...]
    bonus: int | None
    source: str
    source_file: str
    winners: dict[str, int] = field(default_factory=dict)
    pots: dict[str, int] = field(default_factory=dict)


def xsmb_category(column: str) -> tuple[str, int]:
    if column == "special":
        return "DB", 1
    group, _, position = column.partition("_")
    return "G" + group.removeprefix("prize"), int(position or 1)


def read_xsmb(root: Path) -> list[TraditionalDraw]:
    path = root / "data" / "xsmb.csv"
    out = []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [name for name in PRIZE_FIELDS if name not in (reader.fieldnames or [])]
        if missing:
            raise ReadModelError(f"{path.name}: thiếu cột {missing}")
        for row in reader:
            draw = TraditionalDraw("xsmb", "", row["date"], "canonical", "data/xsmb.csv")
            for column in PRIZE_FIELDS:
                category, position = xsmb_category(column)
                draw.prizes.append((category, position, row[column].strip()))
            out.append(draw)
    return out


def read_region(root: Path, lottery: str) -> list[TraditionalDraw]:
    path = root / "data" / "regions" / REGION_FILES[lottery]
    draws: dict[tuple[str, str], TraditionalDraw] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row["date"], row["province"])
            if key not in draws:
                draws[key] = TraditionalDraw(lottery, row["province"], row["date"], row["source"],
                                             f"data/regions/{REGION_FILES[lottery]}")
            category = REGIONAL_PRIZES.get(row["prize"])
            if category is None:
                raise ReadModelError(f"{path.name}: giải lạ {row['prize']!r}")
            draws[key].prizes.append((category, int(row["position"]), row["value"].strip()))
    return [draws[key] for key in sorted(draws)]


def _jsonl(path: Path) -> Iterator[dict]:
    if not path.exists():
        return
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                LOG.warning("%s:%d: dòng không phải JSON, bỏ qua", path.name, number)
                continue
            if isinstance(row, dict):
                yield row


def _source_rank(source: str) -> int:
    return 3 if source.startswith("vietlott") else 2 if source.startswith("canonical") else 1


def _excluded(seed_dir: Path) -> dict[str, set[int]]:
    path = seed_dir / "exclusions.json"
    out: dict[str, set[int]] = {}
    if path.exists():
        for entry in json.loads(path.read_text(encoding="utf-8")):
            out.setdefault(entry["product"], set()).add(int(entry["draw_id"]))
    return out


def _record(game: str, row: dict):
    from vlm.database.schema import DrawRecord
    if "game_type" in row:
        return DrawRecord.model_validate(row)
    return DrawRecord.from_legacy(game, row)


def read_vietlott(root: Path, warnings: list[str]) -> list[VietlottDraw]:
    data = root / "vietlott" / "data"
    seed_dir = data / "seed"
    excluded = _excluded(seed_dir)
    draws: dict[tuple[str, int], VietlottDraw] = {}

    def add(game: str, row: dict, source_file: str) -> None:
        try:
            record = _record(game, row)
        except (ValueError, TypeError, KeyError) as error:
            warnings.append(f"{source_file}: {game} kỳ {row.get('id', row.get('draw_id'))} không hợp lệ ({error})")
            return
        if record.draw_id in excluded.get(game, set()):
            return
        candidate = VietlottDraw(game, record.draw_id, record.draw_date.date().isoformat(),
                                 tuple(int(x) for x in record.winning_numbers), record.bonus_number,
                                 str(record.source), source_file)
        for tier, value in (("jackpot1", record.jackpot1_value), ("jackpot2", record.jackpot2_value)):
            if value is not None:
                candidate.pots[tier] = value
        for tier, value in (("jackpot1", record.jackpot1_winners), ("jackpot2", record.jackpot2_winners)):
            if value is not None:
                candidate.winners[tier] = value
        for tier, value in ((record.sub_prizes_json or {}).get("winners") or {}).items():
            if isinstance(value, int):
                candidate.winners.setdefault(tier, value)
        key = (game, record.draw_id)
        old = draws.get(key)
        if old is None:
            draws[key] = candidate
            return
        same = (old.draw_date, old.numbers, old.bonus) == (candidate.draw_date, candidate.numbers, candidate.bonus)
        if not same:
            warnings.append(f"{game} kỳ {record.draw_id}: {old.source} và {candidate.source} khác nhau")
        keep, other = (candidate, old) if _source_rank(candidate.source) >= _source_rank(old.source) else (old, candidate)
        if same:
            keep.winners = {**other.winners, **keep.winners}
            keep.pots = {**other.pots, **keep.pots}
        draws[key] = keep

    for game in VIETLOTT_GAMES:
        for row in _jsonl(seed_dir / VIETLOTT_SEEDS[game]):
            add(game, row, f"vietlott/data/seed/{VIETLOTT_SEEDS[game]}")
    for row in _jsonl(data / "results" / "results.jsonl"):
        if row.get("game_type") in VIETLOTT_GAMES:
            add(row["game_type"], row, "vietlott/data/results/results.jsonl")
    corrections = seed_dir / "corrections.json"
    if corrections.exists():
        for fix in json.loads(corrections.read_text(encoding="utf-8")).get("corrections", []):
            stored = draws.get((fix["game"], int(fix["draw_id"])))
            if stored is None or _source_rank(stored.source) == 3:
                continue
            stored.draw_date, stored.numbers = fix["draw_date"], tuple(sorted(int(n) for n in fix["numbers"]))
            stored.bonus, stored.source = fix.get("bonus"), "correction"
    for game in VIETLOTT_GAMES:
        for row in _jsonl(seed_dir / f"prizes_{game}.jsonl"):
            draw = draws.get((game, int(row.get("draw_id", 0))))
            if draw is None or str(row.get("draw_date")) != draw.draw_date:
                continue
            for tier, value in (row.get("winners") or {}).items():
                if isinstance(value, int):
                    draw.winners.setdefault(tier, value)
            for tier, value in (row.get("jackpot_pots") or {}).items():
                if isinstance(value, int):
                    draw.pots.setdefault(tier, value)
    return [draws[key] for key in sorted(draws)]


def prize_row(draw_key: str, category: str, position: int, number: str) -> tuple:
    if not number.isdigit() or len(number) < 2:
        raise ReadModelError(f"{draw_key} {category}{position}: giá trị {number!r} không phải dãy số")
    tail = int(number[-2:])
    three = int(number[-3:]) if len(number) >= 3 else None
    return draw_key, category, position, number, len(number), tail, three, tail // 10, tail % 10


def number_ref_rows() -> list[tuple]:
    rows = []
    for n in range(100):
        head, tail = divmod(n, 10)
        rows.append((n, f"{n:02d}", head, tail, head + tail, (head + tail) % 10, n % 2, int(n >= 50),
                     int(head == tail), int(abs(head - tail) == 5), tail * 10 + head))
    return rows


def git_commit(root: Path) -> str:
    try:
        result = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True,
                                timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() or "unknown"


def _weekday(day: str) -> int:
    return date.fromisoformat(day).weekday()


def populate(connection: sqlite3.Connection, root: Path) -> dict:
    warnings: list[str] = []
    connection.executescript(SCHEMA)
    counts: dict[str, int] = {}
    last: dict[str, str] = {}
    traditional = [*read_xsmb(root), *read_region(root, "xsmt"), *read_region(root, "xsmn")]
    index: dict[tuple[str, str], int] = {}
    seen: set[str] = set()
    for draw in sorted(traditional, key=lambda d: (d.lottery_type, d.province, d.draw_date)):
        key = f"{draw.lottery_type}:{draw.province}:{draw.draw_date}"
        if key in seen:
            raise ReadModelError(f"kỳ trùng {key}")
        seen.add(key)
        slot = (draw.lottery_type, draw.province)
        index[slot] = index.get(slot, 0) + 1
        station = venue_for(draw.draw_date) if draw.lottery_type == "xsmb" else draw.province
        connection.execute("INSERT INTO draw VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                           (key, draw.lottery_type, REGION_NAMES[draw.lottery_type], draw.province, station, None,
                            draw.draw_date, _weekday(draw.draw_date), index[slot], "final", draw.source,
                            draw.source_file))
        connection.executemany("INSERT INTO prize_result VALUES (?,?,?,?,?,?,?,?,?)",
                               [prize_row(key, *prize) for prize in draw.prizes])
        counts[draw.lottery_type] = counts.get(draw.lottery_type, 0) + 1
        last[draw.lottery_type] = max(last.get(draw.lottery_type, ""), draw.draw_date)
    order: dict[str, int] = {}
    for draw in read_vietlott(root, warnings):
        key = f"{draw.game}:{draw.draw_id}"
        order[draw.game] = order.get(draw.game, 0) + 1
        connection.execute("INSERT INTO draw VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                           (key, draw.game, "Vietlott", "", "", draw.draw_id, draw.draw_date,
                            _weekday(draw.draw_date), order[draw.game], "final", draw.source, draw.source_file))
        numbers = [(key, i, n, 0) for i, n in enumerate(draw.numbers)]
        if draw.bonus is not None:
            numbers.append((key, len(draw.numbers), draw.bonus, 1))
        connection.executemany("INSERT INTO vietlott_numbers VALUES (?,?,?,?)", numbers)
        tiers = sorted(set(draw.winners) | set(draw.pots))
        connection.executemany("INSERT INTO vietlott_prize VALUES (?,?,?,?)",
                               [(key, t, draw.winners.get(t), draw.pots.get(t)) for t in tiers])
        counts[draw.game] = counts.get(draw.game, 0) + 1
        last[draw.game] = max(last.get(draw.game, ""), draw.draw_date)
    connection.executemany("INSERT INTO number_ref VALUES (?,?,?,?,?,?,?,?,?,?,?)", number_ref_rows())
    info = {
        "schema_version": str(SCHEMA_VERSION),
        "source_commit": git_commit(root),
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": json.dumps(counts, sort_keys=True),
        "last_dates": json.dumps(last, sort_keys=True),
        "warnings": json.dumps(warnings[:200], ensure_ascii=False),
    }
    connection.executemany("INSERT INTO build_info VALUES (?,?)", sorted(info.items()))
    return info


def build(out: Path, root: Path = REPO_ROOT) -> dict:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    handle, temporary = tempfile.mkstemp(prefix=out.name + ".", suffix=".tmp", dir=out.parent)
    os.close(handle)
    try:
        connection = sqlite3.connect(temporary)
        try:
            with connection:
                info = populate(connection, Path(root))
        finally:
            connection.close()
        os.replace(temporary, out)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    LOG.info("read model %s dựng trong %.1f s: %s", out, time.perf_counter() - started, info["counts"])
    return info


def open_read_only(path: Path) -> sqlite3.Connection:
    path = Path(path)
    if not path.is_file():
        raise ReadModelError(f"chưa có read model ở {path}")
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    version = connection.execute("SELECT value FROM build_info WHERE key = 'schema_version'").fetchone()
    if version is None or int(version[0]) != SCHEMA_VERSION:
        connection.close()
        raise ReadModelError(f"read model {path} khác phiên bản {SCHEMA_VERSION}; dựng lại")
    return connection


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    info = build(args.out, args.root)
    print(json.dumps({k: info[k] for k in ("source_commit", "counts", "last_dates")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
