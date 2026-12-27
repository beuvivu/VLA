(function (root) {
  'use strict';

  var doc = root.document;
  var TRADITIONAL_URL = 'assets/chat-traditional.json';
  var VIETLOTT_URL = 'assets/chat-vietlott.json';
  var PRIZE_NAMES = { DB: 'Đặc Biệt', G1: 'Giải nhất', G2: 'Giải nhì', G3: 'Giải ba', G4: 'Giải tư', G5: 'Giải năm',
    G6: 'Giải sáu', G7: 'Giải bảy', G8: 'Giải tám' };
  var TIER_NAMES = { jackpot1: 'Jackpot 1', jackpot2: 'Jackpot 2', first: 'Giải nhất', second: 'Giải nhì',
    third: 'Giải ba', fourth: 'Giải tư', fifth: 'Giải năm', consolation: 'Giải khuyến khích' };
  var LOTTERY_NAMES = { xsmb: 'XSMB', xsmt: 'XSMT', xsmn: 'XSMN' };
  var GAME_NAMES = { mega645: 'Mega 6/45', power655: 'Power 6/55', lotto535: 'Lotto 5/35' };
  var EXAMPLES = [
    'Kết quả XSMB hôm nay',
    'Top 10 số về nhiều nhất 30 ngày',
    'Lô gan miền Bắc',
    'Số 27 về bao nhiêu lần trong 6 tháng?',
    'So sánh 27 và 72',
    'Cặp số hay về cùng nhau 90 ngày',
    'Đặc Biệt 100 kỳ gần nhất',
    'Mega 6/45 100 kỳ gần nhất',
    'Xác suất trúng Power 6/55',
    'Báo cáo hôm nay',
  ];

  function mk(tag, attrs, kids) {
    var node = doc.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      var value = attrs[key];
      if (value === null || value === undefined || value === false || value === '') return;
      node.setAttribute(key, value === true ? '' : String(value));
    });
    (kids || []).forEach(function (kid) {
      if (kid === null || kid === undefined || kid === false) return;
      node.appendChild(typeof kid === 'string' || typeof kid === 'number' ? doc.createTextNode(String(kid)) : kid);
    });
    return node;
  }

  function dmy(day) {
    return day ? day.slice(8, 10) + '/' + day.slice(5, 7) + '/' + day.slice(0, 4) : '—';
  }

  function num(value, digits) {
    if (value === null || value === undefined) return '—';
    var text = Number(value).toFixed(digits || 0);
    var parts = text.split('.');
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0');
    return parts.join(',');
  }

  function pct(value, digits) {
    return num(value * 100, digits === undefined ? 1 : digits) + '%';
  }

  function pctSig(value) {
    var v = value * 100;
    if (!(v > 0)) return '0%';
    return num(v, Math.min(12, Math.max(0, 2 - Math.floor(Math.log10(v))))) + '%';
  }

  function pValue(value) {
    if (value === null || value === undefined) return '—';
    if (value < 0.001) return '< 0,001';
    return num(value, 3);
  }

  function two(n) {
    return (n < 10 ? '0' : '') + n;
  }

  function money(value) {
    return value === null || value === undefined ? '—' : num(value, 0) + ' đ';
  }

  function scopeName(meta) {
    return (LOTTERY_NAMES[meta.lottery] || meta.lottery) + (meta.province ? ' · ' + meta.province : '');
  }

  function metaLine(meta) {
    return scopeName(meta) + ' · ' + meta.window + ' · ' + num(meta.draws) + ' ' + meta.unit + ' (' +
      dmy(meta.first_date) + ' → ' + dmy(meta.last_date) + ')';
  }

  function table(head, rows, caption) {
    var data = { head: head, rows: rows };
    var node = mk('div', { class: 'app-chat-table-wrap' }, [
      mk('table', { class: 'app-chat-table' }, [
        caption ? mk('caption', {}, [caption]) : null,
        mk('thead', {}, [mk('tr', {}, head.map(function (h) { return mk('th', { scope: 'col' }, [h]); }))]),
        mk('tbody', {}, rows.map(function (row) {
          return mk('tr', {}, row.map(function (cell, i) { return mk(i ? 'td' : 'th', i ? {} : { scope: 'row' }, [cell]); }));
        })),
      ]),
    ]);
    node.chatTable = data;
    return node;
  }

  function csvOf(tables) {
    var lines = [];
    tables.forEach(function (t, index) {
      if (index) lines.push('');
      [t.head].concat(t.rows).forEach(function (row) {
        lines.push(row.map(function (cell) {
          var text = String(cell);
          return /[",\n;]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
        }).join(','));
      });
    });
    return '\ufeff' + lines.join('\n') + '\n';
  }

  function p(text, cls) {
    return mk('p', { class: cls || '' }, [text]);
  }

  function verdictFrequency(list) {
    if (!list.length) {
      return 'Không số nào lệch khỏi mức chọn bừa sau hiệu chỉnh Holm cho 100 phép kiểm. Thứ hạng chỉ mô tả các kỳ đã quay, không phải xác suất kỳ tới.';
    }
    return 'Lệch khỏi mức chọn bừa sau hiệu chỉnh Holm: ' + list.join(', ') + '. Một độ lệch của quá khứ vẫn không phải xác suất kỳ tới.';
  }

  var RENDER = {
    get_results: function (r) {
      return r.boards.map(function (board) {
        var title = (LOTTERY_NAMES[r.lottery] || r.lottery) + ' ngày ' + dmy(r.date) +
          (board.station ? ' · ' + (r.lottery === 'xsmb' ? 'Đài phát hành: ' : '') + board.station : '');
        var rows = Object.keys(board.prizes).map(function (cat) {
          return [PRIZE_NAMES[cat] || cat, board.prizes[cat].join('  ')];
        });
        return [p(title, 'app-chat-title'), table(['Giải', 'Số'], rows), p('Lô tô: ' + board.loto.join(' '), 'app-chat-note')];
      }).reduce(function (a, b) { return a.concat(b); }, []);
    },
    frequency_rank: function (r) {
      var first = r.items[0];
      return [
        p((r.order === 'most' ? 'Số về nhiều nhất' : 'Số về ít nhất') + ' · ' + metaLine(r.meta), 'app-chat-title'),
        p('Khi quay công bằng, mỗi số có về ở ' + pct(r.baseline_rate) + ' số kỳ: kỳ vọng ' +
          num(first.expected_draws_hit, 2).replace(/,00$/, '') + ' kỳ, 95% nằm trong ' + first.fair_range_95[0] + '–' +
          first.fair_range_95[1] + ' kỳ.', 'app-chat-note'),
        table(['Số', 'Số kỳ có về', 'Nháy', 'Tỉ lệ kỳ', 'p (Holm)'], r.items.map(function (it) {
          return [it.number, num(it.draws_hit), num(it.nhay), pct(it.rate), pValue(it.p_holm)];
        })),
        p(verdictFrequency(r.significant_after_holm), 'app-chat-verdict'),
      ];
    },
    frequency_table: function (r) {
      var first = r.rows[0];
      return [
        p('Tần suất đủ 100 số · ' + metaLine(r.meta), 'app-chat-title'),
        p('Kỳ vọng mỗi số ' + num(first.expected_draws_hit, 2) + ' kỳ có về; 95% nằm trong ' + first.fair_range_95[0] + '–' +
          first.fair_range_95[1] + ' kỳ.', 'app-chat-note'),
        table(['Số', 'Số kỳ có về', 'Nháy', 'Tỉ lệ kỳ', 'p (Holm)'], r.rows.map(function (it) {
          return [it.number, num(it.draws_hit), num(it.nhay), pct(it.rate), pValue(it.p_holm)];
        })),
        p(verdictFrequency(r.significant_after_holm), 'app-chat-verdict'),
      ];
    },
    absence_rank: function (r) {
      var top = r.items[0];
      return [
        p('Số lâu chưa về (lô gan) · ' + scopeName(r.meta) + ' · toàn sổ ' + num(r.meta.draws) + ' ' + r.meta.unit +
          ', đến ' + dmy(r.meta.last_date), 'app-chat-title'),
        table(['Số', 'Gan hiện tại', 'Gan dài nhất', 'Chu kỳ TB', 'Lần về cuối'], r.items.map(function (it) {
          return [it.number, num(it.current_gap) + ' kỳ', num(it.max_gap) + ' kỳ',
            it.mean_cycle === null || it.mean_cycle === undefined ? '—' : num(it.mean_cycle, 2), dmy(it.last_date)];
        })),
        p('Gan đếm theo kỳ quay. Chu kỳ kỳ vọng của một số là ' + num(r.expected_cycle, 2) + ' kỳ. Khi quay công bằng, một số cụ thể gan ' +
          num(top.current_gap) + ' kỳ có xác suất ' + pct(top.fair_chance_of_this_gap, 2) + ', nhưng trong 100 số có ít nhất một số gan như thế với xác suất ' +
          pct(top.fair_chance_any_of_100, 1) + '. Số gan không vì thế mà dễ về hơn ở kỳ tới.', 'app-chat-verdict'),
      ];
    },
    number_profile: function (r) {
      var out = [p('Hồ sơ số · ' + metaLine(r.meta), 'app-chat-title')];
      r.items.forEach(function (it) {
        var prizes = Object.keys(it.by_prize).map(function (k) { return (PRIZE_NAMES[k] || k) + ' ×' + it.by_prize[k]; });
        out.push(mk('div', { class: 'app-chat-card' }, [
          mk('p', { class: 'app-chat-number' }, ['Số ' + it.number]),
          p('Về ' + num(it.draws_hit) + '/' + num(r.meta.draws) + ' kỳ (' + pct(it.rate) + '), ' + num(it.nhay) + ' nháy. Kỳ vọng ' +
            num(it.expected_draws_hit, 2) + ' kỳ, 95% trong ' + it.fair_range_95[0] + '–' + it.fair_range_95[1] + '; p sau Holm ' + pValue(it.p_holm) + '.'),
          p('Trên toàn sổ: gan hiện tại ' + num(it.current_gap) + ' kỳ (về lần cuối ' + dmy(it.last_date) + '), gan dài nhất ' +
            num(it.max_gap) + ' kỳ; chu kỳ trung bình ' + num(it.mean_cycle, 2) + ', trung vị ' + num(it.median_cycle, 1) +
            ', ngắn nhất ' + num(it.min_cycle) + ' kỳ.'),
          prizes.length ? p('Về ở: ' + prizes.join(', ') + '.') : null,
          it.recent_dates.length ? p('Các lần về gần nhất trong khoảng: ' + it.recent_dates.map(dmy).join(', ') + '.') : null,
        ]));
      });
      if (r.together) {
        out.push(p('Hai số cùng về trong một kỳ: ' + num(r.together.draws_both) + ' kỳ, kỳ vọng khi quay công bằng ' +
          num(r.together.expected_draws_both, 2) + ' kỳ.', 'app-chat-verdict'));
      }
      return out;
    },
    head_tail: function (r, context) {
      var rows = [];
      for (var d = 0; d < 10; d += 1) rows.push([String(d), num(r.head.counts[d]), num(r.tail.counts[d])]);
      var out = [
        p('Đầu và đuôi lô tô · ' + metaLine(r.meta), 'app-chat-title'),
        table(['Chữ số', 'Đầu', 'Đuôi'], rows),
        p('Tổng ' + num(r.loto_count) + ' con lô; kỳ vọng mỗi chữ số ' + num(r.head.expected_each, 2) + ' lần. p (χ², xấp xỉ): đầu ' +
          pValue(r.head.chi_square_p_approx) + ', đuôi ' + pValue(r.tail.chi_square_p_approx) + '.', 'app-chat-verdict'),
      ];
      var focus = context && context.focusDigit;
      if (focus) {
        var side = focus.side === 'tail' ? r.tail : r.head;
        out.splice(1, 0, p((focus.side === 'tail' ? 'Đuôi ' : 'Đầu ') + focus.digit + ': ' + num(side.counts[focus.digit]) +
          ' lần, kỳ vọng ' + num(side.expected_each, 2) + '.', 'app-chat-number'));
      }
      return out;
    },
    pair_cooccurrence: function (r) {
      var top = r.items[0];
      var inside = top && top.draws_both <= r.fair_luckiest_pair_90[1];
      return [
        p('Cặp số hay cùng về một kỳ · ' + metaLine(r.meta), 'app-chat-title'),
        table(['Cặp', 'Số kỳ cùng về'], r.items.map(function (it) { return [it.pair.join(' – '), num(it.draws_both)]; })),
        p('Kỳ vọng mỗi cặp ' + num(r.expected_draws_both, 2) + ' kỳ. Trong 4 950 cặp, cặp may nhất của một kỳ quay công bằng thường đạt ' +
          num(r.fair_luckiest_pair_mean, 1) + ' kỳ (90%: ' + r.fair_luckiest_pair_90[0] + '–' + r.fair_luckiest_pair_90[1] + '). ' +
          (inside ? 'Cặp đứng đầu nằm trong dải ấy.' : 'Cặp đứng đầu vượt dải ấy; cần kiểm tiếp trước khi tin.'), 'app-chat-verdict'),
      ];
    },
    special_stats: function (r) {
      var heads = Object.keys(r.head_counts).map(function (d) { return d + ': ' + r.head_counts[d]; }).join(' · ');
      var tails = Object.keys(r.tail_counts).map(function (d) { return d + ': ' + r.tail_counts[d]; }).join(' · ');
      return [
        p('Hai số cuối giải Đặc Biệt · ' + metaLine(r.meta), 'app-chat-title'),
        table(['Số', 'Lần về'], r.top.map(function (it) { return [it.number, num(it.count)]; }), 'Về nhiều nhất'),
        p('Kỳ vọng mỗi số ' + num(r.expected_each, 2) + ' lần (mức nền ' + pct(r.baseline_rate, 0) + ' mỗi kỳ).', 'app-chat-note'),
        p('Đầu: ' + heads, 'app-chat-note'),
        p('Đuôi: ' + tails, 'app-chat-note'),
        table(['Số', 'Gan hiện tại'], r.longest_absent.map(function (it) { return [it.number, num(it.current_gap) + ' kỳ']; }), 'Lâu chưa về (toàn sổ)'),
        p('Các kỳ gần nhất: ' + r.recent.map(function (it) { return dmy(it.date) + ' ' + it.special_tail; }).join(' · '), 'app-chat-note'),
      ];
    },
    compare_periods: function (r) {
      return [
        p('So sánh hai giai đoạn · ' + scopeName(r.first), 'app-chat-title'),
        p('Kỳ đầu: ' + r.first.window + ', ' + num(r.first.draws) + ' ' + r.first.unit + ' (' + dmy(r.first.first_date) + ' → ' + dmy(r.first.last_date) + ').', 'app-chat-note'),
        p('Kỳ sau: ' + r.second.window + ', ' + num(r.second.draws) + ' ' + r.second.unit + ' (' + dmy(r.second.first_date) + ' → ' + dmy(r.second.last_date) + ').', 'app-chat-note'),
        table(['Số', 'Tỉ lệ kỳ đầu', 'Tỉ lệ kỳ sau', 'Thay đổi', 'p (Holm)'], r.items.map(function (it) {
          return [it.number, pct(it.rate_first), pct(it.rate_second), (it.change > 0 ? '+' : '') + num(it.change * 100, 1) + ' điểm', pValue(it.p_holm)];
        })),
        p(r.significant_after_holm.length ? 'Đổi đáng kể sau hiệu chỉnh Holm (Fisher, hai phía): ' + r.significant_after_holm.join(', ') + '.' :
          'Không số nào đổi đáng kể giữa hai giai đoạn sau hiệu chỉnh Holm (Fisher, hai phía).', 'app-chat-verdict'),
      ];
    },
    vietlott_results: function (r) {
      var out = [];
      r.draws.forEach(function (d) {
        out.push(p(GAME_NAMES[r.game] + ' kỳ #' + String(d.draw_id).padStart(5, '0') + ' ngày ' + dmy(d.date), 'app-chat-title'));
        out.push(mk('p', { class: 'app-chat-balls' }, d.numbers.map(function (n) { return mk('span', { class: 'app-chat-ball' }, [two(n)]); })
          .concat(d.bonus ? [mk('span', { class: 'app-chat-ball is-bonus' }, [two(d.bonus)])] : [])));
        var tiers = Object.keys(d.prizes);
        if (tiers.length) {
          out.push(table(['Hạng', 'Số giải', 'Giá trị'], tiers.map(function (t) {
            var prize = d.prizes[t];
            return [TIER_NAMES[t] || t, prize.winners === null || prize.winners === undefined ? '—' : num(prize.winners), money(prize.value)];
          })));
        }
        if (d.bonus) out.push(p('Số cuối (viền khác) là số đặc biệt.', 'app-chat-note'));
      });
      return out;
    },
    vietlott_frequency: function (r) {
      var oddRows = Object.keys(r.odd_count.observed).map(function (j) {
        return [j + ' số lẻ', num(r.odd_count.observed[j]), num(r.odd_count.theory[j], 1)];
      });
      var lowRows = Object.keys(r.low_count.observed).map(function (j) {
        return [j + ' số ' + r.low_count.low_is, num(r.low_count.observed[j]), num(r.low_count.theory[j], 1)];
      });
      return [
        p(GAME_NAMES[r.game] + ' · ' + num(r.draws) + ' kỳ (#' + r.first.draw_id + ' ' + dmy(r.first.date) + ' → #' + r.last.draw_id + ' ' + dmy(r.last.date) + ')', 'app-chat-title'),
        r.note ? p(r.note + '.', 'app-chat-note') : null,
        p('Kỳ vọng mỗi số ' + num(r.expected_each, 2) + ' lần. p đồng đều (χ²): ' + pValue(r.uniformity_chi_square_p) + '.', 'app-chat-note'),
        table(['Số', 'Lần về'], r.most.map(function (it) { return [two(it.number), num(it.count)]; }), 'Về nhiều nhất'),
        table(['Số', 'Lần về'], r.least.map(function (it) { return [two(it.number), num(it.count)]; }), 'Về ít nhất'),
        r.bonus ? table(['Số đặc biệt', 'Lần về'], r.bonus.most.map(function (it) { return [two(it.number), num(it.count)]; }), 'Số đặc biệt về nhiều nhất (kỳ vọng ' + num(r.bonus.expected_each, 2) + ')') : null,
        table(['Chẵn lẻ', 'Số kỳ', 'Kỳ vọng'], oddRows),
        table(['Thấp cao', 'Số kỳ', 'Kỳ vọng'], lowRows),
        p('Tổng các số: trung bình ' + num(r.sum.mean, 2) + ' (lý thuyết ' + num(r.sum.theory_mean, 1) + '), nhỏ nhất ' + r.sum.min + ', lớn nhất ' + r.sum.max +
          '. Bộ số trùng hệt một kỳ trước trên toàn sổ: ' + r.repeated_combinations_all_history + '.', 'app-chat-verdict'),
      ];
    },
    vietlott_odds: function (r) {
      return [
        p('Xác suất trúng ' + GAME_NAMES[r.game] + ' (một vé, chính xác theo luật quay)', 'app-chat-title'),
        table(['Hạng', 'Một trên', 'Xác suất'], r.tiers.map(function (t) {
          return [TIER_NAMES[t.tier] || t.tier, t.one_in === null ? '—' : num(t.one_in, t.one_in < 100 ? 1 : 0), pctSig(t.probability)];
        })),
        p('Trúng ít nhất một hạng: ' + pct(r.any_prize, 3) + '. Tổng số bộ có thể: ' + num(r.combinations) + '.', 'app-chat-verdict'),
      ];
    },
  };

  function ChatApp() {
    this.engine = null;
    this.context = {};
    this.loading = null;
    this.vietlottLoading = null;
    this.build();
  }

  ChatApp.prototype.build = function () {
    var self = this;
    this.launcher = mk('button', { type: 'button', class: 'app-chat-launcher', 'aria-expanded': 'false', 'aria-controls': 'app-chat' }, [
      mk('span', { class: 'app-chat-launcher-dot', 'aria-hidden': 'true' }), 'Hỏi số liệu',
    ]);
    this.log = mk('div', { class: 'app-chat-log', role: 'log', 'aria-live': 'polite', 'aria-relevant': 'additions' });
    this.input = mk('input', { type: 'text', class: 'app-chat-input', id: 'app-chat-input', name: 'q', autocomplete: 'off', maxlength: '300',
      placeholder: 'Ví dụ: số 27 về bao nhiêu lần trong 6 tháng?', 'aria-label': 'Câu hỏi' });
    this.form = mk('form', { class: 'app-chat-form', novalidate: true }, [this.input, mk('button', { type: 'submit', class: 'app-chat-send' }, ['Gửi'])]);
    this.status = mk('p', { class: 'app-chat-status' }, ['Mọi con số được tính từ sổ kết quả ngay trên máy bạn.']);
    this.close = mk('button', { type: 'button', class: 'app-chat-close', 'aria-label': 'Đóng cửa sổ hỏi đáp' }, ['×']);
    this.panel = mk('section', { id: 'app-chat', class: 'app-chat', role: 'dialog', 'aria-modal': 'false', 'aria-labelledby': 'app-chat-heading', hidden: true }, [
      mk('header', { class: 'app-chat-head' }, [
        mk('div', {}, [mk('h2', { id: 'app-chat-heading' }, ['Hỏi đáp thống kê']), this.status]),
        this.close,
      ]),
      this.log,
      this.form,
    ]);
    doc.body.appendChild(this.launcher);
    doc.body.appendChild(this.panel);
    this.launcher.addEventListener('click', function () { self.toggle(); });
    this.close.addEventListener('click', function () { self.hide(); });
    this.panel.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        event.preventDefault();
        self.hide();
      }
    });
    this.form.addEventListener('submit', function (event) {
      event.preventDefault();
      var text = self.input.value.trim();
      if (!text) return;
      self.input.value = '';
      self.ask(text);
    });
  };

  ChatApp.prototype.toggle = function () {
    if (this.panel.hidden) this.show(); else this.hide();
  };

  ChatApp.prototype.show = function () {
    this.panel.hidden = false;
    this.launcher.setAttribute('aria-expanded', 'true');
    doc.documentElement.classList.add('app-chat-open');
    this.input.focus();
    if (!this.log.childNodes.length) this.greet();
    this.ready();
  };

  ChatApp.prototype.hide = function () {
    this.panel.hidden = true;
    this.launcher.setAttribute('aria-expanded', 'false');
    doc.documentElement.classList.remove('app-chat-open');
    this.launcher.focus();
  };

  ChatApp.prototype.fetchJson = function (url) {
    return root.fetch(url, { cache: 'no-cache' }).then(function (response) {
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.json();
    });
  };

  ChatApp.prototype.ready = function () {
    var self = this;
    if (!this.loading) {
      this.loading = this.fetchJson(TRADITIONAL_URL).then(function (data) {
        self.engine = new root.ChatEngine.Engine(data, null);
        var last = self.engine.lastDate('xsmb');
        self.status.textContent = 'Sổ XSMB đến ' + dmy(last) + '. Mọi con số được tính từ sổ ngay trên máy bạn.';
        return self.engine;
      }).catch(function (error) {
        self.loading = null;
        throw error;
      });
    }
    return this.loading;
  };

  ChatApp.prototype.readyVietlott = function () {
    var self = this;
    if (!this.vietlottLoading) {
      this.vietlottLoading = this.ready().then(function (engine) {
        return self.fetchJson(VIETLOTT_URL).then(function (data) {
          engine.vietlott = data;
          return engine;
        });
      }).catch(function (error) {
        self.vietlottLoading = null;
        throw error;
      });
    }
    return this.vietlottLoading;
  };

  ChatApp.prototype.bubble = function (who, kids) {
    var node = mk('div', { class: 'app-chat-msg is-' + who }, kids);
    this.log.appendChild(node);
    node.scrollIntoView({ block: 'nearest' });
    this.log.scrollTop = this.log.scrollHeight;
    return node;
  };

  ChatApp.prototype.chips = function (list) {
    var self = this;
    return mk('div', { class: 'app-chat-chips' }, list.map(function (text) {
      var chip = mk('button', { type: 'button', class: 'app-chat-chip' }, [text]);
      chip.addEventListener('click', function () { self.ask(text); });
      return chip;
    }));
  };

  ChatApp.prototype.greet = function () {
    this.bubble('bot', [
      p('Hỏi bằng tiếng Việt về kết quả và thống kê XSMB, XSMT, XSMN, Mega 6/45, Power 6/55, Lotto 5/35. Cửa sổ nhớ câu trước: hỏi tiếp «còn 90 ngày thì sao?» là đổi khoảng thời gian, giữ nguyên loại xổ số.'),
      p('Đây là thống kê các kỳ đã quay, không phải dự đoán: tần suất quá khứ không phải xác suất kỳ tới.', 'app-chat-note'),
      this.chips(EXAMPLES.slice(0, 6)),
    ]);
  };

  ChatApp.prototype.catalog = function () {
    var engine = this.engine;
    return { provinces: { xsmn: engine.provinces('xsmn'), xsmt: engine.provinces('xsmt') } };
  };

  ChatApp.prototype.ask = function (text) {
    var self = this;
    this.bubble('user', [text]);
    var waiting = this.bubble('bot', [p('Đang tính…', 'app-chat-note')]);
    waiting.setAttribute('aria-busy', 'true');
    this.ready().then(function () {
      var parsed = root.ChatParser.parse(text, self.context, self.catalog(), new Date());
      var needsVietlott = parsed.kind === 'calls' && parsed.calls.some(function (c) { return c[0].indexOf('vietlott') === 0; });
      return (needsVietlott ? self.readyVietlott() : Promise.resolve()).then(function () { return parsed; });
    }).then(function (parsed) {
      waiting.removeAttribute('aria-busy');
      while (waiting.firstChild) waiting.removeChild(waiting.firstChild);
      self.answer(waiting, parsed);
    }).catch(function (error) {
      if (root.console) root.console.error(error);
      waiting.removeAttribute('aria-busy');
      while (waiting.firstChild) waiting.removeChild(waiting.firstChild);
      waiting.appendChild(p('Chưa tải được sổ kết quả. Kiểm tra kết nối rồi hỏi lại.', 'app-chat-error'));
    });
  };

  ChatApp.prototype.answer = function (node, parsed) {
    var self = this;
    if (parsed.kind === 'help' || parsed.kind === 'empty') {
      node.appendChild(p('Một vài câu mẫu:'));
      node.appendChild(this.chips(EXAMPLES));
      return;
    }
    if (parsed.kind === 'unknown') {
      node.appendChild(p('Mình chưa hiểu câu này. Hãy nêu loại thống kê (kết quả, về nhiều nhất, lô gan, cặp số, đầu đuôi, Đặc Biệt…), loại xổ số và khoảng thời gian.'));
      node.appendChild(this.chips(EXAMPLES.slice(0, 5)));
      return;
    }
    if (parsed.kind === 'forecast') {
      this.context = parsed.context;
      node.appendChild(p('Cửa sổ này chỉ thống kê các kỳ đã quay, không dự đoán. Tần suất hay lô gan của quá khứ không phải xác suất kỳ tới.'));
      node.appendChild(mk('p', {}, ['Các danh sách dự đoán và thành tích đo được của chúng ở trang ',
        mk('a', { href: 'du-doan-ky-toi.html' }, ['Dự đoán kỳ tới']), '.']));
      return;
    }
    this.context = parsed.context;
    var tables = [];
    parsed.calls.forEach(function (call) {
      var reply = self.engine.dispatch(call[0], call[1]);
      if (!reply.ok) {
        var help = self.fallback(call, reply.error);
        node.appendChild(p(help.text, 'app-chat-error'));
        if (!help.call) return;
        call = help.call;
        reply = self.engine.dispatch(call[0], call[1]);
        if (!reply.ok) return;
      }
      var parts = RENDER[call[0]](reply.result, self.context);
      parts.forEach(function (part) {
        if (!part) return;
        if (part.chatTable) tables.push(part.chatTable);
        node.appendChild(part);
      });
      reply.defaults.forEach(function (line) { node.appendChild(p('Mặc định ' + line + '.', 'app-chat-note')); });
    });
    if (tables.length) node.appendChild(this.download(tables));
  };

  function friendly(message) {
    var text = message.replace(/\b(\d{4})-(\d{2})-(\d{2})\b/g, '$3/$2/$1')
      .replace(/\b(xsmb|xsmt|xsmn)\b/g, function (code) { return LOTTERY_NAMES[code]; })
      .replace(/\b(mega645|power655|lotto535)\b/g, function (code) { return GAME_NAMES[code]; });
    return text.charAt(0).toUpperCase() + text.slice(1) + '.';
  }

  ChatApp.prototype.fallback = function (call, message) {
    var args = call[1];
    if (call[0] === 'get_results' && args.date) {
      var last = this.engine.lastDate(args.lottery || 'xsmb');
      if (args.date > last) {
        return { text: friendly(message) + ' Kết quả kỳ mới được đưa vào sổ sau giờ quay; dưới đây là kỳ mới nhất trong sổ.',
          call: ['get_results', Object.assign({}, args, { date: undefined })] };
      }
    }
    if (call[0] === 'vietlott_results' && args.date) {
      var before = this.engine.vietlott.games[args.game || 'mega645'].draws.filter(function (d) { return d[1] <= args.date; });
      if (before.length) {
        var draw = before[before.length - 1];
        return { text: friendly(message) + ' Kỳ gần nhất trước đó là ngày ' + dmy(draw[1]) + '. Muốn xem xổ số truyền thống thì hỏi kèm XSMB, XSMT hay XSMN.',
          call: ['vietlott_results', { game: args.game, draw_id: draw[0] }] };
      }
    }
    var text = friendly(message);
    if (/phải chọn một đài/.test(message)) text += ' Ví dụ: ' + this.engine.provinces(args.lottery).slice(0, 4).join(', ') + '.';
    return { text: text, call: null };
  };

  ChatApp.prototype.download = function (tables) {
    var button = mk('button', { type: 'button', class: 'app-chat-download' }, ['Tải bảng CSV']);
    button.addEventListener('click', function () {
      var blob = new root.Blob([csvOf(tables)], { type: 'text/csv;charset=utf-8' });
      var url = root.URL.createObjectURL(blob);
      var link = mk('a', { href: url, download: 'thong-ke.csv' });
      doc.body.appendChild(link);
      link.click();
      doc.body.removeChild(link);
      root.setTimeout(function () { root.URL.revokeObjectURL(url); }, 1000);
    });
    return button;
  };

  function start() {
    if (!root.ChatEngine || !root.ChatParser || doc.getElementById('app-chat')) return;
    root.appChat = new ChatApp();
  }

  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', start);
  else start();

  root.HomeChat = { csvOf: csvOf, RENDER: RENDER };
})(window);
