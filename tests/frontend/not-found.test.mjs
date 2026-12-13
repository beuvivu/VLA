import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';
import { JSDOM } from 'jsdom';

const root = new URL('../../', import.meta.url);
const published = readFileSync(new URL('docs/404.html', root), 'utf8');
const doc = new JSDOM(published).window.document;
const redirect = doc.getElementById('app-retired-pages').textContent;
const head = '(function(){var map=';
const map = JSON.parse(redirect.slice(head.length, redirect.indexOf(';var name=')));

function visit(pathname, hash = '') {
  const calls = [];
  runInNewContext(redirect, {
    Object,
    location: { pathname, hash, replace: url => calls.push(url) },
  });
  return calls;
}

test('Trang 404 có đoạn chuyển hướng chạy trước khi vẽ trang', () => {
  assert.ok(redirect.startsWith(head));
  const pageHead = published.slice(0, published.indexOf('</head>'));
  assert.ok(pageHead.includes(redirect));
  assert.ok(pageHead.indexOf('id="app-retired-pages"') < pageHead.indexOf('<link'));
});

test('Mỗi địa chỉ trang đã gộp chuyển sang đúng trang mới, giữ phần neo', () => {
  assert.deepEqual(map, {
    'landing.html': 'index.html',
    'bang-dac-biet-thang.html': 'bang-dac-biet.html?xem=thang',
    'bang-dac-biet-nam.html': 'bang-dac-biet.html?xem=nam',
    'cau-dac-biet-theo-bo-so.html': 'chu-ky-dac-biet.html',
    'thong-ke-tong-hop.html': 'thong-ke.html',
    'statistics.html': 'thong-ke.html',
    'ml_top10_loto.html': 'dashboard.html#app-dash-ml-loto',
    'ml_top10_de.html': 'dashboard.html#app-dash-ml-de',
    'landing_desktop.html': 'index.html',
  });
  for (const [old, target] of Object.entries(map)) {
    assert.deepEqual(visit(`/site/${old}`), [target]);
    const kept = target.includes('#') ? target : `${target}#bang`;
    assert.deepEqual(visit(`/${old}`, '#bang'), [kept]);
  }
  assert.deepEqual(visit('/statistics.html', '#gan-nhip'), ['thong-ke.html#gan-nhip']);
  assert.deepEqual(visit('/ml_top10_de.html', '#app-lab-ranking'), ['dashboard.html#app-dash-ml-de']);
});

test('Địa chỉ lạ ở lại trang 404, kể cả tên thuộc tính của Object', () => {
  for (const path of ['/site/khong-co.html', '/site/', '/site/toString', '/site/__proto__', '/site/constructor']) {
    assert.deepEqual(visit(path), [], path);
  }
});
