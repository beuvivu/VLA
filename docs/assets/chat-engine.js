(function (root) {
  'use strict';

  var MAX_WINDOW_DRAWS = 5000;
  var MAX_WINDOW_DAYS = 4500;
  var MAX_ITEMS = 100;
  var BINOM_TOLERANCE = 1 + 1e-7;
  var FISHER_TOLERANCE = 1e-7;
  var LOTTERIES = ['xsmb', 'xsmt', 'xsmn'];
  var GAMES = ['mega645', 'power655', 'lotto535'];
  var LANCZOS = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313,
    -176.61502916214059, 12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];

  function AnalyticsError(message) {
    this.name = 'AnalyticsError';
    this.message = message;
  }
  AnalyticsError.prototype = Object.create(Error.prototype);
  AnalyticsError.prototype.constructor = AnalyticsError;

  function fail(message) {
    throw new AnalyticsError(message);
  }

  function lgamma(x) {
    if (x < 0.5) return Math.log(Math.PI / Math.abs(Math.sin(Math.PI * x))) - lgamma(1 - x);
    x -= 1;
    var a = LANCZOS[0];
    var t = x + 7.5;
    for (var i = 1; i < 9; i += 1) a += LANCZOS[i] / (x + i);
    return 0.5 * Math.log(2 * Math.PI) + (x + 0.5) * Math.log(t) - t + Math.log(a);
  }

  function logChoose(n, k) {
    return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1);
  }

  function binomPmf(n, p) {
    var out = new Float64Array(n + 1);
    var lp = Math.log(p);
    var lq = Math.log1p(-p);
    for (var k = 0; k <= n; k += 1) out[k] = Math.exp(logChoose(n, k) + k * lp + (n - k) * lq);
    return out;
  }

  function binomPpf(pmf, q) {
    var total = 0;
    for (var k = 0; k < pmf.length; k += 1) {
      total += pmf[k];
      if (total >= q) return k;
    }
    return pmf.length - 1;
  }

  function binomTwoSided(pmf, k) {
    var limit = pmf[k] * BINOM_TOLERANCE;
    var total = 0;
    for (var i = 0; i < pmf.length; i += 1) if (pmf[i] <= limit) total += pmf[i];
    return Math.min(1, total);
  }

  function fisherTwoSided(a, nA, b, nB) {
    var total = nA + nB;
    var hits = a + b;
    if (hits === 0 || hits === total) return 1;
    var low = Math.max(0, hits - nB);
    var high = Math.min(hits, nA);
    var whole = logChoose(total, hits);
    var logs = [];
    for (var x = low; x <= high; x += 1) logs.push(logChoose(nA, x) + logChoose(nB, hits - x) - whole);
    var limit = logs[a - low] + FISHER_TOLERANCE;
    var sum = 0;
    for (var i = 0; i < logs.length; i += 1) if (logs[i] <= limit) sum += Math.exp(logs[i]);
    return Math.min(1, sum);
  }

  function gammaQ(a, x) {
    if (x <= 0) return 1;
    var gln = lgamma(a);
    if (x < a + 1) {
      var ap = a;
      var del = 1 / a;
      var sum = del;
      for (var n = 0; n < 10000; n += 1) {
        ap += 1;
        del *= x / ap;
        sum += del;
        if (Math.abs(del) < Math.abs(sum) * 1e-16) break;
      }
      return 1 - sum * Math.exp(-x + a * Math.log(x) - gln);
    }
    var tiny = 1e-300;
    var b = x + 1 - a;
    var c = 1 / tiny;
    var d = 1 / b;
    var h = d;
    for (var i = 1; i < 10000; i += 1) {
      var an = -i * (i - a);
      b += 2;
      d = an * d + b;
      if (Math.abs(d) < tiny) d = tiny;
      c = b + an / c;
      if (Math.abs(c) < tiny) c = tiny;
      d = 1 / d;
      var step = d * c;
      h *= step;
      if (Math.abs(step - 1) < 1e-16) break;
    }
    return Math.exp(-x + a * Math.log(x) - gln) * h;
  }

  function chiSquareP(counts) {
    var total = 0;
    for (var i = 0; i < counts.length; i += 1) total += counts[i];
    var expected = total / counts.length;
    var stat = 0;
    for (var j = 0; j < counts.length; j += 1) stat += (counts[j] - expected) * (counts[j] - expected) / expected;
    return gammaQ((counts.length - 1) / 2, stat / 2);
  }

  function hypergeomPmf(k, total, good, drawn) {
    if (k < Math.max(0, drawn - (total - good)) || k > Math.min(good, drawn)) return 0;
    return Math.exp(logChoose(good, k) + logChoose(total - good, drawn - k) - logChoose(total, drawn));
  }

  function holm(values) {
    var order = values.map(function (_, i) { return i; });
    order.sort(function (a, b) { return values[a] - values[b] || a - b; });
    var adjusted = values.map(function () { return 1; });
    var running = 0;
    order.forEach(function (index, rank) {
      running = Math.max(running, Math.min(1, (values.length - rank) * values[index]));
      adjusted[index] = running;
    });
    return adjusted;
  }

  function pairChanceMaximum(n, pairCount, rate) {
    if (n <= 0) return [0, [0, 0]];
    var ceiling = Math.min(n, Math.trunc(n * rate + 12 * Math.sqrt(n * rate * (1 - rate))) + 20);
    var pmf = new Float64Array(ceiling + 1);
    var odds = Math.log(rate / (1 - rate));
    var running = 0;
    pmf[0] = Math.exp(n * Math.log1p(-rate));
    for (var s = 1; s <= ceiling; s += 1) {
      running += Math.log((n - (s - 1)) / s) + odds;
      pmf[s] = Math.exp(n * Math.log1p(-rate) + running);
    }
    var above = new Float64Array(ceiling + 1);
    var tail = 0;
    for (var t = ceiling; t >= 1; t -= 1) {
      tail += pmf[t];
      above[t - 1] = tail;
    }
    var logCdf = new Float64Array(ceiling + 1);
    var mean = 0;
    for (var u = 0; u <= ceiling; u += 1) {
      logCdf[u] = pairCount * Math.log1p(-Math.min(above[u], 1 - 1e-15));
      mean += -Math.expm1(logCdf[u]);
    }
    function search(level) {
      var target = Math.log(level);
      for (var v = 0; v <= ceiling; v += 1) if (logCdf[v] >= target) return v;
      return ceiling + 1;
    }
    return [mean, [search(0.05), search(0.95)]];
  }

  function roundTo(x, digits) {
    if (!isFinite(x)) return x;
    var negative = x < 0;
    var text = Math.abs(x).toFixed(Math.min(100, digits + 40));
    var point = text.indexOf('.');
    var whole = text.slice(0, point);
    var fraction = text.slice(point + 1);
    var keep = fraction.slice(0, digits);
    var rest = fraction.slice(digits);
    var digitsText = whole + keep;
    var up = false;
    if (rest.charAt(0) > '5') up = true;
    else if (rest.charAt(0) === '5') {
      up = /[1-9]/.test(rest.slice(1)) || Number(digitsText.charAt(digitsText.length - 1)) % 2 === 1;
    }
    var number = Number(whole + (digits ? '.' + keep : ''));
    if (up) number = Number((BigInt(digitsText) + 1n).toString()) / Math.pow(10, digits);
    var value = negative ? -number : number;
    return value === 0 ? 0 : value;
  }

  function label(n) {
    return (n < 10 ? '0' : '') + n;
  }

  function isoMinusDays(day, days) {
    var t = Date.UTC(Number(day.slice(0, 4)), Number(day.slice(5, 7)) - 1, Number(day.slice(8, 10)));
    return new Date(t - days * 86400000).toISOString().slice(0, 10);
  }

  function validDate(value) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    var t = new Date(value + 'T00:00:00Z');
    return !isNaN(t) && t.toISOString().slice(0, 10) === value;
  }

  function Window(spec) {
    spec = spec || {};
    this.draws = spec.draws == null ? null : spec.draws;
    this.days = spec.days == null ? null : spec.days;
    this.start = spec.start == null ? null : spec.start;
    this.end = spec.end == null ? null : spec.end;
  }

  Window.prototype.describe = function () {
    var parts = [];
    if (this.draws !== null) parts.push(this.draws + ' kỳ gần nhất');
    if (this.days !== null) parts.push(this.days + ' ngày gần nhất');
    if (this.start !== null) parts.push('từ ' + this.start);
    if (this.end !== null) parts.push('đến ' + this.end);
    return parts.join(', ') || 'toàn bộ lịch sử';
  };

  Window.prototype.isEmpty = function () {
    return this.draws === null && this.days === null && this.start === null && this.end === null;
  };

  Window.prototype.check = function () {
    if (this.draws !== null && !(Number.isInteger(this.draws) && this.draws >= 1 && this.draws <= MAX_WINDOW_DRAWS)) {
      fail('số kỳ phải trong 1..' + MAX_WINDOW_DRAWS);
    }
    if (this.days !== null && !(Number.isInteger(this.days) && this.days >= 1 && this.days <= MAX_WINDOW_DAYS)) {
      fail('số ngày phải trong 1..' + MAX_WINDOW_DAYS);
    }
    [this.start, this.end].forEach(function (value) {
      if (value !== null && !validDate(value)) fail("ngày '" + value + "' không đúng dạng YYYY-MM-DD");
    });
  };

  function checkK(k) {
    if (!Number.isInteger(k) || k < 1 || k > MAX_ITEMS) fail('số dòng trả về phải trong 1..' + MAX_ITEMS);
    return k;
  }

  function checkNumbers(numbers) {
    if (!Array.isArray(numbers) || !numbers.length || numbers.length > 10) fail('hỏi từ 1 đến 10 số');
    var out = [];
    numbers.forEach(function (n) {
      if (!Number.isInteger(n) || n < 0 || n > 99) fail('số ' + n + ' phải trong 00..99');
      if (out.indexOf(n) < 0) out.push(n);
    });
    return out;
  }

  function Engine(traditional, vietlott) {
    this.traditional = traditional || { lotteries: {}, closed: [] };
    this.vietlott = vietlott || null;
    this.cache = {};
    this.pmfCache = {};
  }

  Engine.prototype.lotteryData = function (lottery) {
    if (LOTTERIES.indexOf(lottery) < 0) fail("loại xổ số '" + lottery + "' không có; chọn một trong xsmb, xsmt, xsmn");
    var data = this.traditional.lotteries[lottery];
    if (!data) fail('chưa tải dữ liệu ' + lottery);
    return data;
  };

  Engine.prototype.provinces = function (lottery) {
    var data = this.traditional.lotteries[lottery];
    return data ? data.provinces.filter(function (name) { return name; }) : [];
  };

  Engine.prototype.checkLottery = function (lottery, province) {
    var data = this.lotteryData(lottery);
    if (province) {
      if (lottery === 'xsmb') fail('XSMB quay một kỳ chung cho cả miền, không chọn đài');
      if (data.provinces.indexOf(province) < 0) fail("đài '" + province + "' không có trong sổ " + lottery);
    }
    return province || '';
  };

  Engine.prototype.series = function (lottery, province) {
    province = this.checkLottery(lottery, province);
    var key = lottery + '|' + province;
    if (this.cache[key]) return this.cache[key];
    var data = this.lotteryData(lottery);
    var code = data.provinces.indexOf(province);
    var rows = [];
    for (var i = 0; i < data.dates.length; i += 1) if (!province || data.province_of[i] === code) rows.push(i);
    if (!rows.length) fail(('chưa có kỳ nào của ' + lottery + ' ' + province).trim());
    var width = data.layout.length;
    var offsets = [];
    var at = 0;
    data.layout.forEach(function (cell) { at += cell[2]; offsets.push(at); });
    var n = rows.length;
    var tails = new Int32Array(n * width);
    var nhay = new Int32Array(n * 100);
    var present = new Uint8Array(n * 100);
    var special = new Int32Array(n);
    var dates = new Array(n);
    var specialSlot = -1;
    data.layout.forEach(function (cell, slot) { if (cell[0] === 'DB') specialSlot = slot; });
    rows.forEach(function (row, r) {
      var text = data.digits[row];
      dates[r] = data.dates[row];
      for (var s = 0; s < width; s += 1) {
        var end = offsets[s];
        var tail = (text.charCodeAt(end - 2) - 48) * 10 + (text.charCodeAt(end - 1) - 48);
        tails[r * width + s] = tail;
        nhay[r * 100 + tail] += 1;
        present[r * 100 + tail] = 1;
      }
      special[r] = specialSlot >= 0 ? tails[r * width + specialSlot] : -1;
    });
    var series = {
      lottery: lottery, province: province, rows: rows, dates: dates, n: n, width: width, tails: tails,
      nhay: nhay, present: present, special: special,
      categories: data.layout.map(function (cell) { return cell[0] + '.' + cell[1]; }),
    };
    this.cache[key] = series;
    return series;
  };

  Engine.prototype.rates = function (lottery) {
    return this.lotteryData(lottery).rates;
  };

  Engine.prototype.mask = function (series, window) {
    window.check();
    var end = window.end !== null ? window.end : series.dates[series.n - 1];
    var first = window.days !== null ? isoMinusDays(end, window.days - 1) : null;
    var chosen = [];
    for (var i = 0; i < series.n; i += 1) {
      var d = series.dates[i];
      if (d > end) continue;
      if (window.start !== null && d < window.start) continue;
      if (first !== null && d < first) continue;
      chosen.push(i);
    }
    if (window.draws !== null) chosen = chosen.slice(Math.max(0, chosen.length - window.draws));
    if (!chosen.length) fail('không có kỳ nào trong khoảng ' + window.describe());
    return chosen;
  };

  Engine.prototype.meta = function (series, chosen, window) {
    return {
      lottery: series.lottery,
      province: series.province || null,
      window: window.describe(),
      draws: chosen.length,
      unit: series.lottery === 'xsmb' || series.province ? 'kỳ' : 'kỳ đài',
      first_date: series.dates[chosen[0]],
      last_date: series.dates[chosen[chosen.length - 1]],
      data_last_date: series.dates[series.n - 1],
    };
  };

  Engine.prototype.pmf = function (n, rate) {
    var key = n + '|' + rate;
    if (!this.pmfCache[key]) this.pmfCache[key] = binomPmf(n, rate);
    return this.pmfCache[key];
  };

  Engine.prototype.frequencyRows = function (series, chosen) {
    var n = chosen.length;
    var rate = this.rates(series.lottery).loto;
    var hits = new Array(100).fill(0);
    var nhay = new Array(100).fill(0);
    chosen.forEach(function (i) {
      for (var k = 0; k < 100; k += 1) {
        hits[k] += series.present[i * 100 + k];
        nhay[k] += series.nhay[i * 100 + k];
      }
    });
    var pmf = this.pmf(n, rate);
    var low = binomPpf(pmf, 0.025);
    var high = binomPpf(pmf, 0.975);
    var p = hits.map(function (h) { return binomTwoSided(pmf, h); });
    var adjusted = holm(p);
    return hits.map(function (h, k) {
      return {
        number: label(k), draws_hit: h, nhay: nhay[k], rate: roundTo(h / n, 4),
        expected_draws_hit: roundTo(n * rate, 2), fair_range_95: [low, high],
        p_value: roundTo(p[k], 6), p_holm: roundTo(adjusted[k], 6),
      };
    });
  };

  Engine.prototype.frequencyTable = function (lottery, window, province) {
    var series = this.series(lottery, province);
    var chosen = this.mask(series, window);
    var rows = this.frequencyRows(series, chosen);
    return {
      meta: this.meta(series, chosen, window), baseline_rate: roundTo(this.rates(lottery).loto, 6), rows: rows,
      significant_after_holm: rows.filter(function (r) { return r.p_holm < 0.05; }).map(function (r) { return r.number; }),
    };
  };

  Engine.prototype.frequencyRank = function (lottery, window, k, order, province) {
    if (order !== 'most' && order !== 'least') fail("order phải là 'most' hoặc 'least'");
    k = checkK(k);
    var table = this.frequencyTable(lottery, window, province);
    var sign = order === 'most' ? -1 : 1;
    var ranked = table.rows.slice().sort(function (a, b) {
      return sign * (a.draws_hit - b.draws_hit) || sign * (a.nhay - b.nhay) || (a.number < b.number ? -1 : 1);
    });
    return {
      meta: table.meta, baseline_rate: table.baseline_rate, significant_after_holm: table.significant_after_holm,
      order: order, items: ranked.slice(0, k),
    };
  };

  Engine.prototype.gapRows = function (series) {
    var n = series.n;
    var rate = this.rates(series.lottery).loto;
    var out = [];
    for (var k = 0; k < 100; k += 1) {
      var where = [];
      for (var i = 0; i < n; i += 1) if (series.present[i * 100 + k]) where.push(i);
      if (!where.length) {
        out.push({ number: label(k), current_gap: n, last_date: null, max_gap: n, mean_gap: null, median_gap: null,
          appearances: 0 });
        continue;
      }
      var gaps = [];
      for (var j = 1; j < where.length; j += 1) gaps.push(where[j] - where[j - 1]);
      var current = n - 1 - where[where.length - 1];
      var between = gaps.length ? Math.max.apply(null, gaps) - 1 : 0;
      var longest = Math.max(between, where[0], current);
      var chance = Math.pow(1 - rate, current);
      var sorted = gaps.slice().sort(function (a, b) { return a - b; });
      var median = null;
      if (sorted.length) {
        var mid = sorted.length >> 1;
        median = sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
      }
      var mean = gaps.length ? gaps.reduce(function (a, b) { return a + b; }, 0) / gaps.length : null;
      out.push({
        number: label(k), current_gap: current, last_date: series.dates[where[where.length - 1]], max_gap: longest,
        mean_cycle: mean === null ? null : roundTo(mean, 2), median_cycle: median === null ? null : roundTo(median, 2),
        min_cycle: sorted.length ? sorted[0] : null, appearances: where.length,
        fair_chance_of_this_gap: roundTo(chance, 6),
        fair_chance_any_of_100: roundTo(1 - Math.pow(1 - chance, 100), 6),
      });
    }
    return out;
  };

  Engine.prototype.absenceRank = function (lottery, k, province) {
    k = checkK(k);
    var series = this.series(lottery, province);
    var all = [];
    for (var i = 0; i < series.n; i += 1) all.push(i);
    var rows = this.gapRows(series).sort(function (a, b) {
      return b.current_gap - a.current_gap || (a.number < b.number ? -1 : 1);
    });
    return {
      meta: this.meta(series, all, new Window()), gap_unit: 'kỳ',
      expected_cycle: roundTo(1 / this.rates(lottery).loto, 2), items: rows.slice(0, k),
    };
  };

  Engine.prototype.numberProfile = function (lottery, numbers, window, province) {
    var wanted = checkNumbers(numbers);
    var series = this.series(lottery, province);
    var chosen = this.mask(series, window);
    var table = this.frequencyRows(series, chosen);
    var gaps = this.gapRows(series);
    var items = wanted.map(function (n) {
      var seen = chosen.filter(function (i) { return series.present[i * 100 + n]; });
      var positions = {};
      seen.forEach(function (i) {
        for (var s = 0; s < series.width; s += 1) {
          if (series.tails[i * series.width + s] === n) {
            var name = series.categories[s].split('.')[0];
            positions[name] = (positions[name] || 0) + 1;
          }
        }
      });
      var byPrize = {};
      Object.keys(positions).sort().forEach(function (name) { byPrize[name] = positions[name]; });
      var item = Object.assign({}, table[n]);
      Object.keys(gaps[n]).forEach(function (key) { if (key !== 'number') item[key] = gaps[n][key]; });
      item.recent_dates = seen.slice(-5).reverse().map(function (i) { return series.dates[i]; });
      item.by_prize = byPrize;
      return item;
    });
    var out = { meta: this.meta(series, chosen, window), baseline_rate: roundTo(this.rates(lottery).loto, 6), items: items };
    if (wanted.length === 2) {
      var both = 0;
      chosen.forEach(function (i) {
        if (series.present[i * 100 + wanted[0]] && series.present[i * 100 + wanted[1]]) both += 1;
      });
      out.together = { draws_both: both, expected_draws_both: roundTo(chosen.length * this.rates(lottery).pair, 2) };
    }
    return out;
  };

  Engine.prototype.headTail = function (lottery, window, province) {
    var series = this.series(lottery, province);
    var chosen = this.mask(series, window);
    var heads = new Array(10).fill(0);
    var ends = new Array(10).fill(0);
    chosen.forEach(function (i) {
      for (var s = 0; s < series.width; s += 1) {
        var t = series.tails[i * series.width + s];
        heads[Math.floor(t / 10)] += 1;
        ends[t % 10] += 1;
      }
    });
    var total = chosen.length * series.width;
    var out = { meta: this.meta(series, chosen, window), loto_count: total };
    [['head', heads], ['tail', ends]].forEach(function (pair) {
      var counts = {};
      pair[1].forEach(function (c, d) { counts[String(d)] = c; });
      out[pair[0]] = { counts: counts, expected_each: roundTo(total / 10, 2), chi_square_p_approx: roundTo(chiSquareP(pair[1]), 6) };
    });
    return out;
  };

  Engine.prototype.pairCooccurrence = function (lottery, window, k, province) {
    k = checkK(k);
    var series = this.series(lottery, province);
    var chosen = this.mask(series, window);
    var together = new Int32Array(10000);
    chosen.forEach(function (i) {
      var here = [];
      for (var x = 0; x < 100; x += 1) if (series.present[i * 100 + x]) here.push(x);
      for (var a = 0; a < here.length; a += 1) {
        for (var b = a + 1; b < here.length; b += 1) together[here[a] * 100 + here[b]] += 1;
      }
    });
    var pairs = [];
    for (var a = 0; a < 100; a += 1) for (var b = a + 1; b < 100; b += 1) pairs.push([a, b, together[a * 100 + b]]);
    pairs.sort(function (p, q) { return q[2] - p[2] || p[0] - q[0] || p[1] - q[1]; });
    var n = chosen.length;
    var rate = this.rates(lottery).pair;
    var luckiest = pairChanceMaximum(n, 4950, rate);
    return {
      meta: this.meta(series, chosen, window), expected_draws_both: roundTo(n * rate, 2),
      fair_luckiest_pair_mean: roundTo(luckiest[0], 2), fair_luckiest_pair_90: luckiest[1],
      items: pairs.slice(0, k).map(function (p) { return { pair: [label(p[0]), label(p[1])], draws_both: p[2] }; }),
    };
  };

  Engine.prototype.specialStats = function (lottery, window, k, province) {
    k = checkK(k);
    var series = this.series(lottery, province);
    if (lottery !== 'xsmb' && !province) fail('Đặc Biệt miền Trung/Nam phải chọn một đài');
    var chosen = this.mask(series, window);
    var counts = new Array(100).fill(0);
    var heads = new Array(10).fill(0);
    var ends = new Array(10).fill(0);
    chosen.forEach(function (i) {
      var v = series.special[i];
      counts[v] += 1;
      heads[Math.floor(v / 10)] += 1;
      ends[v % 10] += 1;
    });
    var numbers = [];
    for (var x = 0; x < 100; x += 1) numbers.push(x);
    var top = numbers.slice().sort(function (a, b) { return counts[b] - counts[a] || a - b; }).slice(0, k);
    var last = {};
    for (var i = 0; i < series.n; i += 1) last[series.special[i]] = i;
    var gaps = numbers.map(function (v) { return [series.n - 1 - (v in last ? last[v] : -1), v]; });
    gaps.sort(function (p, q) { return q[0] - p[0] || q[1] - p[1]; });
    var recent = chosen.slice(-k).reverse().map(function (r) {
      return { date: series.dates[r], special_tail: label(series.special[r]) };
    });
    function digits(list) {
      var out = {};
      list.forEach(function (c, d) { out[String(d)] = c; });
      return out;
    }
    return {
      meta: this.meta(series, chosen, window), baseline_rate: this.rates(lottery).special,
      expected_each: roundTo(chosen.length / 100, 3),
      top: top.map(function (v) { return { number: label(v), count: counts[v] }; }),
      head_counts: digits(heads), tail_counts: digits(ends),
      longest_absent: gaps.slice(0, k).map(function (g) { return { number: label(g[1]), current_gap: g[0] }; }),
      recent: recent,
    };
  };

  Engine.prototype.comparePeriods = function (lottery, first, second, k, province) {
    k = checkK(k);
    var series = this.series(lottery, province);
    var a = this.mask(series, first);
    var b = this.mask(series, second);
    var inA = {};
    a.forEach(function (i) { inA[i] = true; });
    if (b.some(function (i) { return inA[i]; })) fail('hai giai đoạn chồng lên nhau; chọn hai khoảng rời nhau');
    function hitsOf(list) {
      var hits = new Array(100).fill(0);
      list.forEach(function (i) { for (var x = 0; x < 100; x += 1) hits[x] += series.present[i * 100 + x]; });
      return hits;
    }
    var hitA = hitsOf(a);
    var hitB = hitsOf(b);
    var nA = a.length;
    var nB = b.length;
    var p = hitA.map(function (h, x) { return fisherTwoSided(h, nA, hitB[x], nB); });
    var adjusted = holm(p);
    var change = hitA.map(function (h, x) { return hitB[x] / nB - h / nA; });
    var order = [];
    for (var x = 0; x < 100; x += 1) order.push(x);
    order.sort(function (u, v) { return Math.abs(change[v]) - Math.abs(change[u]) || u - v; });
    return {
      first: this.meta(series, a, first), second: this.meta(series, b, second),
      items: order.slice(0, k).map(function (v) {
        return {
          number: label(v), rate_first: roundTo(hitA[v] / nA, 4), rate_second: roundTo(hitB[v] / nB, 4),
          change: roundTo(change[v], 4), p_value: roundTo(p[v], 6), p_holm: roundTo(adjusted[v], 6),
        };
      }),
      significant_after_holm: order.slice().sort(function (u, v) { return u - v; })
        .filter(function (v) { return adjusted[v] < 0.05; }).map(label),
    };
  };

  Engine.prototype.lastDate = function (lottery) {
    var dates = this.lotteryData(lottery).dates;
    return dates[dates.length - 1];
  };

  Engine.prototype.results = function (lottery, day, province) {
    if (GAMES.indexOf(lottery) >= 0) return this.vietlottResults(lottery, day, null);
    province = this.checkLottery(lottery, province);
    var data = this.lotteryData(lottery);
    if (day == null) day = this.lastDate(lottery);
    new Window({ start: day }).check();
    var code = data.provinces.indexOf(province);
    var rows = [];
    for (var i = 0; i < data.dates.length; i += 1) {
      if (data.dates[i] === day && (!province || data.province_of[i] === code)) rows.push(i);
    }
    if (!rows.length) {
      if (lottery === 'xsmb' && this.traditional.closed.indexOf(day) >= 0) {
        fail('ngày ' + day + ' XSMB nghỉ quay (Tết), không có kết quả');
      }
      fail('không có kỳ ' + lottery + ' ngày ' + day + ' trong sổ');
    }
    rows.sort(function (x, y) {
      var px = data.provinces[data.province_of[x]];
      var py = data.provinces[data.province_of[y]];
      return px < py ? -1 : px > py ? 1 : 0;
    });
    var boards = rows.map(function (row) {
      var text = data.digits[row];
      var prizes = {};
      var loto = [];
      var at = 0;
      data.layout.forEach(function (cell) {
        var number = text.slice(at, at + cell[2]);
        at += cell[2];
        (prizes[cell[0]] = prizes[cell[0]] || []).push(number);
        loto.push(number.slice(-2));
      });
      loto.sort();
      var name = data.provinces[data.province_of[row]];
      var station = lottery === 'xsmb' ? data.stations[data.station_of[row]] : name;
      return { province: name || null, station: station || null, prizes: prizes, loto: loto };
    });
    return { lottery: lottery, date: day, boards: boards };
  };

  Engine.prototype.game = function (game) {
    if (GAMES.indexOf(game) < 0) fail("sản phẩm '" + game + "' không có; chọn một trong mega645, power655, lotto535");
    if (!this.vietlott) fail('chưa tải dữ liệu Vietlott');
    var data = this.vietlott.games[game];
    if (!data || !data.draws.length) fail('chưa có kỳ nào của ' + game);
    return data;
  };

  Engine.prototype.vietlottResults = function (game, day, drawId) {
    var data = this.game(game);
    var draws = data.draws;
    var chosen;
    if (drawId != null) chosen = draws.filter(function (d) { return d[0] === drawId; });
    else if (day != null) chosen = draws.filter(function (d) { return d[1] === day; });
    else chosen = draws.slice(-1);
    if (!chosen.length) fail('không có kỳ ' + game + ' như đã hỏi trong sổ');
    return {
      game: game,
      draws: chosen.map(function (d) {
        var prizes = {};
        Object.keys(d[4]).sort().forEach(function (tier) {
          prizes[tier] = { winners: d[4][tier][0], value: d[4][tier][1] };
        });
        return { draw_id: d[0], date: d[1], numbers: d[2].slice(), bonus: d[3] ? d[3] : null, prizes: prizes };
      }),
    };
  };

  Engine.prototype.vietlottFrequency = function (game, lastN, k) {
    k = checkK(k);
    var data = this.game(game);
    var draws = data.draws;
    if (lastN != null && lastN < 1) fail('số kỳ phải từ 1 trở lên');
    var note = null;
    if (lastN != null && lastN > draws.length) {
      note = 'sổ chỉ có ' + draws.length + ' kỳ; dùng cả ' + draws.length + ' kỳ';
      lastN = draws.length;
    }
    var chosen = lastN ? draws.slice(-lastN) : draws.slice();
    var pool = data.pool;
    var width = data.pick;
    var n = chosen.length;
    var counts = new Array(pool).fill(0);
    var odd = new Array(width + 1).fill(0);
    var low = new Array(width + 1).fill(0);
    var sums = [];
    chosen.forEach(function (d) {
      var sum = 0;
      var odds = 0;
      var lows = 0;
      d[2].forEach(function (x) {
        counts[x - 1] += 1;
        sum += x;
        if (x % 2 === 1) odds += 1;
        if (x <= Math.floor(pool / 2)) lows += 1;
      });
      sums.push(sum);
      odd[odds] += 1;
      low[lows] += 1;
    });
    var numbers = [];
    for (var x = 0; x < pool; x += 1) numbers.push(x);
    var most = numbers.slice().sort(function (a, b) { return counts[b] - counts[a] || a - b; }).slice(0, k);
    var least = numbers.slice().sort(function (a, b) { return counts[a] - counts[b] || a - b; }).slice(0, k);
    var combos = {};
    draws.forEach(function (d) { var key = d[2].join(','); combos[key] = (combos[key] || 0) + 1; });
    var repeated = Object.keys(combos).filter(function (key) { return combos[key] > 1; }).length;
    var oddPool = Math.floor((pool + 1) / 2);
    var lowPool = Math.floor(pool / 2);
    function table(observed, good) {
      var seen = {};
      var theory = {};
      for (var j = 0; j <= width; j += 1) {
        seen[String(j)] = observed[j];
        theory[String(j)] = roundTo(hypergeomPmf(j, pool, good, width) * n, 2);
      }
      return { observed: seen, theory: theory };
    }
    var mean = sums.reduce(function (a, b) { return a + b; }, 0) / n;
    var lowTable = table(low, lowPool);
    var out = {
      game: game, draws: n,
      first: { draw_id: chosen[0][0], date: chosen[0][1] },
      last: { draw_id: draws[draws.length - 1][0], date: draws[draws.length - 1][1] },
      expected_each: roundTo(n * width / pool, 2),
      most: most.map(function (v) { return { number: v + 1, count: counts[v] }; }),
      least: least.map(function (v) { return { number: v + 1, count: counts[v] }; }),
      uniformity_chi_square_p: roundTo(chiSquareP(counts), 6),
      sum: { mean: roundTo(mean, 2), theory_mean: roundTo(width * (pool + 1) / 2, 2),
        min: Math.min.apply(null, sums), max: Math.max.apply(null, sums) },
      odd_count: table(odd, oddPool),
      low_count: { low_is: '1..' + lowPool, observed: lowTable.observed, theory: lowTable.theory },
      repeated_combinations_all_history: repeated,
      note: note,
    };
    if (data.bonus_pool) {
      var bonus = new Array(data.bonus_pool).fill(0);
      chosen.forEach(function (d) { if (d[3]) bonus[d[3] - 1] += 1; });
      var all = [];
      for (var y = 0; y < data.bonus_pool; y += 1) all.push(y);
      out.bonus = {
        expected_each: roundTo(n / data.bonus_pool, 2),
        most: all.sort(function (a, b) { return bonus[b] - bonus[a] || a - b; }).slice(0, k)
          .map(function (v) { return { number: v + 1, count: bonus[v] }; }),
      };
    }
    return out;
  };

  Engine.prototype.vietlottOdds = function (game) {
    return this.game(game).odds;
  };

  function windowOf(spec, defaults) {
    var window = new Window(spec || {});
    if (window.isEmpty()) {
      var fallback = new Window({ draws: 30 });
      defaults.push('khoảng thời gian: ' + fallback.describe() + ' (mặc định)');
      return fallback;
    }
    return window;
  }

  var TOOLS = {
    get_results: function (e, a, d) {
      if (a.date == null) d.push('ngày: kỳ mới nhất trong sổ (mặc định)');
      return e.results(a.lottery || 'xsmb', a.date, a.province);
    },
    frequency_rank: function (e, a, d) {
      return e.frequencyRank(a.lottery || 'xsmb', windowOf(a.window, d), a.k || 10, a.order || 'most', a.province);
    },
    frequency_table: function (e, a, d) {
      return e.frequencyTable(a.lottery || 'xsmb', windowOf(a.window, d), a.province);
    },
    absence_rank: function (e, a) {
      return e.absenceRank(a.lottery || 'xsmb', a.k || 10, a.province);
    },
    number_profile: function (e, a, d) {
      return e.numberProfile(a.lottery || 'xsmb', a.numbers, windowOf(a.window, d), a.province);
    },
    head_tail: function (e, a, d) {
      return e.headTail(a.lottery || 'xsmb', windowOf(a.window, d), a.province);
    },
    pair_cooccurrence: function (e, a, d) {
      return e.pairCooccurrence(a.lottery || 'xsmb', windowOf(a.window, d), a.k || 10, a.province);
    },
    special_stats: function (e, a, d) {
      return e.specialStats(a.lottery || 'xsmb', windowOf(a.window, d), a.k || 10, a.province);
    },
    compare_periods: function (e, a) {
      var first = new Window(a.first || {});
      var second = new Window(a.second || {});
      if (first.isEmpty() || second.isEmpty()) fail('so sánh cần hai khoảng thời gian rõ ràng');
      return e.comparePeriods(a.lottery || 'xsmb', first, second, a.k || 10, a.province);
    },
    vietlott_results: function (e, a, d) {
      if (a.date == null && a.draw_id == null) d.push('kỳ: mới nhất trong sổ (mặc định)');
      return e.vietlottResults(a.game || 'mega645', a.date, a.draw_id);
    },
    vietlott_frequency: function (e, a) {
      return e.vietlottFrequency(a.game || 'mega645', a.last_n == null ? 100 : a.last_n, a.k || 10);
    },
    vietlott_odds: function (e, a) {
      return e.vietlottOdds(a.game || 'mega645');
    },
  };

  Engine.prototype.dispatch = function (name, args) {
    var tool = TOOLS[name];
    if (!tool) return { ok: false, tool: name, error: "không có công cụ '" + name + "'" };
    var defaults = [];
    try {
      return { ok: true, tool: name, arguments: args || {}, defaults: defaults, result: tool(this, args || {}, defaults) };
    } catch (error) {
      if (error instanceof AnalyticsError) return { ok: false, tool: name, error: error.message };
      if (root.console) root.console.error(error);
      return { ok: false, tool: name, error: 'lỗi nội bộ khi tính' };
    }
  };

  root.ChatEngine = {
    Engine: Engine, Window: Window, AnalyticsError: AnalyticsError, TOOLS: Object.keys(TOOLS),
    roundTo: roundTo, holm: holm, chiSquareP: chiSquareP, fisherTwoSided: fisherTwoSided,
    pairChanceMaximum: pairChanceMaximum, binomPmf: binomPmf, binomTwoSided: binomTwoSided, binomPpf: binomPpf,
  };
})(typeof window !== 'undefined' ? window : globalThis);
