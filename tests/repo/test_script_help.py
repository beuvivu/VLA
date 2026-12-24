from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "scripts").rglob("*") if p.suffix in {".py", ".sh"})
MISSING_MODULE = re.compile(r"No module named '([^']+)'")


def _snapshot(root: Path) -> dict[str, tuple[int, int] | None]:
    seen: dict[str, tuple[int, int] | None] = {}
    for path in root.rglob("*"):
        rel = path.relative_to(root).as_posix()
        if path.is_dir():
            seen[rel] = None
        else:
            stat = path.stat()
            seen[rel] = (stat.st_size, stat.st_mtime_ns)
    return seen


def help_offence(script: Path, root: Path) -> str | None:
    before = _snapshot(root)
    env = {k: v for k, v in os.environ.items() if k != "VN_LOTTERY_ROOT"}
    env |= {"PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    shell = "bash" if script.suffix == ".sh" else sys.executable
    run = subprocess.run(
        [shell, str(script), "--help"],
        cwd=root, env=env, capture_output=True, text=True, timeout=300, check=False,
    )
    after = _snapshot(root)
    touched = sorted(before.keys() ^ after.keys() | {k for k in before.keys() & after.keys() if before[k] != after[k]})
    if touched:
        return f"--help đã ghi {touched[:5]}"
    if run.returncode != 0:
        missing = MISSING_MODULE.search(run.stderr)
        if missing and importlib.util.find_spec(missing.group(1).split(".")[0]) is None:
            pytest.skip(f"thiếu thư viện {missing.group(1)}")
        tail = run.stderr.strip().splitlines()[-1:] or run.stdout.strip().splitlines()[-1:]
        return f"--help thoát mã {run.returncode}: {tail}"
    if not run.stdout.startswith("usage: "):
        return f"--help không in cách dùng mà chạy thật: {run.stdout[:120]!r}"
    return None


@pytest.fixture(scope="module")
def pristine_copy(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("kho")
    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(ROOT / "scripts", root / "scripts", ignore=skip)
    shutil.copytree(ROOT / "src", root / "src", ignore=skip)
    shutil.copytree(ROOT / "vietlott" / "src", root / "vietlott" / "src", ignore=skip)
    return root


@pytest.fixture
def repo_copy(pristine_copy: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(pristine_copy, tmp_path / "kho"))


@pytest.mark.parametrize("script", SCRIPTS)
def test_every_script_answers_help_without_doing_its_work(script: str, repo_copy: Path) -> None:
    assert help_offence(repo_copy / script, repo_copy) is None


def test_each_script_gets_its_own_copy_of_the_repository(repo_copy: Path, pristine_copy: Path) -> None:
    assert repo_copy != pristine_copy
    assert set(_snapshot(repo_copy)) == set(_snapshot(pristine_copy))


def test_the_scan_includes_the_scripts_once_run_by_mistake() -> None:
    assert {
        "scripts/web/extract_critical_css.py",
        "scripts/research/replicate_top5_special.py",
        "scripts/release/release_check.sh",
    } <= set(SCRIPTS)


SAMPLES = {
    "dung.py": (
        "import argparse\nfrom pathlib import Path\n"
        "def main(argv=None):\n"
        "    argparse.ArgumentParser().parse_args(argv)\n"
        "    (Path.cwd() / 'ra.txt').write_text('x')\n"
        "if __name__ == '__main__':\n    main()\n",
        None,
    ),
    "khong_argparse_ghi_tep.py": (
        "from pathlib import Path\n"
        "def main():\n    (Path.cwd() / 'ra.txt').write_text('x')\n"
        "if __name__ == '__main__':\n    main()\n",
        "đã ghi",
    ),
    "tao_thu_muc_truoc_khi_doc_tham_so.py": (
        "import argparse\nfrom pathlib import Path\n"
        "def main(argv=None):\n"
        "    (Path.cwd() / 'anh').mkdir()\n"
        "    argparse.ArgumentParser().parse_args(argv)\n"
        "if __name__ == '__main__':\n    main()\n",
        "đã ghi",
    ),
    "doc_du_lieu_truoc_khi_doc_tham_so.py": (
        "import argparse\nfrom pathlib import Path\n"
        "def main(argv=None):\n"
        "    (Path.cwd() / 'data' / 'xsmb.csv').read_text()\n"
        "    argparse.ArgumentParser().parse_args(argv)\n"
        "if __name__ == '__main__':\n    main()\n",
        "thoát mã 1",
    ),
    "khong_argparse_chi_in.py": (
        "def main():\n    print('done', 0, 'files')\n"
        "if __name__ == '__main__':\n    main()\n",
        "không in cách dùng",
    ),
    "dung.sh": (
        "set -Eeuo pipefail\n"
        "if (($#)); then\n  printf 'usage: %s\\n' \"${0##*/}\"\n  exit 0\nfi\n"
        "cd \"$(dirname \"$0\")/../..\"\ntouch ra.txt\n",
        None,
    ),
    "theo_bien_goc_kho.sh": (
        "set -Eeuo pipefail\ncd \"${VN_LOTTERY_ROOT:-$(dirname \"$0\")/../..}\"\ntouch ra.txt\necho \"usage: x\"\n",
        "đã ghi",
    ),
    "khong_doc_tham_so.sh": (
        "set -Eeuo pipefail\ncd \"$(dirname \"$0\")/../..\"\ntouch ra.txt\necho \"usage: x\"\n",
        "đã ghi",
    ),
}


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_the_rule_is_pinned_on_built_samples(name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    text, expected = SAMPLES[name]
    real = tmp_path / "kho_that"
    real.mkdir()
    monkeypatch.setenv("VN_LOTTERY_ROOT", str(real))
    root = tmp_path / "ban_sao"
    script = root / "scripts" / "web" / name
    script.parent.mkdir(parents=True)
    script.write_text(text, encoding="utf-8")
    offence = help_offence(script, root)
    assert not any(real.iterdir())
    if expected is None:
        assert offence is None
    else:
        assert offence is not None and expected in offence
