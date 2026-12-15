import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { runInNewContext } from 'node:vm';
import { setup } from './shell-fixture.mjs';
const root = new URL('../../', import.meta.url);
test('Định danh cặp chỉ nhận số thuần, từ chối chuỗi chứa thẻ', () => {
  const source = readFileSync(new URL('src/web/templates/stat_pages.js', root), 'utf8');
  const start = source.indexOf('function asPair(value) {');
  const end = source.indexOf('\nfunction markPair(', start);
  const asPair = runInNewContext(`${source.slice(start, end)}; asPair`);
  for (const [input, expected] of [[34, '34'], ['07', '07'], [' 34 - 66 ', '34-66'], ['00', '00']]) {
    assert.equal(asPair(input), expected);
  }
  for (const input of [null, undefined, 7, '7', '123', '<b>07</b>', '<script>07</script>', '0<b></b>7', '<scr<script>ipt>07']) {
    assert.equal(asPair(input), null, String(input));
  }
});
function visibleLinks(dom) {
  return [...dom.window.document.querySelectorAll('.app-nav-item')]
    .filter(a => !a.hidden && !a.closest('[hidden]'));
}
test('Menu Thống kê mở bằng trang tổng quan rồi tách Đặc Biệt và LOTO', () => {
  const dom = setup(), d = dom.window.document;
  assert.equal(d.getElementById('app-sidebar-filter'), null);
  assert.equal(d.querySelectorAll('.app-rail-btn').length, 6);
  assert.equal(d.querySelector('.app-nav-item[href="statistics.html"]'), null);
  d.getElementById('app-tab-2').click();
  const links = visibleLinks(dom);
  assert.equal(links[0].getAttribute('href'), 'thong-ke.html');
  const bySection = heading => links
    .filter(a => a.closest('section').querySelector('h3').textContent === heading)
    .map(a => a.getAttribute('href'));
  assert.deepEqual(bySection('Tổng quan'), ['thong-ke.html']);
  assert.ok(bySection('Đặc Biệt').includes('cau-giai-dac-biet.html'));
  assert.ok(bySection('Đặc Biệt').includes('giai-dac-biet-theo-tong.html'));
  assert.ok(bySection('Đặc Biệt').every(href => !href.includes('loto')));
  assert.deepEqual(bySection('LOTO'), [
    'tan-suat-loto.html', 'tan-suat-cap-loto.html', 'dau-duoi-loto.html', 'cap-lon-loto.html', 'lo-gan.html',
  ]);
  d.getElementById('app-tab-4').click();
  assert.equal(visibleLinks(dom)[0].getAttribute('href'), 'du-doan-ky-toi.html');
  assert.equal(d.querySelectorAll('.app-panel-group:not([hidden])').length, 1);
  dom.window.close();
});
test('Bàn phím chọn nhóm theo thứ tự hiển thị và chỉ để một tab trong luồng Tab', () => {
  const dom = setup(), d = dom.window.document;
  const tabs = [...d.querySelectorAll('.app-rail-btn')];
  const press = key => d.activeElement.dispatchEvent(new dom.window.KeyboardEvent('keydown', {
    key, bubbles: true, cancelable: true,
  }));
  const selected = index => {
    assert.equal(d.activeElement, tabs[index]);
    assert.deepEqual(tabs.filter(b => b.tabIndex === 0), [tabs[index]]);
    assert.equal(tabs[index].getAttribute('aria-selected'), 'true');
    assert.equal(d.querySelector('.app-panel-group:not([hidden])').id, `app-panel-${index}`);
    assert.equal(d.getElementById('app-panel-title').textContent, tabs[index].getAttribute('aria-label'));
  };
  tabs[0].focus(); press('ArrowDown'); selected(1);
  press('End'); selected(5);
  press('ArrowDown'); selected(0);
  press('ArrowUp'); selected(5);
  press('Home'); selected(0);
  assert.equal(d.body.classList.contains('app-panel-open'), true);
  dom.window.close();
});
test('Menu đóng không nhận focus; nội dung bị khóa khi mở menu điện thoại', () => {
  const dom = setup({ narrow: true }), d = dom.window.document;
  assert.equal(d.getElementById('app-panel').inert, true);
  d.getElementById('app-toggle').click();
  assert.equal(d.getElementById('app-panel').inert, false);
  assert.equal(d.getElementById('app-main').inert, true);
  d.getElementById('app-scrim').click();
  assert.equal(d.getElementById('app-main').inert, false);
  assert.equal(d.getElementById('app-toggle').getAttribute('aria-expanded'), 'false'); dom.window.close();
});
test('Escape đóng menu cả trên máy tính', () => {
  const dom = setup(), d = dom.window.document;
  d.getElementById('app-toggle').click();
  d.dispatchEvent(new dom.window.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  assert.equal(d.getElementById('app-toggle').getAttribute('aria-expanded'), 'false'); dom.window.close();
});
for (const target of ['#app-panel-0 .app-nav-item', '#app-tab-1']) {
  test(`Đóng bằng nền phủ trả focus khỏi ${target} trước khi khóa menu`, () => {
    const dom = setup({ narrow: true }), d = dom.window.document;
    d.getElementById('app-toggle').click();
    d.querySelector(target).focus();
    assert.equal(d.activeElement, d.querySelector(target));
    const focusStates = [];
    d.getElementById('app-toggle').addEventListener('focus', () => {
      focusStates.push([
        d.getElementById('app-panel').inert,
        d.getElementById('app-panel').getAttribute('aria-hidden'),
        d.getElementById('app-rail').inert,
      ]);
    });
    d.getElementById('app-scrim').click();
    assert.equal(d.activeElement.id, 'app-toggle');
    assert.deepEqual(focusStates, [[false, 'false', false]]);
    assert.equal(d.getElementById('app-panel').inert, true);
    assert.equal(d.getElementById('app-main').inert, false);
    dom.window.close();
  });
}
test('Bấm nền phủ trả focus ngay cả khi thao tác chuột đã làm liên kết mất focus', () => {
  const dom = setup({ narrow: true }), d = dom.window.document;
  d.getElementById('app-toggle').click();
  const sidebar = d.querySelector('.app-panel-group:not([hidden]) .app-nav-item');
  sidebar.focus();
  sidebar.blur();
  assert.equal(d.activeElement, d.body);
  const focusStates = [];
  d.getElementById('app-toggle').addEventListener('focus', () => {
    focusStates.push([d.getElementById('app-panel').inert, d.getElementById('app-scrim').hidden]);
  });
  d.getElementById('app-scrim').click();
  assert.equal(d.activeElement.id, 'app-toggle');
  assert.deepEqual(focusStates, [[false, false]]);
  assert.equal(d.getElementById('app-panel').inert, true);
  assert.equal(d.getElementById('app-scrim').hidden, true);
  assert.equal(d.getElementById('app-main').inert, false);
  dom.window.close();
});
test('Thu cửa sổ trả focus khỏi dải biểu tượng bị khóa', () => {
  const dom = setup(), d = dom.window.document;
  d.getElementById('app-tab-1').focus();
  const railStates = [];
  d.getElementById('app-toggle').addEventListener('focus', () => {
    railStates.push(d.getElementById('app-rail').inert);
  });
  dom.window.matchMedia = () => ({ matches: true });
  dom.window.dispatchEvent(new dom.window.Event('resize'));
  assert.equal(d.getElementById('app-rail').inert, true);
  assert.equal(d.activeElement.id, 'app-toggle');
  assert.deepEqual(railStates, [false]);
  dom.window.close();
});
test('Đóng panel máy tính giữ focus trên dải biểu tượng còn dùng được', () => {
  const dom = setup(), d = dom.window.document;
  d.getElementById('app-toggle').click();
  d.getElementById('app-tab-1').focus();
  d.getElementById('app-toggle').click();
  assert.equal(d.getElementById('app-panel').inert, true);
  assert.equal(d.getElementById('app-rail').inert, false);
  assert.equal(d.activeElement.id, 'app-tab-1');
  dom.window.close();
});
test('Thu cửa sổ giữ focus ở nội dung không bị khóa', () => {
  const dom = setup(), d = dom.window.document;
  const target = d.getElementById('backtest');
  target.tabIndex = -1;
  target.focus();
  dom.window.matchMedia = () => ({ matches: true });
  dom.window.dispatchEvent(new dom.window.Event('resize'));
  assert.equal(d.getElementById('app-main').inert, false);
  assert.equal(d.activeElement, target);
  dom.window.close();
});
test('Mục neo chỉ đánh dấu đúng một liên kết và đường dẫn', () => {
  const dom = setup({ hash: '#backtest' }), d = dom.window.document;
  assert.equal(d.querySelectorAll('.app-nav-item[aria-current="page"]').length, 1);
  assert.equal(d.querySelector('.app-nav-item[aria-current="page"]').getAttribute('href'), 'index.html#backtest');
  assert.equal(d.querySelector('.app-crumb--now').textContent, 'Kiểm định AI/ML'); dom.window.close();
});
test('Ctrl K mở tìm kiếm và đưa focus vào ô nhập', () => {
  const dom = setup(), d = dom.window.document;
  d.dispatchEvent(new dom.window.KeyboardEvent('keydown', { key: 'k', ctrlKey: true, bubbles: true }));
  assert.equal(d.activeElement.id, 'app-global-search-input');
  assert.equal(d.body.classList.contains('app-panel-open'), false); dom.window.close();
});

test('Nút toàn màn hình đồng bộ nhãn và trạng thái mà không bật tooltip', () => {
  const dom = setup(), d = dom.window.document;
  const button = d.getElementById('app-fullscreen');
  for (const [element, label, pressed] of [
    [d.documentElement, 'Thoát toàn màn hình', 'true'],
    [null, 'Toàn màn hình', 'false'],
  ]) {
    d.fullscreenElement = element;
    d.dispatchEvent(new dom.window.Event('fullscreenchange'));
    assert.equal(button.hasAttribute('title'), false);
    assert.equal(button.getAttribute('aria-label'), label);
    assert.equal(button.getAttribute('aria-pressed'), pressed);
  }
  dom.window.close();
});

test('Đi tới neo còn trong menu sẽ chọn đúng nhóm và liên kết', () => {
  const dom = setup(), d = dom.window.document;
  dom.window.history.replaceState(null, '', '#duong-cau');
  dom.window.dispatchEvent(new dom.window.HashChangeEvent('hashchange'));
  assert.equal(d.getElementById('app-tab-3').getAttribute('aria-selected'), 'true');
  assert.equal(d.querySelector('.app-nav-item[aria-current="page"]').getAttribute('href'), 'index.html#duong-cau');
  assert.equal(visibleLinks(dom).length, 13);
  dom.window.close();
});

test('Header dropdowns exclude each other, dismiss outside and return focus with Escape', () => {
  const dom = setup(), d = dom.window.document;
  const profile = d.getElementById('app-profile-toggle');
  const notifications = d.getElementById('app-notifications-toggle');
  profile.click();
  assert.equal(d.getElementById('app-profile-menu').hidden, false);
  notifications.click();
  assert.equal(d.getElementById('app-profile-menu').hidden, true);
  assert.equal(profile.getAttribute('aria-expanded'), 'false');
  assert.equal(d.getElementById('app-notifications-menu').hidden, false);
  d.getElementById('app-notifications-menu').querySelector('a').focus();
  d.dispatchEvent(new dom.window.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  assert.equal(d.activeElement, notifications);
  assert.equal(d.getElementById('app-notifications-menu').hidden, true);
  profile.click(); d.body.click();
  assert.equal(d.getElementById('app-profile-menu').hidden, true);
  dom.window.close();
});

test('App menu lists the new lead pages and opens the full menu on mobile', () => {
  const dom = setup({ narrow: true }), d = dom.window.document;
  const links = [...d.querySelectorAll('#app-profile-menu a')].map(a => a.getAttribute('href'));
  assert.ok(links.includes('thong-ke.html') && links.includes('du-doan-ky-toi.html'));
  assert.equal(d.getElementById('app-panel').inert, true);
  d.getElementById('app-profile-toggle').click();
  d.getElementById('app-profile-all').click();
  assert.equal(d.getElementById('app-profile-menu').hidden, true);
  assert.equal(d.getElementById('app-profile-toggle').getAttribute('aria-expanded'), 'false');
  assert.equal(d.body.classList.contains('app-nav-open'), true);
  assert.equal(d.getElementById('app-panel').inert, false);
  assert.equal(d.getElementById('app-rail').inert, false);
  assert.equal(d.getElementById('app-main').inert, true);
  assert.equal(d.activeElement.getAttribute('role'), 'tab');
  assert.equal(d.activeElement.getAttribute('aria-selected'), 'true');
  dom.window.close();
});

test('Rail plus opens global search and exit closes the mobile menu', () => {
  const dom = setup({ narrow: true }), d = dom.window.document;
  d.getElementById('app-toggle').click();
  d.getElementById('app-rail-add').click();
  assert.equal(d.getElementById('app-global-search').open, true);
  d.getElementById('app-global-search-close').click();
  d.getElementById('app-rail-exit').click();
  assert.equal(d.getElementById('app-panel').inert, true);
  assert.equal(d.activeElement.id, 'app-toggle');
  dom.window.close();
});

test('Header same-page destination releases the mobile overlay and hidden dropdown focus', () => {
  const dom = setup({ narrow: true }), d = dom.window.document;
  d.getElementById('app-toggle').click();
  d.getElementById('app-notifications-toggle').click();
  const link = d.querySelector('#app-notifications-menu a[href="index.html#backtest"]');
  link.focus(); link.click();
  dom.window.history.replaceState(null, '', '#backtest');
  dom.window.dispatchEvent(new dom.window.HashChangeEvent('hashchange'));
  assert.equal(d.getElementById('app-main').inert, false);
  assert.equal(d.getElementById('app-panel').inert, true);
  assert.equal(d.getElementById('app-notifications-menu').hidden, true);
  assert.equal(d.activeElement.id, 'app-notifications-toggle');
  dom.window.close();
});

test('Reloading shell runtime does not double-bind header menus', () => {
  const dom = setup(), d = dom.window.document;
  dom.window.eval(readFileSync(new URL('src/web/assets/app-shell.js', root), 'utf8'));
  d.getElementById('app-profile-toggle').click();
  assert.equal(d.getElementById('app-profile-menu').hidden, false);
  dom.window.close();
});

test('Vietlott hover xem nhanh, click giữ mở và click lại thu menu', async () => {
  const dom = setup(), d = dom.window.document;
  dom.window.matchMedia = query => ({ matches: query.includes('hover: hover') });
  const ticket = d.querySelector('[data-app-module="vietlott"][role=tab]');
  ticket.dispatchEvent(new dom.window.Event('pointerenter'));
  await new Promise(resolve => setTimeout(resolve, 190));
  assert.equal(d.getElementById('app-panel').inert, false);
  assert.equal(ticket.getAttribute('aria-selected'), 'true');
  assert.equal(dom.window.localStorage.getItem('app-panel-open'), '0');
  ticket.click();
  d.getElementById('app-rail').dispatchEvent(new dom.window.Event('pointerleave'));
  await new Promise(resolve => setTimeout(resolve, 250));
  assert.equal(d.getElementById('app-panel').inert, false);
  assert.equal(dom.window.localStorage.getItem('app-panel-open'), '1');
  ticket.click();
  assert.equal(d.getElementById('app-panel').inert, true);
  dom.window.close();
});

test('Rời icon trước độ trễ không mở menu; rời preview khôi phục nhóm cũ', async () => {
  const dom = setup(), d = dom.window.document;
  dom.window.matchMedia = query => ({ matches: query.includes('hover: hover') });
  const ticket = d.querySelector('[data-app-module="vietlott"][role=tab]');
  ticket.dispatchEvent(new dom.window.Event('pointerenter'));
  ticket.dispatchEvent(new dom.window.Event('pointerleave'));
  await new Promise(resolve => setTimeout(resolve, 190));
  assert.equal(d.getElementById('app-panel').inert, true);
  ticket.dispatchEvent(new dom.window.Event('pointerenter'));
  await new Promise(resolve => setTimeout(resolve, 190));
  d.getElementById('app-panel').dispatchEvent(new dom.window.Event('pointerleave'));
  await new Promise(resolve => setTimeout(resolve, 250));
  assert.equal(d.getElementById('app-panel').inert, true);
  assert.equal(d.querySelector('[role=tab][aria-selected=true]').getAttribute('aria-label'), 'Kết quả');
  dom.window.close();
});

test('Hover không ẩn nhóm đang giữ focus bàn phím', async () => {
  const dom = setup(), d = dom.window.document;
  dom.window.matchMedia = query => ({ matches: query.includes('hover: hover') });
  const ticket = d.querySelector('[data-app-module="vietlott"][role=tab]');
  ticket.dispatchEvent(new dom.window.Event('pointerenter'));
  await new Promise(resolve => setTimeout(resolve, 190));
  const link = d.querySelector('.app-panel-group:not([hidden]) a');
  link.focus();
  d.querySelector('[role=tab][aria-label="Thống kê"]').dispatchEvent(new dom.window.Event('pointerenter'));
  await new Promise(resolve => setTimeout(resolve, 190));
  assert.equal(d.querySelector('[role=tab][aria-selected=true]').getAttribute('aria-label'), 'Vietlott');
  assert.equal(link.closest('[hidden]'), null);
  dom.window.close();
});
