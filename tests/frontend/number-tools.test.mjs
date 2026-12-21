import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { JSDOM, VirtualConsole } from 'jsdom';

const build = `import json
from pathlib import Path
from pages import build_number_tools as page
from soi_cau import number_sets as ns
data = ns.payload(Path("data"))
print(json.dumps({"page": page.render(data), "presets": ns.presets(), "criteria": data["criteria"]}))`;
const fixture = JSON.parse(execFileSync(process.env.APP_TEST_PYTHON || 'python3', ['-c', build], {
  cwd: fileURLToPath(new URL('../../', import.meta.url)), env: { ...process.env, PYTHONPATH: 'src' },
  encoding: 'utf8', maxBuffer: 64 * 1024 * 1024,
}));

async function open(t, search = '') {
  const virtualConsole = new VirtualConsole();
  const errors = [];
  virtualConsole.on('jsdomError', (error) => errors.push(error));
  const dom = new JSDOM(fixture.page, { url: `https://example.test/tao-dan.html${search}`, runScripts: 'outside-only', virtualConsole });
  t.after(() => dom.window.close());
  for (const script of dom.window.document.querySelectorAll('script:not([src])')) {
    if (script.type !== 'application/json' && script.textContent.includes('NumberTools')) dom.window.eval(script.textContent);
  }
  if (dom.window.document.readyState === 'loading') {
    await new Promise((resolve) => dom.window.document.addEventListener('DOMContentLoaded', resolve));
  }
  t.after(() => assert.deepEqual(errors, []));
  return dom;
}

const plain = (value) => JSON.parse(JSON.stringify(value));
const ALL = Array.from({ length: 100 }, (_, i) => i);
const head = (n) => Math.floor(n / 10);
const tail = (n) => n % 10;
const sum = (n) => (head(n) + tail(n)) % 10;
const shadow = (d) => (d + 5) % 10;
const inBo = (seed, n) => {
  const pairs = [[head(seed), tail(seed)], [tail(seed), head(seed)]];
  return pairs.some(([a, b]) => [a, shadow(a)].includes(head(n)) && [b, shadow(b)].includes(tail(n)));
};

function seeded(seed) {
  let state = seed >>> 0;
  return () => {
    state = (state * 1664525 + 1013904223) >>> 0;
    return state / 2 ** 32;
  };
}

function digitsSample(random) {
  return Array.from({ length: 10 }, (_, d) => d).filter(() => random() < 0.3);
}

test('bộ số, chạm và đầu đuôi tổng đúng định nghĩa', async (t) => {
  const { NumberTools: api } = (await open(t)).window;
  assert.deepEqual(plain(api.bo(3)), [3, 8, 30, 35, 53, 58, 80, 85]);
  assert.deepEqual(plain(api.bo(55)), [0, 5, 50, 55]);
  for (const n of ALL) assert.deepEqual(plain(api.bo(n)), ALL.filter((m) => inBo(n, m)), `bộ ${n}`);
  assert.equal(api.chamSet([3]).length, 19);
  assert.equal(api.chamSet([3, 7]).length, 36);
  assert.deepEqual(plain(api.ghep('trung', api.chamSet([3]).join(' '), api.chamSet([7]).join(' ')).numbers), [37, 73]);
  assert.deepEqual(plain(api.parseNums('01, 5;77/123 a9 99')), [1, 5, 77, 99]);
  assert.equal(api.p2(7), '07');
  assert.equal(api.p2('123'), '123');
});

