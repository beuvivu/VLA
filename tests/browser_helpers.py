from __future__ import annotations

import importlib
import json
import os
from contextlib import contextmanager
from pathlib import Path

import pytest

REQUIRED = "UI_BROWSER_REQUIRED"


def browser_required() -> bool:
    return os.environ.get(REQUIRED) == "1"


def browser_module(name: str):
    if browser_required():
        return importlib.import_module(name)
    return pytest.importorskip(name)


def playwright_api():
    return browser_module("playwright.sync_api")


def launch_options(extra_args: tuple[str, ...] = ()) -> dict:
    options: dict = {"args": ["--no-sandbox", *extra_args]}
    if os.environ.get("UI_CHROMIUM_EXECUTABLE"):
        options["executable_path"] = os.environ["UI_CHROMIUM_EXECUTABLE"]
    if os.environ.get("UI_CHROMIUM_ARGS_FILE"):
        options["args"] = json.loads(Path(os.environ["UI_CHROMIUM_ARGS_FILE"]).read_text(encoding="utf-8"))
    return options


@contextmanager
def chromium(extra_args: tuple[str, ...] = ()):
    api = playwright_api()
    with api.sync_playwright() as pw:
        options = launch_options(extra_args)
        try:
            browser = pw.chromium.launch(**options)
        except api.Error:
            if browser_required() or options.get("executable_path"):
                raise
            pytest.skip("chưa cài Chromium; browser CI phải cài và chạy phép kiểm này")
        try:
            yield browser
        finally:
            browser.close()
