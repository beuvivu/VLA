import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { JSDOM, VirtualConsole } from 'jsdom';

const build = `import json
from pathlib import Path
from pages import build_special_trend as page
from stats import special_trend as st
dates, digits = st.load(Path("data"))
om = st.omissions(digits)
data = st.payload(dates, digits)
extra = {}
for w in (10, 80, 3000):
    freq, gan, note = page.heat_parts(om, w)
    extra[str(w)] = {"table": page.table_inner(dates, digits, om, w) if w != 3000 else "", "freq": freq, "gan": gan, "note": note}
short = st.omissions(digits[:23])
freq, gan, note = page.heat_parts(short, 30)
extra["short"] = {"table": page.table_inner(dates[:23], digits[:23], short, 30), "freq": freq, "gan": gan, "note": note}
print(json.dumps({"page": page.render(data, dates, digits, om), "extra": extra}))`;
const fixture = JSON.parse(execFileSync(process.env.APP_TEST_PYTHON || 'python3', ['-c', build], {
  cwd: fileURLToPath(new URL('../../', import.meta.url)), env: { ...process.env, PYTHONPATH: 'src' },
  encoding: 'utf8', maxBuffer: 256 * 1024 * 1024,
}));

const serial = (node) => (node.nodeType === 3 ? node.data
  : [node.tagName, [...node.attributes].map((a) => [a.name, a.value]), [...node.childNodes].map(serial)]);

function parsedTable(inner) {
  const dom = new JSDOM(`<!doctype html><table>${inner}</table>`);
  return [...dom.window.document.querySelector('table').childNodes].map(serial);
}

async function open(t, search = '') {
  const virtualConsole = new VirtualConsole();
  const errors = [];
  virtualConsole.on('jsdomError', (error) => errors.push(error));
  const dom = new JSDOM(fixture.page, { url: `https://example.test/xu-huong-dac-biet.html${search}`, runScripts: 'outside-only', virtualConsole });
  t.after(() => dom.window.close());
  for (const script of dom.window.document.querySelectorAll('script:not([src])')) {
    if (script.type !== 'application/json' && script.textContent.includes('SpecialTrend')) dom.window.eval(script.textContent);
  }
  if (dom.window.document.readyState === 'loading') {
    await new Promise((resolve) => dom.window.document.addEventListener('DOMContentLoaded', resolve));
  }
  t.after(() => assert.deepEqual(errors, []));
  return dom;
}

function jsTable(dom, size) {
  const { SpecialTrend: api } = dom.window;
  const data = JSON.parse(dom.window.document.getElementById('app-xh-data').textContent);
  return api.tableParts(api.prepare(data.draws), size, data.positions);
}

test('bảng dựng trên trình duyệt trùng từng ô bảng Python in sẵn, ở mọi cỡ cửa sổ đã ghim', async (t) => {
  const printed = new JSDOM(fixture.page);
  t.after(() => printed.window.close());
  const server = [...printed.window.document.getElementById('app-xh-table').childNodes].map(serial);
  const dom = await open(t);
  assert.deepEqual(Array.from(jsTable(dom, 30).parts, serial), server);
  for (const size of [10, 80]) {
    assert.deepEqual(Array.from(jsTable(dom, size).parts, serial), parsedTable(fixture.extra[String(size)].table), `cửa sổ ${size}`);
  }
});

test('bản đồ nhiệt và câu tóm tắt trùng bản Python', async (t) => {
  const printed = new JSDOM(fixture.page);
  t.after(() => printed.window.close());
  const doc = printed.window.document;
  const dom = await open(t);
  const { SpecialTrend: api } = dom.window;
  const data = JSON.parse(dom.window.document.getElementById('app-xh-data').textContent);
  const prepared = api.prepare(data.draws);
  const heat = (size) => {
    const stats = api.windowStats(prepared, size);
    return {
      freq: Array.from(api.heatParts(stats, data.positions, stats.freq, (v) => api.freqTier(v, stats.rows)), serial),
      gan: Array.from(api.heatParts(stats, data.positions, stats.gan, api.ganTier), serial),
      note: api.heatNote(stats),
    };
  };
  const at30 = heat(30);
  assert.deepEqual(at30.freq, [...doc.getElementById('app-xh-heat-freq').childNodes].map(serial));
  assert.deepEqual(at30.gan, [...doc.getElementById('app-xh-heat-gan').childNodes].map(serial));
  assert.equal(at30.note, doc.getElementById('app-xh-heat-note').textContent);
  for (const size of [10, 80, 3000]) {
    const got = heat(size);
    const want = fixture.extra[String(size)];
    assert.deepEqual(got.freq, parsedTable(want.freq), `tần suất ${size}`);
    assert.deepEqual(got.gan, parsedTable(want.gan), `gan ${size}`);
    assert.equal(got.note, want.note);
  }
});

test('sổ ngắn hơn cửa sổ: bảng, bản đồ nhiệt và câu tóm tắt vẫn trùng bản Python', async (t) => {
  const dom = await open(t);
  const { SpecialTrend: api } = dom.window;
  const data = JSON.parse(dom.window.document.getElementById('app-xh-data').textContent);
  const prepared = api.prepare(data.draws.slice(0, 23));
  const stats = api.windowStats(prepared, 30);
  const want = fixture.extra.short;
  assert.equal(stats.rows, 23);
  assert.deepEqual(Array.from(api.tableParts(prepared, 30, data.positions).parts, serial), parsedTable(want.table));
  assert.deepEqual(Array.from(api.heatParts(stats, data.positions, stats.freq, (v) => api.freqTier(v, stats.rows)), serial), parsedTable(want.freq));
  assert.deepEqual(Array.from(api.heatParts(stats, data.positions, stats.gan, api.ganTier), serial), parsedTable(want.gan));
  assert.equal(api.heatNote(stats), want.note);
  assert.match(want.note, /về trung bình 2,3 lần/);
});

