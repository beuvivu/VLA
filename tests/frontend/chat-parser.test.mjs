import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = readFileSync(new URL('../../src/web/assets/chat-parser.js', import.meta.url), 'utf8');
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const { parse } = sandbox.ChatParser;
const NOW = new Date('2026-12-27T05:00:00Z');
const CATALOG = { provinces: { xsmn: ['Hồ Chí Minh', 'Long An', 'Bến Tre'], xsmt: ['Đà Nẵng', 'Thừa Thiên Huế'] } };
const plain = (value) => JSON.parse(JSON.stringify(value));

function calls(question, context = {}) {
  const out = parse(question, context, CATALOG, NOW);
  return { kind: out.kind, calls: plain(out.calls || []), context: out.context };
}

test('Các câu mẫu của yêu cầu ra đúng phép tính và đúng khoảng thời gian', () => {
  const cases = [
    ['Top 10 số xuất hiện nhiều nhất trong 30 ngày.', [['frequency_rank', { lottery: 'xsmb', window: { days: 30 }, order: 'most', k: 10 }]]],
    ['Những số nào lâu chưa xuất hiện?', [['absence_rank', { lottery: 'xsmb', k: 10 }]]],
    ['Thống kê 00-99 trong 90 ngày gần nhất.', [['frequency_table', { lottery: 'xsmb', window: { days: 90 } }]]],
    ['Số 27 xuất hiện bao nhiêu lần trong 6 tháng?', [['number_profile', { lottery: 'xsmb', numbers: [27], window: { days: 180 } }]]],
    ['Chu kỳ xuất hiện của số 68 như thế nào?', [['number_profile', { lottery: 'xsmb', numbers: [68] }]]],
    ['Phân tích đầu 3 trong tháng này.', [['head_tail', { lottery: 'xsmb', window: { start: '2026-12-01' } }]]],
    ['So sánh tần suất 27 và 72.', [['number_profile', { lottery: 'xsmb', numbers: [27, 72] }]]],
    ['Cặp số nào có tần suất đồng xuất hiện cao?', [['pair_cooccurrence', { lottery: 'xsmb', k: 10 }]]],
    ['Phân tích kết quả Vietlott Mega 6/45 trong 100 kỳ gần nhất.', [['vietlott_frequency', { game: 'mega645', last_n: 100, k: 10 }]]],
    ['Power 6/55 có những số nào xuất hiện thường xuyên nhất?', [['vietlott_frequency', { game: 'power655', last_n: 100, k: 10 }]]],
    ['kq mega kỳ 1600', [['vietlott_results', { game: 'mega645', draw_id: 1600 }]]],
    ['Mega 6/45 kỳ gần nhất', [['vietlott_results', { game: 'mega645' }]]],
    ['xsmb kỳ mới nhất', [['get_results', { lottery: 'xsmb' }]]],
    ['Xác suất trúng Power 6/55', [['vietlott_odds', { game: 'power655' }]]],
    ['kết quả xsmb 20/12/2026', [['get_results', { lottery: 'xsmb', date: '2026-12-20' }]]],
    ['kết quả hôm qua', [['get_results', { lottery: 'xsmb', date: '2026-12-26' }]]],
    ['so sánh tháng này với tháng trước', [['compare_periods', { lottery: 'xsmb', first: { start: '2026-11-01', end: '2026-11-30' }, second: { start: '2026-12-01' }, k: 10 }]]],
    ['giải đặc biệt 100 kỳ', [['special_stats', { lottery: 'xsmb', window: { draws: 100 }, k: 10 }]]],
    ['lô gan miền nam', [['absence_rank', { lottery: 'xsmn', k: 10 }]]],
    ['tần suất lô Long An 60 kỳ', [['frequency_rank', { lottery: 'xsmn', province: 'Long An', window: { draws: 60 }, order: 'most', k: 10 }]]],
    ['kết quả tp hcm', [['get_results', { lottery: 'xsmn', province: 'Hồ Chí Minh' }]]],
  ];
  for (const [question, expected] of cases) assert.deepEqual(calls(question).calls, expected, question);
});

