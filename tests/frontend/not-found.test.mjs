import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';
import { JSDOM } from 'jsdom';

const root = new URL('../../', import.meta.url);
const published = readFileSync(new URL('docs/404.html', root), 'utf8');
const doc = new JSDOM(published).window.document;
const map = JSON.parse(doc.getElementById('app-retired-pages').textContent);
const redirect = [...doc.querySelectorAll('script:not([src]):not([type])')]
  .map(script => script.textContent).find(text => text.includes('app-retired-pages'));

function visit(pathname, hash = '') {
  const calls = [];
  runInNewContext(redirect, {
    JSON, Object,
    document: { getElementById: id => (id === 'app-retired-pages' ? { textContent: JSON.stringify(map) } : null) },
    location: { pathname, hash, replace: url => calls.push(url) },
  });
  return calls;
}

test('Trang 404 có đoạn chuyển hướng chạy trước khi vẽ trang', () => {
  assert.ok(redirect);
  const head = published.slice(0, published.indexOf('</head>'));
  assert.ok(head.includes('app-retired-pages'));
  assert.ok(head.indexOf('id="app-retired-pages"') < head.indexOf(redirect));
});

test('Mỗi địa chỉ trang đã gộp chuyển sang đúng trang mới, giữ phần neo', () => {
  assert.deepEqual(map, {
    'landing.html': 'index.html',
    'bang-dac-biet-thang.html': 'bang-dac-biet.html?xem=thang',
    'bang-dac-biet-nam.html': 'bang-dac-biet.html?xem=nam',
    'cau-dac-biet-theo-bo-so.html': 'chu-ky-dac-biet.html',
    'thong-ke-tong-hop.html': 'tan-suat-loto.html',
    'statistics.html': 'index.html',
    'ml_top10_loto.html': 'dashboard.html#app-dash-ml-loto',
    'ml_top10_de.html': 'dashboard.html#app-dash-ml-de',
    'landing_desktop.html': 'index.html',
  });
  for (const [old, target] of Object.entries(map)) {
    assert.deepEqual(visit(`/site/${old}`), [target]);
    const kept = target.includes('#') ? target : `${target}#bang`;
    assert.deepEqual(visit(`/${old}`, '#bang'), [kept]);
  }
  assert.deepEqual(visit('/statistics.html', '#gan-nhip'), ['index.html#gan-nhip']);
  assert.deepEqual(visit('/ml_top10_de.html', '#app-lab-ranking'), ['dashboard.html#app-dash-ml-de']);
});

test('Địa chỉ lạ ở lại trang 404, kể cả tên thuộc tính của Object', () => {
  for (const path of ['/site/khong-co.html', '/site/', '/site/toString', '/site/__proto__', '/site/constructor']) {
    assert.deepEqual(visit(path), [], path);
  }
});