test('đổi số kỳ, ẩn vị trí và các công tắc hiển thị', async (t) => {
  const dom = await open(t, '?ky=80');
  const d = dom.window.document;
  const table = d.getElementById('app-xh-table');
  assert.equal(table.querySelectorAll('tbody tr').length, 80);
  assert.equal(d.getElementById('app-xh-window').value, '80');
  assert.deepEqual([...table.querySelectorAll('tbody tr')].map(serial), parsedTable(fixture.extra['80'].table)[1][2]);
  assert.equal(d.querySelectorAll('#app-xh-lines polyline').length, 5);
  const select = d.getElementById('app-xh-window');
  select.value = '10';
  select.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
  assert.equal(table.querySelectorAll('tbody tr').length, 10);
  assert.equal(new URL(dom.window.location.href).searchParams.get('ky'), '10');
  assert.equal(d.getElementById('app-xh-heat-note').textContent, fixture.extra['10'].note);
  select.value = '30';
  select.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
  assert.equal(new URL(dom.window.location.href).searchParams.get('ky'), null);

  const box = d.querySelector('[data-pos-toggle="2"]');
  box.checked = false;
  box.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
  assert.ok(table.classList.contains('app-xh-hide-2'));
  assert.deepEqual([...d.querySelectorAll('#app-xh-lines polyline')].map((l) => l.getAttribute('data-pos')), ['0', '1', '3', '4']);
  const lines = d.getElementById('app-xh-show-lines');
  lines.checked = false;
  lines.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
  assert.equal(d.getElementById('app-xh-lines').hidden, true);
  assert.equal(d.querySelectorAll('#app-xh-lines polyline').length, 0);
  for (const [id, cls] of [['app-xh-show-num', 'app-xh-no-num'], ['app-xh-show-fill', 'app-xh-no-fill']]) {
    const input = d.getElementById(id);
    input.checked = false;
    input.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
    assert.ok(table.classList.contains(cls), cls);
  }
  const font = d.getElementById('app-xh-font');
  font.value = '15';
  font.dispatchEvent(new dom.window.Event('input', { bubbles: true }));
  assert.equal(table.style.getPropertyValue('--app-xh-font'), '15px');
  assert.equal(d.getElementById('app-xh-font-out').textContent, '15px');
});

test('đường nối đi qua đúng các ô tròn của từng vị trí, theo thứ tự kỳ', async (t) => {
  const dom = await open(t);
  const d = dom.window.document;
  const table = d.getElementById('app-xh-table');
  const hits = [...table.querySelectorAll('tbody .app-xh-hit[data-pos="0"] b')];
  let n = 0;
  for (const ball of hits) {
    const k = n;
    ball.getBoundingClientRect = () => ({ left: 10 * k, top: 20 * k, width: 4, height: 6, right: 0, bottom: 0 });
    n += 1;
  }
  d.getElementById('app-xh-show-lines').dispatchEvent(new dom.window.Event('change', { bubbles: true }));
  const line = d.querySelector('#app-xh-lines polyline[data-pos="0"]');
  const want = hits.map((_, k) => `${(10 * k + 2).toFixed(1)},${(20 * k + 3).toFixed(1)}`).join(' ');
  assert.equal(line.getAttribute('points'), want);
  assert.equal(hits.length, 30);
});

test('chữ số chưa từng về đếm tới đầu sổ, mức nhiệt đặt đúng ngưỡng', async (t) => {
  const { SpecialTrend: api } = (await open(t)).window;
  const data = api.prepare(['2026010312345', '2026010200000', '2026010100009']);
  const at = (i, p, d) => data.om[i * 50 + p * 10 + d];
  assert.deepEqual([at(0, 0, 7), at(1, 0, 7), at(2, 0, 7)], [3, 2, 1]);
  assert.deepEqual([at(0, 4, 9), at(1, 4, 9), at(2, 4, 9)], [2, 1, 0]);
  assert.deepEqual([at(0, 0, 1), at(1, 0, 0), at(0, 0, 0)], [0, 0, 1]);
  assert.equal(data.dates[0], '03/01/2026');
  assert.deepEqual(Array.from(data.digits.subarray(0, 5)), [1, 2, 3, 4, 5]);
  assert.deepEqual([0, 9, 10, 19, 20, 45].map(api.ganTier), [0, 0, 1, 1, 2, 2]);
  for (const rows of [10, 30, 50, 80, 150, 200, 500, 1000, 3000]) {
    for (let freq = 0; freq < rows / 4; freq += 1) {
      const want = 8 * freq >= rows ? 2 : 40 * freq <= 3 * rows ? 0 : 1;
      assert.equal(api.freqTier(freq, rows), want, `${rows}:${freq}`);
    }
  }
  assert.equal(api.freqTier(4, 30), 2);
  assert.equal(api.freqTier(3, 30), 1);
  assert.equal(api.freqTier(2, 30), 0);
  assert.equal(api.avgGapTenths(10, 1), 45);
  assert.equal(api.tenths(45), '4,5');
});
