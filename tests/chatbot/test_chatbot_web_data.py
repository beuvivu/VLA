from __future__ import annotations

import json
from pathlib import Path

import pytest

from chatbot import web_data, web_vietlott
from chatbot.ledgers import read_xsmb
from chatbot.read_model import build, open_read_only
from chatbot_helpers import make_repo
from privacy_helpers import LEAK_TOKENS
from web.page_output import CHAT_SCRIPTS, attach_chat

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return make_repo(tmp_path_factory.mktemp("chat") / "repo")


def test_every_cell_of_the_browser_file_matches_the_read_model(repo: Path, tmp_path: Path) -> None:
    payload = web_data.traditional_payload(repo)
    build(tmp_path / "bot.sqlite", repo)
    connection = open_read_only(tmp_path / "bot.sqlite")
    for lottery, data in payload["lotteries"].items():
        widths = [cell[2] for cell in data["layout"]]
        for index, (day, code, text) in enumerate(zip(data["dates"], data["province_of"], data["digits"], strict=True)):
            province = data["provinces"][code]
            key = f"{lottery}:{province}:{day}"
            stored = [row[0] for row in connection.execute(
                "SELECT prize_number FROM prize_result WHERE draw_key = ? ORDER BY prize_category, position", (key,))]
            cut, at = [], 0
            for width in widths:
                cut.append(text[at:at + width])
                at += width
            assert cut == stored, (key, index)
        assert data["dates"] == sorted(data["dates"])
    assert payload["lotteries"]["xsmb"]["stations"]
    assert len(payload["lotteries"]["xsmb"]["station_of"]) == len(payload["lotteries"]["xsmb"]["dates"])


def test_the_digits_follow_the_prize_layout_whatever_order_the_ledger_lists_them(repo: Path) -> None:
    draws = read_xsmb(repo)
    reference = web_data.lottery_payload("xsmb", draws)
    for draw in draws:
        draw.prizes.reverse()
    assert web_data.lottery_payload("xsmb", draws) == reference


def test_a_draw_with_a_different_prize_layout_is_refused(repo: Path) -> None:
    draws = read_xsmb(repo)
    draws[3].prizes.pop()
    with pytest.raises(web_data.ReadModelError, match="bố cục giải"):
        web_data.lottery_payload("xsmb", draws)


def test_the_vietlott_file_follows_the_read_model_merge(repo: Path, tmp_path: Path) -> None:
    payload = web_vietlott.vietlott_payload(repo)
    build(tmp_path / "bot.sqlite", repo)
    connection = open_read_only(tmp_path / "bot.sqlite")
    for game, data in payload["games"].items():
        stored = connection.execute(
            "SELECT draw_id, draw_date FROM draw WHERE lottery_type = ? ORDER BY draw_id", (game,)).fetchall()
        assert [(d[0], d[1]) for d in data["draws"]] == [tuple(r) for r in stored]
        for draw in data["draws"]:
            numbers = [row[0] for row in connection.execute(
                "SELECT number FROM vietlott_numbers WHERE draw_key = ? AND is_bonus = 0 ORDER BY ord", (f"{game}:{draw[0]}",))]
            assert draw[2] == numbers
    mega = {d[0]: d for d in payload["games"]["mega645"]["draws"]}
    assert 2 not in mega
    assert mega[4][2] == [40, 41, 42, 43, 44, 45]
    assert payload["games"]["power655"]["bonus_pool"] == 55
    assert payload["games"]["mega645"]["bonus_pool"] is None
    assert payload["games"]["mega645"]["odds"]["tiers"][0]["tier"] == "jackpot1"


def test_the_browser_files_carry_no_source_name_and_no_build_stamp(repo: Path) -> None:
    for payload in (web_data.traditional_payload(repo), web_vietlott.vietlott_payload(repo)):
        text = json.dumps(payload, ensure_ascii=False)
        for token in (*LEAK_TOKENS, "xskt", "nhanaz", "vietlott.vn", "source", "built_at", "commit"):
            assert token not in text


def test_writing_twice_on_the_same_data_leaves_the_same_bytes(repo: Path, tmp_path: Path) -> None:
    first = web_data.write_traditional(tmp_path, repo).read_bytes()
    path = web_data.write_traditional(tmp_path, repo)
    assert path.read_bytes() == first
    assert path.name == web_data.TRADITIONAL_FILE


def test_the_two_commands_write_their_files(repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    assert web_data.main(["--docs", str(tmp_path), "--root", str(repo)]) == 0
    assert web_vietlott.main(["--docs", str(tmp_path), "--root", str(repo)]) == 0
    assert (tmp_path / "assets" / web_data.TRADITIONAL_FILE).is_file()
    assert (tmp_path / "assets" / web_vietlott.VIETLOTT_FILE).is_file()
    assert web_vietlott.VIETLOTT_FILE in capsys.readouterr().out


def test_only_the_home_page_carries_the_chat_and_attaching_twice_changes_nothing(tmp_path: Path) -> None:
    page = "<!doctype html><html><head><title>x</title>\n</head><body><main id=\"app-main\"></main></body></html>"
    home = attach_chat(tmp_path / "index.html", page)
    assert attach_chat(tmp_path / "index.html", home) == home
    assert home.count("data-app-chat") == 1 + len(CHAT_SCRIPTS)
    for name in CHAT_SCRIPTS:
        assert (tmp_path / "assets" / f"{name}.js").is_file()
    assert (tmp_path / "assets" / "home-chat.css").is_file()
    assert attach_chat(tmp_path / "other.html", page) == page
    assert "data-app-chat" not in attach_chat(tmp_path / "other.html", home)


def test_the_published_home_page_loads_the_chat_and_its_data_exists() -> None:
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for name in CHAT_SCRIPTS:
        assert f'src="assets/{name}.js?rev=' in html
    payload = json.loads((ROOT / "docs" / "assets" / web_data.TRADITIONAL_FILE).read_text(encoding="utf-8"))
    canonical = (ROOT / "data" / "xsmb.csv").read_text(encoding="utf-8").strip().splitlines()
    assert payload["lotteries"]["xsmb"]["dates"][-1] == canonical[-1].split(",")[0]
    assert (ROOT / "docs" / "assets" / web_vietlott.VIETLOTT_FILE).is_file()
