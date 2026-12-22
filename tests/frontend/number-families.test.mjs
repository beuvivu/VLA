import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const root = new URL('../../', import.meta.url);
const WINDOWS = [7, 10, 30, 100];
const PAGES = {
  'cau-giai-dac-biet': {numbers: draw => [draw.s.slice(-2)], perDraw: 1},
  'cap-lon-loto': {numbers: draw => draw.n, perDraw: 27},
};
const two = value => String(value).padStart(2, '0');
const day = index => new Date(Date.UTC(2026, 0, 1 + index + Math.floor(index / 9))).toISOString().slice(0, 10);

function randomHistory(length, seed) {
  let state = seed;
  const next = () => {
    state = (Math.imul(state, 1103515245) + 12345) >>> 0;
    return Math.floor(((state >>> 8) % 10007) * 100 / 10007);
  };
  return Array.from({length}, (_, index) => {
    const n = Array.from({length: 27}, () => two(next()));
    return {d: day(index), s: `123${n[0]}`, n};
  });
}

const tiny = ['07', '07', '30', '07', '00', '12', '21'].map((number, index) => ({
  d: day(index), s: `000${number}`, n: [number, number, ...Array(25).fill('99')],
}));
const histories = {random: randomHistory(130, 20261222), tiny, empty: []};
const build = `import json,sys
from core.number_reference import unique_bo_catalog
from pages.build_stat_pages import PAGES,render_page
fixtures=json.load(sys.stdin)
slugs={"cau-giai-dac-biet","cap-lon-loto"}
print(json.dumps({"families":[[row["canonical_family_id"],list(row["members"])] for row in unique_bo_catalog()],
 "pages":{key:{p.slug:render_page(p,rows,generated="2026-12-22T00:00:00Z") for p in PAGES if p.slug in slugs} for key,rows in fixtures.items()}}))`;
const built = JSON.parse(execFileSync(process.env.CODEX_PRIMARY_RUNTIME_PYTHON || 'python3', ['-c', build], {
  cwd: fileURLToPath(root), env: {...process.env, PYTHONPATH: 'src'},
  input: JSON.stringify(histories), encoding: 'utf8', maxBuffer: 16 * 1024 * 1024,
}));

function setup(t, slug, history) {
  const errors = [];
  const dom = new JSDOM(built.pages[history][slug], {
    url: `https://example.test/${slug}.html`, runScripts: 'dangerously', pretendToBeVisual: true,
    beforeParse(w) {
      w.addEventListener('error', event => errors.push(String(event.error)));
      w.ResizeObserver = class {observe() {}};
      w.HTMLElement.prototype.scrollIntoView = function () {};
      w.matchMedia = () => ({matches: false, addEventListener() {}});
    },
  });
  t.after(() => {dom.window.close(); assert.deepEqual(errors, []);});
  assert.deepEqual(errors, []);
  return dom;
}
function range(dom, from, to) {
  for (const [id, value] of [['sp-from', from], ['sp-to', to]]) {
    const input = dom.window.document.getElementById(id);
    input.value = value;
    input.dispatchEvent(new dom.window.Event('change', {bubbles: true}));
  }
}
const rowsOf = dom => [...dom.window.document.querySelectorAll('#sp-bo tbody tr')]
  .map(row => [...row.cells].map(cell => cell.textContent));
const rowOf = (dom, family) => [...dom.window.document.querySelectorAll('#sp-bo tbody tr')]
  .find(row => row.cells[0].textContent === family);

function expectedRows(history, {numbers, perDraw}, first, last) {
  const upTo = history.slice(0, last + 1);
  return built.families.map(([id, members]) => {
    const hits = draws => {
      let total = 0;
      for (const draw of draws) for (const number of numbers(draw)) if (members.includes(number)) total++;
      return total;
    };
    const waits = members.map(member => {
      let wait = 0;
      for (let index = last; index >= 0 && !numbers(upTo[index]).includes(member); index--) wait++;
      return wait;
    });
    const longest = Math.max(...waits);
    const inRange = upTo.slice(first);
    return [id, members.join(' '), String(hits(inRange)),
      (inRange.length * perDraw * members.length / 100).toFixed(1).replace('.', ','),
      ...WINDOWS.map(size => upTo.length >= size ? String(hits(upTo.slice(upTo.length - size))) : '—'),
      String(Math.min(...waits)), `${longest}số ${members[waits.indexOf(longest)]}`];
  });
}

