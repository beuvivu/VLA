from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
VN = ZoneInfo("Asia/Ho_Chi_Minh")
REAL_DATE = shutil.which("date")
LAST_BEFORE_TET = "2026-02-15"
TET = ("2026-02-16", "2026-02-17", "2026-02-18", "2026-02-19")
FIRST_AFTER_TET = "2026-02-20"

pytestmark = pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("git") is None or REAL_DATE is None,
    reason="cần bash, git và date",
)


def _step(workflow: str, job: str, key: str) -> dict:
    doc = yaml.safe_load((ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8"))
    for step in doc["jobs"][job]["steps"]:
        if key in (step.get("id"), step.get("name")):
            return step
    raise AssertionError(f"{workflow}: không thấy bước {key!r} trong job {job!r}")


def _shell_command(step: dict, script: Path) -> list[str]:
    if step.get("shell") == "bash":
        return ["bash", "--noprofile", "--norc", "-eo", "pipefail", str(script)]
    return ["bash", "-e", str(script)]


def _write_exe(path: Path, body: str) -> None:
    path.write_text("#!/usr/bin/env bash\n" + body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class LiveHarness:

    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.bin = tmp / "bin"
        self.bin.mkdir()
        _write_exe(self.bin / "date", f'exec {REAL_DATE} -d "@$(cat "$FAKE_DIR/clock")" "$@"\n')
        _write_exe(
            self.bin / "sleep",
            'now=$(cat "$FAKE_DIR/clock")\n'
            'echo $(( now + $1 )) > "$FAKE_DIR/clock"\n'
            'echo "$1" >> "$FAKE_DIR/sleeps"\n',
        )
        _write_exe(
            self.bin / "git",
            'case "$1" in\n'
            "  config) exit 0 ;;\n"
            "  hash-object) echo blob ;;\n"
            '  mktree|commit-tree) cat > /dev/null; echo "obj$RANDOM" ;;\n'
            "  push)\n"
            '    left=$(cat "$FAKE_DIR/push_failures")\n'
            "    if (( left > 0 )); then\n"
            '      echo $(( left - 1 )) > "$FAKE_DIR/push_failures"\n'
            '      echo "remote: Internal Server Error" >&2\n'
            "      exit 1\n"
            "    fi\n"
            '    cat "$FAKE_DIR/clock" >> "$FAKE_DIR/pushes" ;;\n'
            '  *) echo "git giả không hiểu: $*" >&2; exit 2 ;;\n'
            "esac\n",
        )
        _write_exe(
            self.bin / "python",
            'if [[ "$1" == "src/ingest/live_sync.py" ]]; then\n'
            '  status=$(head -n 1 "$FAKE_DIR/statuses")\n'
            '  if (( $(wc -l < "$FAKE_DIR/statuses") > 1 )); then sed -i 1d "$FAKE_DIR/statuses"; fi\n'
            '  printf \'{"status": "%s", "checked_at_utc": "%s"}\' "$status" "$RANDOM" > "$3"\n'
            '  echo "$(cat "$FAKE_DIR/clock") $status" >> "$FAKE_DIR/polls"\n'
            "  exit 0\n"
            "fi\n"
            f'exec {sys.executable} "$@"\n',
        )

    def run(
        self,
        start: datetime,
        *,
        statuses: list[str],
        push_failures: int = 0,
        max_seconds: int = 3600,
        canonical_latest: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        step = _step("live-results.yml", "live", "poll")
        script = self.tmp / "poll.sh"
        script.write_text(step["run"], encoding="utf-8")
        if canonical_latest is not None:
            (self.tmp / "data").mkdir(exist_ok=True)
            (self.tmp / "data/xsmb.csv").write_text(
                f"date,special\n2026-09-20,12345\n{canonical_latest},67890\n", encoding="utf-8"
            )
        (self.tmp / "clock").write_text(str(int(start.timestamp())), encoding="utf-8")
        (self.tmp / "statuses").write_text("\n".join(statuses) + "\n", encoding="utf-8")
        (self.tmp / "push_failures").write_text(str(push_failures), encoding="utf-8")
        for name in ("output", "polls", "pushes", "sleeps"):
            (self.tmp / name).write_text("", encoding="utf-8")
        env = {
            **os.environ,
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "TZ": "Asia/Ho_Chi_Minh",
            "FAKE_DIR": str(self.tmp),
            "PYTHONPATH": str(ROOT / "src"),
            "GITHUB_OUTPUT": str(self.tmp / "output"),
            "RUNNER_TEMP": str(self.tmp),
            "POLL_SECONDS": "15",
            "MAX_SECONDS": str(max_seconds),
        }
        return subprocess.run(
            _shell_command(step, script),
            cwd=self.tmp,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    def lines(self, name: str) -> list[str]:
        return (self.tmp / name).read_text(encoding="utf-8").split()

    def output(self) -> str:
        return (self.tmp / "output").read_text(encoding="utf-8")

    def polls(self) -> list[tuple[datetime, str]]:
        rows = (self.tmp / "polls").read_text(encoding="utf-8").splitlines()
        return [
            (datetime.fromtimestamp(int(ts), VN), status)
            for ts, status in (row.split() for row in rows)
        ]


def _vn(hhmmss: str, day: str = "2026-09-25") -> datetime:
    return datetime.fromisoformat(f"{day}T{(hhmmss + ':00')[:8]}").replace(tzinfo=VN)


@pytest.fixture
def live(tmp_path: Path) -> LiveHarness:
    return LiveHarness(tmp_path)


@pytest.mark.parametrize(
    "start",
    [
        "17:00:40",
        "17:08:00",
        "17:09:30",
        "18:07:30",
        "18:08:00",
        "18:09:59",
        "18:10:00",
        "19:08:00",
        "14:08:00",
        "16:09:00",
    ],
)
def test_live_poll_starts_polling_at_every_minute_of_the_draw_window(
    live: LiveHarness, start: str
) -> None:
    result = live.run(_vn(start), statuses=["live", "complete_verified"])

    assert result.returncode == 0, result.stderr[-600:]
    polls = live.polls()
    assert polls, "bước thoát mà chưa thăm dò lần nào"
    first = polls[0][0]
    assert (first.hour, first.minute) >= (18, 8), f"thăm dò trước khung quay: {first}"
    assert "verified=true" in live.output()


@pytest.mark.parametrize("start", ["08:08:00", "09:09:00", "09:59:00", "13:37:00", "14:07:00"])
def test_live_poll_leaves_too_early_starts_to_a_later_slot(live: LiveHarness, start: str) -> None:
    result = live.run(_vn(start), statuses=["complete_verified"])

    assert result.returncode == 0, result.stderr[-600:]
    assert live.polls() == []
    assert "verified=false" in live.output()


@pytest.mark.parametrize("start", ["18:40:00", "19:30:00", "23:50:00"])
def test_live_poll_skips_a_draw_already_in_the_canonical_ledger(live: LiveHarness, start: str) -> None:
    result = live.run(_vn(start), statuses=["complete_verified"], canonical_latest="2026-09-25")

    assert result.returncode == 0, result.stderr[-600:]
    assert live.polls() == []
    assert live.lines("pushes") == []
    assert "verified=false" in live.output()


@pytest.mark.parametrize("start", ["16:09:00", "18:40:00", "23:50:00"])
def test_live_poll_still_polls_while_the_canonical_ledger_ends_yesterday(live: LiveHarness, start: str) -> None:
    result = live.run(_vn(start), statuses=["live", "complete_verified"], canonical_latest="2026-09-24")

    assert result.returncode == 0, result.stderr[-600:]
    assert live.polls(), "sổ chuẩn chưa có kỳ hôm nay mà bước không thăm dò"
    assert "verified=true" in live.output()


@pytest.mark.parametrize("day", [TET[0], TET[-1]])
@pytest.mark.parametrize("start", ["15:00:00", "18:20:00", "18:44:59", "19:30:00", "23:50:00"])
@pytest.mark.parametrize("status", ["waiting", "partial"])
def test_a_registered_holiday_is_probed_once_and_never_published(
    live: LiveHarness, day: str, start: str, status: str
) -> None:
    result = live.run(_vn(start, day), statuses=[status], canonical_latest=LAST_BEFORE_TET)

    assert result.returncode == 0, result.stderr[-600:]
    polls = live.polls()
    assert len(polls) == 1, "ngày nghỉ chỉ cần một lượt thăm dò, không giữ runner cả giờ"
    assert (polls[0][0].hour, polls[0][0].minute) >= (18, 45), "thăm dò trước giờ quay xong thì không biết gì"
    assert live.lines("pushes") == [], "không đè bảng kết quả kỳ trước bằng ảnh chụp rỗng"
    assert "verified=false" in live.output()
    assert "::notice::" in result.stdout


@pytest.mark.parametrize("status", ["complete_verified", "complete_provisional", "complete_conflict"])
def test_a_new_draw_on_a_registered_holiday_turns_the_run_red(live: LiveHarness, status: str) -> None:
    result = live.run(_vn("18:20", TET[1]), statuses=[status], canonical_latest=LAST_BEFORE_TET)

    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert TET[1] in result.stdout
    assert live.lines("pushes") == []
    assert "verified=true" not in live.output()


@pytest.mark.parametrize("day", [LAST_BEFORE_TET, FIRST_AFTER_TET])
def test_the_days_around_the_break_are_polled_from_the_usual_minute(live: LiveHarness, day: str) -> None:
    result = live.run(_vn("18:00", day), statuses=["live", "complete_verified"], canonical_latest="2026-02-14")

    assert result.returncode == 0, result.stderr[-600:]
    first = live.polls()[0][0]
    assert (first.hour, first.minute) == (18, 8)
    assert "verified=true" in live.output()


def test_a_transient_push_error_does_not_end_the_live_window(live: LiveHarness) -> None:
    result = live.run(_vn("18:20"), statuses=["live", "complete_verified"], push_failures=1)

    assert result.returncode == 0, result.stderr[-600:]
    assert [status for _, status in live.polls()] == ["live", "complete_verified"]
    assert len(live.lines("pushes")) == 2, "ảnh chụp đầu phải được đẩy lại, không bị bỏ"
    assert "verified=true" in live.output()


def test_a_verified_result_is_republished_until_the_push_goes_through(
    live: LiveHarness,
) -> None:
    result = live.run(_vn("18:30"), statuses=["complete_verified"], push_failures=4)

    assert result.returncode == 0, result.stderr[-600:]
    assert len(live.polls()) == 2, "vòng đầu hỏng cả ba lần đẩy, vòng hai phải thử tiếp"
    assert len(live.lines("pushes")) == 1
    assert "verified=true" in live.output()


def test_a_push_that_never_recovers_ends_at_the_time_limit_not_a_crash(
    live: LiveHarness,
) -> None:
    result = live.run(
        _vn("18:30"), statuses=["complete_verified"], push_failures=10**6, max_seconds=120
    )

    assert result.returncode == 0, result.stderr[-600:]
    assert live.lines("pushes") == []
    assert "Chưa đẩy được ảnh chụp live" in result.stdout
    assert 1 < len(live.polls()) < 20
    assert "verified=true" in live.output()


def test_the_live_harness_itself_catches_the_octal_bug(live: LiveHarness, tmp_path: Path) -> None:
    script = tmp_path / "old.sh"
    script.write_text(
        "while true; do\n"
        "  now_min=$(( $(date +%H) * 60 + $(date +%M) ))\n"
        "  (( now_min >= 18 * 60 + 8 )) && break\n"
        "  sleep $(( (18 * 60 + 8 - now_min) * 60 ))\n"
        "done\n"
        'echo "ra khỏi vòng, now_min=[$now_min]"\n',
        encoding="utf-8",
    )
    (tmp_path / "clock").write_text(str(int(_vn("17:08:00").timestamp())), encoding="utf-8")
    (tmp_path / "sleeps").write_text("", encoding="utf-8")
    env = {
        **os.environ,
        "PATH": f"{live.bin}{os.pathsep}{os.environ['PATH']}",
        "TZ": "Asia/Ho_Chi_Minh",
        "FAKE_DIR": str(tmp_path),
    }
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", str(script)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert "value too great for base" in result.stderr
    assert result.returncode == 0
    assert "ra khỏi vòng, now_min=[]" in result.stdout
    assert (tmp_path / "sleeps").read_text(encoding="utf-8") == ""


def _run_dispatch_step(
    tmp: Path, replies: list[int]
) -> tuple[subprocess.CompletedProcess[str], list[dict]]:
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    seen: list[dict] = []
    queue = list(replies)

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            seen.append(
                {
                    "path": self.path,
                    "auth": self.headers.get("Authorization"),
                    "body": json.loads(body),
                }
            )
            self.send_response(queue.pop(0) if len(queue) > 1 else queue[0])
            self.end_headers()

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        step = _step("live-results.yml", "live", "Kích hoạt hoàn tất dữ liệu ngày ngay lập tức")
        script = tmp / "dispatch.sh"
        script.write_text(step["run"], encoding="utf-8")
        fake = tmp / "bin"
        fake.mkdir(exist_ok=True)
        _write_exe(fake / "python", f'exec {sys.executable} "$@"\n')
        env = {
            **os.environ,
            "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}",
            "GH_TOKEN": "khong-phai-token-that",
            "REPOSITORY": "chu/kho",
            "DEFAULT_BRANCH": "main",
            "GITHUB_API_URL": f"http://127.0.0.1:{server.server_port}",
            "NO_PROXY": "127.0.0.1",
            "no_proxy": "127.0.0.1",
        }
        result = subprocess.run(
            _shell_command(step, script),
            cwd=tmp,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    finally:
        server.shutdown()
    return result, seen


def test_the_finalization_dispatch_retries_a_transient_server_error(tmp_path: Path) -> None:
    result, seen = _run_dispatch_step(tmp_path, [502, 204])

    assert result.returncode == 0, result.stderr[-600:]
    assert len(seen) == 2
    assert seen[-1]["path"] == "/repos/chu/kho/actions/workflows/update-data.yml/dispatches"
    assert seen[-1]["body"] == {"ref": "main", "inputs": {"reason": "live_verified"}}
    assert seen[-1]["auth"] == "Bearer khong-phai-token-that"


def test_the_finalization_dispatch_does_not_retry_a_permission_error(tmp_path: Path) -> None:
    result, seen = _run_dispatch_step(tmp_path, [403])

    assert result.returncode != 0
    assert len(seen) == 1


class LiveBranch:

    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.origin = tmp / "origin.git"
        self.clone = tmp / "clone"
        self.bin = tmp / "bin"
        self.bin.mkdir()
        self.git("init", "-q", "--bare", str(self.origin))
        self.git("init", "-q", str(self.clone))
        self.git("remote", "add", "origin", str(self.origin), cwd=self.clone)
        _write_exe(self.bin / "python", f'exec {sys.executable} "$@"\n')
        _write_exe(self.bin / "sleep", "exit 0\n")
        _write_exe(
            self.bin / "git",
            'if [[ "$1" == push ]]; then\n'
            '  left=$(cat "$FAKE_DIR/push_failures")\n'
            "  if (( left > 0 )); then\n"
            '    echo $(( left - 1 )) > "$FAKE_DIR/push_failures"\n'
            "    echo \"! [remote rejected] obj -> live (cannot lock ref 'refs/heads/live')\" >&2\n"
            "    exit 1\n"
            "  fi\n"
            "fi\n"
            f'exec {shutil.which("git")} "$@"\n',
        )

    def git(self, *args: str, cwd: Path | None = None, stdin: str | None = None) -> str:
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                              cwd=cwd or self.tmp, input=stdin, capture_output=True, text=True, check=True).stdout.strip()

    def holds(self, payload: str) -> None:
        blob = self.git("hash-object", "-w", "--stdin", cwd=self.origin, stdin=payload)
        tree = self.git("mktree", cwd=self.origin, stdin=f"100644 blob {blob}\tlive.json\n")
        commit = self.git("commit-tree", tree, "-m", "live: XSMB snapshot", cwd=self.origin)
        self.git("update-ref", "refs/heads/live", commit, cwd=self.origin)

    def published(self) -> str | None:
        shown = subprocess.run(["git", "show", "refs/heads/live:live.json"], cwd=self.origin, capture_output=True, text=True,
                               check=False)
        return shown.stdout if shown.returncode == 0 else None

    def reconcile(self, canonical: str, failures: int = 0) -> subprocess.CompletedProcess[str]:
        step = _step("update-data.yml", "reconcile", "Xuất bản ảnh chụp chuẩn lên nhánh live")
        assert step["env"] == {"LIVE_PATH": "${{ steps.live-payload.outputs.path }}"}
        (self.tmp / "push_failures").write_text(str(failures), encoding="utf-8")
        payload = self.tmp / "live-canonical.json"
        payload.write_text(canonical, encoding="utf-8")
        script = self.tmp / "publish.sh"
        script.write_text(step["run"], encoding="utf-8")
        return subprocess.run(
            _shell_command(step, script), cwd=self.clone,
            env={**os.environ, "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}", "FAKE_DIR": str(self.tmp),
                 "LIVE_PATH": str(payload)},
            capture_output=True, text=True, timeout=60, check=False,
        )


CANONICAL = json.dumps({"draw_date": "2026-12-22", "status": "complete_verified", "canonical_reconciled": True})


@pytest.mark.parametrize("before", [
    None, "{hỏng", "{}", json.dumps({"draw_date": "2026-12-21"}),
    json.dumps({"draw_date": "2026-12-22", "status": "complete_provisional"}),
])
def test_the_reconcile_replaces_whatever_is_not_newer_with_a_single_commit(tmp_path: Path, before: str | None) -> None:
    branch = LiveBranch(tmp_path)
    if before is not None:
        branch.holds(before)

    result = branch.reconcile(CANONICAL)

    assert result.returncode == 0, result.stdout + result.stderr
    assert branch.published() == CANONICAL
    assert branch.git("rev-list", "--count", "refs/heads/live", cwd=branch.origin) == "1"


def test_the_reconcile_never_covers_a_draw_in_progress_with_an_older_one(tmp_path: Path) -> None:
    branch = LiveBranch(tmp_path)
    today = json.dumps({"draw_date": "2026-12-23", "status": "partial"})
    branch.holds(today)

    result = branch.reconcile(CANONICAL)

    assert result.returncode == 0, result.stdout + result.stderr
    assert branch.published() == today
    assert "::notice::" in result.stdout and "2026-12-23" in result.stdout


@pytest.mark.parametrize(("failures", "code"), [(1, 0), (3, 0), (4, 1)])
def test_the_reconcile_retries_a_rejected_push_and_says_when_it_gives_up(tmp_path: Path, failures: int, code: int) -> None:
    branch = LiveBranch(tmp_path)

    result = branch.reconcile(CANONICAL, failures)

    assert result.returncode == code, result.stdout + result.stderr
    assert branch.published() == (CANONICAL if code == 0 else None)
    assert ("::error::Không đẩy được ảnh chụp chuẩn" in result.stdout) is (code == 1)


class CanonicalPush:

    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.origin, self.seed, self.runner = tmp / "origin.git", tmp / "seed", tmp / "runner"
        _git_in(tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git_in(tmp, "clone", "-q", str(self.origin), str(self.seed))
        self.write(self.seed, "data/xsmb.csv", "date,special\n2026-12-21,1\n")
        self.write(self.seed, "docs/index.html", "cũ")
        for number in range(3):
            self.write(self.seed, "docs/index.html", f"lượt {number}")
            self.commit(self.seed, f"nền {number}")
        _git_in(self.seed, "push", "-q", "origin", "HEAD:main")
        _git_in(tmp, "clone", "-q", "--depth=1", f"file://{self.origin}", str(self.runner))

    @staticmethod
    def write(repo: Path, name: str, text: str) -> None:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    @staticmethod
    def commit(repo: Path, message: str) -> None:
        _git_in(repo, "add", "-A")
        _git_in(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", message)

    def advance(self, name: str, text: str) -> None:
        self.write(self.seed, name, text)
        self.commit(self.seed, f"đổi {name}")
        _git_in(self.seed, "push", "-q", "origin", "HEAD:main")

    def run(self, refuse: int = 0) -> tuple[subprocess.CompletedProcess[str], str]:
        step = _step("update-data.yml", "canonical", "canonical_commit")
        script, output, bin_dir = self.tmp / "commit.sh", self.tmp / "output", self.tmp / "bin"
        script.write_text(step["run"], encoding="utf-8")
        output.write_text("", encoding="utf-8")
        bin_dir.mkdir()
        _write_exe(bin_dir / "sleep", "exit 0\n")
        (self.tmp / "refuse").write_text(str(refuse), encoding="utf-8")
        hook = self.origin / "hooks/pre-receive"
        hook.parent.mkdir(exist_ok=True)
        _write_exe(hook, f'left=$(cat "{self.tmp}/refuse")\n'
                         f'if (( left > 0 )); then echo $(( left - 1 )) > "{self.tmp}/refuse"; exit 1; fi\n')
        result = subprocess.run(
            _shell_command(step, script), cwd=self.runner,
            env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "GITHUB_OUTPUT": str(output),
                 "GITHUB_REF_NAME": "main", "TARGET_DATE": "2026-12-22"},
            capture_output=True, text=True, timeout=120, check=False,
        )
        return result, output.read_text(encoding="utf-8").strip()

    def remote(self, name: str) -> str:
        return subprocess.run(["git", "show", f"main:{name}"], cwd=self.origin, capture_output=True, text=True, check=True).stdout


NEW_LEDGER = "date,special\n2026-12-21,1\n2026-12-22,2\n"


@pytest.mark.parametrize("refuse", [0, 2])
def test_the_canonical_result_lands_on_a_branch_that_moved_on(tmp_path: Path, refuse: int) -> None:
    repo = CanonicalPush(tmp_path)
    for name in ("source_audit.json", "excel/daily.xlsx"):
        repo.write(repo.runner, f"data/{name}", "{}")
    repo.write(repo.runner, "data/xsmb.csv", NEW_LEDGER)
    repo.advance("docs/index.html", "trang của workflow khác")

    result, output = repo.run(refuse)

    assert result.returncode == 0, result.stdout + result.stderr
    assert output == "canonical_changed=true"
    assert repo.remote("data/xsmb.csv") == NEW_LEDGER
    assert repo.remote("docs/index.html") == "trang của workflow khác"


def test_a_canonical_result_that_never_lands_stops_the_chain(tmp_path: Path) -> None:
    repo = CanonicalPush(tmp_path)
    for name in ("source_audit.json", "excel/daily.xlsx"):
        repo.write(repo.runner, f"data/{name}", "{}")
    repo.write(repo.runner, "data/xsmb.csv", NEW_LEDGER)

    result, output = repo.run(refuse=99)

    assert result.returncode == 1 and output == ""
    assert "::error::Không đẩy được kết quả chuẩn" in result.stdout
    assert "2026-12-22" not in repo.remote("data/xsmb.csv")


def _git_in(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def test_the_page_build_keeps_every_tracked_forecast_file_the_cache_overwrote(tmp_path: Path) -> None:
    doc = yaml.safe_load((ROOT / ".github/workflows/vietlott-results.yml").read_text(encoding="utf-8"))
    steps = doc["jobs"]["build"]["steps"]
    cache = next(s for s in steps if str(s.get("uses", "")).startswith("actions/cache/restore"))
    keep = _step("vietlott-results.yml", "build", "Giữ bản tóm tắt mô hình đã commit")
    assert steps.index(cache) < steps.index(keep), "phải giữ bản đã commit SAU khi khôi phục cache"
    assert "vietlott/data/forecast/*.json" in cache["with"]["path"]

    repo = tmp_path / "repo"
    forecast = repo / "vietlott" / "data" / "forecast"
    forecast.mkdir(parents=True)
    tracked = {"multi-agent-summary.json": '{"v": 2}', "transfer.json": '{"engine_fingerprint": "moi"}',
               "tep-moi-sau-nay.json": '{"a": 1}'}
    for name, text in tracked.items():
        (forecast / name).write_text(text, encoding="utf-8")
    _git_in(repo, "init", "-q")
    _git_in(repo, "add", ".")
    _git_in(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "goc")
    for name in tracked:
        (forecast / name).write_text('{"cu": true}', encoding="utf-8")
    (forecast / "state-mega645.json").write_text('{"trang_thai": 1}', encoding="utf-8")

    script = tmp_path / "keep.sh"
    script.write_text(keep["run"], encoding="utf-8")
    result = subprocess.run(_shell_command(keep, script), cwd=repo, capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    for name, text in tracked.items():
        assert (forecast / name).read_text(encoding="utf-8") == text, name
    assert (forecast / "state-mega645.json").read_text(encoding="utf-8") == '{"trang_thai": 1}'
    status = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True, check=True)
    assert status.stdout.split() == ["??", "vietlott/data/forecast/state-mega645.json"]
