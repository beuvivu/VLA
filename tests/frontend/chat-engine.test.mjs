import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import vm from 'node:vm';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const source = readFileSync(new URL('../../src/web/assets/chat-engine.js', import.meta.url), 'utf8');

function load() {
  const sandbox = { console };
  vm.createContext(sandbox);
  vm.runInContext(source, sandbox);
  return sandbox.ChatEngine;
}

const WEEK = { start: '2026-01-08', end: '2026-01-31' };
const FIXTURE = [
  ['get_results', {}],
  ['get_results', { date: '2026-01-15' }],
  ['get_results', { date: '2027-01-01' }],
  ['get_results', { lottery: 'xsmn' }],
  ['get_results', { lottery: 'xsmn', province: 'Long An' }],
  ['get_results', { lottery: 'xsmb', province: 'Long An' }],
  ['get_results', { lottery: 'xsmt' }],
  ['frequency_rank', {}],
  ['frequency_rank', { order: 'least', k: 15, window: { days: 20 } }],
  ['frequency_rank', { window: { draws: 60 }, k: 100 }],
  ['frequency_rank', { window: WEEK }],
  ['frequency_rank', { lottery: 'xsmn', window: { draws: 16 } }],
  ['frequency_rank', { window: { start: '2027-01-01' } }],
  ['frequency_table', { window: { draws: 45, end: '2026-02-20' } }],
  ['absence_rank', {}],
  ['absence_rank', { lottery: 'xsmn', province: 'Hồ Chí Minh', k: 30 }],
  ['absence_rank', { lottery: 'xsmt', k: 100 }],
  ['number_profile', { numbers: [5, 77], window: { draws: 60 } }],
  ['number_profile', { numbers: [5, 5, 12, 99] }],
  ['number_profile', { numbers: [3], lottery: 'xsmn', window: { draws: 16 } }],
  ['head_tail', { window: { draws: 60 } }],
  ['head_tail', { lottery: 'xsmt', window: { draws: 6 } }],
  ['pair_cooccurrence', { window: { draws: 60 }, k: 20 }],
  ['pair_cooccurrence', { lottery: 'xsmn', window: { draws: 16 } }],
  ['special_stats', { window: { draws: 60 } }],
  ['special_stats', { lottery: 'xsmn', province: 'Long An', window: { draws: 8 }, k: 5 }],
  ['special_stats', { lottery: 'xsmn', window: { draws: 8 } }],
  ['compare_periods', { first: { start: '2026-01-01', end: '2026-01-30' }, second: { start: '2026-01-31' } }],
  ['compare_periods', { first: { draws: 30 }, second: { draws: 10 } }],
  ['vietlott_results', {}],
  ['vietlott_results', { game: 'mega645', draw_id: 1 }],
  ['vietlott_results', { game: 'mega645', draw_id: 4 }],
  ['vietlott_results', { game: 'power655', date: '2026-01-03' }],
  ['vietlott_results', { game: 'lotto535', draw_id: 9 }],
  ['vietlott_frequency', {}],
  ['vietlott_frequency', { game: 'power655', last_n: 1, k: 3 }],
  ['vietlott_frequency', { game: 'lotto535' }],
  ['vietlott_odds', {}],
  ['vietlott_odds', { game: 'power655' }],
  ['vietlott_odds', { game: 'lotto535' }],
];
const REAL = [
  ['get_results', {}],
  ['get_results', { date: '2026-02-17' }],
  ['get_results', { lottery: 'xsmn', date: '2026-12-20' }],
  ['frequency_rank', { window: { days: 30 } }],
  ['frequency_rank', { window: { days: 90 }, order: 'least', k: 20 }],
  ['frequency_table', { window: { draws: 5000 } }],
  ['frequency_rank', { lottery: 'xsmn', province: 'Long An', window: { draws: 60 } }],
  ['absence_rank', { k: 20 }],
  ['absence_rank', { lottery: 'xsmt', k: 10 }],
  ['number_profile', { numbers: [27, 72], window: { days: 180 } }],
  ['number_profile', { numbers: [68], window: { draws: 5000 } }],
  ['head_tail', { window: { start: '2026-12-01' } }],
  ['pair_cooccurrence', { window: { draws: 365 } }],
  ['pair_cooccurrence', { window: { draws: 5000 }, k: 5 }],
  ['special_stats', { window: { draws: 100 } }],
  ['special_stats', { window: { draws: 5000 }, k: 30 }],
  ['compare_periods', { first: { start: '2026-10-01', end: '2026-10-31' }, second: { start: '2026-11-01', end: '2026-11-30' } }],
  ['compare_periods', { first: { draws: 1000, end: '2020-12-31' }, second: { draws: 1000 } }],
  ['vietlott_results', { game: 'power655' }],
  ['vietlott_frequency', { game: 'mega645', last_n: 100 }],
  ['vietlott_frequency', { game: 'power655', last_n: 5000, k: 55 }],
  ['vietlott_frequency', { game: 'lotto535', last_n: 300 }],
];

