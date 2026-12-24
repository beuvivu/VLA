import assert from 'node:assert/strict';
import { test } from 'node:test';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';

const root = new URL('../../', import.meta.url);
const script = process.env.APP_LANDING_SCRIPT ? readFileSync(process.env.APP_LANDING_SCRIPT, 'utf8')
  : execFileSync('python3', ['-c', 'from pages.build_landing_page import _LANDING_SCRIPT; print(_LANDING_SCRIPT)'],
    { cwd: root, env: { ...process.env, PYTHONPATH: 'src' }, encoding: 'utf8' });
const TET = ['2026-02-16', '2026-02-17', '2026-02-18', '2026-02-19'];

function status(t, instant, closed = TET) {
  const data = JSON.stringify({ explain: {}, ...(closed ? { closed } : {}) });
  const dom = new JSDOM(`<!doctype html><body><script type="application/json" id="landing-data">${data}</script>
    <div id="live-status"><span id="live-status-text"></span></div><p id="live-note"></p></body>`,
  { runScripts: 'outside-only' });
  t.after(() => dom.window.close());
  const RealDate = dom.window.Date;
  dom.window.Date = class extends RealDate {
    constructor(...args) { super(...(args.length ? args : [instant])); }
    static now() { return RealDate.parse(instant); }
  };
  dom.window.IntersectionObserver = class { observe() {} };
  dom.window.setInterval = () => 0;
  dom.window.eval(script);
  const doc = dom.window.document;
  return { state: doc.getElementById('live-status').dataset.state,
    text: doc.getElementById('live-status-text').textContent, note: doc.getElementById('live-note').textContent };
}

test('ngày nghỉ Tết: trang chủ nói nghỉ quay và nêu đúng ngày của kỳ tới', t => {
  for (const instant of ['2026-02-16T11:20:00Z', '2026-02-15T17:00:00Z', '2026-02-18T03:00:00Z', '2026-02-19T16:59:00Z']) {
    const seen = status(t, instant);
    assert.equal(seen.state, 'done', instant);
    assert.match(seen.text, /XSMB nghỉ, không quay thưởng/, instant);
    assert.match(seen.note, /ngày 20\/02\/2026/, instant);
  }
});

test('ngày thường quanh Tết vẫn theo giờ quay', t => {
  for (const instant of ['2026-02-15T11:20:00Z', '2026-02-20T11:20:00Z']) {
    const seen = status(t, instant);
    assert.equal(seen.state, 'live', instant);
    assert.match(seen.text, /Đang quay thưởng/, instant);
  }
  for (const instant of ['2026-02-15T16:59:00Z', '2026-02-19T17:00:00Z']) {
    const seen = status(t, instant);
    assert.equal(seen.state, 'done', instant);
    assert.match(seen.text, /Kỳ quay đã kết thúc/, instant);
  }
});

test('trang dựng trước khi có danh sách ngày nghỉ vẫn chạy', t => {
  assert.equal(status(t, '2026-02-16T11:20:00Z', null).state, 'live');
});
