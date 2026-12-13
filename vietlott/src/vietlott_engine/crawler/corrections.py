from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from pathlib import Path

from vietlott_engine.core.games import GAMES, GameCode, get_game
from vietlott_engine.core.models import Draw
from vietlott_engine.crawler.plausibility import implausible

CORRECTIONS_FILE = "corrections.json"
SOURCE = "correction"
MIN_EVIDENCE = 2
FIELDS = {"game", "draw_id", "draw_date", "numbers", "bonus", "registered_on", "reason", "evidence"}


def _entry(item: object) -> Draw:
    if not isinstance(item, dict) or set(item) != FIELDS:
        raise ValueError("a correction needs exactly the fields " + ", ".join(sorted(FIELDS)))
    if item["game"] not in GAMES:
        raise ValueError(f"unknown game {item['game']!r}")
    if not isinstance(item["reason"], str) or not item["reason"].strip():
        raise ValueError("a correction needs a reason")
    date.fromisoformat(item["registered_on"])
    evidence = item["evidence"]
    if not isinstance(evidence, list) or not all(
            isinstance(e, dict) and isinstance(e.get("source"), str) and isinstance(e.get("url"), str)
            and e["url"].startswith("https://") and isinstance(e.get("checked_on"), str) for e in evidence):
        raise ValueError("each piece of evidence needs a source, an https url and the day it was checked")
    if len({e["source"] for e in evidence}) < MIN_EVIDENCE:
        raise ValueError(f"a correction needs {MIN_EVIDENCE} independent sources")
    return Draw(game=item["game"], draw_id=item["draw_id"], draw_date=date.fromisoformat(item["draw_date"]),
                numbers=item["numbers"], bonus=item["bonus"], source=SOURCE)


def load_corrections(seed_dir: Path | None) -> dict[GameCode, list[Draw]]:
    path = Path(seed_dir) / CORRECTIONS_FILE if seed_dir is not None else None
    if path is None or not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("version") != 1 or not isinstance(raw.get("corrections"), list):
        raise ValueError(f"{path} is not a version 1 corrections file")
    grouped: dict[GameCode, dict[int, Draw]] = defaultdict(dict)
    for item in raw["corrections"]:
        draw = _entry(item)
        if draw.draw_id in grouped[draw.game]:
            raise ValueError(f"{draw.game.value} #{draw.draw_id} is corrected twice")
        grouped[draw.game][draw.draw_id] = draw
    result = {}
    for game, by_id in grouped.items():
        draws = [by_id[i] for i in sorted(by_id)]
        spec = get_game(game)
        for before, after in zip(draws, draws[1:]):
            reason = implausible(spec, after, before)
            if reason is not None:
                raise ValueError(f"corrections contradict the draw calendar: {reason}")
        result[game] = draws
    return result
