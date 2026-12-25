from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

import draw_law_helpers as law
from evaluation import prediction_board as pb
from evaluation.fun_draw_ledger import cutoff_utc
from core.paths import DATA_MOVES
from core.xsmb_domain import LOTO_BASELINE_RATE
from forecast import special_methods

ROOT = Path(__file__).resolve().parents[2]
TARGET = "2026-10-22"
BEFORE = datetime(2026, 10, 21, 13, 0, tzinfo=UTC)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _ranked_csv(rows: list[tuple[str, float]], date: str | None = None) -> str:
    head = ("predict_for_date," if date else "") + "number,prob\n"
    return head + "".join((f"{date}," if date else "") + f"{n},{p}\n" for n, p in rows)


def _method_report(target: str) -> dict:
    codes = "".join(f"{n:02d}" for n in reversed(range(100)))
    level = str(special_methods.DEFAULT_LEVEL)
    return {
        "target_date": target,
        "methods": [{"key": key, "label": label} for key, label, _, _ in special_methods.METHODS],
        "next": {
            "rank": {key: codes[2 * i:2 * i + 128] for i, key in enumerate(special_methods.RANKED)},
            "sets": {"consensus": {level: codes[-72:]}, "union": {level: codes[-96:]}},
            "msme": {"numbers": "010203", "size": 3},
        },
    }


def _data(tmp_path: Path, target: str = TARGET) -> Path:
    data = tmp_path / "data"
    loto = [("05", 0.24), ("75", 0.238)]
    de = [("07", 0.0104), ("54", 0.0103)]
    for mode, rows in (("loto", loto), ("de", de)):
        _write(data / "forecast" / "predict" / f"predict_next_{mode}_top10_{target}.csv", _ranked_csv(rows))
        _write(data / "ai_ml" / "daily" / f"cau_keo_{mode}_top10_{target}.csv", _ranked_csv(rows, target))
        _write(data / "ml" / f"predict_next_{mode}_ml_top10.csv", _ranked_csv(rows, target))
        anchor = (date.fromisoformat(target) - timedelta(days=1)).isoformat()
        _write(data / "soi_cau" / "path_ui" / f"path_manifest_{mode}.json", json.dumps({"anchor_date": anchor}))
        for kind in ("active", "stable"):
            _write(data / "soi_cau" / "path_ui" / f"predict_next_{mode}_{kind}_{anchor}.csv", _ranked_csv(rows))
        base = LOTO_BASELINE_RATE if mode == "loto" else 0.01
        vector = "number,prob\n" + "".join(f"{n:02d},{base}\n" for n in range(100))
        _write(data / "forecast" / "predict" / f"predict_next_{mode}_all_{target}.csv", vector)
    _write(data / "forecast" / "multi_hit" / "vip.json", json.dumps({
        "target_date": target,
        "picks": [{"number": "18", "probability": 0.033}],
        "pairs": {"picks": [{"pair": ["34", "35"]}]},
    }))
    _write(data / "forecast" / "agents" / "report.json", json.dumps({"target_date": target, "modes": {
        m: {"candidate_top5": [{"number": "75", "candidate_probability": 0.24 if m == "loto" else 0.0123}]}
        for m in ("de", "loto")}}))
    _write(data / "soi_cau" / "position_bridges" / "latest.json", json.dumps({"target_date": target, "modes": {
        "lo": {"nhay": 1, "db": False, "best": [{"numbers": ["29", "92"], "streak": 10}]},
        "nhay2": {"nhay": 2, "db": False, "best": [{"numbers": ["66"], "shadow": "11", "streak": 3}]},
        "db": {"nhay": 1, "db": True, "best": [{"numbers": ["49", "94"], "streak": 1}]},
    }}))
    rules = {key: {"kind": kind, "weekday": weekday, "default_weekday": 3 if weekday else None,
                   "groups": [{"key": group, "bridges": 4}]}
             for key, kind, weekday, group in (
                 ("loto", "loto", False, "29,92"), ("hai-nhay", "hai-nhay", False, "05,50"),
                 ("bach-thu", "bach-thu", False, "07,70"), ("loto-theo-thu", "loto", True, "67,76"),
                 ("dac-biet", "dac-biet", False, "46,64"), ("dac-biet-theo-thu", "dac-biet", True, "78,87"),
                 ("bo-so", "bo-so", False, "03,08,30,35,53,58,80,85"))}
    _write(data / "soi_cau" / "bridge_pages" / "latest.json", json.dumps({"target_date": target, "rules": rules}))
    _write(data / "forecast" / "predict" / "fun_draw_next.json", json.dumps({"target_date": target, "rows": [
        {"suffix": "34", "mode": "de", "model_prob": 0.0099},
        {"suffix": "6", "mode": "loto", "model_prob": 0.237},
    ]}))
    _write(data / special_methods.OUT, json.dumps(_method_report(target)))
    return data


