import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const scripts = ['chat-engine', 'chat-parser', 'home-chat']
  .map((name) => readFileSync(new URL(`../../src/web/assets/${name}.js`, import.meta.url), 'utf8'));
const payload = JSON.parse(execFileSync(process.env.APP_TEST_PYTHON || 'python3', ['-c', `import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, "tests")
from chatbot_helpers import make_repo
from chatbot import web_data, web_vietlott
with tempfile.TemporaryDirectory() as tmp:
    root = make_repo(Path(tmp) / "repo")
    print(json.dumps({"traditional": web_data.traditional_payload(root), "vietlott": web_vietlott.vietlott_payload(root)}))`], {
  cwd: ROOT, env: { ...process.env, PYTHONPATH: 'src' }, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'],
}));
const LAST = payload.traditional.lotteries.xsmb.dates.at(-1);
const SECTION = JSON.parse(execFileSync(process.env.APP_TEST_PYTHON || 'python3', ['-c', `import json
from web.home_chat import EXAMPLE_GROUPS, render_chat_section
print(json.dumps({"html": render_chat_section(), "examples": [t for _, group in EXAMPLE_GROUPS for t in group]}))`], {
  cwd: ROOT, env: { ...process.env, PYTHONPATH: 'src' }, encoding: 'utf8',
}));

async function open(t, fetcher, now) {
  const dom = new JSDOM(`<!doctype html><html><head><link rel="stylesheet" href="assets/home-chat.css" data-app-chat></head><body><main id="app-main">${SECTION.html}</main></body></html>`, {
    runScripts: 'outside-only', url: 'https://example.test/index.html', pretendToBeVisual: true,
  });
  t.after(() => dom.window.close());
  const urls = [];
  dom.window.Element.prototype.scrollIntoView = function () {};
  dom.window.fetch = async (url) => {
    urls.push(url);
    return fetcher ? fetcher(url) : { ok: true, json: async () => JSON.parse(JSON.stringify(url.includes('vietlott') ? payload.vietlott : payload.traditional)) };
  };
  if (now) {
    const Real = dom.window.Date;
    dom.window.Date = class extends Real {
      constructor(...args) { super(...(args.length ? args : [now])); }
      static now() { return new Real(now).getTime(); }
    };
  }
  scripts.forEach((code) => dom.window.eval(code));
  const d = dom.window.document;
  const settle = async () => {
    for (let i = 0; i < 20 && d.querySelector('.app-chat-msg[aria-busy]'); i += 1) {
      await new Promise((resolve) => dom.window.setTimeout(resolve, 5));
    }
    await new Promise((resolve) => dom.window.setTimeout(resolve, 5));
  };
  const ask = async (text) => {
    d.querySelector('#app-chat-input').value = text;
    d.querySelector('#app-chat-form').dispatchEvent(new dom.window.Event('submit', { cancelable: true, bubbles: true }));
    await settle();
    const answers = d.querySelectorAll('.app-chat-msg.is-bot');
    return answers[answers.length - 1];
  };
  return { w: dom.window, d, urls, ask, settle };
}

test('Khung nằm sẵn trong trang; chạm vào ô hỏi mới tải sổ, và chỉ tải một lần', async (t) => {
  const { d, w, urls, settle } = await open(t);
  const box = d.querySelector('#app-chat');
  assert.ok(box.classList.contains('is-ready'));
  assert.equal(d.querySelector('.app-chat-launcher'), null);
  assert.equal(d.querySelectorAll('#app-chat-log .app-chat-msg').length, 1);
  assert.deepEqual(urls, []);
  const input = d.querySelector('#app-chat-input');
  input.dispatchEvent(new w.FocusEvent('focus'));
  await settle();
  assert.equal(d.querySelector('#app-chat-status').textContent.startsWith(`Sổ XSMB đến ${LAST.slice(8)}/${LAST.slice(5, 7)}/${LAST.slice(0, 4)}`), true);
  input.dispatchEvent(new w.FocusEvent('focus'));
  await settle();
  assert.deepEqual(urls, ['assets/chat-traditional.json']);
});

test('Mỗi câu hỏi mẫu bên cạnh khung đều ra câu trả lời có số trên sổ đã xuất bản', async (t) => {
  const published = {
    traditional: JSON.parse(readFileSync(new URL('../../docs/assets/chat-traditional.json', import.meta.url), 'utf8')),
    vietlott: JSON.parse(readFileSync(new URL('../../docs/assets/chat-vietlott.json', import.meta.url), 'utf8')),
  };
  const last = published.traditional.lotteries.xsmb.dates.at(-1);
  const { d, settle } = await open(t, async (url) => ({ ok: true, json: async () => JSON.parse(JSON.stringify(url.includes('vietlott') ? published.vietlott : published.traditional)) }),
    `${last}T13:00:00Z`);
  const chips = [...d.querySelectorAll('.app-chat-side [data-app-chat-ask]')];
  assert.deepEqual(chips.map((c) => c.getAttribute('data-app-chat-ask')), SECTION.examples);
  for (const chip of chips) {
    chip.click();
    await settle();
    const answers = d.querySelectorAll('.app-chat-msg.is-bot');
    const answer = answers[answers.length - 1];
    const errors = [...answer.querySelectorAll('.app-chat-error')].map((e) => e.textContent);
    assert.deepEqual(errors, [], chip.textContent);
    assert.ok(answer.querySelector('.app-chat-title'), `${chip.textContent}: ${answer.textContent.slice(0, 200)}`);
  }
});

