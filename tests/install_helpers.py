from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load():
    path = ROOT / "scripts" / "ops" / "audit_install_set.py"
    spec = importlib.util.spec_from_file_location("audit_install_set_for_tests", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AUDIT = _load()


def named_packages(run: str) -> set[str]:
    return {AUDIT.PACKAGE.match(token).group(1).lower() for token in AUDIT.install_tokens(run)}