const script = `import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, "tests")
from chatbot_helpers import make_repo
from chatbot import web_data, web_vietlott
from chatbot.analytics import Analytics
from chatbot.read_model import build, open_read_only
from chatbot.tools import dispatch
from core.paths import REPO_ROOT
cases = json.loads(sys.argv[1])
out = {}
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    roots = {"fixture": make_repo(tmp / "repo"), "real": REPO_ROOT}
    for scope, root in roots.items():
        build(tmp / (scope + ".sqlite"), root)
        analytics = Analytics(open_read_only(tmp / (scope + ".sqlite")))
        out[scope] = {"traditional": web_data.traditional_payload(root), "vietlott": web_vietlott.vietlott_payload(root),
                      "answers": [dispatch(analytics, name, args) for name, args in cases[scope]]}
print(json.dumps(out, ensure_ascii=False))`;

const python = JSON.parse(execFileSync(process.env.APP_TEST_PYTHON || 'python3',
  ['-c', script, JSON.stringify({ fixture: FIXTURE, real: REAL })], {
    cwd: ROOT, env: { ...process.env, PYTHONPATH: 'src' }, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024,
    stdio: ['ignore', 'pipe', 'ignore'],
  }));

function strip(value) {
  if (Array.isArray(value)) return value.map(strip);
  if (value && typeof value === 'object') {
    const out = {};
    for (const key of Object.keys(value).sort()) if (key !== 'source_commit') out[key] = strip(value[key]);
    return out;
  }
  return value;
}

function same(js, py, path, problems) {
  if (problems.length > 20) return;
  if (typeof py === 'number' && typeof js === 'number') {
    if (Number.isInteger(py) && Number.isInteger(js) ? js !== py : Math.abs(js - py) > 1.01e-6 * Math.max(1, Math.abs(py))) {
      problems.push(`${path}: JS ${js} ≠ Python ${py}`);
    }
    return;
  }
  if (Array.isArray(py)) {
    if (!Array.isArray(js) || js.length !== py.length) {
      problems.push(`${path}: độ dài ${Array.isArray(js) ? js.length : typeof js} ≠ ${py.length}`);
      return;
    }
    py.forEach((v, i) => same(js[i], v, `${path}[${i}]`, problems));
    return;
  }
  if (py && typeof py === 'object') {
    if (!js || typeof js !== 'object') {
      problems.push(`${path}: thiếu đối tượng`);
      return;
    }
    const keys = new Set([...Object.keys(py), ...Object.keys(js)]);
    for (const key of keys) same(js[key], py[key], `${path}.${key}`, problems);
    return;
  }
  if (js !== py) problems.push(`${path}: JS ${JSON.stringify(js)} ≠ Python ${JSON.stringify(py)}`);
}

function compare(scope, cases) {
  const { Engine } = load();
  const engine = new Engine(python[scope].traditional, python[scope].vietlott);
  cases.forEach(([name, args], index) => {
    const expected = python[scope].answers[index];
    const actual = engine.dispatch(name, JSON.parse(JSON.stringify(args)));
    const problems = [];
    same(actual.ok, expected.ok, 'ok', problems);
    if (expected.ok) {
      same(actual.defaults, expected.defaults, 'defaults', problems);
      same(strip(actual.result), strip(expected.result), 'result', problems);
    } else {
      same(actual.error, expected.error, 'error', problems);
    }
    assert.deepEqual(problems, [], `${scope} ${name} ${JSON.stringify(args)}`);
  });
}

