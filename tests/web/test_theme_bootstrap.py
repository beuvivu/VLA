from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from web.page_output import write_page


def test_theme_script_is_local_synchronous_and_precedes_styles(tmp_path: Path) -> None:
    page = tmp_path / "example.html"
    source = ('<!doctype html><html><head><meta charset="utf-8">'
              '<meta http-equiv="Content-Security-Policy" content="script-src \'self\'">'
              '<style>body{margin:0}</style></head><body><p>07</p></body></html>')
    write_page(page, source)
    once = page.read_text()
    soup = BeautifulSoup(once, "html.parser")
    script = soup.select_one('head script[data-app-theme]')
    assert script is not None
    assert urlsplit(script["src"]).path == "assets/app-theme.js"
    assert not urlsplit(script["src"]).scheme and not urlsplit(script["src"]).netloc
    assert not script.has_attr("defer") and not script.has_attr("async")
    assert once.index('Content-Security-Policy') < once.index('src="' + script["src"] + '"')
    assert once.index('src="' + script["src"] + '"') < once.index('<style')
    assert (tmp_path / "assets/app-theme.js").read_text() == (
        Path(__file__).resolve().parents[2] / "src/web/assets/app-theme.js"
    ).read_text()
    write_page(page, once)
    assert page.read_text() == once


ROOT = Path(__file__).resolve().parents[2]


def _extractor():
    import importlib.util

    spec = importlib.util.spec_from_file_location("critical_extractor", ROOT / "scripts/web/extract_critical_css.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_committed_critical_styles_are_exactly_what_the_extractor_writes() -> None:
    outputs = _extractor().render((ROOT / "docs/assets/ui.css").read_text(encoding="utf-8"))
    assert {path.relative_to(ROOT).as_posix() for path in outputs} == {
        "docs/assets/critical.css", "src/web/critical_css_generated.py"}
    for path, text in outputs.items():
        assert path.read_text(encoding="utf-8") == text, path.relative_to(ROOT).as_posix()
    from web.page_output import strip_css

    css = outputs[ROOT / "docs/assets/critical.css"]
    assert strip_css(css) == css


def test_critical_styles_have_matching_light_and_dark_tokens() -> None:
    module = _extractor()
    css = (':root{--ui-bg:#ffffff;--ui-ink:#111111;--ui-surface:#eeeeee;}'
           ':root.dark,:root[data-ui-theme="dark"]{--ui-bg:#121418;--ui-ink:#eeeeee;--ui-surface:#222222;}'
           '@media(prefers-color-scheme:dark){:root:not([data-ui-theme="light"]){'
           '--ui-bg:#121418;--ui-ink:#eeeeee;--ui-surface:#222222;}}'
           '.ui-card{background:var(--ui-surface);color:var(--ui-ink)}')
    actual = module.extract(css)
    assert ':root.dark' in actual
    assert 'prefers-color-scheme:dark' in actual
    assert actual.count('--ui-bg:#121418') == 2
    assert 'color-scheme:dark' in actual
