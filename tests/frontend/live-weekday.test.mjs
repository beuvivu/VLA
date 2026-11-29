import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { JSDOM } from 'jsdom';

const script = readFileSync(new URL('../../src/web/assets/live-weekday.js', import.meta.url), 'utf8');
const markup = '<section id="live-weekday" data-summary-url="https://example.test/weekday.json">' +
  '<span data-weekday-range></span><table><tbody data-weekday-body></tbody></table>' +
  '<p data-weekday-verdict></p><p data-weekday-note></p></section>';
const NAMES = ['Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ Nhật'];
const summary = (nextWeekday = 6) => ({
  draws: 4280, first: '2015-01-01', through: '2026-11-28',
  verdict: 'Chưa thứ nào có con số khác chọn bừa <b>x</b>', note: 'Tỉ lệ = số kỳ có về ÷ số kỳ.',
  next_draw: { date: '2026-11-29', weekday: nextWeekday },
  weekdays: NAMES.map((name, index) => ({
    index, name, draws: 611, fair_top_median: 0.282, fair_top_p95: 0.296, top_p_holm: index === 0 ? 0.119 : 1,
    top: [0, 1, 2, 3, 4].map((k) => ({ number: `${index}${k}`, hit_draws: 185 - k, rate: (185 - k) / 611 })),
  })),
});

async function setup(t, fetcher) {
  const dom = new JSDOM(markup, { runScripts: 'outside-only', url: 'https://example.test/live.html' });
  t.after(() => dom.window.close());
  const urls = [];
  dom.window.fetch = async (url) => { urls.push(url); return fetcher(url); };
  dom.window.eval(script);
  await new Promise((resolve) => dom.window.setTimeout(resolve, 0));
  await new Promise((resolve) => dom.window.setTimeout(resolve, 0));
  return { d: dom.window.document, w: dom.window, urls };
}

test('Bảng theo thứ có bảy hàng, mỗi hàng năm số kèm tỉ lệ kỳ có về', async (t) => {
  const { d, urls } = await setup(t, async () => ({ ok: true, json: async () => summary() }));
  assert.deepEqual(urls, ['https://example.test/weekday.json']);
  const rows = [...d.querySelectorAll('[data-weekday-body] tr')];
  assert.equal(rows.length, 7);
  assert.deepEqual(rows.map((r) => r.querySelector('th').firstChild.textContent), NAMES);
  const monday = rows[0];
  assert.deepEqual([...monday.querySelectorAll('.live-weekday-number')].map((n) => n.textContent), ['00', '01', '02', '03', '04']);
  assert.equal(monday.querySelector('.live-weekday-rate').textContent, '30,3%');
  assert.equal(monday.querySelector('.live-weekday-count').textContent, '185/611 kỳ');
  assert.equal(monday.querySelector('td[data-label="p sau hiệu chỉnh"]').textContent, '0,119');
  assert.match(monday.querySelector('td[data-label="Con đầu khi quay công bằng"]').textContent, /^28,2%95%: 29,6%$/);
  assert.equal(d.querySelector('[data-weekday-range]').textContent, '4 280 kỳ · 01/01/2015 → 28/11/2026');
});

test('Thứ của kỳ tới được đánh dấu; kết luận in nguyên văn dưới dạng chữ', async (t) => {
  const { d } = await setup(t, async () => ({ ok: true, json: async () => summary(2) }));
  const rows = [...d.querySelectorAll('[data-weekday-body] tr')];
  assert.deepEqual(rows.map((r, i) => (r.classList.contains('is-next') ? i : -1)).filter((i) => i >= 0), [2]);
  assert.equal(rows[2].querySelector('.live-weekday-badge').textContent, 'Kỳ tới');
  const verdict = d.querySelector('[data-weekday-verdict]');
  assert.equal(verdict.textContent, 'Chưa thứ nào có con số khác chọn bừa <b>x</b>');
  assert.equal(verdict.querySelector('b'), null, 'kết luận phải là chữ, không phải HTML');
  assert.equal(d.querySelector('[data-weekday-note]').textContent, 'Tỉ lệ = số kỳ có về ÷ số kỳ.');
});

test('Tải hỏng thì báo chưa tải được, không để bảng trống im lặng', async (t) => {
  const { d } = await setup(t, async () => ({ ok: false, json: async () => null }));
  assert.equal(d.querySelector('.live-weekday-status').textContent, 'Chưa tải được bảng LOTO theo thứ.');
  assert.equal(d.querySelector('[data-weekday-verdict]').textContent, '');
});
