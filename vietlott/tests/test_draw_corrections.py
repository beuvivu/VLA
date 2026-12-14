import asyncio
import json
from datetime import date
from pathlib import Path

import pytest

from vietlott_engine.core.games import GAMES, GameCode, get_game
from vietlott_engine.core.models import Draw
from vietlott_engine.crawler.corrections import CORRECTIONS_FILE, load_corrections
from vietlott_engine.crawler.pipeline import SyncPipeline
from vietlott_engine.crawler.plausibility import implausible
from vietlott_engine.crawler.sources.base import DrawSource, FetchResult
from vietlott_engine.crawler.sources.fallback import FallbackDrawSource
from vietlott_engine.crawler.sources.mirror import MIRROR_FILES, parse_jsonl
from vietlott_engine.crawler.storage import InMemoryRepository

SEED = Path(__file__).resolve().parents[1] / "data" / "seed"
MEGA = get_game("mega645")


def _mega(draw_id, day, numbers, source="mirror", jackpot=None):
    return Draw(game="mega645", draw_id=draw_id, draw_date=date.fromisoformat(day), numbers=numbers,
                source=source, jackpot1_value=jackpot)


ANCHOR = _mega(1597, "2026-12-04", (13, 23, 30, 32, 33, 40), "github_mirror", 31440357500)
TRUE_TAIL = [
    _mega(1598, "2026-12-06", (14, 26, 27, 29, 30, 39)),
    _mega(1599, "2026-12-09", (20, 22, 30, 33, 34, 44)),
    _mega(1600, "2026-12-11", (3, 8, 9, 13, 15, 38)),
    _mega(1601, "2026-12-13", (15, 29, 33, 37, 42, 43)),
]
SHIFTED_TAIL = [
    _mega(1598, "2026-12-04", (13, 23, 30, 32, 33, 40), "xskt"),
    _mega(1599, "2026-12-06", (14, 26, 27, 29, 30, 39), "xskt"),
    _mega(1600, "2026-12-09", (20, 22, 30, 33, 34, 44), "xskt"),
]


class _Fixed(DrawSource):
    def __init__(self, name, draws):
        self.name = name
        self.draws = draws

    async def fetch(self, spec, since_id=None):
        return FetchResult(draws=[d for d in self.draws if since_id is None or d.draw_id > since_id])


def test_a_second_draw_on_the_same_day_cannot_follow_a_once_a_day_game():
    assert implausible(MEGA, SHIFTED_TAIL[0], ANCHOR) is not None
    assert implausible(MEGA, TRUE_TAIL[0], ANCHOR) is None
    assert implausible(MEGA, _mega(1599, "2026-12-06", TRUE_TAIL[0].numbers), ANCHOR) is not None
    assert implausible(MEGA, _mega(1598, "2026-12-05", TRUE_TAIL[0].numbers), ANCHOR) is not None
    assert implausible(MEGA, _mega(1598, "2026-12-02", TRUE_TAIL[0].numbers), ANCHOR) is not None
    assert implausible(MEGA, _mega(1598, "2026-12-07", TRUE_TAIL[0].numbers), ANCHOR) is not None


def test_a_gap_fill_must_also_fit_before_the_next_stored_draw():
    assert implausible(MEGA, TRUE_TAIL[0], ANCHOR, TRUE_TAIL[1]) is None
    assert implausible(MEGA, _mega(1598, "2026-12-09", TRUE_TAIL[0].numbers), ANCHOR, TRUE_TAIL[1]) is not None


def test_lotto_535_holds_two_draws_a_day_but_not_three():
    lotto = get_game("lotto535")
    first = Draw(game="lotto535", draw_id=10, draw_date=date(2026, 12, 13), numbers=(1, 2, 3, 4, 5), bonus=6)
    second = first.model_copy(update={"draw_id": 11})
    third = first.model_copy(update={"draw_id": 12})
    assert implausible(lotto, second, first) is None
    assert implausible(lotto, third, first) is not None


