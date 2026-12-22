from __future__ import annotations

from pathlib import Path

import pytest
from browser_helpers import chromium

DOCS = Path(__file__).resolve().parents[2] / "docs"
PAGES = ("cau-giai-dac-biet", "giai-dac-biet-theo-tong", "chu-ky-dac-biet", "cap-lon-loto", "lo-gan")

_HEAT = """() => {
  const seen = {};
  const add = (key, node) => {
    const colour = getComputedStyle(node).backgroundColor;
    seen[key] = seen[key] || {};
    seen[key][colour] = (seen[key][colour] || 0) + 1;
  };
  for (const node of document.querySelectorAll('[class*="app-stat-level-"]')) {
    const names = [...node.classList];
    const metric = ['gap', 'cycle', 'frequency'].find(name => names.includes(`app-stat-${name}`));
    add(`${metric} ${names.find(name => name.startsWith('app-stat-level-')).slice(-1)}`, node);
  }
  for (const parity of ['even', 'odd']) {
    for (const node of document.querySelectorAll(`.app-stat-parity-${parity}`)) add(`parity ${parity}`, node);
  }
  return {seen, cells: document.querySelectorAll('td[data-stat-level]').length};
}"""


@pytest.fixture(scope="module")
def browser():
    with chromium() as opened:
        yield opened


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("slug", PAGES)
def test_a_heat_level_has_one_colour_in_every_row_and_in_the_legend(browser, slug: str, theme: str) -> None:
    page = browser.new_page(viewport={"width": 1280, "height": 900}, color_scheme=theme, reduced_motion="reduce")
    page.goto(f"file://{DOCS / slug}.html", wait_until="load")
    page.wait_for_timeout(500)
    got = page.evaluate(_HEAT)
    page.close()
    seen = got["seen"]
    assert got["cells"] >= 10, f"{slug}: bảng không có ô tô nhiệt, phép kiểm mất đối tượng"
    mixed = {key: colours for key, colours in seen.items() if len(colours) != 1}
    assert not mixed, f"{slug} ({theme}): một mức nhiệt hiện nhiều màu, hàng chẵn hoặc chú giải bị quy tắc khác đè: {mixed}"
    colour = {key: next(iter(colours)) for key, colours in seen.items()}
    for metric in {key.split()[0] for key in seen}:
        levels = [colour[key] for key in sorted(colour) if key.split()[0] == metric]
        assert len(set(levels)) == len(levels), f"{slug} ({theme}): các mức của {metric} trùng màu nhau: {levels}"
