import numpy as np
import pytest

from core import number_reference as nr
from soi_cau import number_sets as ns

ALL = range(100)


def _head(n):
    return n // 10


def _tail(n):
    return n % 10


def _sum(n):
    return (n // 10 + n % 10) % 10


DEFINITIONS = {
    "dt": lambda n: _head(n) >= 5, "dx": lambda n: _head(n) <= 4,
    "dc": lambda n: _head(n) in (0, 2, 4, 6, 8), "dl": lambda n: _head(n) in (1, 3, 5, 7, 9),
    "xt": lambda n: _tail(n) >= 5, "xx": lambda n: _tail(n) <= 4,
    "xc": lambda n: _tail(n) in (0, 2, 4, 6, 8), "xl": lambda n: _tail(n) in (1, 3, 5, 7, 9),
    "tt": lambda n: _sum(n) >= 5, "tx": lambda n: _sum(n) <= 4,
    "tc": lambda n: _sum(n) % 2 == 0, "tl": lambda n: _sum(n) % 2 == 1,
    "cc": lambda n: _head(n) % 2 == 0 and _tail(n) % 2 == 0, "ll": lambda n: _head(n) % 2 and _tail(n) % 2,
    "cl": lambda n: _head(n) % 2 == 0 and _tail(n) % 2 == 1, "lc": lambda n: _head(n) % 2 == 1 and _tail(n) % 2 == 0,
    "bb": lambda n: _head(n) < 5 and _tail(n) < 5, "LL": lambda n: _head(n) > 4 and _tail(n) > 4,
    "bL": lambda n: _head(n) < 5 and _tail(n) > 4, "Lb": lambda n: _head(n) > 4 and _tail(n) < 5,
    "vv": lambda n: _head(n) in (1, 2, 4, 5, 7) and _tail(n) in (1, 2, 4, 5, 7),
    "rr": lambda n: _head(n) in (0, 3, 6, 8, 9) and _tail(n) in (0, 3, 6, 8, 9),
    "vr": lambda n: _head(n) in (1, 2, 4, 5, 7) and _tail(n) in (0, 3, 6, 8, 9),
    "rv": lambda n: _head(n) in (0, 3, 6, 8, 9) and _tail(n) in (1, 2, 4, 5, 7),
    **{f"h{k}": (lambda n, k=k: abs(_head(n) - _tail(n)) == k) for k in range(10)},
    "hc": lambda n: abs(_head(n) - _tail(n)) % 2 == 0, "hl": lambda n: abs(_head(n) - _tail(n)) % 2 == 1,
    "kepbang": lambda n: f"{n:02d}" in nr.kep_bang(), "kepam": lambda n: f"{n:02d}" in nr.kep_am(),
    "satkep": lambda n: f"{n:02d}" in nr.sat_kep(),
    "du0": lambda n: n % 3 == 0, "du1": lambda n: n % 3 == 1, "du2": lambda n: n % 3 == 2,
    "trong": lambda n: 25 <= n <= 74, "ngoai": lambda n: not 25 <= n <= 74,
    **{key: (lambda n, r=r: n % 12 == r) for r, key in enumerate(
        ("ty", "suu", "dan", "mao", "thin", "ty2", "ngo", "mui", "than", "dau", "tuat", "hoi"))},
}


def test_every_preset_is_exactly_its_definition():
    presets = ns.presets()
    assert set(presets) == set(DEFINITIONS)
    for key, rule in DEFINITIONS.items():
        assert presets[key] == [n for n in ALL if rule(n)], key


def test_presets_hold_the_counts_and_identities_the_page_prints():
    presets = ns.presets()
    assert [len(presets[k]) for k in ("du0", "du1", "du2")] == [34, 33, 33]
    assert presets["h0"] == presets["kepbang"] == [0, 11, 22, 33, 44, 55, 66, 77, 88, 99]
    assert presets["h5"] == sorted(int(v) for v in nr.kep_lech())
    assert len(presets["satkep"]) == 18 and len(presets["trong"]) == 50
    assert sum(len(presets[k]) for k in ("ty", "suu", "dan", "mao", "thin", "ty2",
                                         "ngo", "mui", "than", "dau", "tuat", "hoi")) == 100
    labels = {item["key"]: item["label"] for group in ns.preset_groups() for item in group["items"]}
    assert labels["tt"] == "Tổng tài (5–9)"
    assert all(key in labels for key in ns.FIXED_CRITERIA)


def _history(rows: int):
    specials = np.full(rows, 12000, dtype=np.int64)
    loto = np.tile(np.arange(27, dtype=np.int64) + 70, (rows, 1)) % 100
    return specials, loto


def test_loto_gan_counts_draws_since_the_last_appearance_and_includes_the_threshold():
    specials, loto = _history(30)
    loto[30 - 1 - ns.LO_GAN_MIN, 0] = 5
    loto[30 - ns.LO_GAN_MIN, 0] = 6
    criteria = ns.history_criteria(specials, loto)
    assert criteria["lo_gan_values"][5] == ns.LO_GAN_MIN
    assert criteria["lo_gan_values"][6] == ns.LO_GAN_MIN - 1
    assert criteria["lo_gan_values"][70] == 0
    assert criteria["lo_gan_values"][3] == 30
    assert 5 in criteria["lo_gan"] and 6 not in criteria["lo_gan"] and 3 in criteria["lo_gan"]
    assert 70 not in criteria["lo_gan"]


def test_back_to_back_loto_needs_both_of_the_two_newest_draws():
    specials, loto = _history(5)
    loto[-1, 0], loto[-2, 0] = 1, 1
    loto[-1, 1], loto[-3, 1] = 2, 2
    loto[-2, 2] = 4
    lo_lt = ns.history_criteria(specials, loto)["lo_lt"]
    assert 1 in lo_lt and 2 not in lo_lt and 4 not in lo_lt


def test_special_gan_reads_the_last_two_digits_of_the_special_prize():
    specials, loto = _history(ns.DE_GAN_MIN + 5)
    specials[4] = 98765
    specials[5] = 11134
    criteria = ns.history_criteria(specials, loto)
    assert criteria["de_gan_values"][65] == ns.DE_GAN_MIN
    assert criteria["de_gan_values"][34] == ns.DE_GAN_MIN - 1
    assert criteria["de_gan_values"][0] == 0
    assert 65 in criteria["de_gan"] and 34 not in criteria["de_gan"]


def test_digit_gans_track_head_tail_sum_and_touch_separately():
    specials = np.array([47, 3, 90, 12], dtype=np.int64) + 100000
    gans = ns.digit_gans(specials)
    assert gans["dau"][1] == 0 and gans["dau"][9] == 1 and gans["dau"][0] == 2 and gans["dau"][4] == 3
    assert gans["duoi"][2] == 0 and gans["duoi"][0] == 1 and gans["duoi"][3] == 2 and gans["duoi"][7] == 3
    assert gans["tong"][3] == 0 and gans["tong"][9] == 1 and gans["tong"][1] == 3
    assert gans["dau"][5] == gans["duoi"][5] == gans["tong"][5] == 4
    assert gans["cham"] == [min(a, b) for a, b in zip(gans["dau"], gans["duoi"], strict=True)]


@pytest.mark.parametrize("mode", sorted(ns.GAN_MODES))
def test_touch_uses_at_least_and_the_other_digits_use_strictly_more(mode):
    cfg = ns.GAN_MODES[mode]
    gans = {key: [0] * 10 for key in ("dau", "duoi", "tong", "cham")}
    gans["cham"][4] = cfg["cham"]
    gans["cham"][6] = cfg["cham"] - 1
    gans["dau"][2] = cfg["khac"]
    gans["dau"][3] = cfg["khac"] + 1
    gans["duoi"][7] = cfg["khac"] + 1
    gans["tong"][9] = cfg["khac"] + 1
    gans["tong"][8] = cfg["khac"]
    sets = ns.mode_criteria(gans, mode)
    assert sets["cham_gan"] == [n for n in ALL if 4 in (_head(n), _tail(n))]
    assert sets["dau_gan"] == list(range(30, 40))
    assert sets["duoi_gan"] == [n for n in ALL if _tail(n) == 7]
    assert sets["tong_gan"] == [n for n in ALL if _sum(n) == 9]


def test_the_three_gan_modes_are_the_thresholds_the_page_prints():
    assert {k: (v["cham"], v["khac"]) for k, v in ns.GAN_MODES.items()} == {"1": (10, 10), "2": (12, 15), "3": (15, 20)}
    assert ns.DEFAULT_GAN_MODE == "2"