test('ba phép kết hợp, lấy hết, loại hết khớp phép vét cạn trên 300 bộ điều kiện ngẫu nhiên', async (t) => {
  const { NumberTools: api } = (await open(t)).window;
  const random = seeded(20261220);
  const pick = (preds, op) => {
    if (!preds.length) return [];
    if (op === 'ket_hop') return ALL.filter((n) => preds.every((p) => p(n)));
    const any = ALL.filter((n) => preds.some((p) => p(n)));
    return op === 'lay_het' ? any : ALL.filter((n) => !any.includes(n));
  };
  const finish = (base, them, out) => [...new Set([...base, ...them])].filter((n) => !out.includes(n)).sort((a, b) => a - b);
  for (let i = 0; i < 300; i += 1) {
    const dau = digitsSample(random);
    const duoi = digitsSample(random);
    const tongs = digitsSample(random);
    const cham = digitsSample(random);
    const boNums = ALL.filter(() => random() < 0.02);
    const them = ALL.filter(() => random() < 0.03);
    const out = ALL.filter(() => random() < 0.05);
    const text = (values) => values.map(api.p2).join(' ');
    for (const op of ['ket_hop', 'lay_het', 'loai_het']) {
      const b1Preds = [];
      if (dau.length) b1Preds.push((n) => dau.includes(head(n)));
      if (duoi.length) b1Preds.push((n) => duoi.includes(tail(n)));
      if (tongs.length) b1Preds.push((n) => tongs.includes(sum(n)));
      if (boNums.length) b1Preds.push((n) => boNums.some((s) => inBo(s, n)));
      const got = api.b1(op, { dau, duoi, tong: tongs, bo: text(boNums), them: text(them), boOut: text(out) });
      if (!b1Preds.length && !them.length) assert.ok(got.error);
      else assert.deepEqual(plain(got.numbers), finish(pick(b1Preds, op), them, out), `b1 ${op} #${i}`);
      const b2Preds = [];
      if (cham.length) b2Preds.push((n) => cham.includes(head(n)) || cham.includes(tail(n)));
      if (tongs.length) b2Preds.push((n) => tongs.includes(sum(n)));
      if (boNums.length) b2Preds.push((n) => boNums.some((s) => inBo(s, n)));
      const got2 = api.b2(op, { cham, tong: tongs, bo: text(boNums), them: text(them), boOut: text(out) });
      if (!b2Preds.length && !them.length) assert.ok(got2.error);
      else assert.deepEqual(plain(got2.numbers), finish(pick(b2Preds, op), them, out), `b2 ${op} #${i}`);
      if (op !== 'loai_het') {
        const got3 = api.b3(op, { cham, tong: tongs, bo: text(boNums), them: text(them), boOut: text(out) });
        if (!b2Preds.length && !them.length) assert.ok(got3.error);
        else assert.deepEqual(plain(got3.numbers), finish(pick(b2Preds, op), them, out), `b3 ${op} #${i}`);
      }
    }
    if (cham.length) {
      const only = ALL.filter((n) => (cham.includes(head(n)) || cham.includes(tail(n)))
        && (!boNums.length || boNums.some((s) => inBo(s, n))));
      assert.deepEqual(plain(api.b2('chay_cham', { cham, bo: text(boNums), them: text(them), boOut: text(out) }).numbers),
        finish(only, them, out), `chạy chạm #${i}`);
      const trong = ALL.filter((n) => cham.includes(head(n)) && cham.includes(tail(n)));
      const ngoai = ALL.filter((n) => cham.includes(head(n)) !== cham.includes(tail(n)));
      const tong = ALL.filter((n) => cham.includes(head(n)) || cham.includes(tail(n)) || cham.includes(sum(n)));
      assert.deepEqual(plain(api.b4('trong', { cham }).numbers), trong);
      assert.deepEqual(plain(api.b4('ngoai', { cham }).numbers), ngoai);
      assert.deepEqual(plain(api.b4('tong', { cham }).numbers), tong);
    }
    if (boNums.length) {
      assert.deepEqual(plain(api.b3('chi_bo', { bo: text(boNums) }).numbers), ALL.filter((n) => boNums.some((s) => inBo(s, n))));
    }
  }
});

test('chỉ có ô Thêm thì kết quả chỉ gồm số đã thêm, không phải cả 100 số', async (t) => {
  const { NumberTools: api } = (await open(t)).window;
  for (const op of ['ket_hop', 'lay_het', 'loai_het']) {
    assert.deepEqual(plain(api.b1(op, { them: '05 07' }).numbers), [5, 7], `b1 ${op}`);
    assert.deepEqual(plain(api.b2(op, { them: '05 07', boOut: '07' }).numbers), [5], `b2 ${op}`);
  }
  assert.deepEqual(plain(api.b3('lay_het', { them: '42 42' }).numbers), [42]);
  assert.ok(api.b1('lay_het', {}).error);
});

