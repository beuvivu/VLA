from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from pages import build_not_found_page
from pages.build_not_found_page import (
    PAGE_NAME,
    REDIRECT_HEAD,
    REDIRECT_TAIL,
    RETIRED_PAGES,
    redirect_map,
    render_page,
)
from web.page_output import write_page
from web.ui_theme import SITE_NAV

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"


def test_every_retired_page_is_gone_from_the_site() -> None:
    assert len(RETIRED_PAGES) >= 5
    for old, _, _ in RETIRED_PAGES:
        assert not (DOCS / old).exists(), old


def test_every_redirect_lands_on_a_published_page_the_menu_or_home_reaches() -> None:
    nav = {href for _, items in SITE_NAV for href, _, _ in items}
    for old, new, _ in RETIRED_PAGES:
        target = urlsplit(new).path
        assert (DOCS / target).is_file(), f"{old} chuyển tới trang không có: {new}"
        assert target in nav | {"index.html"}, target
        assert target != old
        anchor = urlsplit(new).fragment
        if anchor:
            page = BeautifulSoup((DOCS / target).read_text(encoding="utf-8"), "html.parser")
            assert page.find(id=anchor) is not None, f"{old} chuyển tới neo không có: {new}"


def test_the_published_page_carries_the_same_redirect_map() -> None:
    soup = BeautifulSoup((DOCS / PAGE_NAME).read_text(encoding="utf-8"), "html.parser")
    script = soup.select_one("script#app-retired-pages")
    assert script is not None and script.parent.name == "head"
    text = script.string
    assert text.startswith(REDIRECT_HEAD) and text.endswith(REDIRECT_TAIL)
    literal = text[len(REDIRECT_HEAD) : -len(REDIRECT_TAIL)]
    assert json.loads(literal) == redirect_map() == {old: new for old, new, _ in RETIRED_PAGES}
    links = [a["href"] for a in soup.select(".app-retired-pages a")]
    assert links == [new for _, new, _ in RETIRED_PAGES]


def test_the_redirect_never_reads_its_targets_from_the_page() -> None:
    soup = BeautifulSoup(render_page(), "html.parser")
    scripts = [tag.string or "" for tag in soup.find_all("script") if not tag.get("src")]
    redirect = [text for text in scripts if "location.replace" in text]
    assert len(redirect) == 1
    assert "document" not in redirect[0]
    assert not soup.select('script[type="application/json"]')


def test_the_published_page_is_what_the_builder_writes(tmp_path: Path) -> None:
    target = tmp_path / PAGE_NAME
    write_page(target, render_page())
    published = (DOCS / PAGE_NAME).read_text(encoding="utf-8")
    rebuilt = target.read_text(encoding="utf-8")
    strip = lambda text: BeautifulSoup(text, "html.parser").select_one("script#app-retired-pages").string
    assert strip(rebuilt) == strip(published)
    assert build_not_found_page.build(tmp_path) == target


def test_the_pipeline_builds_the_not_found_page() -> None:
    pipeline = (ROOT / "src" / "pipeline.py").read_text(encoding="utf-8")
    assert '_py("src/pages/build_not_found_page.py")' in pipeline
    assert pipeline.index("build_stat_pages.py") < pipeline.index("build_not_found_page.py")
