(() => {
  "use strict";

  const DEFAULT_METHOD = "consensus";
  const DEFAULT_LEVEL = 36;
  const WINDOWS = ["30", "60", "90", "180", "365"];
  const RANKED = ["v1", "v2", "v3", "v4_1", "v4_2", "v4_3", "v5", "v7", "v8"];
  const STATES = ["dàn 40 số đơn giản trúng ở kỳ gần nhất", "dàn 40 số đơn giản trượt ở kỳ gần nhất",
    "dàn 40 số đơn giản trượt hai kỳ liền"];

  function el(tag, attrs, text) {
    const node = document.createElement(tag);
    if (attrs) for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
    if (text !== undefined) node.textContent = String(text);
    return node;
  }

  function row(cells) {
    const tr = el("tr");
    tr.append(...cells);
    return tr;
  }

  function section(tag, rows) {
    const node = el(tag);
    node.append(...rows);
    return node;
  }

  const thousands = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const tenths = (value) => `${thousands(Math.floor(value / 10))},${value % 10}`;
  const hundredths = (value) => Math.floor(value * 100 + 0.5);
  const rateTenths = (hits, n) => Math.floor((2000 * hits + n) / (2 * n));
  const expectedText = (expected) => tenths(Math.floor((hundredths(expected) + 5) / 10));
  const dateText = (iso) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;

  function ratioText(hits, expected) {
    const h = hundredths(expected);
    const value = Math.floor((20000 * hits + h) / (2 * h));
    return `${Math.floor(value / 100)},${String(value % 100).padStart(2, "0")}`;
  }

  function pText(p) {
    const m = Math.floor(1000 * p + 0.5);
    if (m >= 1000) return "1";
    if (m === 0) return "< 0,001";
    return `0,${String(m).padStart(3, "0").replace(/0+$/, "")}`;
  }

  const methodOf = (data, key) => data.methods.find((m) => m.key === key);

  function summaryOf(data, key, level) {
    const wanted = key === "msme" ? 0 : level;
    return data.summary.find((r) => r.method === key && r.level === wanted);
  }

  function pairs(codes) {
    const out = [];
    for (let i = 0; i < codes.length; i += 2) out.push(codes.slice(i, i + 2));
    return out;
  }

  function danNumbers(data, key, level) {
    if (key === "msme") return pairs(data.next.msme.numbers);
    if (key === "consensus" || key === "union") return pairs(data.next.sets[key][String(level)]);
    return pairs(data.next.rank[key]).slice(0, level).sort();
  }

  function danNote(data, key, level) {
    const count = danNumbers(data, key, level).length;
    const chance = `Chọn bừa ${count} số thì mỗi kỳ trúng với xác suất ${count}%.`;
    if (key === "msme") {
      const info = data.next.msme;
      const m = hundredths(info.confidence);
      return `${count} số: ${STATES[info.state]}, độ tách điểm ${Math.floor(m / 100)},${String(m % 100).padStart(2, "0")}. ${chance}`;
    }
    if (key === "union") return `${count} số: hợp top ${level} của năm phương pháp. ${chance}`;
    if (key === "consensus") return `${count} số được nhiều phiếu nhất trong năm phương pháp. ${chance}`;
    let text = `${count} số có điểm cao nhất theo ${methodOf(data, key).label}. ${chance}`;
    const v5 = data.next.v5;
    if (key === "v5" && v5) {
      const weights = `tần suất 30 kỳ × ${v5.w30}, kỳ 31–100 × ${v5.w100}, kỳ 101–365 × ${String(v5.w365).replace(".", ",")}, `
        + `cùng thứ × ${v5.wd}, gan từ ${v5.gt} kỳ × ${v5.gw}`;
      text += ` Bộ trọng số đang dùng: ${weights}; bộ này đưa số về vào top 50 ở ${v5.hits}/${v5.tests} kỳ thử.`;
    }
    return text;
  }

  function statsRows(data, key, level) {
    const r = summaryOf(data, key, level);
    const rows = WINDOWS.map((w) => [`${w} kỳ gần nhất`, ...r.windows[w]]);
    rows.push([`Toàn bộ từ ${dateText(data.start)}`, r.hits, r.n, r.expected]);
    return rows;
  }

  function statsParts(data, key, level) {
    const names = ["Khoảng", "Số kỳ", "Trúng", "Chọn bừa trúng", "Tỉ lệ trúng", "Tỉ lệ chọn bừa"];
    const head = section("thead", [row(names.map((name) => el("th", { scope: "col" }, name)))]);
    const body = section("tbody", statsRows(data, key, level).map(([name, hits, n, expected]) => row([
      el("th", { scope: "row" }, name),
      el("td", null, thousands(n)),
      el("td", null, thousands(hits)),
      el("td", null, expectedText(expected)),
      el("td", null, `${tenths(rateTenths(hits, n))}%`),
      el("td", null, `${tenths(Math.floor((20 * hundredths(expected) + n) / (2 * n)))}%`),
    ])));
    return [head, body];
  }

  function statsNote(data, key, level) {
    const r = summaryOf(data, key, level);
    return `p hai phía so với chọn bừa: ${pText(r.p)}, sau hiệu chỉnh Holm: ${pText(r.p_holm)}. `
      + `Chuỗi trượt dài nhất ${r.longest_miss} kỳ; chọn bừa có chuỗi dài như thế trở lên với xác suất `
      + `${pText(r.p_longest)} (sau Holm ${pText(r.p_longest_holm)}). Đang trượt ${r.current_miss} kỳ.`;
  }

  function trackRows(data, key, level) {
    const track = data.track;
    return track.dates.map((day, i) => {
      const actual = track.actual[i];
      if (RANKED.includes(key)) {
        const rank = track.rank[key][i];
        return [day, actual, rank < level, String(rank + 1)];
      }
      if (key === "msme") return [day, actual, Boolean(track.msme.hit[i]), String(track.msme.size[i])];
      if (key === "union") return [day, actual, Boolean(track.union[String(level)][i]), String(track.union_size[String(level)][i])];
      return [day, actual, Boolean(track.consensus[String(level)][i]), String(level)];
    });
  }

  function trackParts(data, key, level) {
    const names = ["Ngày quay", "Đặc Biệt", "Kết quả", RANKED.includes(key) ? "Hạng của số về" : "Cỡ dàn"];
    const head = section("thead", [row(names.map((name) => el("th", { scope: "col" }, name)))]);
    const body = section("tbody", trackRows(data, key, level).map(([day, actual, hit, value]) => row([
      el("td", null, dateText(day)),
      el("td", { class: "app-dd-num" }, actual),
      el("td", { class: hit ? "app-dd-hit" : "app-dd-miss" }, hit ? "Trúng" : "Trượt"),
      el("td", null, value),
    ])));
    return [head, body];
  }

  function mount() {
    const holder = document.getElementById("app-dd-data");
    const methodSelect = document.getElementById("app-dd-method");
    const levelSelect = document.getElementById("app-dd-level");
    if (!holder || !methodSelect || !levelSelect) return;
    const data = JSON.parse(holder.textContent);
    const text = document.getElementById("app-dd-method-text");
    const dan = document.getElementById("app-dd-dan");
    const note = document.getElementById("app-dd-dan-note");
    const stats = document.getElementById("app-dd-stats");
    const statsText = document.getElementById("app-dd-stats-note");
    const track = document.getElementById("app-dd-track");
    const matrix = document.getElementById("app-dd-matrix");
    const copy = document.getElementById("app-dd-copy");
    const status = document.getElementById("app-dd-copy-status");
    const keys = data.methods.map((m) => m.key);
    const params = new URLSearchParams(window.location.search);
    let method = keys.includes(params.get("pp")) ? params.get("pp") : DEFAULT_METHOD;
    const asked = Number(params.get("muc"));
    let level = data.levels.includes(asked) ? asked : DEFAULT_LEVEL;

    function render() {
      methodSelect.value = method;
      levelSelect.value = String(level);
      levelSelect.disabled = method === "msme";
      text.textContent = methodOf(data, method).text;
      dan.replaceChildren(...danNumbers(data, method, level).map((n) => el("li", null, n)));
      note.textContent = danNote(data, method, level);
      stats.replaceChildren(...statsParts(data, method, level));
      statsText.textContent = statsNote(data, method, level);
      track.replaceChildren(...trackParts(data, method, level));
      const cellLevel = method === "msme" ? 0 : level;
      for (const cell of matrix.querySelectorAll(".app-dd-cell")) {
        cell.setAttribute("aria-pressed", String(cell.dataset.pp === method && Number(cell.dataset.muc) === cellLevel));
      }
      status.textContent = "";
    }

    function remember() {
      const url = new URL(window.location.href);
      if (method === DEFAULT_METHOD) url.searchParams.delete("pp");
      else url.searchParams.set("pp", method);
      if (method === "msme" || level === DEFAULT_LEVEL) url.searchParams.delete("muc");
      else url.searchParams.set("muc", String(level));
      window.history.replaceState(null, "", url);
    }

    methodSelect.addEventListener("change", () => {
      method = methodSelect.value;
      render();
      remember();
    });
    levelSelect.addEventListener("change", () => {
      level = Number(levelSelect.value);
      render();
      remember();
    });
    matrix.addEventListener("click", (event) => {
      const cell = event.target.closest(".app-dd-cell");
      if (!cell) return;
      method = cell.dataset.pp;
      if (method !== "msme") level = Number(cell.dataset.muc);
      render();
      remember();
    });
    copy.addEventListener("click", async () => {
      const numbers = danNumbers(data, method, level);
      try {
        await navigator.clipboard.writeText(numbers.join(" "));
        status.textContent = `Đã chép ${numbers.length} số.`;
      } catch {
        status.textContent = "Không chép được: hãy bôi đen dàn rồi chép tay.";
      }
    });
    if (method !== DEFAULT_METHOD || level !== DEFAULT_LEVEL) render();
  }

  window.SpecialMethods = { danNumbers, danNote, statsParts, statsNote, trackParts, pText, ratioText, expectedText, rateTenths };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();