@pytest.mark.parametrize("code", list(MIRROR_FILES))
def test_every_bundled_draw_fits_the_calendar_of_its_game(code):
    spec = get_game(code)
    draws = parse_jsonl((SEED / MIRROR_FILES[code]).read_text(encoding="utf-8"), spec, None, "seed").draws
    assert len(draws) > 500
    draws.sort(key=lambda d: d.draw_id)
    assert [d.draw_id for d in draws if implausible(spec, d, None) is not None] == []
    assert [(a.draw_id, b.draw_id) for a, b in zip(draws, draws[1:]) if implausible(spec, b, a)] == []


def test_the_chain_takes_the_first_source_whose_draw_fits_the_calendar():
    repo = InMemoryRepository([ANCHOR])
    chain = FallbackDrawSource([_Fixed("xskt", SHIFTED_TAIL), _Fixed("github_mirror", TRUE_TAIL)])
    report = asyncio.run(SyncPipeline(chain, repo).run(MEGA))
    stored = {d.draw_id: (str(d.draw_date), d.numbers) for d in repo.load("mega645")}
    assert stored == {d.draw_id: (str(d.draw_date), d.numbers) for d in [ANCHOR, *TRUE_TAIL]}
    assert report.implausible_ids == [] and chain.name == "auto:github_mirror"


def test_a_lone_source_that_numbers_a_draw_twice_fails_the_sync_and_adds_nothing():
    from vietlott_engine.core.exceptions import SourceError

    repo = InMemoryRepository([ANCHOR])
    with pytest.raises(SourceError, match="#1598 that fits the draw calendar after #1597"):
        asyncio.run(SyncPipeline(FallbackDrawSource([_Fixed("xskt", SHIFTED_TAIL)]), repo).run(MEGA))
    assert [d.draw_id for d in repo.load("mega645")] == [1597]


def test_the_pipeline_keeps_calendar_breaking_draws_out_and_reports_them():
    repo = InMemoryRepository([ANCHOR])
    report = asyncio.run(SyncPipeline(_Fixed("xskt", SHIFTED_TAIL), repo).run(MEGA))
    assert [d.draw_id for d in repo.load("mega645")] == [1597]
    assert report.implausible_ids == [1598, 1599, 1600]


def test_a_full_official_refresh_is_not_held_to_the_calendar():
    official = [d.model_copy(update={"source": "vietlott"}) for d in SHIFTED_TAIL]
    repo = InMemoryRepository([ANCHOR])
    report = asyncio.run(SyncPipeline(_Fixed("vietlott", official), repo).run(MEGA, full_refresh=True))
    assert [d.draw_id for d in repo.load("mega645")] == [1597, 1598, 1599, 1600]
    assert report.implausible_ids == []


def test_the_committed_corrections_restore_the_mega_tail_from_two_sources():
    fixes = load_corrections(SEED)
    assert list(fixes) == [GameCode.MEGA_645]
    got = [(d.draw_id, str(d.draw_date), d.numbers, d.source) for d in fixes[GameCode.MEGA_645]]
    assert got == [(d.draw_id, str(d.draw_date), d.numbers, "correction") for d in TRUE_TAIL[:3]]
    chain = [ANCHOR, *fixes[GameCode.MEGA_645], TRUE_TAIL[3]]
    assert [b.draw_id for a, b in zip(chain, chain[1:]) if implausible(MEGA, b, a)] == []
    raw = json.loads((SEED / CORRECTIONS_FILE).read_text(encoding="utf-8"))
    assert all(len({e["source"] for e in item["evidence"]}) >= 2 for item in raw["corrections"])


def _write(tmp_path, entries):
    (tmp_path / CORRECTIONS_FILE).write_text(json.dumps({"version": 1, "corrections": entries}), encoding="utf-8")
    return tmp_path


def _entry(draw_id=1598, day="2026-12-06", sources=("a", "b")):
    return {"game": "mega645", "draw_id": draw_id, "draw_date": day, "numbers": [14, 26, 27, 29, 30, 39],
            "bonus": None, "registered_on": "2026-12-14", "reason": "test",
            "evidence": [{"source": s, "url": f"https://example.test/{s}", "checked_on": "2026-12-14"} for s in sources]}


@pytest.mark.parametrize(("entries", "message"), [
    ([_entry(sources=("a",))], "independent sources"),
    ([_entry(sources=("a", "a"))], "independent sources"),
    ([_entry(), _entry()], "corrected twice"),
    ([_entry(1598, "2026-12-06"), _entry(1599, "2026-12-06")], "draw calendar"),
    ([{**_entry(), "reason": " "}], "reason"),
])
def test_a_correction_without_two_sources_or_against_the_calendar_is_refused(tmp_path, entries, message):
    with pytest.raises(ValueError, match=message):
        load_corrections(_write(tmp_path, entries))


