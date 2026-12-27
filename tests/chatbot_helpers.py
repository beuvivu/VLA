from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

from core.xsmb_domain import FIELD_WIDTHS

XSMB_DAYS = 60
PLANTED_HOT = 5
PLANTED_HOT_FROM = 40
PLANTED_COLD = 77
PLANTED_COLD_LAST = 10
FIRST_DAY = date(2026, 1, 1)
REGION_PRIZES = (("ĐB", 1, 6), ("G.1", 1, 5), ("G.2", 1, 5), ("G.3", 2, 5), ("G.4", 7, 5), ("G.5", 1, 4),
                 ("G.6", 3, 4), ("G.7", 1, 3), ("G.8", 1, 2))


def _value(rng: random.Random, width: int, avoid: int) -> str:
    while True:
        text = "".join(rng.choice("0123456789") for _ in range(width))
        if int(text[-2:]) != avoid:
            return text


def xsmb_rows() -> list[dict[str, str]]:
    rng = random.Random(20261227)
    rows = []
    for i in range(XSMB_DAYS):
        row = {"date": (FIRST_DAY + timedelta(days=i)).isoformat()}
        for name, width in FIELD_WIDTHS:
            row[name] = _value(rng, width, PLANTED_COLD)
        if i == PLANTED_COLD_LAST:
            row["prize6_1"] = f"4{PLANTED_COLD:02d}"
        if i >= PLANTED_HOT_FROM:
            row["prize7_1"] = f"{PLANTED_HOT:02d}"
        rows.append(row)
    return rows


def region_rows(region: str, provinces: tuple[str, ...], days: int) -> list[dict[str, str]]:
    rng = random.Random(region)
    rows = []
    for i in range(days):
        day = (FIRST_DAY + timedelta(days=7 * i)).isoformat()
        for province in provinces:
            for prize, count, width in REGION_PRIZES:
                for position in range(1, count + 1):
                    rows.append({"date": day, "region": region, "province": province, "prize": prize,
                                 "position": str(position), "value": _value(rng, width, -1), "source": "fixture",
                                 "fetched_at": "2026-03-01T00:00:00+07:00"})
    return rows


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


MEGA_SEED = [
    {"date": "2026-01-02", "id": "00001", "result": [1, 2, 3, 4, 5, 6], "source": "vietlott.vn"},
    {"date": "2026-01-04", "id": "00002", "result": [7, 8, 9, 10, 11, 12], "source": "vietlott.vn"},
    {"date": "2026-01-07", "id": "00003", "result": [13, 14, 15, 16, 17, 18], "source": "vietlott.vn"},
]
POWER_SEED = [
    {"date": "2026-01-01", "id": "00001", "result": [1, 2, 3, 4, 5, 6, 55], "source": "vietlott.vn"},
    {"date": "2026-01-03", "id": "00002", "result": [10, 20, 30, 40, 50, 55, 1], "source": "vietlott.vn"},
]
LOTTO_SEED = [{"date": "2026-01-01", "id": "00001", "result": [1, 2, 3, 4, 5, 12], "source": "vietlott.vn"}]


def _journal(game: str, draw_id: int, day: str, numbers: list[int], source: str, bonus: int | None = None,
             jackpot: int | None = None, winners: int | None = None) -> dict:
    return {"game_type": game, "draw_id": draw_id, "draw_date": f"{day}T00:00:00+07:00", "winning_numbers": numbers,
            "time_precision": "day", "bonus_number": bonus, "jackpot1_value": jackpot, "jackpot2_value": None,
            "jackpot1_winners": winners, "jackpot2_winners": None, "sub_prizes_json": None, "source": source,
            "source_url": None, "source_sha256": None}


JOURNAL = [
    _journal("mega645", 3, "2026-01-07", [20, 21, 22, 23, 24, 25], "xskt"),
    _journal("mega645", 3, "2026-01-07", [13, 14, 15, 16, 17, 18], "xskt", jackpot=15000000000, winners=2),
    _journal("mega645", 4, "2026-01-09", [30, 31, 32, 33, 34, 35], "xskt"),
    _journal("mega645", 5, "2026-01-11", [36, 37, 38, 39, 40, 41], "xskt"),
    _journal("mega645", 5, "2026-01-11", [36, 37, 38, 39, 40, 42], "nhanaz:x"),
]
CORRECTIONS = {"version": 1, "corrections": [
    {"game": "mega645", "draw_id": 4, "draw_date": "2026-01-09", "numbers": [40, 41, 42, 43, 44, 45], "bonus": None},
    {"game": "mega645", "draw_id": 1, "draw_date": "2026-01-02", "numbers": [40, 41, 42, 43, 44, 45], "bonus": None},
]}
EXCLUSIONS = [{"product": "mega645", "draw_id": 2, "draw_status": "not_confirmed"}]
MEGA_PRIZES = [{"game": "mega645", "draw_id": 1, "draw_date": "2026-01-02", "winners": {"jackpot1": 1, "first": 9},
                "jackpot_pots": {"jackpot1": 12000000000}, "source": "vietlott.vn"}]


def make_repo(root: Path) -> Path:
    _write_csv(root / "data" / "xsmb.csv", xsmb_rows())
    _write_csv(root / "data" / "regions" / "xsmn.csv", region_rows("mn", ("Hồ Chí Minh", "Long An"), 8))
    _write_csv(root / "data" / "regions" / "xsmt.csv", region_rows("mt", ("Đà Nẵng",), 6))
    seed = root / "vietlott" / "data" / "seed"
    _write_jsonl(seed / "power645.jsonl", MEGA_SEED)
    _write_jsonl(seed / "power655.jsonl", POWER_SEED)
    _write_jsonl(seed / "power535.jsonl", LOTTO_SEED)
    _write_jsonl(seed / "prizes_mega645.jsonl", MEGA_PRIZES)
    (seed / "corrections.json").write_text(json.dumps(CORRECTIONS), encoding="utf-8")
    (seed / "exclusions.json").write_text(json.dumps(EXCLUSIONS), encoding="utf-8")
    _write_jsonl(root / "vietlott" / "data" / "results" / "results.jsonl", JOURNAL)
    return root
