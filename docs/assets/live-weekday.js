(function () {
  'use strict';
  var root = document.getElementById('live-weekday');
  if (!root) return;

  var E = { h: 'cmF3LmdpdGh1YnVzZXJjb250ZW50LmNvbQ==', s: 'LmdpdGh1Yi5pbw==', b: 'bWFpbg==',
    p: 'ZGF0YS9zdGF0cy93ZWVrZGF5L3dlZWtkYXlfbG90b19zdW1tYXJ5Lmpzb24=' };
  function d(k) { return atob(E[k]); }

  var body = root.querySelector('[data-weekday-body]');
  var range = root.querySelector('[data-weekday-range]');
  var verdictNode = root.querySelector('[data-weekday-verdict]');
  var noteNode = root.querySelector('[data-weekday-note]');

  function dataUrl(path) {
    var host = location.hostname;
    if (host.endsWith(d('s'))) {
      var owner = host.split('.')[0];
      var first = location.pathname.split('/').filter(Boolean)[0];
      var repo = first || (owner + d('s'));
      return 'https://' + d('h') + '/' + owner + '/' + repo + '/' + d('b') + '/' + path;
    }
    return path;
  }

  function summaryUrl() {
    return root.dataset.summaryUrl || dataUrl(d('p'));
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function pct(value) {
    return typeof value === 'number' && isFinite(value) ? (100 * value).toFixed(1).replace('.', ',') + '%' : '—';
  }

  function pValue(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    return value < 0.001 ? '< 0,001' : value.toFixed(3).replace('.', ',');
  }

  function day(iso) {
    return typeof iso === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(iso)
      ? iso.slice(8, 10) + '/' + iso.slice(5, 7) + '/' + iso.slice(0, 4) : '—';
  }

  function labelled(className, label, text) {
    var cell = el('td', className, text);
    cell.dataset.label = label;
    return cell;
  }

  function status(text) {
    while (body.firstChild) body.removeChild(body.firstChild);
    var row = el('tr');
    var cell = el('td', 'live-weekday-status', text);
    cell.colSpan = 5;
    row.appendChild(cell);
    body.appendChild(row);
    verdictNode.textContent = '';
    noteNode.textContent = '';
    range.textContent = '';
  }

  function render(summary) {
    var weekdays = summary && Array.isArray(summary.weekdays) ? summary.weekdays : null;
    if (!weekdays || weekdays.length !== 7) {
      status('Chưa tải được bảng LOTO theo thứ.');
      return false;
    }
    while (body.firstChild) body.removeChild(body.firstChild);
    var nextWeekday = summary.next_draw ? summary.next_draw.weekday : null;
    weekdays.forEach(function (entry) {
      var draws = Number(entry.draws) || 0;
      var row = el('tr', entry.index === nextWeekday ? 'is-next' : '');
      var head = el('th', '', entry.name);
      head.scope = 'row';
      if (entry.index === nextWeekday) head.appendChild(el('span', 'live-weekday-badge', 'Kỳ tới'));
      row.appendChild(head);
      row.appendChild(labelled('live-weekday-num-cell', 'Số kỳ', draws));
      var listCell = el('td');
      var list = el('ol', 'live-weekday-top');
      (Array.isArray(entry.top) ? entry.top : []).forEach(function (item) {
        if (!/^\d{2}$/.test(String(item.number))) return;
        var chip = el('li');
        chip.appendChild(el('b', 'live-weekday-number', item.number));
        chip.appendChild(el('span', 'live-weekday-rate', pct(item.rate)));
        chip.appendChild(el('span', 'live-weekday-count', (Number(item.hit_draws) || 0) + '/' + draws + ' kỳ'));
        list.appendChild(chip);
      });
      listCell.appendChild(list);
      row.appendChild(listCell);
      var fair = labelled('live-weekday-num-cell', 'Con đầu khi quay công bằng', pct(entry.fair_top_median));
      fair.appendChild(el('small', '', '95%: ' + pct(entry.fair_top_p95)));
      row.appendChild(fair);
      row.appendChild(labelled('live-weekday-num-cell', 'p sau hiệu chỉnh', pValue(entry.top_p_holm)));
      body.appendChild(row);
    });
    range.textContent = String(Number(summary.draws) || 0).replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + ' kỳ · ' +
      day(summary.first) + ' → ' + day(summary.through);
    verdictNode.textContent = typeof summary.verdict === 'string' ? summary.verdict : '';
    noteNode.textContent = typeof summary.note === 'string' ? summary.note : '';
    return true;
  }

  function load() {
    return fetch(summaryUrl(), { cache: 'no-cache' })
      .then(function (response) { return response.ok ? response.json() : null; })
      .then(render)
      .catch(function () { return render(null); });
  }

  window.LiveWeekday = { render: render, load: load };
  load();
})();