def _lists(board: dict) -> dict[str, dict]:
    return {entry["id"]: entry for entry in board["lists"]}


def test_every_published_source_of_the_day_is_on_the_board(tmp_path: Path) -> None:
    board = pb.build_board(_data(tmp_path), TARGET, now=BEFORE)
    assert board["missing"] == []
    assert [entry["id"] for entry in board["lists"]] == [source[0] for source in pb.SOURCES]
    lists = _lists(board)
    assert lists["ensemble-loto"]["items"][0] == {
        "label": "05", "rule": {"on": "loto", "numbers": ["05"], "need": 1}, "prob": 0.24,
        "base": pytest.approx(LOTO_BASELINE_RATE)}
    assert lists["cau-keo-de"]["items"][0]["rule"] == {"on": "special", "numbers": ["07"]}
    assert lists["vip"]["items"][0]["rule"]["need"] == 2
    assert lists["xien"]["items"][0]["rule"] == {"on": "loto", "numbers": ["34", "35"], "all": True}
    assert lists["best-lo"]["items"][0]["rule"] == {"on": "loto", "numbers": ["29", "92"], "need": 1}
    assert lists["best-nhay2"]["items"][0]["rule"] == {"on": "loto", "numbers": ["66"], "need": 2}
    assert lists["best-db"]["items"][0]["rule"] == {"on": "special", "numbers": ["49", "94"]}
    assert lists["bridge-hai-nhay"]["items"][0]["rule"]["need"] == 2
    assert lists["bridge-dac-biet"]["items"][0]["rule"] == {"on": "special_digit", "digits": [4, 6]}
    assert lists["bridge-bo-so"]["items"][0]["rule"]["numbers"] == ["03", "08", "30", "35", "53", "58", "80", "85"]
    fun = lists["fun-draw"]["items"]
    assert [item["rule"]["on"] for item in fun] == ["special", "loto"]
    assert fun[1]["label"] == "06", "số 0 đứng đầu phải giữ"
    assert len(board["vectors"]["loto"]) == len(board["vectors"]["de"]) == 100


def test_each_method_puts_the_set_its_page_opens_with_on_the_board(tmp_path: Path) -> None:
    data = _data(tmp_path)
    report = json.loads((data / special_methods.OUT).read_text(encoding="utf-8"))
    items = _lists(pb.build_board(data, TARGET, now=BEFORE))["special-methods"]["items"]
    assert [item["query"]["pp"] for item in items] == [key for key, _, _, _ in special_methods.METHODS]
    assert len({item["label"] for item in items}) == len(items)
    for item in items:
        key = item["query"]["pp"]
        numbers = special_methods.next_numbers(report, key, special_methods.DEFAULT_LEVEL)
        assert item["query"]["muc"] == special_methods.DEFAULT_LEVEL
        assert item["rule"] == {"on": "special", "numbers": numbers}
        assert item["prob"] is None and item["base"] == pytest.approx(len(numbers) / 100)
        assert item["label"] == f"{special_methods.SHORT[key]} ({len(numbers)} số)"
        assert item["name"] == special_methods.label_of(key)
    assert {len(item["rule"]["numbers"]) for item in items} == {3, special_methods.DEFAULT_LEVEL, 48}