test('dàn mẫu trên trang là đúng bộ Python, lấy hết là hợp và lấy trùng là giao', async (t) => {
  const dom = await open(t);
  const { NumberTools: api } = dom.window;
  const data = JSON.parse(dom.window.document.getElementById('app-dan-data').textContent);
  const catalog = {};
  for (const group of data.presets) for (const item of group.items) catalog[item.key] = item;
  assert.deepEqual(Object.fromEntries(Object.entries(catalog).map(([k, v]) => [k, v.numbers])), fixture.presets);
  assert.deepEqual(plain(api.b5('all', ['dt', 'xt'], catalog).numbers), ALL.filter((n) => head(n) >= 5 || tail(n) >= 5));
  assert.deepEqual(plain(api.b5('trung', ['dt', 'xt', 'tc'], catalog).numbers),
    ALL.filter((n) => head(n) >= 5 && tail(n) >= 5 && sum(n) % 2 === 0));
  assert.deepEqual(plain(api.b5('last', ['dt', 'kepbang'], catalog).numbers), [0, 11, 22, 33, 44, 55, 66, 77, 88, 99]);
  assert.ok(api.b5('all', [], catalog).error);
});

test('loại theo thống kê bỏ đúng hợp các tiêu chí khỏi dàn gốc', async (t) => {
  const dom = await open(t);
  const d = dom.window.document;
  const { NumberTools: api } = dom.window;
  const data = JSON.parse(d.getElementById('app-dan-data').textContent);
  const sets = api.criteriaSets(data, '2', '05 06');
  assert.deepEqual(plain(sets.lo_gan), fixture.criteria.lo_gan);
  assert.deepEqual(plain(sets.cham_gan), fixture.criteria.modes['2'].cham_gan);
  assert.deepEqual(plain(api.criteriaSets(data, '3', '').tong_gan), fixture.criteria.modes['3'].tong_gan);
  assert.deepEqual(plain(sets.lo_top), [5, 6]);
  assert.deepEqual(plain(sets.h5), fixture.presets.h5);
  const drop = new Set([...fixture.criteria.lo_gan, ...fixture.presets.kepbang, ...fixture.criteria.de_gan]);
  assert.deepEqual(plain(api.b6('', ['lo_gan', 'kepbang', 'de_gan'], sets).numbers), ALL.filter((n) => !drop.has(n)));
  assert.deepEqual(plain(api.b6('00 01 02 11', ['kepbang'], sets).numbers), [1, 2]);
  assert.ok(api.b6('abc', ['kepbang'], sets).error);
  assert.ok(api.b6('', [], sets).error);

  const panel = d.querySelector('[data-tool="b6"]');
  panel.querySelector('[data-criterion="lo_gan"]').click();
  panel.querySelector('[data-criterion="kepbang"]').click();
  panel.querySelector('[data-run="loai"]').click();
  const shown = d.getElementById('app-dan-output').value.split(', ').map(Number);
  const both = new Set([...fixture.criteria.lo_gan, ...fixture.presets.kepbang]);
  assert.deepEqual(shown, ALL.filter((n) => !both.has(n)));
  assert.match(d.getElementById('app-dan-result-label').textContent, new RegExp(`· ${shown.length} số$`));
  assert.match(panel.querySelector('[data-describe]').textContent, /^Kép bằng — sẽ loại 10 số: 00 11 22/);

  const count = (key) => Number(panel.querySelector(`[data-criterion="${key}"] .app-dan-chip-count`).textContent);
  assert.equal(count('cham_gan'), fixture.criteria.modes['2'].cham_gan.length);
  const select = panel.querySelector('[data-field="gan-mode"]');
  select.value = '3';
  select.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
  assert.equal(count('cham_gan'), fixture.criteria.modes['3'].cham_gan.length);
  assert.equal(count('dau_gan'), fixture.criteria.modes['3'].dau_gan.length);
  assert.equal(panel.querySelector('[data-gan-cham]').textContent, '15');
  assert.equal(panel.querySelector('[data-gan-khac]').textContent, '20');
  const hot = panel.querySelector('[data-field="hot"]');
  hot.value = 'Ngày 12/11/2026: 23, 45 67 năm 2026 tháng 11 (đợt 2025)';
  panel.querySelector('[data-normalize]').click();
  assert.equal(hot.value, '23 45 67');
  assert.equal(count('lo_top'), 3);
});