test('Báo cáo hôm nay gồm kết quả mới nhất, top về nhiều, lô gan và Đặc Biệt', () => {
  assert.deepEqual(calls('Tạo báo cáo thống kê hôm nay.').calls.map((c) => c[0]),
    ['get_results', 'frequency_rank', 'absence_rank', 'special_stats']);
  assert.equal(calls('Hôm nay thống kê XSMB như thế nào?').calls[0][1].date, undefined);
});

test('Hỏi tiếp giữ loại xổ số và khoảng thời gian, chỉ đổi phần được nhắc', () => {
  let context = {};
  const step = (question) => {
    const out = calls(question, context);
    context = out.context;
    return out.calls;
  };
  assert.deepEqual(step('Thống kê XSMB 30 ngày gần nhất'), [['frequency_rank', { lottery: 'xsmb', window: { days: 30 }, order: 'most', k: 10 }]]);
  assert.deepEqual(step('Còn 90 ngày thì sao?'), [['frequency_rank', { lottery: 'xsmb', window: { days: 90 }, order: 'most', k: 10 }]]);
  assert.deepEqual(step('Phân tích riêng số 27 và 72'), [['number_profile', { lottery: 'xsmb', numbers: [27, 72], window: { days: 90 } }]]);
  assert.equal(step('xác suất trúng power')[0][0], 'vietlott_odds');
  assert.equal(step('báo cáo hôm nay')[0][0], 'get_results');
  assert.equal(step('xác suất trúng power')[0][0], 'vietlott_odds');
  assert.equal(step('đầu đuôi 30 kỳ')[0][0], 'head_tail');
  assert.deepEqual(step('lô gan miền nam'), [['absence_rank', { lottery: 'xsmn', k: 10 }]]);
  assert.deepEqual(step('còn Long An?'), [['absence_rank', { lottery: 'xsmn', k: 10, province: 'Long An' }]]);
  assert.deepEqual(step('xs đề 30 kỳ'), [['special_stats', { lottery: 'xsmn', province: 'Long An', window: { draws: 30 }, k: 10 }]]);
  assert.deepEqual(step('Mega 6/45 200 kỳ'), [['vietlott_frequency', { game: 'mega645', last_n: 200, k: 10 }]]);
  assert.deepEqual(step('còn power?'), [['vietlott_frequency', { game: 'power655', last_n: 200, k: 10 }]]);
  assert.deepEqual(step('thống kê lô 30 kỳ gần nhất'), [['frequency_rank', { lottery: 'xsmn', province: 'Long An', window: { draws: 30 }, order: 'most', k: 10 }]]);
});

test('"gần nhất" không bị đọc là lô gan, "để" không bị đọc là đề', () => {
  assert.equal(calls('top 5 số về nhiều 30 kỳ gần nhất').calls[0][0], 'frequency_rank');
  assert.equal(calls('so ve nhieu nhat 30 ky gan nhat').calls[0][0], 'frequency_rank');
  assert.equal(calls('lo gan mien bac').calls[0][0], 'absence_rank');
  assert.equal(calls('số gan nhất').calls[0][0], 'absence_rank');
  assert.equal(calls('để xem tần suất 30 kỳ').calls[0][0], 'frequency_rank');
  assert.equal(calls('đề 30 kỳ').calls[0][0], 'special_stats');
});

test('Câu xin dự đoán được trả lời là cửa sổ không dự đoán, câu lạ thì hỏi lại', () => {
  assert.equal(calls('ngày mai về số gì').kind, 'forecast');
  assert.equal(calls('nên đánh con nào kỳ tới').kind, 'forecast');
  assert.equal(calls('xin chào bạn').kind, 'unknown');
  assert.equal(calls('để xem', { scope: 'vietlott', game: 'mega645' }).kind, 'unknown');
  assert.equal(calls('giúp tôi').kind, 'help');
});

test('Ngày không có năm lấy năm nay, trừ khi rơi vào tương lai', () => {
  assert.equal(calls('kết quả 20/12').calls[0][1].date, '2026-12-20');
  assert.equal(calls('kết quả 30/12').calls[0][1].date, '2025-12-30');
  assert.equal(calls('kết quả 31/02/2026').calls[0][1].date, undefined);
});
