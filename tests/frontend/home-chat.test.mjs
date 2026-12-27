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

async function open(t, fetcher) {
  const dom = new JSDOM('<!doctype html><html><head></head><body><main id="app-main"></main></body></html>', {
    runScripts: 'outside-only', url: 'https://example.test/index.html', pretendToBeVisual: true,
  });
  t.after(() => dom.window.close());
  const urls = [];
  dom.window.Element.prototype.scrollIntoView = function () {};
  dom.window.fetch = async (url) => {
    urls.push(url);
    return fetcher ? fetcher(url) : { ok: true, json: async () => JSON.parse(JSON.stringify(url.includes('vietlott') ? payload.vietlott : payload.traditional)) };
  };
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
    d.querySelector('.app-chat-form').dispatchEvent(new dom.window.Event('submit', { cancelable: true, bubbles: true }));
    await settle();
    const answers = d.querySelectorAll('.app-chat-msg.is-bot');
    return answers[answers.length - 1];
  };
  return { w: dom.window, d, urls, ask, settle };
}

test('Nút mở cửa sổ có sẵn; mở ra mới tải sổ, và chỉ tải một lần', async (t) => {
  const { d, urls, settle } = await open(t);
  const launcher = d.querySelector('.app-chat-launcher');
  assert.equal(launcher.textContent, 'Hỏi số liệu');
  assert.equal(d.querySelector('#app-chat').hidden, true);
  assert.deepEqual(urls, []);
  launcher.click();
  await settle();
  assert.equal(d.querySelector('#app-chat').hidden, false);
  assert.equal(launcher.getAttribute('aria-expanded'), 'true');
  assert.equal(d.activeElement, d.querySelector('#app-chat-input'));
  assert.ok(d.querySelectorAll('.app-chat-chip').length >= 5);
  assert.equal(d.querySelector('.app-chat-status').textContent.startsWith(`Sổ XSMB đến ${LAST.slice(8)}/${LAST.slice(5, 7)}/${LAST.slice(0, 4)}`), true);
  d.querySelector('.app-chat-close').click();
  launcher.click();
  await settle();
  assert.deepEqual(urls, ['assets/chat-traditional.json']);
});

test('Câu hỏi được trả bằng bảng tính từ sổ, đúng thứ hạng của bộ tính', async (t) => {
  const { d, w, ask } = await open(t);
  d.querySelector('.app-chat-launcher').click();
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
  d.querySelector('.app-chat-launcher').click();
  const first = await ask('kết quả mega mới nhất');
  assert.match(first.querySelector('.app-chat-title').textContent, /^Mega 6\/45 kỳ #\d{5} ngày /);
  assert.ok(first.querySelectorAll('.app-chat-ball').length >= 6);
  const odds = await ask('xác suất trúng power');
  assert.match(odds.querySelector('tbody tr td:last-child').textContent, /^0,00000345%$/);
  assert.deepEqual(urls, ['assets/chat-traditional.json', 'assets/chat-vietlott.json']);
});

test('Ngày chưa có trong sổ thì nói rõ và hiện kỳ mới nhất', async (t) => {
  const { d, ask } = await open(t);
  d.querySelector('.app-chat-launcher').click();
  const answer = await ask('kết quả xsmb 27/12/2026');
  assert.match(answer.querySelector('.app-chat-error').textContent, /^Không có kỳ XSMB ngày 27\/12\/2026 trong sổ\. .*kỳ mới nhất trong sổ\.$/);
  const title = answer.querySelector('.app-chat-title').textContent;
  assert.equal(title.startsWith(`XSMB ngày ${LAST.slice(8)}/${LAST.slice(5, 7)}/${LAST.slice(0, 4)}`), true);
});

test('Xin dự đoán thì được chỉ sang trang dự đoán, không nhận con số nào', async (t) => {
  const { d, ask } = await open(t);
  d.querySelector('.app-chat-launcher').click();
  const answer = await ask('ngày mai về số gì?');
  assert.equal(answer.querySelector('a').getAttribute('href'), 'du-doan-ky-toi.html');
  assert.equal(answer.querySelector('table'), null);
});

test('Câu hỏi hiện nguyên chữ, không thành HTML', async (t) => {
  const { d, ask } = await open(t);
  d.querySelector('.app-chat-launcher').click();
  await ask('<b>top</b> 5 số');
  const mine = d.querySelector('.app-chat-msg.is-user');
  assert.equal(mine.textContent, '<b>top</b> 5 số');
  assert.equal(mine.querySelector('b'), null);
});

test('Esc đóng cửa sổ và trả tiêu điểm về nút mở', async (t) => {
  const { d, w, settle } = await open(t);
  const launcher = d.querySelector('.app-chat-launcher');
  launcher.click();
  await settle();
  d.querySelector('#app-chat-input').dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  assert.equal(d.querySelector('#app-chat').hidden, true);
  assert.equal(d.activeElement, launcher);
});

test('Tải sổ hỏng thì báo, lần hỏi sau tải lại', async (t) => {
  let broken = true;
  const { d, urls, ask } = await open(t, async () => (broken ? { ok: false, status: 503, json: async () => null } :
    { ok: true, json: async () => JSON.parse(JSON.stringify(payload.traditional)) }));
  d.querySelector('.app-chat-launcher').click();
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