def test_no_corrections_file_means_no_corrections(tmp_path):
    assert load_corrections(tmp_path) == {} and load_corrections(None) == {}


def _state(tmp_path, draws, seed=SEED):
    from vietlott_engine.api.deps import AppState
    from vietlott_engine.core.config import Settings

    return AppState(Settings(data_dir=tmp_path / "data", product_seed_dir=seed), InMemoryRepository(draws))


def _journal(state):
    from vlm.updates.service import journal_path

    path = journal_path(state)
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_startup_rewrites_the_shifted_mega_tail_once_and_journals_it(tmp_path):
    from vietlott_engine.core.prizes import PrizeRecord
    from vlm.updates.service import replay_results

    state = _state(tmp_path, [ANCHOR, *[d.model_copy(update={"jackpot1_value": 1}) for d in SHIFTED_TAIL], TRUE_TAIL[3]])
    state.repository.upsert_prizes([PrizeRecord(game="mega645", draw_id=1599, draw_date=date(2026, 12, 6),
                                                winners={}, jackpot_pots={"jackpot1": 1}, source="xskt")])
    replay_results(state)
    stored = {d.draw_id: d for d in state.repository.load("mega645")}
    assert [(i, str(stored[i].draw_date), stored[i].numbers) for i in range(1597, 1602)] == \
        [(d.draw_id, str(d.draw_date), d.numbers) for d in [ANCHOR, *TRUE_TAIL]]
    assert [stored[i].jackpot1_value for i in (1598, 1599, 1600)] == [None, None, None]
    assert stored[1597].jackpot1_value == ANCHOR.jackpot1_value
    assert [p.draw_id for p in state.repository.load_prizes("mega645")] == []
    journal = _journal(state)
    assert [(r["draw_id"], r["draw_date"][:10], r["source"]) for r in journal] == \
        [(1598, "2026-12-06", "correction"), (1599, "2026-12-09", "correction"), (1600, "2026-12-11", "correction")]
    restarted = _state(tmp_path, list(state.repository.load("mega645")))
    replay_results(restarted)
    assert len(_journal(restarted)) == 3 and restarted.replay_conflicts == []
    stale_cache = _state(tmp_path, [ANCHOR, *SHIFTED_TAIL, TRUE_TAIL[3]])
    replay_results(stale_cache)
    assert stale_cache.replay_conflicts == [] and len(_journal(stale_cache)) == 3
    assert [str(d.draw_date) for d in stale_cache.repository.load("mega645")][1:4] == ["2026-12-06", "2026-12-09", "2026-12-11"]


def test_a_journal_restored_into_an_empty_database_ends_corrected(tmp_path):
    from vlm.database.schema import DrawRecord
    from vlm.updates.service import _append, replay_results

    writer = _state(tmp_path, [])
    _append(writer, [DrawRecord.from_legacy("mega645", {"id": d.draw_id, "date": str(d.draw_date),
                                                        "result": list(d.numbers), "source": d.source})
                     for d in [ANCHOR, *SHIFTED_TAIL]])
    fresh = _state(tmp_path, [])
    replay_results(fresh)
    assert [(d.draw_id, str(d.draw_date)) for d in fresh.repository.load("mega645")] == \
        [(d.draw_id, str(d.draw_date)) for d in [ANCHOR, *TRUE_TAIL[:3]]]
    again = _state(tmp_path, [])
    replay_results(again)
    assert again.replay_conflicts == [] and len(_journal(again)) == 7


def test_corrections_never_insert_a_missing_draw_or_overrule_the_official_record(tmp_path):
    from vlm.updates.service import replay_results

    official = SHIFTED_TAIL[1].model_copy(update={"source": "vietlott"})
    state = _state(tmp_path, [ANCHOR, official])
    replay_results(state)
    stored = {d.draw_id: d for d in state.repository.load("mega645")}
    assert sorted(stored) == [1597, 1599] and stored[1599] == official and _journal(state) == []