def test_the_backfill_fetches_the_sets_of_the_draw() -> None:
    assert special_methods.OUT.as_posix() in pb.source_files(TARGET)


def test_fair_draw_baselines_match_the_repository_constants() -> None:
    vip = json.loads((ROOT / "data" / "forecast" / "multi_hit" / "vip.json").read_text(encoding="utf-8"))
    assert pb.base_probability({"on": "loto", "numbers": ["18"], "need": 1}) == pytest.approx(LOTO_BASELINE_RATE)
    assert pb.base_probability({"on": "loto", "numbers": ["18"], "need": 2}) == pytest.approx(vip["base_theory"])
    assert pb.base_probability({"on": "loto", "numbers": ["34", "35"], "all": True}) == pytest.approx(
        vip["pairs"]["base_theory"])
    assert pb.base_probability({"on": "loto", "numbers": ["29", "92"], "need": 1}) == pytest.approx(law.EITHER)
    assert pb.base_probability({"on": "special", "numbers": ["49", "94"]}) == pytest.approx(0.02)
    assert pb.base_probability({"on": "special_digit", "digits": [4, 6]}) == pytest.approx(1 - 0.8**2)


@pytest.mark.parametrize("ids,break_source", [
    (("ml-de", "ml-loto"), lambda d: (d / "ml" / "predict_next_de_ml_top10.csv").write_text(
        _ranked_csv([("07", 0.01)], "2026-10-21"), encoding="utf-8")),
    (("vip", "xien"), lambda d: (d / "forecast" / "multi_hit" / "vip.json").write_text(
        json.dumps({"target_date": "2026-10-21", "picks": [{"number": "18"}]}), encoding="utf-8")),
    (("special-methods",), lambda d: (d / special_methods.OUT).write_text(
        json.dumps(_method_report("2026-10-21")), encoding="utf-8")),
    (("path-loto-active",), lambda d: (d / "soi_cau" / "path_ui" / "predict_next_loto_active_2026-10-21.csv").unlink()),
    (("path-de-active", "path-de-stable"), lambda d: (
        (d / "soi_cau" / "path_ui" / "path_manifest_de.json").write_text(json.dumps({"anchor_date": TARGET}), encoding="utf-8"),
        (d / "soi_cau" / "path_ui" / f"predict_next_de_active_{TARGET}.csv").write_text(
            _ranked_csv([("99", 0.0101)]), encoding="utf-8"),
    )),
])
def test_a_source_that_belongs_to_another_draw_is_left_out(tmp_path: Path, ids, break_source) -> None:
    data = _data(tmp_path)
    break_source(data)
    board = pb.build_board(data, TARGET, now=BEFORE)
    missing = {entry["id"] for entry in board["missing"]}
    assert ids[0] in missing
    assert ids[0] not in _lists(board)


def test_weekday_bridges_must_be_for_the_weekday_of_the_draw(tmp_path: Path) -> None:
    friday = "2026-10-23"
    board = pb.build_board(_data(tmp_path, friday), friday, now=BEFORE)
    missing = {entry["id"]: entry["reason"] for entry in board["missing"]}
    assert set(missing) == {"bridge-loto-theo-thu", "bridge-dac-biet-theo-thu"}
    assert all("thứ" in reason for reason in missing.values())
    assert "bridge-loto" in _lists(board), "bảng không theo thứ vẫn giữ"


def test_the_board_freezes_at_ten_past_six_on_the_draw_day(tmp_path: Path) -> None:
    data = _data(tmp_path)
    lock = cutoff_utc(TARGET)
    path = pb.write_board(data, TARGET, now=lock - timedelta(minutes=1))
    assert path is not None and json.loads(path.read_text())["locks_at"] == f"{TARGET}T18:10+07:00"
    written = path.read_bytes()
    (data / "ml" / "predict_next_loto_ml_top10.csv").write_text(
        _ranked_csv([("99", 0.3)], TARGET), encoding="utf-8")
    assert pb.write_board(data, TARGET, now=lock) is None
    assert path.read_bytes() == written, "sau giờ khoá sổ không được đổi"
    path.unlink()
    assert pb.write_board(data, TARGET, now=lock + timedelta(hours=1)) is None
    assert not path.exists(), "sổ dựng khi đã quay không còn là phỏng đoán trước kết quả"