test('Mọi phép tính của cửa sổ hỏi đáp ra đúng từng số như bản Python trên sổ dựng sẵn', () => {
  assert.ok(python.fixture.answers.some((a) => !a.ok), 'bộ ca phải có cả câu bị từ chối');
  compare('fixture', FIXTURE);
});

test('Mọi phép tính ra đúng từng số như bản Python trên sổ thật', () => {
  assert.ok(python.real.traditional.lotteries.xsmb.dates.length > 4000);
  compare('real', REAL);
});

test('Phép so khớp tự nó bắt được một con số lệch', () => {
  const problems = [];
  same({ a: [1, 0.5, 'x'] }, { a: [1, 0.5001, 'x'] }, 'r', problems);
  same({ a: 3 }, { a: 4 }, 'r', problems);
  same({ a: [1] }, { a: [1, 2] }, 'r', problems);
  assert.equal(problems.length, 3);
});

test('p Fisher hai phía và cặp may nhất khớp Python, kể cả khi một giai đoạn rất ngắn', () => {
  const { fisherTwoSided, pairChanceMaximum } = load();
  const tables = [];
  for (const [nA, nB] of [[30, 30], [1000, 10], [10, 1000], [365, 7], [4, 4], [200, 150]]) {
    for (const share of [0, 0.1, 0.24, 0.5, 0.9, 1]) {
      tables.push([Math.round(nA * share), nA, Math.round(nB * (1 - share)), nB], [Math.round(nA * share), nA, Math.round(nB * share), nB]);
    }
  }
  const sizes = [1, 2, 7, 30, 100, 365, 1000, 4308];
  const expected = JSON.parse(execFileSync(process.env.APP_TEST_PYTHON || 'python3', ['-c', `import json, sys
from chatbot.analytics import fisher_two_sided
from core.xsmb_domain import PAIR_COOCCURRENCE_RATE, pair_chance_maximum
cases = json.load(sys.stdin)
print(json.dumps({"fisher": [fisher_two_sided(*t) for t in cases["tables"]],
                  "pairs": [list(pair_chance_maximum(n)) for n in cases["sizes"]], "rate": PAIR_COOCCURRENCE_RATE}))`],
  { cwd: ROOT, env: { ...process.env, PYTHONPATH: 'src' }, encoding: 'utf8', input: JSON.stringify({ tables, sizes }) }));
  const problems = [];
  tables.forEach((t, i) => same(fisherTwoSided(...t), expected.fisher[i], `fisher${JSON.stringify(t)}`, problems));
  sizes.forEach((n, i) => same(JSON.parse(JSON.stringify(pairChanceMaximum(n, 4950, expected.rate))), expected.pairs[i], `pair${n}`, problems));
  assert.deepEqual(problems, []);
  assert.ok(expected.fisher.some((p) => p < 1e-6) && expected.fisher.some((p) => p === 1));
});

test('Làm tròn theo đúng luật của Python, kể cả số nằm đúng giữa', () => {
  const { roundTo } = load();
  const values = [0.125, 0.375, 2.675, 1.0000005, 0.1234565, -0.125, 7, 1e-9, 0.5, 1.5, 2.5, 123.455, 0.0049999];
  for (let i = 1; i < 400; i += 1) values.push(i / 64, i / 7, 1 / (i + 3), i * 0.001 + 0.0005);
  const digits = [0, 1, 2, 3, 4, 6];
  const pairs = values.flatMap((x) => digits.map((d) => [x, d]));
  const expected = JSON.parse(execFileSync(process.env.APP_TEST_PYTHON || 'python3',
    ['-c', 'import json,sys; print(json.dumps([round(x, d) for x, d in json.load(sys.stdin)]))'],
    { encoding: 'utf8', input: JSON.stringify(pairs) }));
  const wrong = pairs.filter(([x, d], i) => roundTo(x, d) !== expected[i]);
  assert.deepEqual(wrong, []);
  assert.ok(expected.includes(0.12) && expected.includes(2.67));
});