def test_corrections_only_come_from_the_configured_seed_directory(tmp_path):
    from vlm.updates.service import replay_results

    state = _state(tmp_path, [ANCHOR, *SHIFTED_TAIL], seed=tmp_path / "no-seed")
    replay_results(state)
    assert [d.source for d in state.repository.load("mega645")[1:]] == ["xskt"] * 3


def _ledger_entry(target_id, target_day, based_on_id, based_on_day, score=None):
    return {"product": "mega645", "made_at": f"{based_on_day}T13:00:00+00:00", "based_on_id": based_on_id,
            "based_on_date": based_on_day, "target_id": target_id, "digest": f"d{target_id}{target_day}",
            "evidence_valid": True, "pre_draw": True, "target_draw_time": f"{target_day}T18:00:00+07:00",
            "log10_wealth": 0.0, "picks": {"main": [14, 26, 27, 29, 30, 39]}, "ticket": None, "top": {}, "score": score}


def _series(draws):
    from vietlott_engine.core.products import ProductCode
    from vietlott_engine.forecast.data import load_series

    return load_series(ProductCode("mega645"), repository=InMemoryRepository(draws), store=None, seed_dir=None)


def _score(directory, entries, draws):
    from vietlott_engine.forecast.engine import LEDGER, score_ledger

    (directory / LEDGER).write_text("".join(json.dumps(e) + "\n" for e in entries), encoding="utf-8")
    score_ledger(directory, _series(draws))
    return [json.loads(line) for line in (directory / LEDGER).read_text(encoding="utf-8").splitlines()]


def test_a_ticket_is_scored_against_the_draw_held_at_its_target_time(tmp_path):
    entries = [
        _ledger_entry(1598, "2026-12-06", 1597, "2026-12-04",
                      {"draw_id": 1598, "date": "2026-12-04", "components": {}}),
        _ledger_entry(1599, "2026-12-06", 1598, "2026-12-04",
                      {"draw_id": 1599, "date": "2026-12-06", "components": {}}),
        _ledger_entry(1601, "2026-12-11", 1600, "2026-12-09",
                      {"draw_id": 1601, "date": "2026-12-13", "components": {}}),
        _ledger_entry(1602, "2026-12-16", 1601, "2026-12-13"),
        _ledger_entry(1599, "2026-12-06", 1598, "2026-12-06"),
    ]
    rows = _score(tmp_path, entries, [ANCHOR, *TRUE_TAIL])
    assert [(r["score"]["draw_id"], r["score"]["date"]) if r["score"] else None for r in rows] == \
        [(1598, "2026-12-06"), (1598, "2026-12-06"), (1600, "2026-12-11"), None, None]
    assert rows[0]["score"]["components"]["main"]["hits"] == 6


def test_a_postponed_draw_keeps_its_ticket_and_an_earlier_draw_never_scores_it(tmp_path):
    late = _mega(1598, "2026-12-09", TRUE_TAIL[0].numbers)
    entries = [
        _ledger_entry(1598, "2026-12-06", 1597, "2026-12-04"),
        _ledger_entry(1598, "2026-12-06", 1597, "2026-12-04",
                      {"draw_id": 1597, "date": "2026-12-04", "components": {}}),
    ]
    rows = _score(tmp_path, entries, [ANCHOR, late])
    assert [(r["score"]["draw_id"], r["score"]["date"]) for r in rows] == [(1598, "2026-12-09")] * 2
    rows = _score(tmp_path, entries, [ANCHOR])
    assert [r["score"] for r in rows] == [None, None]


def test_the_scoreboard_counts_one_ticket_per_target_time(tmp_path):
    from vietlott_engine.forecast.engine import scoreboard

    entries = [_ledger_entry(1598, "2026-12-06", 1597, "2026-12-04"),
               _ledger_entry(1599, "2026-12-06", 1598, "2026-12-04"),
               _ledger_entry(1600, "2026-12-09", 1599, "2026-12-06")]
    _score(tmp_path, entries, [ANCHOR, *TRUE_TAIL])
    board = scoreboard(tmp_path)[0]
    assert (board["recorded"], board["scored"]) == (2, 2)


def test_every_game_with_a_calendar_is_covered_by_the_guard():
    assert {code for code, spec in GAMES.items() if spec.draw_weekdays} == set(GAMES)