test('số đếm in sẵn trên mỗi tiêu chí trùng số đếm trình duyệt tính lại', async (t) => {
  const dom = new JSDOM(fixture.page);
  t.after(() => dom.window.close());
  const printed = Object.fromEntries([...dom.window.document.querySelectorAll('[data-criterion]')]
    .map((chip) => [chip.dataset.criterion, Number(chip.querySelector('.app-dan-chip-count').textContent)]));
  const live = await open(t);
  const counted = Object.fromEntries([...live.window.document.querySelectorAll('[data-criterion]')]
    .map((chip) => [chip.dataset.criterion, Number(chip.querySelector('.app-dan-chip-count').textContent)]));
  assert.deepEqual(printed, counted);
  assert.equal(Object.keys(printed).length, 22);
});

test('ghép hai dàn, đảo dàn và mức số', async (t) => {
  const { NumberTools: api } = (await open(t)).window;
  const d1 = '01 02 03 10';
  const d2 = '03 10 99';
  assert.deepEqual(plain(api.ghep('trung', d1, d2).numbers), [3, 10]);
  assert.deepEqual(plain(api.ghep('het', d1, d2).numbers), [1, 2, 3, 10, 99]);
  assert.equal(api.ghep('loai', d1, d2).numbers.length, 95);
  assert.deepEqual(plain(api.ghep('1loai2', d1, d2).numbers), [1, 2]);
  assert.deepEqual(plain(api.ghep('2loai1', d1, d2).numbers), [99]);
  assert.ok(api.ghep('trung', '', '').error);
  assert.deepEqual(plain(api.reverseDan('01 12 21 30')), [3, 10, 12, 21]);
  const { levels, distinct } = api.mucLevels('01 02 01, 05 01 02');
  assert.equal(distinct, 3);
  assert.deepEqual(plain(levels.map((l) => [l.level, l.numbers.length])), [[0, 97], [1, 1], [2, 1], [3, 1]]);
  assert.match(api.mucText(levels), /^Mức 0: \(97 số\)\n00,03,04,06/);
  assert.match(api.mucText(levels), /\n\nMức 3: \(1 số\)\n01$/);
  assert.deepEqual(plain(api.digitFrequency('112 3; 21')), { rows: [{ digit: 1, count: 3 }, { digit: 2, count: 2 }, { digit: 3, count: 1 }], total: 6 });
  const random = seeded(7);
  const drawn = api.randomDan('10', random);
  assert.equal(new Set(drawn).size, 10);
  assert.deepEqual(plain(drawn), [...drawn].sort((a, b) => a - b));
  assert.equal(api.randomDan('abc', seeded(1)).length, 64);
  assert.equal(api.randomDan('-3', seeded(1)).length, 64);
  assert.equal(api.randomDan('500', seeded(1)).length, 100);
});

test('dàn 3D/4D: ghép từ càng, ghép chồng và tách', async (t) => {
  const { NumberTools: api } = (await open(t)).window;
  assert.deepEqual(plain(api.d34Multiply('1', '', '05').values), Array.from({ length: 10 }, (_, b) => `1${b}05`));
  const three = api.d34Multiply('', '43', '');
  assert.equal(three.values.length, 200);
  assert.equal(three.values[0], '300');
  assert.equal(three.values[199], '499');
  assert.deepEqual(plain(api.d34Multiply('21', '7', '5 66').values), ['1705', '1766', '2705', '2766']);
  assert.ok(api.d34Multiply('', '', '01').error);
  assert.deepEqual(plain(api.d34Overlap('3d', '', '12 23 345', '23 34 45').values), ['123', '234', '345']);
  assert.deepEqual(plain(api.d34Overlap('4d', '01 91', '12', '23 24').values), ['0123', '0124', '9123', '9124']);
  assert.ok(api.d34Overlap('4d', '', '12', '23').error);
  const split = api.d34Extract('123 4567 129');
  assert.deepEqual(plain(split.sections.map((s) => s.title)), ['Dàn 3D (2 số)', 'Dàn 4D (1 số)']);
  assert.deepEqual(plain(split.sections[0].lists), [['Càng 3D (chữ số đầu)', ['1']], ['CD (hai chữ số đầu)', ['12']],
    ['DE (hai chữ số cuối)', ['23', '29']]]);
  assert.deepEqual(plain(split.sections[1].lists.map(([, v]) => v)), [['4'], ['5'], ['45'], ['56'], ['67']]);
  assert.ok(api.d34Extract('12 34').error);
});

