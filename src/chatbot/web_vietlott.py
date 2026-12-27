from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from chatbot.analytics import Analytics
from chatbot.read_model import read_vietlott
from chatbot.web_data import VERSION, write
from core.paths import REPO_ROOT
from vietlott_engine.core.games import get_game

LOG = logging.getLogger("chatbot.web_vietlott")

VIETLOTT_FILE = "chat-vietlott.json"
GAMES = ("mega645", "power655", "lotto535")
GAME_NAMES = {"mega645": "Mega 6/45", "power655": "Power 6/55", "lotto535": "Lotto 5/35"}


def vietlott_payload(root: Path) -> dict:
    warnings: list[str] = []
    by_game: dict[str, list] = {game: [] for game in GAMES}
    for draw in read_vietlott(root, warnings):
        prizes = {tier: [draw.winners.get(tier), draw.pots.get(tier)]
                  for tier in sorted(set(draw.winners) | set(draw.pots))}
        by_game[draw.game].append([draw.draw_id, draw.draw_date, list(draw.numbers), draw.bonus, prizes])
    for warning in warnings:
        LOG.warning("%s", warning)
    games = {}
    odds = Analytics(None)
    for game in GAMES:
        spec = get_game(game)
        games[game] = {"name": GAME_NAMES[game], "pool": int(spec.pool_size), "pick": int(spec.pick),
                       "bonus_pool": int(spec.bonus_pool_size or spec.pool_size) if spec.has_bonus else None,
                       "odds": odds.vietlott_odds(game), "draws": sorted(by_game[game])}
    return {"version": VERSION, "games": games}


def write_vietlott(docs_dir: Path, root: Path = REPO_ROOT) -> Path:
    return write(Path(docs_dir) / "assets" / VIETLOTT_FILE, vietlott_payload(Path(root)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docs", type=Path, default=REPO_ROOT / "docs")
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    print(write_vietlott(args.docs, args.root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