test('Cuộc hỏi mới xoá các câu đã hỏi, giữ lời chào và quên ngữ cảnh', async (t) => {
  const { d, ask } = await open(t);
  await ask('top 5 số về nhiều 20 kỳ');
  assert.ok(d.querySelectorAll('#app-chat-log .app-chat-msg').length > 1);
  d.querySelector('#app-chat-reset').click();
  const left = d.querySelectorAll('#app-chat-log .app-chat-msg');
  assert.equal(left.length, 1);
  assert.ok(left[0].classList.contains('app-chat-greeting'));
  const follow = await ask('còn 90 ngày thì sao?');
  assert.equal(follow.querySelector('.app-chat-title'), null);
});

test('Câu hỏi được trả bằng bảng tính từ sổ, đúng thứ hạng của bộ tính', async (t) => {
  const { d, w, ask } = await open(t);
  const answer = await ask('Top 5 số về nhiều nhất 30 kỳ');
  const rows = [...answer.querySelectorAll('tbody tr')].map((r) => r.firstChild.textContent);
  const engine = new w.ChatEngine.Engine(payload.traditional, null);
  const expected = JSON.parse(JSON.stringify(engine.dispatch('frequency_rank', { lottery: 'xsmb', window: { draws: 30 }, k: 5 }).result.items.map((i) => i.number)));
  assert.deepEqual(rows, expected);
  assert.match(answer.querySelector('.app-chat-title').textContent, /^Số về nhiều nhất · XSMB · 30 kỳ gần nhất · 30 kỳ/);
  assert.match(answer.querySelector('.app-chat-verdict').textContent, /hiệu chỉnh Holm/);
  assert.ok(answer.querySelector('.app-chat-download'));
  const follow = await ask('còn 20 kỳ thì sao?');
  assert.match(follow.querySelector('.app-chat-title').textContent, /XSMB · 20 kỳ gần nhất · 20 kỳ/);
});

test('Câu hỏi Vietlott tải sổ Vietlott một lần, sau sổ truyền thống', async (t) => {
  const { d, urls, ask } = await open(t);
  const first = await ask('kết quả mega mới nhất');
  assert.match(first.querySelector('.app-chat-title').textContent, /^Mega 6\/45 kỳ #\d{5} ngày /);
  assert.ok(first.querySelectorAll('.app-chat-ball').length >= 6);
  const odds = await ask('xác suất trúng power');
  assert.match(odds.querySelector('tbody tr td:last-child').textContent, /^0,00000345%$/);
  assert.deepEqual(urls, ['assets/chat-traditional.json', 'assets/chat-vietlott.json']);
});

test('Ngày chưa có trong sổ thì nói rõ và hiện kỳ mới nhất', async (t) => {
  const { d, ask } = await open(t);
  const answer = await ask('kết quả xsmb 27/12/2026');
  assert.match(answer.querySelector('.app-chat-error').textContent, /^Không có kỳ XSMB ngày 27\/12\/2026 trong sổ\. .*kỳ mới nhất trong sổ\.$/);
  const title = answer.querySelector('.app-chat-title').textContent;
  assert.equal(title.startsWith(`XSMB ngày ${LAST.slice(8)}/${LAST.slice(5, 7)}/${LAST.slice(0, 4)}`), true);
});

test('Xin dự đoán thì được chỉ sang trang dự đoán, không nhận con số nào', async (t) => {
  const { d, ask } = await open(t);
  const answer = await ask('ngày mai về số gì?');
  assert.equal(answer.querySelector('a').getAttribute('href'), 'du-doan-ky-toi.html');
  assert.equal(answer.querySelector('table'), null);
});

test('Câu hỏi hiện nguyên chữ, không thành HTML', async (t) => {
  const { d, ask } = await open(t);
  await ask('<b>top</b> 5 số');
  const mine = d.querySelector('.app-chat-msg.is-user');
  assert.equal(mine.textContent, '<b>top</b> 5 số');
  assert.equal(mine.querySelector('b'), null);
});

test('Tải sổ hỏng thì báo, lần hỏi sau tải lại', async (t) => {
  let broken = true;
  const { d, urls, ask } = await open(t, async () => (broken ? { ok: false, status: 503, json: async () => null } :
    { ok: true, json: async () => JSON.parse(JSON.stringify(payload.traditional)) }));
  const failed = await ask('lô gan');
  assert.equal(failed.querySelector('.app-chat-error').textContent, 'Chưa tải được sổ kết quả. Kiểm tra kết nối rồi hỏi lại.');
  broken = false;
  const fine = await ask('lô gan');
  assert.match(fine.querySelector('.app-chat-title').textContent, /^Số lâu chưa về/);
  assert.ok(urls.length >= 2);
});

test('Bảng tải về là CSV đúng các ô đang hiện', async (t) => {
  const { w } = await open(t);
  const csv = w.HomeChat.csvOf([{ head: ['Số', 'Lần về'], rows: [['05', '3'], ['a,b', 'x"y']] }]);
  assert.equal(csv, '\ufeffSố,Lần về\n05,3\n"a,b","x""y"\n');
});