test('danh mục có 15 bộ phủ đúng 100 số', () => {
  assert.equal(built.families.length, 15);
  assert.deepEqual(built.families.flatMap(([, members]) => members).sort(), Array.from({length: 100}, (_, i) => two(i)));
});

for (const [slug, kind] of Object.entries(PAGES)) {
  test(`${slug}: 15 bộ khớp phép đếm từng số ở mọi dải, cửa sổ và số kỳ chưa về lùi từ kỳ cuối của dải`, t => {
    const dom = setup(t, slug, 'random'), history = histories.random;
    const headers = [...dom.window.document.querySelectorAll('#sp-bo thead th')].map(cell => cell.textContent);
    assert.deepEqual(headers, ['Bộ', 'Các số', 'Lượt trong dải', 'Mức chọn bừa', '7 kỳ cuối', '10 kỳ cuối',
      '30 kỳ cuối', '100 kỳ cuối', 'Bộ chưa về (kỳ)', 'Số gan nhất (kỳ)']);
    assert.deepEqual(rowsOf(dom), expectedRows(history, kind, 40, 129));
    for (const [first, last] of [[0, 129], [100, 129], [20, 104], [3, 98], [5, 5]]) {
      range(dom, history[first].d, history[last].d);
      assert.deepEqual(rowsOf(dom), expectedRows(history, kind, first, last), `${first}–${last}`);
    }
  });

  test(`${slug}: ô đã đánh dấu đi theo bộ khi đổi dải, không biến thành cặp số`, t => {
    const dom = setup(t, slug, 'random'), d = dom.window.document;
    d.getElementById('sp-pair-mode').click();
    const cell = rowOf(dom, '13').cells[0];
    cell.click();
    assert.ok(cell.classList.contains('marked'));
    assert.equal(d.querySelectorAll('.marked').length, 1);
    range(dom, histories.random[100].d, histories.random[129].d);
    assert.ok(rowOf(dom, '13').cells[0].classList.contains('marked'));
    assert.equal(d.querySelectorAll('.marked').length, 1);
  });

  test(`${slug}: dải không có kỳ nào thì bảng nói rõ, không in số`, t => {
    for (const history of ['random', 'empty']) {
      const dom = setup(t, slug, history), d = dom.window.document;
      if (history === 'random') range(dom, '2030-01-01', '2030-01-02');
      assert.equal(d.querySelectorAll('#sp-bo tbody .sp-empty-row').length, 1);
      assert.equal(d.querySelectorAll('#sp-bo [data-stat-value]').length, 0);
      assert.doesNotMatch(d.getElementById('sp-bo').textContent, /NaN|Infinity|undefined/);
    }
  });
}

test('sổ ngắn: cửa sổ dài hơn sổ in gạch, số chưa về lần nào đếm trọn sổ', t => {
  const special = setup(t, 'cau-giai-dac-biet', 'tiny');
  assert.deepEqual([...rowOf(special, '02').cells].map(cell => cell.textContent),
    ['02', '02 07 20 25 52 57 70 75', '3', '0,6', '3', '—', '—', '—', '3', '7số 02']);
  assert.deepEqual([...rowOf(special, '00').cells].map(cell => cell.textContent),
    ['00', '00 05 50 55', '1', '0,3', '1', '—', '—', '—', '2', '7số 05']);
  const loto = setup(t, 'cap-lon-loto', 'tiny');
  assert.deepEqual([...rowOf(loto, '02').cells].map(cell => cell.textContent),
    ['02', '02 07 20 25 52 57 70 75', '6', '15,1', '6', '—', '—', '—', '3', '7số 02']);
  const gap = rowOf(special, '02').cells[8], oldest = rowOf(special, '02').cells[9];
  assert.equal(gap.dataset.statMetric, 'gap');
  assert.equal(gap.dataset.statValue, '3');
  assert.match(gap.getAttribute('aria-label'), /Bộ 02 · Chưa về: 3 kỳ/);
  assert.equal(oldest.dataset.statValue, '7');
  assert.match(oldest.getAttribute('aria-label'), /Bộ 02 · Số 02 gan nhất: 7 kỳ/);
  const d = special.window.document;
  assert.match(d.getElementById('app-family-gap-legend').textContent, /^Bộ chưa về0 kỳ/);
  assert.match(d.getElementById('app-family-oldest-legend').textContent, /^Số gan nhất0 kỳ.*7 kỳ/);
});
