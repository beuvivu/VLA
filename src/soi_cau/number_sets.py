from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from core import number_reference as nr
from soi_cau.position_bridges import load_draws

ALL = tuple(range(100))
VUONG = (1, 2, 4, 5, 7)
TRON = (0, 3, 6, 8, 9)
CON_GIAP = (
    ("ty", "Tý"), ("suu", "Sửu"), ("dan", "Dần"), ("mao", "Mão"), ("thin", "Thìn"), ("ty2", "Tỵ"),
    ("ngo", "Ngọ"), ("mui", "Mùi"), ("than", "Thân"), ("dau", "Dậu"), ("tuat", "Tuất"), ("hoi", "Hợi"),
)
GAN_MODES = {
    "1": {"label": "Gan cơ bản", "cham": 10, "khac": 10},
    "2": {"label": "Gan khuyến cáo", "cham": 12, "khac": 15},
    "3": {"label": "Gan an toàn", "cham": 15, "khac": 20},
}
DEFAULT_GAN_MODE = "2"
LO_GAN_MIN = 10
DE_GAN_MIN = 150
FIXED_CRITERIA = ("dt", "dx", "dc", "dl", "xt", "xx", "xc", "xl", "tt", "tx", "tc", "tl", "kepbang", "h5")


def head(n: int) -> int:
    return n // 10


def tail(n: int) -> int:
    return n % 10


