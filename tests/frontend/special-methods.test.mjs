import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { JSDOM, VirtualConsole } from 'jsdom';

const build = `import json
from pathlib import Path
from forecast import special_methods as sm
from pages import build_special_methods as page
data = sm.run(sm.load(Path("data")))
picks = [("consensus", 36), ("v3", 10), ("v5", 64), ("union", 64), ("msme", 20), ("consensus", 20), ("v4_2", 50), ("v8", 40)]
extra = {f"{k}/{l}": {"dan": page.dan_numbers(data, k, l), "note": page.dan_note(data, k, l), "stats": page.stats_inner(data, k, l),
         "stats_note": page.stats_note(data, k, l), "track": page.track_inner(data, k, l), "matrix": page.matrix_inner(data, (k, 0 if k == "msme" else l))}
         for k, l in picks}
values = [0, 0.0004, 0.0005, 0.0125, 0.05, 0.5, 0.5554, 0.9994, 0.9995, 1, 0.123456, 0.987654]
spreads = [0.0, 0.05, 0.0049, 0.129831, 0.995, 1.0]
def spread_note(c, state):
    copy = json.loads(json.dumps(data))
    copy["next"]["msme"]["confidence"] = c
    copy["next"]["msme"]["state"] = state
    return page.dan_note(copy, "msme", 0)
formats = {"p": [page.p_text(v) for v in values], "values": values, "spreads": spreads,
           "spread_notes": [spread_note(c, i % 3) for i, c in enumerate(spreads)],
           "ratio": [page.ratio_text(h, e) for h, e in [(10, 9.995), (406, 393.7), (7, 8), (3613, 3626.37), (0, 3.5)]],
           "expected": [page.expected_text(e) for e in [393.7, 716.25, 1417.25, 12.34, 0.005, 3626.37]]}
print(json.dumps({"page": page.render(data), "extra": extra, "formats": formats}))`;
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

async function open(t, search = '', clipboard = undefined) {
  const virtualConsole = new VirtualConsole();
  const errors = [];
  virtualConsole.on('jsdomError', (error) => errors.push(error));
  const dom = new JSDOM(fixture.page, { url: `https://example.test/dan-dac-biet.html${search}`, runScripts: 'outside-only', virtualConsole });
  t.after(() => dom.window.close());
  if (clipboard) Object.defineProperty(dom.window.navigator, 'clipboard', { value: clipboard, configurable: true });
  for (const script of dom.window.document.querySelectorAll('script:not([src])')) {
    if (script.type !== 'application/json' && script.textContent.includes('SpecialMethods')) dom.window.eval(script.textContent);
  }
  if (dom.window.document.readyState === 'loading') {
    await new Promise((resolve) => dom.window.document.addEventListener('DOMContentLoaded', resolve));
  }
  t.after(() => assert.deepEqual(errors, []));
  return dom;
}

const picks = Object.keys(fixture.extra).map((key) => {
  const [method, level] = key.split('/');
  return [key, method, Number(level)];
});

function shown(dom) {
  const doc = dom.window.document;
  return {
    dan: [...doc.querySelectorAll('#app-dd-dan li')].map((li) => li.textContent),
    note: doc.getElementById('app-dd-dan-note').textContent,
    stats: [...doc.getElementById('app-dd-stats').childNodes].map(serial),
    statsNote: doc.getElementById('app-dd-stats-note').textContent,
    track: [...doc.getElementById('app-dd-track').childNodes].map(serial),
    pressed: [...doc.querySelectorAll('.app-dd-cell')].map((c) => c.getAttribute('aria-pressed')),
  };
}

function printed(key) {
  const want = fixture.extra[key];
  const matrix = new JSDOM(`<!doctype html><table>${want.matrix}</table>`).window.document;
  return {
    dan: want.dan,
    note: want.note,
    stats: parsedTable(want.stats),
    statsNote: want.stats_note,
    track: parsedTable(want.track),
    pressed: [...matrix.querySelectorAll('.app-dd-cell')].map((c) => c.getAttribute('aria-pressed')),
  };
}

test('trang in sẵn trùng bản Python cho lựa chọn mặc định', async (t) => {
  const dom = await open(t);
  assert.deepEqual(shown(dom), printed('consensus/36'));
});

test('mỗi lựa chọn dựng trên trình duyệt trùng bản Python', async (t) => {
  const dom = await open(t);
  const doc = dom.window.document;
  const method = doc.getElementById('app-dd-method');
  const level = doc.getElementById('app-dd-level');
  for (const [key, name, size] of picks) {
    level.value = String(size);
    level.dispatchEvent(new dom.window.Event('change'));
    method.value = name;
    method.dispatchEvent(new dom.window.Event('change'));
    assert.equal(level.disabled, name === 'msme', key);
    assert.deepEqual(shown(dom), printed(key), key);
  }
});

