(() => {
  "use strict";

  const POS = 5;
  const CELLS = 50;
  const FOOT_ROWS = ["Số", "Tần số xuất hiện", "Không xuất hiện lâu nhất", "Trung bình không xuất hiện", "Liên tiếp tối đa"];
  const SVG = "http://www.w3.org/2000/svg";

  function el(tag, attrs, text) {
    const node = document.createElement(tag);
    if (attrs) for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
    if (text !== undefined) node.textContent = String(text);
    return node;
  }

  function prepare(draws) {
    const total = draws.length;
    const dates = new Array(total);
    const digits = new Uint8Array(total * POS);
    for (let i = 0; i < total; i += 1) {
      const s = draws[i];
      dates[i] = `${s.slice(6, 8)}/${s.slice(4, 6)}/${s.slice(0, 4)}`;
      for (let p = 0; p < POS; p += 1) digits[i * POS + p] = s.charCodeAt(8 + p) - 48;
    }
    const om = new Int32Array(total * CELLS);
    const last = new Int32Array(CELLS).fill(-1);
    for (let t = 0; t < total; t += 1) {
      const i = total - 1 - t;
      for (let p = 0; p < POS; p += 1) last[p * 10 + digits[i * POS + p]] = t;
      for (let k = 0; k < CELLS; k += 1) om[i * CELLS + k] = last[k] >= 0 ? t - last[k] : t + 1;
    }
    return { total, dates, digits, om };
  }

  const tenths = (value) => `${Math.floor(value / 10)},${value % 10}`;
  const avgGapTenths = (rows, freq) => Math.floor((20 * (rows - freq) + freq + 1) / (2 * (freq + 1)));
  const freqTier = (freq, rows) => (8 * freq >= rows ? 2 : 40 * freq <= 3 * rows ? 0 : 1);
  const ganTier = (gan) => (gan >= 20 ? 2 : gan >= 10 ? 1 : 0);
  const thousands = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const perDigit = (rows) => (rows % 10 === 0 ? String(rows / 10) : tenths(rows));

  function windowStats(data, size) {
    const rows = Math.min(size, data.total);
    const freq = new Array(CELLS).fill(0);
    const maxGap = new Array(CELLS).fill(0);
    const maxRun = new Array(CELLS).fill(0);
    const run = new Array(CELLS).fill(0);
    const first = new Array(CELLS).fill(rows);
    for (let i = 0; i < rows; i += 1) {
      for (let k = 0; k < CELLS; k += 1) {
        const v = data.om[i * CELLS + k];
        if (v === 0) {
          freq[k] += 1;
          run[k] += 1;
          if (run[k] > maxRun[k]) maxRun[k] = run[k];
          if (first[k] === rows) first[k] = i;
        } else {
          run[k] = 0;
        }
        if (v > maxGap[k]) maxGap[k] = v;
      }
    }
    const gan = Array.from(data.om.subarray(0, CELLS));
    return { rows, freq, maxGap, maxRun, first, gan, avg: freq.map((f) => avgGapTenths(rows, f)) };
  }

  function tableParts(data, size, positions) {
    const stats = windowStats(data, size);
    const thead = el("thead");
    const top = el("tr");
    top.append(el("th", { scope: "col", rowspan: 2 }, "Lượt"), el("th", { scope: "col", rowspan: 2 }, "Ngày quay"),
      el("th", { scope: "col", rowspan: 2 }, "Kết quả"));
    positions.forEach((name, p) => top.append(el("th", { scope: "colgroup", colspan: 10, "data-pos": p }, name)));
    const second = el("tr");
    for (let p = 0; p < POS; p += 1) for (let d = 0; d < 10; d += 1) second.append(el("th", { scope: "col", "data-pos": p }, d));
    thead.append(top, second);
    const tbody = el("tbody");
    const frag = document.createDocumentFragment();
    for (let i = 0; i < stats.rows; i += 1) {
      const tr = el("tr");
      const result = el("td", { class: "app-xh-result" });
      for (let p = 0; p < POS; p += 1) result.append(el("span", { "data-pos": p }, data.digits[i * POS + p]));
      tr.append(el("td", null, i + 1), el("td", null, data.dates[i]), result);
      for (let k = 0; k < CELLS; k += 1) {
        const p = Math.floor(k / 10);
        const v = data.om[i * CELLS + k];
        if (v === 0) {
          const td = el("td", { "data-pos": p, class: "app-xh-hit" });
          td.append(el("b", null, k % 10));
          tr.append(td);
        } else {
          const td = el("td", { "data-pos": p, class: i >= stats.first[k] ? "app-xh-miss app-xh-fill" : "app-xh-miss" });
          td.append(el("span", null, v));
          tr.append(td);
        }
      }
      frag.append(tr);
    }
    tbody.append(frag);
    const tfoot = el("tfoot");
    const rowsOut = [
      Array.from({ length: CELLS }, (_, k) => k % 10), stats.freq, stats.maxGap, stats.avg.map(tenths), stats.maxRun,
    ];
    FOOT_ROWS.forEach((name, r) => {
      const tr = el("tr");
      tr.append(el("th", { scope: "row", colspan: 3 }, name));
      rowsOut[r].forEach((v, k) => tr.append(el("td", { "data-pos": Math.floor(k / 10) }, v)));
      tfoot.append(tr);
    });
    return { stats, parts: [thead, tbody, tfoot] };
  }

  function heatParts(stats, positions, values, tierOf) {
    const thead = el("thead");
    const head = el("tr");
    head.append(el("th", { scope: "col" }, "Vị trí"));
    for (let d = 0; d < 10; d += 1) head.append(el("th", { scope: "col" }, d));
    thead.append(head);
    const tbody = el("tbody");
    positions.forEach((name, p) => {
      const tr = el("tr");
      tr.append(el("th", { scope: "row" }, name));
      for (let d = 0; d < 10; d += 1) {
        const v = values[p * 10 + d];
        tr.append(el("td", { class: `app-xh-t${tierOf(v)}` }, v));
      }
      tbody.append(tr);
    });
    return [thead, tbody];
  }

  function heatNote(stats) {
    const lo = Math.min(...stats.freq);
    const hi = Math.max(...stats.freq);
    return `Trong ${thousands(stats.rows)} kỳ, mỗi chữ số ở một vị trí về trung bình ${perDigit(stats.rows)} lần nếu kỳ quay công bằng; `
      + `số lần thật từ ${lo} đến ${hi}. Gan hiện tại dài nhất là ${Math.max(...stats.gan)} kỳ.`;
  }

  function linePoints(wrap, table, p) {
    const origin = wrap.getBoundingClientRect();
    const dx = wrap.scrollLeft - origin.left - wrap.clientLeft;
    const dy = wrap.scrollTop - origin.top - wrap.clientTop;
    return [...table.querySelectorAll(`tbody .app-xh-hit[data-pos="${p}"] b`)].map((ball) => {
      const r = ball.getBoundingClientRect();
      return `${(r.left + r.width / 2 + dx).toFixed(1)},${(r.top + r.height / 2 + dy).toFixed(1)}`;
    });
  }

  const api = { prepare, windowStats, tableParts, heatParts, heatNote, freqTier, ganTier, tenths, avgGapTenths };

  function mount() {
    const dataNode = document.getElementById("app-xh-data");
    const table = document.getElementById("app-xh-table");
    if (!dataNode || !table) return;
    const DATA = JSON.parse(dataNode.textContent);
    const data = prepare(DATA.draws);
    const wrap = document.getElementById("app-xh-wrap");
    const svg = document.getElementById("app-xh-lines");
    const select = document.getElementById("app-xh-window");
    const showNum = document.getElementById("app-xh-show-num");
    const showLines = document.getElementById("app-xh-show-lines");
    const showFill = document.getElementById("app-xh-show-fill");
    const font = document.getElementById("app-xh-font");
    const fontOut = document.getElementById("app-xh-font-out");
    const posBoxes = [...document.querySelectorAll("[data-pos-toggle]")];
    const visible = () => posBoxes.filter((b) => b.checked).map((b) => Number(b.dataset.posToggle));
    let frame = 0;

    const draw = () => {
      frame = 0;
      if (!svg || !wrap) return;
      svg.replaceChildren();
      const on = !showLines || showLines.checked;
      svg.hidden = !on;
      if (!on) return;
      svg.setAttribute("width", String(table.scrollWidth));
      svg.setAttribute("height", String(table.scrollHeight));
      for (const p of visible()) {
        const points = linePoints(wrap, table, p);
        if (points.length < 2) continue;
        const line = document.createElementNS(SVG, "polyline");
        line.setAttribute("data-pos", String(p));
        line.setAttribute("points", points.join(" "));
        svg.append(line);
      }
    };
    const redraw = () => {
      if (frame) return;
      frame = typeof requestAnimationFrame === "function" ? requestAnimationFrame(draw) : (draw(), 0);
    };

    const render = (size) => {
      const { stats, parts } = tableParts(data, size, DATA.positions);
      table.replaceChildren(...parts);
      const freq = document.getElementById("app-xh-heat-freq");
      const gan = document.getElementById("app-xh-heat-gan");
      if (freq) freq.replaceChildren(...heatParts(stats, DATA.positions, stats.freq, (v) => freqTier(v, stats.rows)));
      if (gan) gan.replaceChildren(...heatParts(stats, DATA.positions, stats.gan, ganTier));
      const note = document.getElementById("app-xh-heat-note");
      if (note) note.textContent = heatNote(stats);
      redraw();
    };

    const wanted = Number(new URLSearchParams(window.location.search).get("ky"));
    if (DATA.windows.includes(wanted) && wanted !== DATA.default_window) {
      if (select) select.value = String(wanted);
      render(wanted);
    } else {
      redraw();
    }
    if (select) {
      select.addEventListener("change", () => {
        const value = Number(select.value);
        render(value);
        try {
          const url = new URL(window.location.href);
          if (value === DATA.default_window) url.searchParams.delete("ky");
          else url.searchParams.set("ky", String(value));
          window.history.replaceState(null, "", url);
        } catch {
          return;
        }
      });
    }
    for (const box of posBoxes) {
      box.addEventListener("change", () => {
        table.classList.toggle(`app-xh-hide-${box.dataset.posToggle}`, !box.checked);
        redraw();
      });
    }
    if (showNum) showNum.addEventListener("change", () => table.classList.toggle("app-xh-no-num", !showNum.checked));
    if (showFill) showFill.addEventListener("change", () => table.classList.toggle("app-xh-no-fill", !showFill.checked));
    if (showLines) showLines.addEventListener("change", redraw);
    if (font) {
      font.addEventListener("input", () => {
        table.style.setProperty("--app-xh-font", `${font.value}px`);
        if (fontOut) fontOut.textContent = `${font.value}px`;
        redraw();
      });
    }
    if (typeof ResizeObserver === "function") new ResizeObserver(redraw).observe(table);
    else window.addEventListener("resize", redraw);
  }

  window.SpecialTrend = api;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();
