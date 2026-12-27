(function (root) {
  'use strict';

  var GAME_WORDS = [
    ['mega645', /\bmega\b|\b6\s*\/\s*45\b|\b645\b/],
    ['power655', /\bpower\b|\b6\s*\/\s*55\b|\b655\b/],
    ['lotto535', /\blotto\b|\b5\s*\/\s*35\b|\b535\b/],
  ];
  var REGION_WORDS = [
    ['xsmn', /\bxsmn\b|\bmien nam\b|\bmn\b|\bsxmn\b/],
    ['xsmt', /\bxsmt\b|\bmien trung\b|\bmt\b|\bsxmt\b/],
    ['xsmb', /\bxsmb\b|\bmien bac\b|\bmb\b|\bsxmb\b|\bha noi\b|\bthu do\b/],
  ];
  var PROVINCE_ALIASES = {
    'ho chi minh': ['tp hcm', 'tphcm', 'hcm', 'sai gon', 'tp ho chi minh', 'thanh pho ho chi minh'],
    'thua thien hue': ['hue', 'thua thien'],
    'da nang': ['dn'],
    'ba ria vung tau': ['vung tau', 'brvt'],
    'dak lak': ['dac lac', 'daklak'],
    'dak nong': ['dac nong', 'daknong'],
  };
  var LOOKAHEAD_WORDS = /\bdu doan\b|\bngay mai\b|\bky toi\b|\bky sau\b|\bnen danh\b|\bnen choi\b|\bsoi cau\b|\bbach thu\b|\bchot so\b|\bse ve\b|\bkha nang ve\b/;
  var HELP_WORDS = /\bgiup\b|\bhuong dan\b|\blam duoc gi\b|\bhoi gi\b|\bhelp\b|^\s*\?\s*$/;

  function fold(text) {
    return String(text || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
      .replace(/đ/g, 'd').replace(/[^a-z0-9/\-. ]+/g, ' ').replace(/\.(?!\d)|(^|[^\d])\./g, '$1 ')
      .replace(/\s+/g, ' ').trim();
  }

  function pad(n) {
    return (n < 10 ? '0' : '') + n;
  }

  function iso(y, m, d) {
    var t = new Date(Date.UTC(y, m - 1, d));
    if (t.getUTCFullYear() !== y || t.getUTCMonth() !== m - 1 || t.getUTCDate() !== d) return null;
    return y + '-' + pad(m) + '-' + pad(d);
  }

  function shift(day, days) {
    var t = Date.UTC(Number(day.slice(0, 4)), Number(day.slice(5, 7)) - 1, Number(day.slice(8, 10)));
    return new Date(t + days * 86400000).toISOString().slice(0, 10);
  }

  function monthBounds(day, back) {
    var y = Number(day.slice(0, 4));
    var m = Number(day.slice(5, 7)) - back;
    while (m < 1) { m += 12; y -= 1; }
    var last = new Date(Date.UTC(y, m, 0)).getUTCDate();
    return { start: iso(y, m, 1), end: iso(y, m, last) };
  }

  function todayVn(now) {
    return new Date(now.getTime() + 7 * 3600000).toISOString().slice(0, 10);
  }

  function take(state, pattern) {
    var match = state.rest.match(pattern);
    if (!match) return null;
    state.rest = (state.rest.slice(0, match.index) + ' ' + state.rest.slice(match.index + match[0].length)).replace(/\s+/g, ' ');
    return match;
  }

  function readDate(state, text, today) {
    var match = take(state, /\b(\d{4})-(\d{1,2})-(\d{1,2})\b/);
    if (match) return iso(Number(match[1]), Number(match[2]), Number(match[3]));
    match = take(state, /\b(\d{1,2})[\/\-.](\d{1,2})(?:[\/\-.](\d{2,4}))?\b/);
    if (match) {
      var year = match[3] ? Number(match[3]) : Number(today.slice(0, 4));
      if (match[3] && match[3].length === 2) year += 2000;
      var found = iso(year, Number(match[2]), Number(match[1]));
      if (found && !match[3] && found > today) found = iso(year - 1, Number(match[2]), Number(match[1]));
      return found;
    }
    if (take(state, /\bhom kia\b/)) return shift(today, -2);
    if (take(state, /\bhom qua\b/)) return shift(today, -1);
    if (take(state, /\bhom nay\b|\btoi nay\b/)) return today;
    return undefined;
  }

  function readRange(state, today) {
    var a = take(state, /\btu (?:ngay )?(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{4}) (?:den|toi|-) (?:ngay )?(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{4})\b/);
    if (a) {
      return { start: iso(Number(a[3]), Number(a[2]), Number(a[1])), end: iso(Number(a[6]), Number(a[5]), Number(a[4])) };
    }
    var b = take(state, /\bnam (20\d{2})\b/);
    if (b) return { start: b[1] + '-01-01', end: b[1] + '-12-31' };
    var c = take(state, /\bthang (\d{1,2})[\/\-.](\d{4})\b|\bthang (\d{1,2})(?: nam (\d{4}))?\b(?! ky| ngay| tuan)/);
    if (c && (c[1] || c[3])) {
      var month = Number(c[1] || c[3]);
      var year = Number(c[2] || c[4] || today.slice(0, 4));
      if (month >= 1 && month <= 12) {
        var bounds = monthBounds(iso(year, month, 1), 0);
        if (!c[2] && !c[4] && bounds.start > today) bounds = monthBounds(iso(year - 1, month, 1), 0);
        return bounds;
      }
    }
    if (take(state, /\bthang nay\b/)) return { start: monthBounds(today, 0).start };
    if (take(state, /\bthang truoc\b/)) return monthBounds(today, 1);
    if (take(state, /\bnam nay\b/)) return { start: today.slice(0, 4) + '-01-01' };
    if (take(state, /\bnam ngoai\b|\bnam truoc\b/)) {
      var prior = Number(today.slice(0, 4)) - 1;
      return { start: prior + '-01-01', end: prior + '-12-31' };
    }
    if (take(state, /\btuan nay\b/)) return { days: 7 };
    if (take(state, /\btuan truoc\b/)) return { start: shift(today, -13), end: shift(today, -7) };
    if (take(state, /\btoan bo\b|\btat ca cac ky\b|\btu truoc den nay\b|\bca lich su\b|\btoan lich su\b|\blich su\b/)) {
      return { draws: 5000 };
    }
    var d = take(state, /\b(\d{1,4}) ?(ky|lan quay|ngay|tuan|thang|nam)\b(?: (?:gan nhat|gan day|qua|vua qua|truoc))?/);
    if (d) {
      var n = Number(d[1]);
      if (d[2] === 'ky' || d[2] === 'lan quay') return { draws: n };
      if (d[2] === 'ngay') return { days: n };
      if (d[2] === 'tuan') return { days: n * 7 };
      if (d[2] === 'thang') return { days: n * 30 };
      return { days: n * 365 };
    }
    return null;
  }

  function readK(state) {
    var match = take(state, /\btop ?(\d{1,3})\b|\b(\d{1,3}) (?:so|con|cap|bo)\b/);
    if (!match) return null;
    return Number(match[1] || match[2]);
  }

  function readProvince(text, catalog) {
    var hits = [];
    Object.keys(catalog.provinces || {}).forEach(function (lottery) {
      catalog.provinces[lottery].forEach(function (name) {
        var key = fold(name);
        var names = [key].concat(PROVINCE_ALIASES[key] || []);
        names.forEach(function (alias) {
          var at = (' ' + text + ' ').indexOf(' ' + alias + ' ');
          if (at >= 0) hits.push({ lottery: lottery, province: name, length: alias.length });
        });
      });
    });
    hits.sort(function (a, b) { return b.length - a.length; });
    return hits[0] || null;
  }

  function readNumbers(state, max) {
    var out = [];
    var pattern = /(^|[^0-9])(\d{1,2})(?![0-9])/g;
    var match;
    while ((match = pattern.exec(state.rest))) {
      var n = Number(match[2]);
      if (n <= max && out.indexOf(n) < 0) out.push(n);
    }
    return out;
  }

  function has(text, pattern) {
    return pattern.test(text);
  }

  function parse(input, context, catalog, now) {
    context = context || {};
    catalog = catalog || {};
    var raw = ' ' + String(input || '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ') + ' ';
    var text = fold(input);
    var today = todayVn(now || new Date());
    var next = Object.assign({}, context);
    if (!text) return { kind: 'empty', context: context };
    if (has(text, HELP_WORDS)) return { kind: 'help', context: context };

    var state = { rest: ' ' + text + ' ' };
    var game = null;
    GAME_WORDS.forEach(function (pair) { if (!game && pair[1].test(text)) game = pair[0]; });
    if (!game && /\bvietlott\b/.test(text)) game = context.game || 'mega645';
    GAME_WORDS.forEach(function (pair) { while (take(state, pair[1])); });
    take(state, /\bvietlott\b/);

    var province = readProvince(text, catalog);
    var lottery = null;
    REGION_WORDS.forEach(function (pair) { if (!lottery && pair[1].test(text)) lottery = pair[0]; });
    REGION_WORDS.forEach(function (pair) { take(state, pair[1]); });
    if (province) {
      lottery = province.lottery;
      state.rest = (' ' + fold(state.rest) + ' ').replace(' ' + fold(province.province) + ' ', ' ');
      (PROVINCE_ALIASES[fold(province.province)] || []).forEach(function (alias) {
        state.rest = state.rest.replace(' ' + alias + ' ', ' ');
      });
    }

    var drawId = null;
    var idMatch = take(state, /\bky (?:so )?#?(\d{3,6})\b/);
    if (idMatch) drawId = Number(idMatch[1]);
    var range = readRange(state, today);
    var compareMatch = null;
    if (has(text, /\bso sanh\b|\bvoi\b/)) {
      compareMatch = readRange(state, today);
    }
    var day = readDate(state, text, today);
    var k = readK(state);

    var traditionalHint = /\blo\b|\blo to\b|\bloto\b|\bdac biet\b|\bgiai db\b|\bbao cao\b|\bdau duoi\b|\bcap so\b/.test(text) || raw.indexOf(' đề ') >= 0;
    if (game) {
      next.game = game;
      next.scope = 'vietlott';
    } else if (lottery) {
      next.lottery = lottery;
      next.province = province ? province.province : (lottery === context.lottery ? context.province : null);
      next.scope = 'traditional';
    } else if (traditionalHint && context.scope !== 'traditional') {
      next.lottery = context.lottery || 'xsmb';
      next.scope = 'traditional';
    }
    var scope = next.scope || 'traditional';
    var activeLottery = next.lottery || 'xsmb';
    if (next.lottery === 'xsmb') next.province = null;

    var numbers = readNumbers(state, scope === 'vietlott' ? 55 : 99);
    var calls = [];
    var forecast = has(text, LOOKAHEAD_WORDS);

    function windowArg() {
      if (range) {
        next.window = range;
        return range;
      }
      return next.window || undefined;
    }

    function base(extra) {
      var args = { lottery: activeLottery };
      if (next.province) args.province = next.province;
      return Object.assign(args, extra || {});
    }

    var analysis = has(text, /\bthong ke\b|\btan suat\b|\bnhieu nhat\b|\bit nhat\b|\bchu ky\b|\bphan tich\b/);
    var asksResults = has(text, /\bket qua\b|\bkq\b|\bxo so\b|\bquay ngay\b|\bgiai thuong\b|\bbang giai\b|\bve gi\b|\bra gi\b|\bmo thuong\b|\bky (?:gan nhat|moi nhat|vua roi|vua quay)\b/) &&
      !analysis && !range;
    var asksOdds = has(text, /\bxac suat\b|\bco hoi\b|\bti le trung\b|\bty le trung\b|\bkha nang trung\b/);
    var asksReport = has(text, /\bbao cao\b|\btong hop\b|\btong quan\b|\bthong ke hom nay\b|\bhom nay thong ke\b|\bthong ke .* the nao\b/);
    var asksPair = has(text, /\bcap so\b|\bcap\b|\bdi cung\b|\bcung ve\b|\bdong xuat hien\b|\bdi kem\b|\bdi doi\b/) && numbers.length < 2;
    var asksSpecial = has(text, /\bdac biet\b|\bgiai db\b|\bdb\b|\bgdb\b/) || raw.indexOf(' đề ') >= 0;
    var asksHeadTail = has(text, /\bdau duoi\b|\bdau\b|\bduoi\b/) && !has(text, /\bdau tien\b/);
    var asksAbsence = has(text, /\blo gan\b|\bso gan\b|\blau chua\b|\bchua ve\b|\bchua xuat hien\b|\bvang mat\b|\blau roi\b/) ||
      (raw.indexOf(' gan ') >= 0 && !has(text, /\bgan (nhat|day)\b/));
    var asksLeast = has(text, /\bit nhat\b|\bit ve\b|\bve it\b|\bit xuat hien\b|\blanh\b/);
    var asksTable = has(text, /\b00 ?- ?99\b|\b00 den 99\b|\bca 100 so\b|\bbang tan suat\b|\bdu 100 so\b/);
    var asksMost = has(text, /\bnhieu nhat\b|\btop\b|\bhay ve\b|\btan suat\b|\bthuong xuyen\b|\bnong\b|\bve nhieu\b|\bxuat hien nhieu\b|\bthong ke\b/);
    var asksCompare = has(text, /\bso sanh\b/) && range && compareMatch;
    var asksProfile = numbers.length > 0 && !asksHeadTail;

    var vietlottIntent = game || asksOdds || asksResults || drawId || day || range || k || asksMost || asksLeast || analysis;
    if (scope === 'vietlott' && !vietlottIntent) return { kind: 'unknown', context: context };
    if (scope === 'vietlott') {
      var g = next.game || 'mega645';
      if (asksOdds) calls.push(['vietlott_odds', { game: g }]);
      else if (asksResults || drawId || (day && !range)) {
        var resultArgs = { game: g };
        if (drawId) resultArgs.draw_id = drawId;
        else if (day) resultArgs.date = day;
        calls.push(['vietlott_results', resultArgs]);
      } else {
        var lastN = range && range.draws ? range.draws : (next.vietlottDraws || 100);
        if (range && range.draws) next.vietlottDraws = range.draws;
        calls.push(['vietlott_frequency', { game: g, last_n: lastN, k: k || 10 }]);
      }
    } else if (forecast && !asksResults) {
      return { kind: 'forecast', context: next };
    } else if (asksReport && !asksResults) {
      var w = windowArg();
      calls.push(['get_results', base(day && day !== today ? { date: day } : {})]);
      calls.push(['frequency_rank', base({ window: w, k: k || 10 })]);
      calls.push(['absence_rank', base({ k: k || 10 })]);
      if (activeLottery === 'xsmb' || next.province) calls.push(['special_stats', base({ window: w, k: 5 })]);
    } else if (asksResults || (day && !range && !asksProfile && !asksMost && !asksAbsence)) {
      calls.push(['get_results', base(day ? { date: day } : {})]);
    } else if (asksCompare) {
      var first = compareMatch;
      var second = range;
      if ((second.start || '') < (first.start || '') || (second.end && first.end && second.end < first.end)) {
        var swap = first;
        first = second;
        second = swap;
      }
      calls.push(['compare_periods', base({ first: first, second: second, k: k || 10 })]);
      next.window = second;
    } else if (asksPair) {
      calls.push(['pair_cooccurrence', base({ window: windowArg(), k: k || 10 })]);
    } else if (asksSpecial && !asksProfile) {
      calls.push(['special_stats', base({ window: windowArg(), k: k || 10 })]);
    } else if (asksHeadTail) {
      var focus = (state.rest.match(/\b(?:dau|duoi) (\d)\b/) || [])[1];
      var htArgs = base({ window: windowArg() });
      calls.push(['head_tail', htArgs]);
      if (focus !== undefined) next.focusDigit = { side: /\bduoi \d\b/.test(state.rest) ? 'tail' : 'head', digit: Number(focus) };
      else next.focusDigit = null;
    } else if (asksTable) {
      calls.push(['frequency_table', base({ window: windowArg() })]);
    } else if (asksProfile) {
      next.numbers = numbers.slice(0, 10);
      calls.push(['number_profile', base({ numbers: next.numbers, window: windowArg() })]);
    } else if (asksAbsence) {
      calls.push(['absence_rank', base({ k: k || 10 })]);
    } else if (asksLeast) {
      calls.push(['frequency_rank', base({ window: windowArg(), order: 'least', k: k || 10 })]);
    } else if (asksMost) {
      calls.push(['frequency_rank', base({ window: windowArg(), order: 'most', k: k || 10 })]);
    } else if (context.last && (range || lottery || k || province)) {
      var again = JSON.parse(JSON.stringify(context.last));
      var name = again[0];
      var args = again[1];
      if (args.lottery !== undefined) {
        args.lottery = activeLottery;
        if (next.province) args.province = next.province; else delete args.province;
      }
      if (range && 'window' in args) args.window = windowArg();
      else if (range && name === 'absence_rank') {
        name = 'frequency_rank';
        args = base({ window: windowArg(), order: 'most', k: args.k || 10 });
      }
      if (k && 'k' in args) args.k = k;
      calls.push([name, args]);
    } else {
      return { kind: 'unknown', context: context };
    }

    calls.forEach(function (call) {
      if (call[1].window === undefined) delete call[1].window;
    });
    next.last = calls[calls.length - 1];
    return { kind: 'calls', calls: calls, context: next };
  }

  root.ChatParser = { parse: parse, fold: fold, todayVn: todayVn };
})(typeof window !== 'undefined' ? window : globalThis);