test('địa chỉ giữ lựa chọn và mở lại đúng lựa chọn ấy', async (t) => {
  const dom = await open(t, '?pp=union&muc=64');
  const doc = dom.window.document;
  assert.equal(doc.getElementById('app-dd-method').value, 'union');
  assert.equal(doc.getElementById('app-dd-level').value, '64');
  assert.deepEqual(shown(dom), printed('union/64'));
  const method = doc.getElementById('app-dd-method');
  method.value = 'consensus';
  method.dispatchEvent(new dom.window.Event('change'));
  assert.equal(dom.window.location.search, '?muc=64');
  const level = doc.getElementById('app-dd-level');
  level.value = '36';
  level.dispatchEvent(new dom.window.Event('change'));
  assert.equal(dom.window.location.search, '');
  method.value = 'msme';
  method.dispatchEvent(new dom.window.Event('change'));
  assert.equal(dom.window.location.search, '?pp=msme');
  const bad = await open(t, '?pp=khong-co&muc=37');
  assert.deepEqual(shown(bad), printed('consensus/36'));
});

test('bấm một ô của bảng mọi phương pháp chọn đúng phương pháp và cỡ dàn', async (t) => {
  const dom = await open(t);
  const doc = dom.window.document;
  doc.querySelector('.app-dd-cell[data-pp="v3"][data-muc="10"]').click();
  assert.deepEqual(shown(dom), printed('v3/10'));
  assert.equal(dom.window.location.search, '?pp=v3&muc=10');
  doc.querySelector('.app-dd-cell[data-pp="msme"]').click();
  const msme = printed('msme/20');
  assert.deepEqual(shown(dom).dan, msme.dan);
  assert.deepEqual(shown(dom).note, msme.note);
  assert.deepEqual(shown(dom).stats, msme.stats);
  assert.deepEqual(shown(dom).track, msme.track);
  assert.deepEqual(shown(dom).pressed, msme.pressed);
  assert.equal(doc.getElementById('app-dd-level').value, '10');
  doc.querySelector('.app-dd-cell[data-pp="v8"][data-muc="40"]').click();
  assert.deepEqual(shown(dom), printed('v8/40'));
});

test('nút chép dàn chép đúng dàn đang hiện, và báo khi không chép được', async (t) => {
  const copied = [];
  const dom = await open(t, '?pp=v4_2&muc=50', { writeText: async (text) => { copied.push(text); } });
  const doc = dom.window.document;
  doc.getElementById('app-dd-copy').click();
  await new Promise((resolve) => dom.window.setTimeout(resolve, 0));
  assert.deepEqual(copied, [fixture.extra['v4_2/50'].dan.join(' ')]);
  assert.equal(doc.getElementById('app-dd-copy-status').textContent, 'Đã chép 50 số.');
  const method = doc.getElementById('app-dd-method');
  method.value = 'v3';
  method.dispatchEvent(new dom.window.Event('change'));
  assert.equal(doc.getElementById('app-dd-copy-status').textContent, '');
  const broken = await open(t, '', { writeText: async () => { throw new Error('bị chặn'); } });
  broken.window.document.getElementById('app-dd-copy').click();
  await new Promise((resolve) => broken.window.setTimeout(resolve, 0));
  assert.equal(broken.window.document.getElementById('app-dd-copy-status').textContent, 'Không chép được: hãy bôi đen dàn rồi chép tay.');
});

test('cách làm tròn số trên trình duyệt trùng bản Python', async (t) => {
  const dom = await open(t);
  const api = dom.window.SpecialMethods;
  assert.deepEqual(Array.from(fixture.formats.values, (v) => api.pText(v)), fixture.formats.p);
  assert.deepEqual([[10, 9.995], [406, 393.7], [7, 8], [3613, 3626.37], [0, 3.5]].map(([h, e]) => api.ratioText(h, e)), fixture.formats.ratio);
  assert.deepEqual([393.7, 716.25, 1417.25, 12.34, 0.005, 3626.37].map((e) => api.expectedText(e)), fixture.formats.expected);
  const data = JSON.parse(dom.window.document.getElementById('app-dd-data').textContent);
  const notes = fixture.formats.spreads.map((c, i) => {
    data.next.msme.confidence = c;
    data.next.msme.state = i % 3;
    return api.danNote(data, 'msme', 0);
  });
  assert.deepEqual(notes, fixture.formats.spread_notes);
});
