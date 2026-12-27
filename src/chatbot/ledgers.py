from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from core.xsmb_domain import PRIZE_FIELDS

TRADITIONAL = ("xsmb", "xsmt", "xsmn")
REGION_FILES = {"xsmn": "xsmn.csv", "xsmt": "xsmt.csv"}
REGION_NAMES = {"xsmb": "Miền Bắc", "xsmt": "Miền Trung", "xsmn": "Miền Nam"}
REGIONAL_PRIZES = {"ĐB": "DB", "G.1": "G1", "G.2": "G2", "G.3": "G3", "G.4": "G4", "G.5": "G5", "G.6": "G6",
                   "G.7": "G7", "G.8": "G8"}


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