def test_the_board_holds_no_private_token(tmp_path: Path) -> None:
    from privacy_helpers import LEAK_TOKENS

    text = json.dumps(pb.build_board(_data(tmp_path), TARGET, now=BEFORE), ensure_ascii=False)
    assert not [token for token in LEAK_TOKENS if token in text]


def test_the_pipeline_builds_the_board_after_every_page_it_reads() -> None:
    text = (ROOT / "src" / "pipeline.py").read_text(encoding="utf-8")
    board = text.index('_py("src/evaluation/prediction_board.py")')
    for builder in ("pages/build_fun_prediction.py", "pages/build_bridge_pages.py",
                    "pages/build_position_bridges.py", "pages/build_multi_hit_page.py",
                    "forecast/xsmb_agents/run_xsmb_agents.py", "ml/cau_keo_daily_top.py"):
        assert text.index(f'_py("src/{builder}"') < board, builder


def test_the_live_page_loads_the_scorecard_and_feeds_it_every_snapshot() -> None:
    page = (ROOT / "docs" / "live.html").read_text(encoding="utf-8")
    assert 'id="live-scorecard"' in page and 'id="live-scorecard-table"' in page
    assert page.index("assets/live-predictions.js") < page.index("assets/live-scorecard.js")
    assert page.index('id="live-predictions"') < page.index('id="live-scorecard"'), "bảng nằm dưới khối dự đoán"
    poll = page.index("window.LivePredictions.loadForDraw(data.draw_date, status);")
    assert page.index("window.LiveScorecard.update(data);") > poll
    assert "assets/live-scorecard.css" in page


def test_backfill_takes_the_last_commit_before_the_lock_and_never_overwrites(tmp_path: Path) -> None:
    import subprocess

    repo = tmp_path / "repo"
    data = _data(repo)
    lock = cutoff_utc(TARGET)

    def commit(message: str, when: datetime) -> str:
        env = {"GIT_AUTHOR_DATE": when.isoformat(), "GIT_COMMITTER_DATE": when.isoformat(),
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin"}
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
        subprocess.run(["git", "-C", str(repo), "commit", "-qm", message], check=True, env=env)
        return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, env=env,
                              capture_output=True, text=True).stdout.strip()

    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    before = commit("trước giờ khoá", lock - timedelta(hours=2))
    (data / "ml" / "predict_next_loto_ml_top10.csv").write_text(
        _ranked_csv([("99", 0.3)], TARGET), encoding="utf-8")
    commit("sau giờ khoá", lock + timedelta(minutes=5))

    out = tmp_path / "out"
    path = pb.backfill_from_git(repo, out, TARGET)
    board = json.loads(path.read_text(encoding="utf-8"))
    assert board["backfilled_from"] == before[:12]
    assert [item["label"] for item in _lists(board)["ml-loto"]["items"]] == ["05", "75"]
    assert not board["missing"], "mọi nguồn, kể cả soi đường theo ngày dữ liệu, phải lấy lại được"
    assert pb.backfill_from_git(repo, out, TARGET) is None, "không đè sổ đã có"


def test_backfill_reads_a_commit_from_before_the_data_regrouping(tmp_path: Path) -> None:
    import subprocess

    repo = tmp_path / "repo"
    data = _data(repo)
    expected = pb.build_board(data, TARGET, now=BEFORE)
    moved = 0
    for name, rel in DATA_MOVES.items():
        if (data / rel).exists():
            (data / rel).rename(data / name)
            moved += 1
    assert moved >= 5, "mẫu phải có nguồn ở nhiều nhóm thì mới kiểm được chỗ cũ"
    when = cutoff_utc(TARGET) - timedelta(hours=2)
    env = {"GIT_AUTHOR_DATE": when.isoformat(), "GIT_COMMITTER_DATE": when.isoformat(),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin"}
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "bố cục cũ"], check=True, env=env)

    board = json.loads(pb.backfill_from_git(repo, tmp_path / "out", TARGET).read_text(encoding="utf-8"))
    assert board["missing"] == []
    assert board["lists"] == expected["lists"]


