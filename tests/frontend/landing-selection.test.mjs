import assert from 'node:assert/strict';
import { test } from 'node:test';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';

const root = new URL('../../', import.meta.url);
const script = process.env.APP_LANDING_SCRIPT ? readFileSync(process.env.APP_LANDING_SCRIPT, 'utf8')
  : execFileSync('python3', ['-c', 'from pages.build_landing_page import _LANDING_SCRIPT; print(_LANDING_SCRIPT)'],
    { cwd: root, env: { ...process.env, PYTHONPATH: 'src' }, encoding: 'utf8' });
function start(t, explain = {}) {
  const ids = ['num', 'mode', 'title', 'score', 'prob', 'reason', 'evidence', 'summary', 'lines'];
  const dom = new JSDOM(`<!doctype html><body><script type="application/json" id="landing-data">${JSON.stringify({ explain })}</script>
    ${ids.map(id => `<div id="inspect-${id}"></div>`).join('')}
    <button id="first" data-mode="loto" data-number="12">12</button>
    <button id="again" data-mode="loto" data-number="12">12</button>
    <button id="other" data-mode="de" data-number="12">12</button>
    <button id="pair" data-pair="49-54">49–54</button>
    <button id="nextpair" data-pair="12-68">12–68</button>
    <p id="app-pair-feedback" role="status"></p></body>`, { runScripts: 'outside-only' });
  t.after(() => dom.window.close());
  dom.window.IntersectionObserver = class { observe() {} };
  dom.window.eval(script);
  return dom.window.document;
}
test('Chọn số phản hồi đồng bộ ở mọi bản sao và giữ riêng Đặc Biệt/LOTO', t => {
  const doc = start(t);
  doc.getElementById('other').click();
  assert.equal(doc.getElementById('other').getAttribute('aria-pressed'), 'true');
  assert.equal(doc.getElementById('first').getAttribute('aria-pressed'), 'false');
  doc.getElementById('again').click();
  assert.equal(doc.getElementById('first').getAttribute('aria-pressed'), 'true');
  assert.equal(doc.getElementById('again').getAttribute('aria-pressed'), 'true');
  assert.equal(doc.getElementById('other').getAttribute('aria-pressed'), 'false');
  assert.equal(doc.getElementById('inspect-num').textContent, '12');
  assert.match(doc.getElementById('app-pair-feedback').textContent, /Đã chọn số 12/);
});
test('Chọn cặp cho phản hồi rõ số đang xem; chọn số khác bỏ trạng thái cặp cũ', t => {
  const doc = start(t);
  doc.getElementById('pair').click();
  assert.equal(doc.getElementById('inspect-num').textContent, '49');
  assert.equal(doc.getElementById('pair').getAttribute('aria-pressed'), 'true');
  assert.match(doc.getElementById('app-pair-feedback').textContent, /49–54.*số 49/);
  doc.getElementById('nextpair').click();
  assert.equal(doc.getElementById('pair').getAttribute('aria-pressed'), 'false');
  assert.equal(doc.getElementById('nextpair').getAttribute('aria-pressed'), 'true');
  doc.getElementById('other').click();
  assert.equal(doc.getElementById('nextpair').getAttribute('aria-pressed'), 'false');
  assert.equal(doc.querySelectorAll('[data-pair].app-number-selected').length, 0);
});

const number = (score, prob, lines = []) => ({ score, prob, reason: 'gan/nhịp cao', evidence: 'gan 3 kỳ', summary: 'Số', lines });
const shown = (doc, mode, n) => {
  doc.defaultView.showNumber(mode, n);
  return doc.getElementById('inspect-prob').textContent;
};
test('Xác suất dưới 1% của Đặc Biệt không bị đọc thành gần 100%', t => {
  const doc = start(t, {
    de: { '00': number(40, 0.0100), '01': number(53.026, 0.01000336), '02': number(30, 0.009999), '03': number(9, 0.0049) },
    loto: { '00': number(74.8, 0.237866) },
  });
  assert.deepEqual(['00', '01', '02', '03'].map(n => shown(doc, 'de', n)), ['1,00%', '1,00%', '1,00%', '0,49%']);
  assert.equal(shown(doc, 'loto', '00'), '23,79%');
  assert.equal(doc.getElementById('inspect-score').textContent, '74,8');
  assert.equal(shown(doc, 'loto', '01'), '—');
});
test('Đường cầu trong khung chi tiết ghi độ trễ, chuỗi và điểm, không ghi tỉ lệ trong mẫu như xác suất', t => {
  const line = { lag: '13', path_line: 'L13: A(3) + B(1) → 31', streak: '0', score: '11.1', reason: 'Cầu bền: trúng 28/1980 kỳ; dự báo kỳ tới 1,00%.' };
  const doc = start(t, { de: { 31: number(49.8, 0.01, [line]) } });
  doc.defaultView.showNumber('de', '31');
  const [title, metrics, reason] = [...doc.querySelector('#inspect-lines li').children].filter(el => el.tagName !== 'BR');
  assert.equal(title.textContent, line.path_line);
  assert.equal(metrics.textContent, 'Độ trễ 13 ngày · chuỗi hiện tại 0 kỳ · điểm quy tắc 11,1');
  assert.equal(reason.textContent, line.reason);
});
test('Trang đang xuất bản in đúng xác suất của tệp dự báo cho cả 200 số', t => {
  const page = new JSDOM(readFileSync(new URL('docs/index.html', root), 'utf8'));
  t.after(() => page.window.close());
  const doc = start(t, JSON.parse(page.window.document.getElementById('landing-data').textContent).explain);
  for (const mode of ['de', 'loto']) {
    const [head, ...rows] = readFileSync(new URL(`data/ai_ml/cau_keo_${mode}_all.csv`, root), 'utf8').trim().split('\n');
    const [n, p] = ['number_str', 'prob'].map(name => head.split(',').findIndex(cell => cell.replaceAll('"', '') === name));
    assert.equal(rows.length, 100);
    for (const row of rows) {
      const cells = row.split(',');
      const text = shown(doc, mode, cells[n].replaceAll('"', ''));
      assert.ok(Math.abs(parseFloat(text.replace(',', '.')) / 100 - Number(cells[p])) < 6e-5, `${mode} ${cells[n]}: ${text}`);
    }
  }
});
