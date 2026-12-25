(() => {
  "use strict";

  const ALL = Array.from({ length: 100 }, (_, i) => i);
  const DIGITS = Array.from({ length: 10 }, (_, i) => i);
  const XIEN_LIMIT = 30000;
  const byNumber = (a, b) => a - b;
  const uniqueSorted = (values) => [...new Set(values)].sort(byNumber);
  const p2 = (value) => {
    const text = String(value);
    return text.length >= 2 ? text : text.padStart(2, "0");
  };
  const head = (n) => Math.floor(n / 10);
  const tail = (n) => n % 10;
  const tong = (n) => (head(n) + tail(n)) % 10;
  const shadow = (d) => (d + 5) % 10;

  function parseNums(text) {
    if (!text || !String(text).trim()) return [];
    return String(text).split(/[\s,;/]+/).map((t) => t.trim())
      .filter((t) => /^\d+$/.test(t)).map((t) => Number.parseInt(t, 10))
      .filter((n) => Number.isInteger(n) && n >= 0 && n <= 99);
  }

  function parseNumsStr(text) {
    if (!text || !String(text).trim()) return [];
    return String(text).split(/[\s,;/]+/).map((t) => t.trim()).filter((t) => /^\d+$/.test(t));
  }

  const digitsOfText = (text) => uniqueSorted([...String(text || "")].filter((c) => /\d/.test(c)).map(Number));

  function bo(n) {
    const a = head(n);
    const b = tail(n);
    const a5 = shadow(a);
    const b5 = shadow(b);
    return uniqueSorted([10 * a + b, 10 * b + a, 10 * a + b5, 10 * b5 + a,
      10 * a5 + b, 10 * b + a5, 10 * a5 + b5, 10 * b5 + a5]);
  }

  const boSet = (numbers) => uniqueSorted(numbers.flatMap(bo));
  const dauSet = (ds) => ALL.filter((n) => ds.includes(head(n)));
  const duoiSet = (ds) => ALL.filter((n) => ds.includes(tail(n)));
  const tongSet = (ds) => ALL.filter((n) => ds.includes(tong(n)));
  const chamSet = (ds) => ALL.filter((n) => ds.includes(head(n)) || ds.includes(tail(n)));
  const intersect = (sets) => (sets.length ? sets.reduce((acc, s) => acc.filter((n) => s.includes(n))) : []);
  const union = (sets) => uniqueSorted(sets.flat());
  const complement = (values) => {
    const seen = new Set(values);
    return ALL.filter((n) => !seen.has(n));
  };

  function finish(base, them, boOut) {
    const out = new Set(base);
    for (const n of parseNums(them)) out.add(n);
    for (const n of parseNums(boOut)) out.delete(n);
    return [...out].sort(byNumber);
  }

  function combine(op, sets) {
    if (!sets.length) return [];
    if (op === "ket_hop") return intersect(sets);
    if (op === "lay_het") return union(sets);
    if (op === "loai_het") return complement(union(sets));
    throw new Error(`phép không hợp lệ: ${op}`);
  }

  const OP_NAME = { ket_hop: "kết hợp", lay_het: "lấy hết", loai_het: "loại hết" };
  const noCondition = { error: "Chọn hoặc nhập ít nhất một điều kiện." };

  function b1(op, input) {
    const { dau = [], duoi = [], tong: tongs = [], bo: boText = "", them = "", boOut = "" } = input;
    const boNums = parseNums(boText);
    if (!dau.length && !duoi.length && !tongs.length && !boNums.length && !parseNums(them).length) return noCondition;
    const sets = [];
    if (dau.length) sets.push(dauSet(dau));
    if (duoi.length) sets.push(duoiSet(duoi));
    if (tongs.length) sets.push(tongSet(tongs));
    if (boNums.length) sets.push(boSet(boNums));
    return { numbers: finish(combine(op, sets), them, boOut), label: `Đầu · đuôi · tổng — ${OP_NAME[op]}` };
  }

  function b2(op, input) {
    const { cham = [], tong: tongs = [], bo: boText = "", them = "", boOut = "" } = input;
    const boNums = parseNums(boText);
    if (op === "chay_cham") {
      if (!cham.length) return { error: "Chọn ít nhất một chạm." };
      const base = boNums.length ? intersect([chamSet(cham), boSet(boNums)]) : chamSet(cham);
      return { numbers: finish(base, them, boOut), label: `Chỉ chạm ${cham.join("")}` };
    }
    if (!cham.length && !tongs.length && !boNums.length && !parseNums(them).length) return noCondition;
    const sets = [];
    if (cham.length) sets.push(chamSet(cham));
    if (tongs.length) sets.push(tongSet(tongs));
    if (boNums.length) sets.push(boSet(boNums));
    return { numbers: finish(combine(op, sets), them, boOut), label: `Chạm · tổng — ${OP_NAME[op]}` };
  }

  function b3(op, input) {
    const { cham = [], tong: tongs = [], bo: boText = "", them = "", boOut = "" } = input;
    const boNums = parseNums(boText);
    if (op === "chi_bo") {
      if (!boNums.length) return { error: "Nhập ít nhất một số để lấy bộ." };
      return { numbers: finish(boSet(boNums), them, boOut), label: "Chỉ lọc bộ" };
    }
    if (op !== "ket_hop" && op !== "lay_het") throw new Error(`phép không hợp lệ: ${op}`);
    if (!cham.length && !tongs.length && !boNums.length && !parseNums(them).length) return noCondition;
    const sets = [];
    if (boNums.length) sets.push(boSet(boNums));
    if (tongs.length) sets.push(tongSet(tongs));
    if (cham.length) sets.push(chamSet(cham));
    return { numbers: finish(combine(op, sets), them, boOut), label: `Bộ · tổng · chạm — ${OP_NAME[op]}` };
  }

  function b4(op, input) {
    const { cham = [], them = "", boOut = "" } = input;
    if (!cham.length) return { error: "Chọn ít nhất một chữ số chạm." };
    let base;
    let name;
    if (op === "trong") {
      base = cham.flatMap((a) => cham.map((b) => 10 * a + b));
      name = "trong";
    } else if (op === "ngoai") {
      const rest = DIGITS.filter((d) => !cham.includes(d));
      base = cham.flatMap((a) => rest.flatMap((b) => [10 * a + b, 10 * b + a]));
      name = "ngoài";
    } else if (op === "tong") {
      base = union([chamSet(cham), tongSet(cham)]);
      name = "tổng";
    } else {
      throw new Error(`phép không hợp lệ: ${op}`);
    }
    return { numbers: finish(base, them, boOut), label: `Ghép chạm ${name} [${cham.join("")}]` };
  }

  function b5(op, keys, catalog) {
    if (!keys.length) return { error: "Chọn ít nhất một dàn mẫu." };
    const setOf = (key) => (catalog[key] ? catalog[key].numbers : []);
    if (op === "last") {
      const key = keys[keys.length - 1];
      return { numbers: uniqueSorted(setOf(key)), label: `Dàn mẫu ${catalog[key] ? catalog[key].label : key}` };
    }
    const sets = keys.map(setOf);
    if (op === "all") return { numbers: union(sets), label: `Dàn mẫu — lấy hết ${keys.length} mẫu` };
    if (op === "trung") return { numbers: intersect(sets).sort(byNumber), label: `Dàn mẫu — lấy trùng ${keys.length} mẫu` };
    throw new Error(`phép không hợp lệ: ${op}`);
  }

  function b6(baseText, keys, sets) {
    if (!keys.length) return { error: "Chọn ít nhất một tiêu chí loại." };
    let base = [...ALL];
    if (String(baseText || "").trim()) {
      base = uniqueSorted(parseNums(baseText));
      if (!base.length) return { error: "Dàn gốc không có số hai chữ số hợp lệ." };
    }
    const drop = new Set(keys.flatMap((key) => sets[key] || []));
    return { numbers: base.filter((n) => !drop.has(n)), label: `Loại theo ${keys.length} tiêu chí` };
  }

  function ghep(op, d1Text, d2Text) {
    const d1 = new Set(parseNums(d1Text));
    const d2 = new Set(parseNums(d2Text));
    if (!d1.size && !d2.size) return { error: "Nhập ít nhất một dàn." };
    const table = {
      trung: [[...d1].filter((n) => d2.has(n)), "Lấy trùng (dàn 1 ∩ dàn 2)"],
      het: [union([[...d1], [...d2]]), "Lấy hết (dàn 1 ∪ dàn 2)"],
      loai: [ALL.filter((n) => !d1.has(n) && !d2.has(n)), "Loại hết (phần bù của hai dàn)"],
      "1loai2": [[...d1].filter((n) => !d2.has(n)), "Dàn 1 bỏ dàn 2"],
      "2loai1": [[...d2].filter((n) => !d1.has(n)), "Dàn 2 bỏ dàn 1"],
    };
    if (!table[op]) throw new Error(`phép không hợp lệ: ${op}`);
    return { numbers: uniqueSorted(table[op][0]), label: table[op][1] };
  }

  const reverseDan = (text) => uniqueSorted(parseNums(text).map((n) => 10 * tail(n) + head(n)));

  function randomDan(count, random = Math.random) {
    let n = Number.parseInt(String(count ?? "").trim(), 10);
    if (!Number.isInteger(n) || n <= 0) n = 64;
    n = Math.min(n, 100);
    const pool = [...ALL];
    for (let i = pool.length - 1; i > 0; i -= 1) {
      const j = Math.floor(random() * (i + 1));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    return pool.slice(0, n).sort(byNumber);
  }

  function mucLevels(text) {
    const counts = new Map();
    for (const n of parseNums(text)) counts.set(n, (counts.get(n) || 0) + 1);
    const top = Math.max(0, ...counts.values());
    const levels = [];
    for (let k = 0; k <= top; k += 1) {
      const numbers = k === 0
        ? ALL.filter((n) => !counts.has(n))
        : [...counts.keys()].filter((n) => counts.get(n) === k).sort(byNumber);
      if (numbers.length) levels.push({ level: k, numbers });
    }
    return { levels, distinct: counts.size };
  }

  const mucText = (levels) => levels
    .map(({ level, numbers }) => `Mức ${level}: (${numbers.length} số)\n${numbers.map(p2).join(",")}`)
    .join("\n\n");

  function digitFrequency(text) {
    const counts = Array(10).fill(0);
    for (const c of String(text || "").replace(/[^0-9]/g, "")) counts[Number(c)] += 1;
    const rows = counts.map((count, digit) => ({ digit, count })).filter((r) => r.count > 0)
      .sort((a, b) => b.count - a.count || a.digit - b.digit);
    return { rows, total: counts.reduce((a, b) => a + b, 0) };
  }

  const numericThenText = (a, b) => Number(a) - Number(b) || (a < b ? -1 : a > b ? 1 : 0);

  function d34Multiply(c4Text, c3Text, gocText) {
    const c4 = digitsOfText(c4Text);
    const c3Input = digitsOfText(c3Text);
    if (!c4.length && !c3Input.length) return { error: "Nhập ít nhất một càng 4D hoặc 3D." };
    let goc = [...new Set(parseNumsStr(gocText).map(p2))];
    if (!goc.length) goc = ALL.map(p2);
    const c3 = c4.length && !c3Input.length ? DIGITS : c3Input;
    const out = c4.length
      ? c4.flatMap((a) => c3.flatMap((b) => goc.map((g) => `${a}${b}${g}`)))
      : c3.flatMap((b) => goc.map((g) => `${b}${g}`));
    return { values: [...new Set(out)].sort(numericThenText), label: c4.length ? "Dàn 4D từ càng" : "Dàn 3D từ càng" };
  }

  function d34Overlap(kind, bcText, cdText, deText) {
    const pick = (text) => [...new Set(parseNumsStr(text).filter((t) => t.length >= 2).map((t) => t.slice(0, 2)))];
    const bc = pick(bcText);
    const cd = pick(cdText);
    const de = pick(deText);
    let out;
    if (kind === "3d") {
      if (!cd.length || !de.length) return { error: "Cần cả dàn CD và dàn DE để ghép 3D." };
      out = cd.flatMap((x) => de.filter((y) => x[1] === y[0]).map((y) => x[0] + x[1] + y[1]));
    } else if (kind === "4d") {
      if (!bc.length || !cd.length || !de.length) return { error: "Cần đủ dàn BC, CD và DE để ghép 4D." };
      out = bc.flatMap((x) => cd.filter((y) => x[1] === y[0])
        .flatMap((y) => de.filter((z) => y[1] === z[0]).map((z) => x[0] + x[1] + y[1] + z[1])));
    } else {
      throw new Error(`loại không hợp lệ: ${kind}`);
    }
    return { values: [...new Set(out)].sort(), label: kind === "3d" ? "Ghép chồng 3D (CDE)" : "Ghép chồng 4D (BCDE)" };
  }

  function d34Extract(text) {
    const tokens = parseNumsStr(text);
    if (!tokens.length) return { error: "Nhập dàn cần tách." };
    const t3 = tokens.filter((t) => t.length === 3);
    const t4 = tokens.filter((t) => t.length === 4);
    if (!t3.length && !t4.length) return { error: "Không thấy số ba hoặc bốn chữ số." };
    const sorted = (values) => [...new Set(values)].sort();
    const sections = [];
    if (t3.length) {
      sections.push({ title: `Dàn 3D (${new Set(t3).size} số)`, lists: [
        ["Càng 3D (chữ số đầu)", sorted(t3.map((t) => t[0]))],
        ["CD (hai chữ số đầu)", sorted(t3.map((t) => t.slice(0, 2)))],
        ["DE (hai chữ số cuối)", sorted(t3.map((t) => t.slice(1)))],
      ] });
    }
    if (t4.length) {
      sections.push({ title: `Dàn 4D (${new Set(t4).size} số)`, lists: [
        ["Càng 4D (chữ số đầu)", sorted(t4.map((t) => t[0]))],
        ["Càng 3D (chữ số thứ hai)", sorted(t4.map((t) => t[1]))],
        ["BC (hai chữ số đầu)", sorted(t4.map((t) => t.slice(0, 2)))],
        ["CD (hai chữ số giữa)", sorted(t4.map((t) => t.slice(1, 3)))],
        ["DE (hai chữ số cuối)", sorted(t4.map((t) => t.slice(2)))],
      ] });
    }
    return { sections };
  }

  const extractText = (sections) => sections
    .map(({ title, lists }) => [title, ...lists.map(([name, values]) => `${name}: ${values.join(", ")}`)].join("\n"))
    .join("\n\n");

  function nCk(n, k) {
    if (k < 0 || k > n) return 0;
    let r = 1;
    for (let i = 1; i <= k; i += 1) r = (r * (n - k + i)) / i;
    return Math.round(r);
  }

  function combinations(values, k) {
    const out = [];
    const pick = [];
    const walk = (start) => {
      if (pick.length === k) {
        out.push([...pick]);
        return;
      }
      for (let i = start; i <= values.length - (k - pick.length); i += 1) {
        pick.push(values[i]);
        walk(i + 1);
        pick.pop();
      }
    };
    walk(0);
    return out;
  }

  function xien(text, k, sep = ",") {
    const nums = [...new Set(parseNums(text).map(p2))].sort();
    if (!nums.length) return { error: "Nhập dàn LOTO hai chữ số." };
    if (nums.length < k) return { error: `Dàn chỉ có ${nums.length} số, không đủ ghép xiên ${k}.` };
    const total = nCk(nums.length, k);
    if (total > XIEN_LIMIT) {
      return { error: `Dàn ${nums.length} số cho ${total.toLocaleString("vi-VN")} bộ xiên ${k}, vượt giới hạn ${XIEN_LIMIT.toLocaleString("vi-VN")} bộ.` };
    }
    return { values: combinations(nums, k).map((c) => c.join(sep)), label: `Xiên ${k} từ ${nums.length} số`, joiner: "; " };
  }

  function normalizeHotLoto(text) {
    let s = String(text || "");
    s = s.replace(/\b\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?\b/g, "");
    s = s.replace(/ngày\s*\d{1,2}/gi, "").replace(/tháng\s*\d{1,2}/gi, "").replace(/năm\s*\d{4}/gi, "");
    s = s.replace(/\b20\d{2}\b/g, "");
    return [...new Set(s.replace(/\D/g, "").match(/\d{2}/g) || [])];
  }

  function criteriaSets(data, mode, hotText) {
    const c = data.criteria;
    const m = c.modes[mode] || c.modes[data.default_gan_mode];
    const sets = {
      lo_gan: c.lo_gan, lo_lt: c.lo_lt, de_gan: c.de_gan,
      lo_top: uniqueSorted(parseNums(hotText)),
      cham_gan: m.cham_gan, dau_gan: m.dau_gan, duoi_gan: m.duoi_gan, tong_gan: m.tong_gan,
    };
    for (const group of data.presets) for (const item of group.items) if (!(item.key in sets)) sets[item.key] = item.numbers;
    return sets;
  }

  const api = {
    ALL, XIEN_LIMIT, p2, parseNums, parseNumsStr, digitsOfText, bo, boSet, dauSet, duoiSet, tongSet, chamSet,
    b1, b2, b3, b4, b5, b6, ghep, reverseDan, randomDan, mucLevels, mucText, digitFrequency,
    d34Multiply, d34Overlap, d34Extract, extractText, nCk, combinations, xien, normalizeHotLoto, criteriaSets,
  };

  function mount() {
    const dataNode = document.getElementById("app-dan-data");
    const root = document.getElementById("app-dan-tool");
    if (!dataNode || !root) return;
    const DATA = JSON.parse(dataNode.textContent);
    const catalog = {};
    for (const group of DATA.presets) for (const item of group.items) catalog[item.key] = item;
    const output = document.getElementById("app-dan-output");
    const label = document.getElementById("app-dan-result-label");
    const status = document.getElementById("app-dan-status");
    const toGhep = document.getElementById("app-dan-to-ghep");
    let lastNumbers = null;
    const b5Order = [];

    const say = (text, bad) => {
      if (!status) return;
      status.textContent = text;
      status.classList.toggle("app-dan-status-bad", Boolean(bad));
    };

    const show = (result) => {
      if (result.error) {
        say(result.error, true);
        return;
      }
      let text;
      let count;
      let unit = "số";
      if (result.numbers) {
        text = result.numbers.map(p2).join(", ");
        count = result.numbers.length;
      } else if (result.values) {
        text = result.values.join(result.joiner || ", ");
        count = result.values.length;
        if (result.joiner) unit = "bộ";
      } else {
        text = result.text;
        count = result.count;
        unit = result.unit || "số";
      }
      if (output) output.value = text;
      if (label) label.textContent = `${result.label} · ${count.toLocaleString("vi-VN")} ${unit}`;
      lastNumbers = result.numbers || null;
      if (toGhep) toGhep.disabled = !lastNumbers;
      say(`Đã tạo: ${result.label} (${count.toLocaleString("vi-VN")} ${unit}).`, false);
    };

    const panelOf = (node) => node.closest("[data-tool]");
    const digitsIn = (panel, name) => [...panel.querySelectorAll(`[data-digits="${name}"] [data-digit][aria-pressed="true"]`)]
      .map((b) => Number(b.dataset.digit));
    const field = (panel, name) => panel.querySelector(`[data-field="${name}"]`);
    const textIn = (panel, name) => {
      const node = field(panel, name);
      return node ? node.value : "";
    };
    const refreshPicked = (box) => {
      const out = box.querySelector(".app-dan-picked");
      if (out) out.textContent = String(box.querySelectorAll('[data-digit][aria-pressed="true"]').length);
    };
    const press = (button, on) => button.setAttribute("aria-pressed", on ? "true" : "false");

    const ganMode = (panel) => {
      const select = field(panel, "gan-mode");
      return select ? select.value : DATA.default_gan_mode;
    };
    const chosenCriteria = (panel) => [...panel.querySelectorAll('[data-criterion][aria-pressed="true"]')]
      .map((b) => b.dataset.criterion);
    const describe = (panel, key) => {
      const box = panel.querySelector("[data-describe]");
      if (!box || !key) return;
      const sets = criteriaSets(DATA, ganMode(panel), textIn(panel, "hot"));
      const chip = panel.querySelector(`[data-criterion="${key}"]`);
      const name = chip ? chip.dataset.label || chip.textContent.trim() : key;
      const numbers = sets[key] || [];
      const titleNode = document.createElement("strong");
      titleNode.textContent = name;
      const body = document.createElement("span");
      body.textContent = numbers.length
        ? ` — sẽ loại ${numbers.length} số: ${numbers.map(p2).join(" ")}`
        : " — hiện không có số nào thuộc tiêu chí này.";
      box.replaceChildren(titleNode, body);
    };
    const refreshCriteriaLabels = (panel) => {
      const sets = criteriaSets(DATA, ganMode(panel), textIn(panel, "hot"));
      for (const chip of panel.querySelectorAll("[data-criterion]")) {
        const count = chip.querySelector(".app-dan-chip-count");
        if (count) count.textContent = String((sets[chip.dataset.criterion] || []).length);
      }
      const mode = DATA.gan_modes.find((m) => m.key === ganMode(panel));
      if (mode) {
        for (const node of panel.querySelectorAll("[data-gan-cham]")) node.textContent = String(mode.cham);
        for (const node of panel.querySelectorAll("[data-gan-khac]")) node.textContent = String(mode.khac);
      }
      const selected = panel.querySelector(".app-dan-selected");
      if (selected) selected.textContent = String(chosenCriteria(panel).length);
    };

    const TOOLS = {
      b1: (op, panel) => b1(op, { dau: digitsIn(panel, "dau"), duoi: digitsIn(panel, "duoi"), tong: digitsIn(panel, "tong"),
        bo: textIn(panel, "bo"), them: textIn(panel, "them"), boOut: textIn(panel, "bo-out") }),
      b2: (op, panel) => b2(op, { cham: digitsIn(panel, "cham"), tong: digitsIn(panel, "tong"),
        bo: textIn(panel, "bo"), them: textIn(panel, "them"), boOut: textIn(panel, "bo-out") }),
      b3: (op, panel) => b3(op, { cham: digitsIn(panel, "cham"), tong: digitsIn(panel, "tong"),
        bo: textIn(panel, "bo"), them: textIn(panel, "them"), boOut: textIn(panel, "bo-out") }),
      b4: (op, panel) => b4(op, { cham: digitsIn(panel, "cham"), them: textIn(panel, "them"), boOut: textIn(panel, "bo-out") }),
      b5: (op) => b5(op, b5Order, catalog),
      b6: (op, panel) => b6(textIn(panel, "goc"), chosenCriteria(panel), criteriaSets(DATA, ganMode(panel), textIn(panel, "hot"))),
      ghep: (op, panel) => ghep(op, textIn(panel, "d1"), textIn(panel, "d2")),
      muc: (op, panel) => {
        const text = textIn(panel, "muc");
        if (op === "random") {
          const numbers = randomDan(textIn(panel, "rand-n"));
          const box = field(panel, "muc");
          if (box) box.value = numbers.map(p2).join(",");
          return { numbers, label: `Ngẫu nhiên ${numbers.length} số` };
        }
        if (!parseNums(text).length && op !== "1d") return { error: "Nhập dàn số hai chữ số." };
        if (op === "union2d") return { numbers: uniqueSorted(parseNums(text)), label: "Hợp dàn 2D" };
        if (op === "2d") {
          const { levels, distinct } = mucLevels(text);
          return { text: mucText(levels), count: distinct, label: "Thống kê mức 2D" };
        }
        if (op === "1d") {
          const { rows, total } = digitFrequency(text);
          if (!total) return { error: "Nhập dãy có chữ số." };
          return { text: rows.map((r) => `${r.digit}: ${r.count}`).join("\n"), count: total, unit: "chữ số",
            label: `Tần suất chữ số (${rows.length} chữ số khác nhau)` };
        }
        throw new Error(`phép không hợp lệ: ${op}`);
      },
      d34: (op, panel) => {
        if (op === "multiply") return d34Multiply(textIn(panel, "c4"), textIn(panel, "c3"), textIn(panel, "goc"));
        if (op === "overlap3d") return d34Overlap("3d", "", textIn(panel, "cd"), textIn(panel, "de"));
        if (op === "overlap4d") return d34Overlap("4d", textIn(panel, "bc"), textIn(panel, "cd"), textIn(panel, "de"));
        if (op === "extract") {
          const result = d34Extract(textIn(panel, "tach"));
          if (result.error) return result;
          const count = result.sections.reduce((acc, s) => acc + s.lists.length, 0);
          return { text: extractText(result.sections), count, unit: "danh sách", label: "Tách dàn 3D/4D" };
        }
        throw new Error(`phép không hợp lệ: ${op}`);
      },
      xien: (op, panel) => {
        const checked = panel.querySelector('input[data-field="sep"]:checked');
        return xien(textIn(panel, "xien"), Number(op.slice(1)), checked ? checked.value : ",");
      },
    };

    const resetPanel = (panel) => {
      for (const node of panel.querySelectorAll("input[type=text], input[type=number], textarea")) node.value = "";
      for (const node of panel.querySelectorAll("[aria-pressed]")) press(node, false);
      for (const box of panel.querySelectorAll("[data-digits]")) refreshPicked(box);
      for (const node of panel.querySelectorAll("[data-bo-lookup]")) node.replaceChildren();
      for (const node of panel.querySelectorAll("[data-describe]")) node.replaceChildren();
      for (const node of panel.querySelectorAll("[data-count]")) node.textContent = "0 số";
      if (panel.dataset.tool === "b5") b5Order.length = 0;
      if (panel.dataset.tool === "b6") refreshCriteriaLabels(panel);
      say("Đã xoá dữ liệu nhập của thẻ này.", false);
    };

    const countGhep = (panel) => {
      for (const name of ["d1", "d2"]) {
        const out = panel.querySelector(`[data-count="${name}"]`);
        if (out) out.textContent = `${new Set(parseNums(textIn(panel, name))).size} số`;
      }
    };

    const lookupBo = (panel) => {
      const host = panel.querySelector("[data-bo-lookup]");
      if (!host) return;
      const raw = textIn(panel, "tra").trim();
      if (!/^\d{1,2}$/.test(raw)) {
        host.replaceChildren();
        return;
      }
      const members = bo(Number.parseInt(raw, 10));
      const intro = document.createElement("span");
      intro.className = "app-dan-lookup-intro";
      intro.textContent = `Bộ ${p2(Number.parseInt(raw, 10))}:`;
      const buttons = members.map((n) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "app-dan-chip";
        b.dataset.addBo = p2(n);
        b.textContent = p2(n);
        return b;
      });
      host.replaceChildren(intro, ...buttons);
    };

    root.addEventListener("click", (event) => {
      const target = event.target.closest("button");
      if (!target || !root.contains(target)) return;
      const panel = panelOf(target);
      if (target.dataset.digit !== undefined) {
        press(target, target.getAttribute("aria-pressed") !== "true");
        refreshPicked(target.closest("[data-digits]"));
        return;
      }
      if (target.dataset.pick) {
        const box = target.closest("[data-digits]");
        for (const b of box.querySelectorAll("[data-digit]")) {
          const d = Number(b.dataset.digit);
          const on = target.dataset.pick === "even" ? d % 2 === 0 : target.dataset.pick === "odd" ? d % 2 === 1 : false;
          press(b, on);
        }
        refreshPicked(box);
        return;
      }
      if (target.dataset.preset) {
        const key = target.dataset.preset;
        const on = target.getAttribute("aria-pressed") !== "true";
        press(target, on);
        const at = b5Order.indexOf(key);
        if (at >= 0) b5Order.splice(at, 1);
        if (on) b5Order.push(key);
        const selected = panel.querySelector(".app-dan-selected");
        if (selected) selected.textContent = String(b5Order.length);
        return;
      }
      if (target.dataset.criterion) {
        press(target, target.getAttribute("aria-pressed") !== "true");
        refreshCriteriaLabels(panel);
        describe(panel, target.dataset.criterion);
        return;
      }
      if (target.dataset.addBo) {
        const input = field(panel, "bo");
        if (input) input.value = input.value.trim() ? `${input.value.trim()} ${target.dataset.addBo}` : target.dataset.addBo;
        say(`Đã thêm ${target.dataset.addBo} vào ô bộ số.`, false);
        return;
      }
      if (target.dataset.normalize !== undefined) {
        const input = field(panel, "hot");
        const values = normalizeHotLoto(input ? input.value : "");
        if (!values.length) {
          say("Ô LOTO hot chưa có số nào.", true);
          return;
        }
        input.value = values.join(" ");
        refreshCriteriaLabels(panel);
        say(`Đã chuẩn hoá ${values.length} số LOTO hot.`, false);
        return;
      }
      if (target.dataset.sort) {
        const input = field(panel, target.dataset.sort);
        input.value = uniqueSorted(parseNums(input.value)).map(p2).join(" ");
        countGhep(panel);
        return;
      }
      if (target.dataset.clear) {
        field(panel, target.dataset.clear).value = "";
        countGhep(panel);
        return;
      }
      if (target.dataset.reverse !== undefined) {
        const numbers = reverseDan(textIn(panel, "d1"));
        if (!numbers.length) {
          say("Dàn 1 đang trống.", true);
          return;
        }
        field(panel, "d2").value = numbers.map(p2).join(", ");
        countGhep(panel);
        say("Đã đảo dàn 1 sang dàn 2.", false);
        return;
      }
      if (target.dataset.reset !== undefined) {
        resetPanel(panel);
        return;
      }
      if (target.dataset.run && panel) {
        show(TOOLS[panel.dataset.tool](target.dataset.run, panel));
      }
    });

    root.addEventListener("input", (event) => {
      const panel = panelOf(event.target);
      if (!panel) return;
      if (panel.dataset.tool === "ghep") countGhep(panel);
      if (event.target.dataset.field === "tra") lookupBo(panel);
      if (panel.dataset.tool === "b6") refreshCriteriaLabels(panel);
    });
    root.addEventListener("change", (event) => {
      const panel = panelOf(event.target);
      if (panel && panel.dataset.tool === "b6") refreshCriteriaLabels(panel);
    });
    root.addEventListener("focusin", (event) => {
      const chip = event.target.closest && event.target.closest("[data-criterion]");
      if (chip) describe(panelOf(chip), chip.dataset.criterion);
    });

    const tabs = [...root.querySelectorAll('[role="tab"]')];
    const select = (tab, focus) => {
      for (const t of tabs) {
        const on = t === tab;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.tabIndex = on ? 0 : -1;
        const panel = document.getElementById(t.getAttribute("aria-controls"));
        if (panel) panel.hidden = !on;
      }
      if (focus) tab.focus();
    };
    for (const tab of tabs) {
      tab.addEventListener("click", () => select(tab, false));
      tab.addEventListener("keydown", (event) => {
        const i = tabs.indexOf(tab);
        const moves = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 };
        if (!(event.key in moves)) return;
        event.preventDefault();
        select(tabs[(moves[event.key] + tabs.length) % tabs.length], true);
      });
    }
    const wanted = new URLSearchParams(window.location.search).get("xem");
    const initial = tabs.find((t) => t.dataset.tab === wanted);
    if (initial) select(initial, false);

    const copy = document.getElementById("app-dan-copy");
    if (copy) {
      copy.addEventListener("click", () => {
        if (!output || !output.value) {
          say("Chưa có kết quả để sao chép.", true);
          return;
        }
        const done = () => say("Đã sao chép kết quả.", false);
        const fallback = () => {
          output.focus();
          output.select();
          try {
            document.execCommand("copy");
            done();
          } catch {
            say("Trình duyệt chặn sao chép; hãy chọn và sao chép thủ công.", true);
          }
        };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(output.value).then(done, fallback);
        else fallback();
      });
    }
    if (toGhep) {
      toGhep.disabled = true;
      toGhep.addEventListener("click", () => {
        if (!lastNumbers) return;
        const panel = root.querySelector('[data-tool="ghep"]');
        const tab = tabs.find((t) => t.dataset.tab === "ghep-dan");
        if (!panel || !tab) return;
        field(panel, "d1").value = lastNumbers.map(p2).join(" ");
        countGhep(panel);
        select(tab, true);
        say("Đã đưa kết quả vào dàn 1.", false);
      });
    }
    const clear = document.getElementById("app-dan-clear");
    if (clear) {
      clear.addEventListener("click", () => {
        if (output) output.value = "";
        if (label) label.textContent = "Chưa có kết quả";
        lastNumbers = null;
        if (toGhep) toGhep.disabled = true;
        say("Đã xoá kết quả.", false);
      });
    }
    for (const panel of root.querySelectorAll('[data-tool="b6"]')) refreshCriteriaLabels(panel);
  }

  window.NumberTools = api;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();
