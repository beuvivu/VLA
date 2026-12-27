from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from chatbot.ledgers import REGION_FILES, ReadModelError, TraditionalDraw, read_region, read_xsmb
from core import regional_domain, xsmb_domain
from core.atomic_io import write_text_unless_only_stamps
from core.paths import REPO_ROOT
from core.time_policy import closed_days
from core.xsmb_schedule import venue_for

VERSION = 1
TRADITIONAL_FILE = "chat-traditional.json"
LOTTERY_NAMES = {"xsmb": "XSMB", "xsmt": "XSMT", "xsmn": "XSMN"}


def _rates(lottery: str) -> dict:
    domain = xsmb_domain if lottery == "xsmb" else regional_domain
    return {"loto": float(domain.LOTO_BASELINE_RATE), "pair": float(domain.PAIR_COOCCURRENCE_RATE),
            "special": float(xsmb_domain.DE_BASELINE_RATE)}


def _layout(draw: TraditionalDraw) -> list[list]:
    return [[category, position, len(number)] for category, position, number in sorted(draw.prizes)]


def lottery_payload(lottery: str, draws: list[TraditionalDraw]) -> dict:
    if not draws:
        raise ReadModelError(f"chưa có kỳ nào của {lottery}")
    ordered = sorted(draws, key=lambda d: (d.draw_date, d.province))
    layout = _layout(ordered[0])
    names = sorted({d.province for d in ordered})
    where = {name: i for i, name in enumerate(names)}
    dates, provinces, digits = [], [], []
    for draw in ordered:
        if _layout(draw) != layout:
            raise ReadModelError(f"{lottery} {draw.province} {draw.draw_date}: bố cục giải khác kỳ đầu")
        text = "".join(number for _, _, number in sorted(draw.prizes))
        if not text.isdigit():
            raise ReadModelError(f"{lottery} {draw.province} {draw.draw_date}: có ô không phải chữ số")
        dates.append(draw.draw_date)
        provinces.append(where[draw.province])
        digits.append(text)
    out = {"name": LOTTERY_NAMES[lottery], "rates": _rates(lottery), "layout": layout, "provinces": names,
           "dates": dates, "province_of": provinces, "digits": digits}
    if lottery == "xsmb":
        venues = [venue_for(day) for day in dates]
        out["stations"] = sorted(set(venues))
        out["station_of"] = [out["stations"].index(v) for v in venues]
    return out


def traditional_payload(root: Path) -> dict:
    lotteries = {"xsmb": lottery_payload("xsmb", read_xsmb(root))}
    for lottery in ("xsmt", "xsmn"):
        if (root / "data" / "regions" / REGION_FILES[lottery]).is_file():
            lotteries[lottery] = lottery_payload(lottery, read_region(root, lottery))
    first = lotteries["xsmb"]["dates"][0]
    return {"version": VERSION, "closed": sorted(day for day in closed_days() if day >= first),
            "lotteries": lotteries}


def _dump(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


def write(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text_unless_only_stamps(path, _dump(payload), ())
    return path


def write_traditional(docs_dir: Path, root: Path = REPO_ROOT) -> Path:
    return write(Path(docs_dir) / "assets" / TRADITIONAL_FILE, traditional_payload(Path(root)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docs", type=Path, default=REPO_ROOT / "docs")
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)
    print(write_traditional(args.docs, args.root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