test('ghép xiên theo thứ tự từ điển, có dấu nối và giới hạn số bộ', async (t) => {
  const { NumberTools: api } = (await open(t)).window;
  assert.deepEqual(plain(api.xien('34 01 12 23 12', 3).values), ['01,12,23', '01,12,34', '01,23,34', '12,23,34']);
  assert.deepEqual(plain(api.xien('5 7', 2, '&').values), ['05&07']);
  for (const [n, k] of [[10, 2], [12, 3], [9, 4]]) {
    const text = Array.from({ length: n }, (_, i) => i * 3).join(' ');
    assert.equal(api.xien(text, k).values.length, api.nCk(n, k));
  }
  assert.ok(api.xien('01', 2).error);
  assert.match(api.xien(ALL.join(' '), 3).error, /vượt giới hạn/);
  assert.equal(api.nCk(100, 3), 161700);
});

test('mọi nút chạy của mọi thẻ trả kết quả hoặc lời báo, không ném lỗi', async (t) => {
  const dom = await open(t);
  const d = dom.window.document;
  const status = d.getElementById('app-dan-status');
  const runs = [...d.querySelectorAll('#app-dan-tool [data-run]')];
  assert.ok(runs.length >= 27);
  for (const button of runs) {
    status.textContent = '';
    button.click();
    assert.notEqual(status.textContent, '', `${button.closest('[data-tool]').dataset.tool}:${button.dataset.run}`);
  }
});

test('thẻ, xoá thẻ và đưa kết quả sang ghép dàn', async (t) => {
  const dom = await open(t, '?xem=xien');
  const d = dom.window.document;
  const tabs = [...d.querySelectorAll('#app-dan-tool [role="tab"]')];
  assert.equal(tabs.length, 10);
  const selected = () => tabs.find((tab) => tab.getAttribute('aria-selected') === 'true');
  assert.equal(selected().dataset.tab, 'xien');
  assert.equal(d.querySelectorAll('#app-dan-tool [role="tabpanel"]:not([hidden])').length, 1);
  assert.equal(d.getElementById(selected().getAttribute('aria-controls')).hidden, false);
  selected().dispatchEvent(new dom.window.KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
  assert.equal(selected().dataset.tab, 'dau-duoi-tong');
  assert.equal(selected().tabIndex, 0);
  assert.equal(tabs.filter((tab) => tab.tabIndex === 0).length, 1);

  const b1 = d.querySelector('[data-tool="b1"]');
  b1.querySelector('[data-digits="dau"] [data-pick="odd"]').click();
  assert.equal(b1.querySelector('[data-digits="dau"] .app-dan-picked').textContent, '5');
  b1.querySelector('[data-digits="duoi"] [data-digit="0"]').click();
  b1.querySelector('[data-run="ket_hop"]').click();
  assert.equal(d.getElementById('app-dan-output').value, '10, 30, 50, 70, 90');
  d.getElementById('app-dan-to-ghep').click();
  assert.equal(selected().dataset.tab, 'ghep-dan');
  assert.equal(d.querySelector('[data-field="d1"]').value, '10 30 50 70 90');
  assert.equal(d.querySelector('[data-count="d1"]').textContent, '5 số');
  b1.querySelector('[data-reset]').click();
  assert.equal(b1.querySelectorAll('[aria-pressed="true"]').length, 0);
  assert.equal(b1.querySelector('[data-digits="dau"] .app-dan-picked').textContent, '0');

  const b3 = d.querySelector('[data-tool="b3"]');
  const lookup = b3.querySelector('[data-field="tra"]');
  lookup.value = '3';
  lookup.dispatchEvent(new dom.window.Event('input', { bubbles: true }));
  const members = [...b3.querySelectorAll('[data-bo-lookup] button')];
  assert.deepEqual(members.map((b) => b.textContent), ['03', '08', '30', '35', '53', '58', '80', '85']);
  members[2].click();
  members[5].click();
  assert.equal(b3.querySelector('[data-field="bo"]').value, '30 58');
});