def _real_bridge_data(tmp_path: Path) -> tuple[Path, str]:
    import shutil

    data = tmp_path / "data"
    src = ROOT / "data" / "soi_cau"
    for rel in ("position_bridges/latest.json", "bridge_pages/latest.json"):
        (data / "soi_cau" / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src / rel, data / "soi_cau" / rel)
    shutil.copytree(src / "path_ui", data / "soi_cau" / "path_ui")
    target = json.loads((src / "position_bridges" / "latest.json").read_text(encoding="utf-8"))["target_date"]
    return data, target


def _formed(board: dict, day: str, a: int, b: int) -> int:
    digits = [int(ch) for ch in "".join(board["draws"][day])]
    return 10 * digits[a] + digits[b]


def test_every_bridge_on_the_board_forms_the_number_its_list_published(tmp_path: Path) -> None:
    from soi_cau import bridge_rules

    data, target = _real_bridge_data(tmp_path)
    board = pb.build_board(data, target, now=BEFORE)
    lists = {entry["id"]: entry for entry in board["lists"] if "bridge" in entry}
    positional = {entry["id"] for entry in board["lists"] if entry["id"].startswith(("best-", "bridge-", "path-"))}
    assert positional == set(lists)
    assert {"best-lo", "best-db", "bridge-loto", "bridge-loto-theo-thu", "bridge-dac-biet",
            "bridge-dac-biet-theo-thu", "bridge-bo-so", "path-loto-stable"} <= set(lists)
    assert not any(entry["id"].startswith(("ensemble", "cau-keo", "ml-", "vip", "fun")) and "bridge" in entry
                   for entry in board["lists"]), "danh sách không sinh từ cặp vị trí không được mang vị trí"
    pages = json.loads((data / "soi_cau" / "bridge_pages" / "latest.json").read_text(encoding="utf-8"))
    checked = 0
    for list_id, entry in lists.items():
        cfg = entry["bridge"]
        for index, item in enumerate(entry["items"]):
            assert 1 <= len(item["bridges"]) <= min(item["bridge_total"], pb.BRIDGES_PER_ITEM)
            for bridge in item["bridges"]:
                checked += 1
                if cfg["type"] == "path":
                    assert cfg["next"] == target
                    base = date.fromisoformat(cfg["next"]) - timedelta(days=bridge["lag"])
                    assert bridge["base"] == base.isoformat()
                    assert f"{_formed(board, bridge['base'], bridge['a'], bridge['b']):02d}" == item["rule"]["numbers"][0]
                    continue
                assert bridge["a"] < bridge["b"]
                n = _formed(board, cfg["series"][-1], bridge["a"], bridge["b"])
                pair = {f"{n:02d}", f"{10 * (n % 10) + n // 10:02d}"}
                if cfg["mark"] == "bo":
                    assert set(bridge_rules.bo_members(int(bridge_rules.BO_ID[n]))) == set(item["rule"]["numbers"])
                elif cfg["mark"] == "special-touch":
                    assert {n // 10, n % 10} == set(item["rule"]["digits"])
                else:
                    assert set(item["rule"]["numbers"]) == pair
            if list_id.startswith("bridge-"):
                key = list_id.removeprefix("bridge-")
                assert item["bridge_total"] == pages["rules"][key]["groups"][index]["bridges"]
        if cfg["type"] != "path":
            assert all(day in board["draws"] for day in cfg["series"])
    assert checked > 100


def test_a_list_whose_bridges_do_not_recompute_carries_no_positions(tmp_path: Path) -> None:
    data, target = _real_bridge_data(tmp_path)
    clean = {e["id"]: e for e in pb.build_board(data, target, now=BEFORE)["lists"]}
    path = data / "soi_cau" / "bridge_pages" / "latest.json"
    pages = json.loads(path.read_text(encoding="utf-8"))
    pages["rules"]["loto"]["groups"][0]["bridges"] += 1
    path.write_text(json.dumps(pages), encoding="utf-8")
    anchor = json.loads((data / "soi_cau" / "path_ui" / "path_manifest_loto.json").read_text(encoding="utf-8"))
    support = data / "soi_cau" / "path_ui" / f"predict_next_loto_stable_{str(anchor['anchor_date'])[:10]}.csv"
    rows = support.read_text(encoding="utf-8").splitlines()
    head, first = rows[0].split(","), rows[1].split(",")
    first[head.index("support_paths_count")] = str(int(first[head.index("support_paths_count")]) + 1)
    support.write_text("\n".join([rows[0], ",".join(first), *rows[2:]]) + "\n", encoding="utf-8")
    board = pb.build_board(data, target, now=BEFORE)
    lists = {e["id"]: e for e in board["lists"]}
    for broken in ("bridge-loto", "path-loto-stable"):
        assert "bridge" not in lists[broken]
        assert not any("bridges" in item for item in lists[broken]["items"])
        assert lists[broken]["items"][0]["rule"] == clean[broken]["items"][0]["rule"], "mục vẫn còn trên bảng"
    assert lists["bridge-bach-thu"]["bridge"] == clean["bridge-bach-thu"]["bridge"]
    assert lists["path-loto-active"]["items"] == clean["path-loto-active"]["items"]


def test_a_path_bridge_after_a_closed_day_names_the_real_target_draw(tmp_path: Path, monkeypatch) -> None:
    data, _ = _real_bridge_data(tmp_path)
    ui = data / "soi_cau" / "path_ui"
    anchor = str(json.loads((ui / "path_manifest_loto.json").read_text(encoding="utf-8"))["anchor_date"])[:10]
    closed = date.fromisoformat(anchor) + timedelta(days=1)
    target = closed + timedelta(days=1)
    monkeypatch.setattr(pb, "known_non_draw_days", lambda: frozenset({closed.isoformat()}))
    pages = json.loads((data / "soi_cau" / "bridge_pages" / "latest.json").read_text(encoding="utf-8"))
    digits_of = {text[:10]: text[10:] for text in pages["draws"]}
    support: Counter[str] = Counter()
    with (ui / "paths_loto_stable.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            digits = digits_of.get((target - timedelta(days=int(row["lag"]))).isoformat())
            if digits:
                support[digits[int(row["i"])] + digits[int(row["j"])]] += 1
    printed = ui / f"predict_next_loto_stable_{anchor}.csv"
    with printed.open(encoding="utf-8", newline="") as handle:
        rows = [{**row, "support_paths_count": support[f"{int(row['number']):02d}"]} for row in csv.DictReader(handle)]
    with printed.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(row for row in rows if row["support_paths_count"])

    board = pb.build_board(data, target.isoformat(), now=datetime.fromisoformat(f"{target}T08:00:00+00:00"))
    entry = {e["id"]: e for e in board["lists"]}["path-loto-stable"]
    assert entry["bridge"]["next"] == target.isoformat()
    lags = set()
    for item in entry["items"]:
        assert item["bridge_total"] == support[item["rule"]["numbers"][0]] > 0
        for bridge in item["bridges"]:
            lags.add(bridge["lag"])
            assert bridge["base"] == (target - timedelta(days=bridge["lag"])).isoformat()
            assert f"{_formed(board, bridge['base'], bridge['a'], bridge['b']):02d}" == item["rule"]["numbers"][0]
    assert min(lags) == 2, "độ trễ 1 rơi vào ngày nghỉ nên không có kỳ gốc"


def test_each_bridge_source_embeds_the_draws_its_own_positions_need(tmp_path: Path) -> None:
    data, target = _real_bridge_data(tmp_path)
    (data / "soi_cau" / "bridge_pages" / "latest.json").unlink()
    board = pb.build_board(data, target, now=BEFORE)
    lists = {e["id"]: e for e in board["lists"]}
    report = json.loads((data / "soi_cau" / "position_bridges" / "latest.json").read_text(encoding="utf-8"))
    source = {row["date"]: [str(v) for v in row["values"]] for row in report["draws"]}
    for list_id in ("best-lo", "best-db"):
        series = lists[list_id]["bridge"]["series"]
        assert len(series) == pb.PATH_DRAWS
        assert {day: board["draws"][day] for day in series} == {day: source[day] for day in series}


def _pair_key(n: int) -> str:
    return ",".join(sorted({f"{n:02d}", f"{10 * (n % 10) + n // 10:02d}"}))


def test_the_running_table_recounts_every_group_the_two_pages_print(tmp_path: Path) -> None:
    data, target = _real_bridge_data(tmp_path)
    board = pb.build_board(data, target, now=BEFORE)
    pages = json.loads((data / "soi_cau" / "bridge_pages" / "latest.json").read_text(encoding="utf-8"))
    assert set(board["running"]) == {"loto", "de"}
    checked = {"loto": 0, "de": 0}
    for mode, key in (("loto", "loto"), ("de", "dac-biet")):
        table, rule = board["running"][mode], pages["rules"][key]
        assert (table["page"], table["count"]) == (f"{rule['slug']}.html", rule["count"])
        assert table["mark"] == {"loto": "loto-lon", "de": "special-touch"}[mode]
        assert {k: g["total"] for k, g in table["groups"].items()} == {g["key"]: g["bridges"] for g in rule["groups"]}
        assert sum(g["total"] for g in table["groups"].values()) == rule["total"]
        assert all(day in board["draws"] for day in table["series"]) and len(table["series"]) == pb.PATH_DRAWS
        for key_, group in table["groups"].items():
            assert 1 <= len(group["bridges"]) == min(group["total"], pb.BRIDGES_PER_ITEM)
            streaks = [b["streak"] for b in group["bridges"]]
            assert streaks == sorted(streaks, reverse=True) and min(streaks) >= rule["count"]
            for bridge in group["bridges"]:
                assert bridge["a"] < bridge["b"]
                assert _pair_key(_formed(board, table["series"][-1], bridge["a"], bridge["b"])) == key_
                checked[mode] += 1
    assert min(checked.values()) >= 50, checked
    draws: dict = {}
    running = pb.running_bridges(data, target, draws)
    assert set(draws) == set(running["loto"]["series"]) | set(running["de"]["series"])
    assert all(draws[day] == board["draws"][day] for day in draws)


def test_a_running_table_that_does_not_recount_is_dropped(tmp_path: Path) -> None:
    data, target = _real_bridge_data(tmp_path)
    clean = pb.build_board(data, target, now=BEFORE)["running"]
    path = data / "soi_cau" / "bridge_pages" / "latest.json"
    pages = json.loads(path.read_text(encoding="utf-8"))
    pages["rules"]["loto"]["groups"][-1]["bridges"] += 1
    path.write_text(json.dumps(pages), encoding="utf-8")
    running = pb.build_board(data, target, now=BEFORE)["running"]
    assert "loto" not in running and running["de"] == clean["de"]
    pages["rules"]["loto"]["groups"][-1]["bridges"] -= 1
    del pages["rules"]["dac-biet"]["groups"][-1]
    path.write_text(json.dumps(pages), encoding="utf-8")
    running = pb.build_board(data, target, now=BEFORE)["running"]
    assert "de" not in running and running["loto"] == clean["loto"]


def test_a_board_without_embedded_draws_still_publishes_every_list(tmp_path: Path) -> None:
    board = pb.build_board(_data(tmp_path), TARGET, now=BEFORE)
    assert board["schema"] == 3 and board["draws"] == {} and board["running"] == {}
    assert board["missing"] == []
    assert not any("bridge" in entry for entry in board["lists"])


def test_the_backfill_fetches_the_path_rules_it_recomputes_bridges_from() -> None:
    files = pb.source_files(TARGET)
    assert {f"soi_cau/path_ui/paths_{m}_{k}.csv" for m in ("loto", "de") for k in ("active", "stable")} <= set(files)