def tong(n: int) -> int:
    return (n // 10 + n % 10) % 10


def _pick(pred: Callable[[int], bool]) -> list[int]:
    return [n for n in ALL if pred(n)]


def _ints(values: Sequence[str]) -> list[int]:
    return sorted(int(v) for v in values)


def preset_groups() -> list[dict]:
    hieu = [(f"h{k}", f"Hiệu {k}", _pick(lambda n, k=k: abs(head(n) - tail(n)) == k)) for k in range(10)]
    hieu[0] = ("h0", "Hiệu 0 · kép bằng", hieu[0][2])
    hieu[5] = ("h5", "Hiệu 5 · kép lệch", hieu[5][2])
    groups = (
        ("Tài · xỉu · chẵn · lẻ", (
            ("dt", "Đầu tài (5–9)", _pick(lambda n: head(n) >= 5)),
            ("dx", "Đầu xỉu (0–4)", _pick(lambda n: head(n) < 5)),
            ("dc", "Đầu chẵn", _pick(lambda n: head(n) % 2 == 0)),
            ("dl", "Đầu lẻ", _pick(lambda n: head(n) % 2 == 1)),
            ("xt", "Đuôi tài (5–9)", _pick(lambda n: tail(n) >= 5)),
            ("xx", "Đuôi xỉu (0–4)", _pick(lambda n: tail(n) < 5)),
            ("xc", "Đuôi chẵn", _pick(lambda n: tail(n) % 2 == 0)),
            ("xl", "Đuôi lẻ", _pick(lambda n: tail(n) % 2 == 1)),
            ("tt", "Tổng tài (5–9)", _pick(lambda n: tong(n) >= 5)),
            ("tx", "Tổng xỉu (0–4)", _pick(lambda n: tong(n) < 5)),
            ("tc", "Tổng chẵn", _pick(lambda n: tong(n) % 2 == 0)),
            ("tl", "Tổng lẻ", _pick(lambda n: tong(n) % 2 == 1)),
        )),
        ("Kết hợp đầu và đuôi", (
            ("cc", "Chẵn chẵn", _pick(lambda n: head(n) % 2 == 0 and tail(n) % 2 == 0)),
            ("ll", "Lẻ lẻ", _pick(lambda n: head(n) % 2 == 1 and tail(n) % 2 == 1)),
            ("cl", "Chẵn lẻ", _pick(lambda n: head(n) % 2 == 0 and tail(n) % 2 == 1)),
            ("lc", "Lẻ chẵn", _pick(lambda n: head(n) % 2 == 1 and tail(n) % 2 == 0)),
            ("bb", "Bé bé", _pick(lambda n: head(n) < 5 and tail(n) < 5)),
            ("LL", "Lớn lớn", _pick(lambda n: head(n) >= 5 and tail(n) >= 5)),
            ("bL", "Bé lớn", _pick(lambda n: head(n) < 5 and tail(n) >= 5)),
            ("Lb", "Lớn bé", _pick(lambda n: head(n) >= 5 and tail(n) < 5)),
            ("vv", "Vuông vuông", _pick(lambda n: head(n) in VUONG and tail(n) in VUONG)),
            ("rr", "Tròn tròn", _pick(lambda n: head(n) in TRON and tail(n) in TRON)),
            ("vr", "Vuông tròn", _pick(lambda n: head(n) in VUONG and tail(n) in TRON)),
            ("rv", "Tròn vuông", _pick(lambda n: head(n) in TRON and tail(n) in VUONG)),
        )),
        ("Hiệu |đầu − đuôi|", (
            *hieu,
            ("hc", "Hiệu chẵn", _pick(lambda n: abs(head(n) - tail(n)) % 2 == 0)),
            ("hl", "Hiệu lẻ", _pick(lambda n: abs(head(n) - tail(n)) % 2 == 1)),
        )),
        ("Kép · dư chia 3 · trong ngoài", (
            ("kepbang", "Kép bằng", _ints(nr.kep_bang())),
            ("kepam", "Kép âm", _ints(nr.kep_am())),
            ("satkep", "Sát kép", _ints(nr.sat_kep())),
            ("du0", "Chia 3 dư 0", _pick(lambda n: n % 3 == 0)),
            ("du1", "Chia 3 dư 1", _pick(lambda n: n % 3 == 1)),
            ("du2", "Chia 3 dư 2", _pick(lambda n: n % 3 == 2)),
            ("trong", "Dàn trong (25–74)", _pick(lambda n: 25 <= n <= 74)),
            ("ngoai", "Dàn ngoài", _pick(lambda n: n < 25 or n > 74)),
        )),
        ("12 con giáp (số chia 12)", tuple(
            (key, label, _pick(lambda n, r=r: n % 12 == r)) for r, (key, label) in enumerate(CON_GIAP)
        )),
    )
    return [{"title": title, "items": [{"key": k, "label": label, "numbers": nums} for k, label, nums in items]}
            for title, items in groups]


def presets() -> dict[str, list[int]]:
    return {item["key"]: item["numbers"] for group in preset_groups() for item in group["items"]}


def load_history(data_dir: Path) -> tuple[list[str], np.ndarray, np.ndarray]:
    raw = pd.read_csv(data_dir / "xsmb.csv", dtype={"date": str})
    dates, _, values = load_draws(raw)
    return dates, values[:, 0].astype(np.int64), (values % 100).astype(np.int64)


def _gan(hits: np.ndarray) -> np.ndarray:
    rows = hits.shape[0]
    seen = hits[::-1].any(axis=0)
    first = np.argmax(hits[::-1], axis=0)
    return np.where(seen, first, rows).astype(np.int64)


def digit_gans(specials: np.ndarray) -> dict[str, list[int]]:
    two = specials % 100
    heads, tails = two // 10, two % 10
    sums = (heads + tails) % 10
    digits = np.arange(10)
    dau = _gan(heads[:, None] == digits)
    duoi = _gan(tails[:, None] == digits)
    return {
        "dau": dau.tolist(),
        "duoi": duoi.tolist(),
        "tong": _gan(sums[:, None] == digits).tolist(),
        "cham": np.minimum(dau, duoi).tolist(),
    }


def number_gans(present: np.ndarray) -> list[int]:
    return _gan(present).tolist()


def mode_criteria(gans: dict[str, list[int]], mode: str) -> dict[str, list[int]]:
    cfg = GAN_MODES[mode]
    cham = {d for d in range(10) if gans["cham"][d] >= cfg["cham"]}
    dau = {d for d in range(10) if gans["dau"][d] > cfg["khac"]}
    duoi = {d for d in range(10) if gans["duoi"][d] > cfg["khac"]}
    tongs = {d for d in range(10) if gans["tong"][d] > cfg["khac"]}
    return {
        "cham_gan": _pick(lambda n: head(n) in cham or tail(n) in cham),
        "dau_gan": _pick(lambda n: head(n) in dau),
        "duoi_gan": _pick(lambda n: tail(n) in duoi),
        "tong_gan": _pick(lambda n: tong(n) in tongs),
    }


def history_criteria(specials: np.ndarray, loto: np.ndarray) -> dict:
    present = np.zeros((len(loto), 100), dtype=bool)
    present[np.arange(len(loto))[:, None], loto] = True
    lo_gan = number_gans(present)
    de_present = np.zeros((len(specials), 100), dtype=bool)
    de_present[np.arange(len(specials)), specials % 100] = True
    de_gan = number_gans(de_present)
    last_two = present[-2:].all(axis=0) if len(present) >= 2 else np.zeros(100, dtype=bool)
    gans = digit_gans(specials)
    return {
        "lo_gan": [n for n in ALL if lo_gan[n] >= LO_GAN_MIN],
        "lo_lt": [n for n in ALL if last_two[n]],
        "de_gan": [n for n in ALL if de_gan[n] >= DE_GAN_MIN],
        "lo_gan_values": lo_gan,
        "de_gan_values": de_gan,
        "digit_gans": gans,
        "modes": {mode: mode_criteria(gans, mode) for mode in GAN_MODES},
    }


def payload(data_dir: Path) -> dict:
    dates, specials, loto = load_history(data_dir)
    criteria = history_criteria(specials, loto)
    groups = preset_groups()
    by_key = {item["key"]: item for group in groups for item in group["items"]}
    return {
        "as_of": dates[-1],
        "draws": len(dates),
        "presets": groups,
        "fixed": [{"key": key, "label": by_key[key]["label"]} for key in FIXED_CRITERIA],
        "gan_modes": [{"key": key, **cfg} for key, cfg in GAN_MODES.items()],
        "default_gan_mode": DEFAULT_GAN_MODE,
        "lo_gan_min": LO_GAN_MIN,
        "de_gan_min": DE_GAN_MIN,
        "criteria": criteria,
    }
