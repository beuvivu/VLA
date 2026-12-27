from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from chatbot import tools
from chatbot.analytics import Analytics
from chatbot.read_model import build, open_read_only
from chatbot_helpers import make_repo


@pytest.fixture(scope="module")
def analytics(tmp_path_factory: pytest.TempPathFactory) -> Analytics:
    base = tmp_path_factory.mktemp("chatbot-tools")
    build(base / "bot.sqlite", make_repo(base / "repo"))
    connection = open_read_only(base / "bot.sqlite")
    yield Analytics(connection)
    connection.close()


def test_every_tool_publishes_a_schema_an_llm_can_call() -> None:
    schemas = tools.schemas()
    assert [s["name"] for s in schemas] == list(tools.TOOLS)
    assert len(schemas) == 12
    for schema in schemas:
        assert schema["description"] and schema["input_schema"]["type"] == "object"
        json.dumps(schema)


def test_a_missing_window_falls_back_to_thirty_draws_and_says_so(analytics: Analytics) -> None:
    answer = tools.dispatch(analytics, "frequency_rank", {"k": 3})
    assert answer["ok"] and answer["result"]["meta"]["draws"] == 30
    assert answer["defaults"] == ["khoảng thời gian: 30 kỳ gần nhất (mặc định)"]
    explicit = tools.dispatch(analytics, "frequency_rank", {"k": 3, "window": {"days": 10}})
    assert explicit["defaults"] == [] and explicit["result"]["meta"]["draws"] == 10


@pytest.mark.parametrize("name,arguments", [
    ("frequency_rank", {"sql": "DROP TABLE draw"}),
    ("frequency_rank", {"k": 1000}),
    ("frequency_rank", {"lottery": "keno"}),
    ("number_profile", {"numbers": []}),
    ("get_results", {"date": "27/12/2026"}),
    ("frequency_rank", {"window": {"days": -1}}),
])
def test_arguments_outside_the_schema_are_refused_before_any_query(analytics: Analytics, name, arguments) -> None:
    answer = tools.dispatch(analytics, name, arguments)
    assert answer == {"ok": False, "tool": name, "error": answer["error"]}
    assert answer["error"].startswith("tham số không hợp lệ")


def test_an_unknown_tool_is_refused(analytics: Analytics) -> None:
    assert tools.dispatch(analytics, "run_sql", {})["ok"] is False


def test_a_domain_refusal_reaches_the_caller_in_words(analytics: Analytics) -> None:
    answer = tools.dispatch(analytics, "frequency_rank", {"lottery": "xsmb", "province": "Long An"})
    assert answer["ok"] is False and "XSMB" in answer["error"]


def test_an_internal_error_is_logged_and_never_guessed(analytics: Analytics, monkeypatch: pytest.MonkeyPatch,
                                                         caplog: pytest.LogCaptureFixture) -> None:
    def broken(*args, **kwargs):
        raise RuntimeError("hỏng")

    monkeypatch.setattr(analytics, "head_tail", broken)
    with caplog.at_level(logging.ERROR, logger="chatbot.tools"):
        answer = tools.dispatch(analytics, "head_tail", {})
    assert answer == {"ok": False, "tool": "head_tail", "error": "lỗi nội bộ khi tính; đã ghi nhật ký"}
    assert "head_tail" in caplog.text


def test_compare_needs_two_explicit_windows(analytics: Analytics) -> None:
    answer = tools.dispatch(analytics, "compare_periods", {"first": {}, "second": {"draws": 5}})
    assert answer["ok"] is False
    good = tools.dispatch(analytics, "compare_periods",
                          {"first": {"end": "2026-02-09"}, "second": {"start": "2026-02-10"}, "k": 2})
    assert good["ok"] and len(good["result"]["items"]) == 2


def test_every_tool_answers_with_its_defaults(analytics: Analytics) -> None:
    required = {"number_profile": {"numbers": [27]},
                "compare_periods": {"first": {"end": "2026-02-09"}, "second": {"start": "2026-02-10"}}}
    for name in tools.TOOLS:
        answer = tools.dispatch(analytics, name, required.get(name, {}))
        assert answer["ok"], (name, answer)
        json.dumps(answer, ensure_ascii=False)


def test_the_read_model_command_builds_and_reports(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    from chatbot.read_model import main
    root = make_repo(tmp_path / "repo")
    assert main(["--out", str(tmp_path / "x.sqlite"), "--root", str(root)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert json.loads(printed["counts"])["xsmb"] == 60
