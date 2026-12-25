from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from core.paths import TEMPLATES
from forecast import self_study as study
from web import hub_ui as ui
from web.evidence_catalog import values_block
from web.page_output import write_page
from web.ui_theme import app_shell_close, app_shell_open, write_stylesheet

PAGE = "tu-hoc.html"
MODEL_REGISTRY = Path("evaluation") / "model_registry" / "registry.json"
KNOWLEDGE = Path("forecast") / "knowledge" / "kb.json"
MODES = ("de", "loto")
DIARY_DRAWS = 14
IDEA_ROWS = 10
FOUND_ROWS = 10
STATUS_ORDER = ("co-bang-chung", "theo-doi", "con-dau-hieu", "dang-kiem", "chua-du", "loai", "khong-giu")
POINT_DIGITS = {"de": 3, "loto": 2}
FOUND_STATUS = {
    "co-bang-chung": "Có bằng chứng", "con-dau-hieu": "Còn dấu hiệu", "dang-kiem": "Đang kiểm",
    "khong-giu": "Không giữ được",
}
DEPLOYMENT = {"production": "Đang dùng", "gated": "Cổng giữ lại", "shadow": "Chạy bóng"}
LEARNERS = ("online_hedge", "agents", "cage_bayes", "knowledge_base", "ml", "cau_keo", "stacking", "ensemble_weights",
            "calibration")
WIDTH, LEFT, RIGHT, TOP, BOTTOM = 720, 52, 14, 18, 30
LABEL_CHAR, LABEL_REACH = 13.5, 14
LABEL_SIDES = {"above": (-12, -23), "below": (21, 23)}
h = ui.h


def _json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def signed(value: float, digits: int) -> str:
    return ("+" if value >= 0 else "−") + ui.decimal(abs(value), digits)


def _minus(text: str) -> str:
    return text.replace("-", "−")


def styles() -> str:
    return '\n<style id="app-study-style">' + (TEMPLATES / "self_study.css").read_text(encoding="utf-8") + "</style>"


def table(label: str, columns: list[str], rows: list[str], *, kind: str = "") -> str:
    head = "".join(f'<th scope="col">{h(c)}</th>' for c in columns)
    attr = f' data-kind="{h(kind)}"' if kind else ""
    return (f'<div class="app-hub-table-wrap" tabindex="0" role="region" aria-label="{h(label)}">'
            f'<table class="app-hub-table app-study-table"{attr}><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def row(first: str, cells: list[str], *, ident: str = "") -> str:
    attr = f' data-evidence-row="{h(ident)}"' if ident else ""
    return f'<tr{attr}><th scope="row">{first}</th>' + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


def note(text: str) -> str:
    return f'<p class="app-hub-note" data-evidence-split>{h(text)}</p>'


def reading(text: str) -> str:
    return f'<p class="app-study-reading" data-evidence-split>{h(text)}</p>'


def pill(status: str, label: str) -> str:
    return f'<span class="app-study-status" data-status="{h(status)}">{h(label)}</span>'


def more(label: str, body: str) -> str:
    return f'<details class="app-study-more"><summary>{h(label)}</summary>{body}</details>'


def folded(label: str, columns: list[str], rows: list[str], shown: int, what: str) -> str:
    rest = rows[shown:]
    return table(label, columns, rows[:shown]) + (
        more(f"Xem {len(rest)} {what} còn lại", table(f"{label}, phần còn lại", columns, rest)) if rest else "")


def _years(dates: list[str]) -> list[tuple[int, str]]:
    return [(i, day[:4]) for i, day in enumerate(dates) if i and day[:4] != dates[i - 1][:4]]


def label_side(end: float, points: list[float], rules: list[float], labels: list[float]) -> str:
    def crossed(side: str) -> tuple[int, int, int]:
        middle = end + LABEL_SIDES[side][1]
        return (sum(abs(v - middle) < 2 * LABEL_REACH for v in labels), sum(abs(v - middle) <= LABEL_REACH for v in points),
                sum(abs(v - middle) <= LABEL_REACH for v in rules))

    return min(LABEL_SIDES, key=crossed)


def line_chart(dates: list[str], series: list[tuple[str, list[float], str]], *, label: str, ticks: list[tuple[float, str]],
               scale, reference: tuple[float, str], height: int = 280) -> str:
    n = len(dates)
    if n < 2:
        return '<p class="app-hub-empty">Chưa đủ lịch sử để vẽ.</p>'
    values = [scale(v) for _, line, _ in series for v in line] + [scale(v) for v, _ in ticks]
    low, high = min(values), max(values)

    def x(i: int) -> float:
        return round(LEFT + i * (WIDTH - LEFT - RIGHT) / (n - 1), 1)

    def y(v: float) -> float:
        return round(height - BOTTOM - (scale(v) - low) * (height - BOTTOM - TOP) / (high - low), 1)

    base = y(reference[0])
    out = [f'<line class="app-study-grid" x1="{LEFT}" y1="{y(v)}" x2="{WIDTH - RIGHT}" y2="{y(v)}"/>'
           f'<text class="app-study-axis" x="{LEFT - 8}" y="{y(v) + 4}" text-anchor="end">{h(text)}</text>'
           for v, text in ticks]
    out += [f'<text class="app-study-axis" data-minor="{"true" if k % 3 else "false"}" x="{x(i)}" y="{height - 8}" '
            f'text-anchor="middle">{year}</text>' for k, (i, year) in enumerate(_years(dates))]
    out.append(f'<line class="app-study-reference" x1="{LEFT}" y1="{base}" x2="{WIDTH - RIGHT}" y2="{base}"/>'
               f'<text class="app-study-reference-label" x="{LEFT + 6}" y="{round(base - 7, 1)}">{h(reference[1])}</text>')
    rules, labels = [y(v) for v, _ in ticks] + [base], []
    for mode, line, text in series:
        points, end = " ".join(f"{x(i)},{y(v)}" for i, v in enumerate(line)), y(line[-1])
        under = [i for i in range(n) if x(i) >= WIDTH - RIGHT - LABEL_CHAR * len(text)]
        side = label_side(end, [y(other[i]) for _, other, _ in series for i in under], rules, labels)
        labels.append(end + LABEL_SIDES[side][1])
        out.append(f'<g data-tone="{mode}"><polyline class="app-study-line" points="{points}"/>'
                   f'<circle class="app-study-end" cx="{x(n - 1)}" cy="{end}" r="4.5"/>'
                   f'<text class="app-study-end-label" data-side="{side}" x="{WIDTH - RIGHT}" '
                   f'y="{round(end + LABEL_SIDES[side][0], 1)}" text-anchor="end">{h(text)}</text></g>')
    return f'<svg class="app-study-chart" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{h(label)}">{"".join(out)}</svg>'


def precision_chart(summary: dict) -> str:
    curves = {mode: summary["modes"][mode]["curve"] for mode in MODES}
    large = summary["config"]["large"]
    series = [(mode, [max(v, 1e-4) for v in curves[mode]["margin"]],
               f"{study.MODE_NAME[mode]} ±{ui.pct(curves[mode]['margin'][-1], 1)}") for mode in MODES]
    top = max(max(line) for _, line, _ in series)
    ticks = [(v, ui.pct(v, 0)) for v in (0.01, 0.02, 0.05, 0.1, 0.2, 0.4) if v < 1.5 * top]
    chart = line_chart(curves["de"]["dates"], series, label="Sai số của một căn cứ qua các năm, thang logarit",
                       ticks=ticks, scale=math.log, reference=(large, f"mức cần đạt {ui.pct(large, 0)}"))
    text = (f"Trục đứng: sai số trung vị của tỉ lệ về (khoảng 95%), tính theo phần trăm của mức chọn bừa; thang logarit. Càng "
            f"nhiều kỳ, sai số càng nhỏ. Từ {ui.day(curves['de']['dates'][0])} đến {ui.day(curves['de']['dates'][-1])}, "
            + " và ".join(f"{study.MODE_NAME[mode]} từ ±{ui.pct(curves[mode]['margin'][0], 1)} xuống "
                          f"±{ui.pct(curves[mode]['margin'][-1], 1)}" for mode in MODES) + ".")
    return f'<figure class="app-hub-figure">{chart}<figcaption data-evidence-split>{h(text)}</figcaption></figure>'


def gain_chart(summary: dict) -> str:
    curves = {mode: summary["modes"][mode]["curve"] for mode in MODES}
    series = [(mode, curves[mode]["gain"], f"{study.MODE_NAME[mode]} {signed(curves[mode]['gain'][-1], 2)}") for mode in MODES]
    values = [v for _, line, _ in series for v in line]
    span = max(max(values), 0.0) - min(min(values), 0.0)
    step = next(s for s in (0.5, 1, 2, 5, 10, 20, 50, 100, 1000) if span / s <= 6)
    ticks = [(k * step, _minus(ui.decimal(k * step, 1 if step < 1 else 0)))
             for k in range(math.floor(min(min(values), 0.0) / step), math.ceil(max(max(values), 0.0) / step) + 1)]
    chart = line_chart(curves["de"]["dates"], series, label="Điểm cộng dồn của bộ học so với dự báo đều, đơn vị nat",
                       ticks=ticks, scale=float, reference=(0.0, "dự báo đều"))
    text = ("Trục đứng: tổng log-loss tiết kiệm được so với dự báo đều, đơn vị nat, cộng dồn từ kỳ "
            f"{ui.day(curves['de']['dates'][0])}. Trên 0 là hơn dự báo đều; đường nằm ngang là không học thêm được gì để dự báo.")
    return f'<figure class="app-hub-figure">{chart}<figcaption data-evidence-split>{h(text)}</figcaption></figure>'


def experience_chart(block: dict, mode: str) -> str:
    cohorts = block["experience"]["cohorts"]
    if len(cohorts) < 2:
        return ""
    height, n = 240, len(cohorts)
    values = [0.0, *(c["z_before"] for c in cohorts), *(c["z_after"] for c in cohorts)]
    low, high = math.floor(min(values)), math.ceil(max(values))

    def x(i: int) -> float:
        return round(LEFT + (i + 0.5) * (WIDTH - LEFT - RIGHT) / n, 1)

    def y(v: float) -> float:
        return round(height - BOTTOM - (v - low) * (height - BOTTOM - TOP) / (high - low), 1)

    out = [f'<line class="{"app-study-reference" if v == 0 else "app-study-grid"}" x1="{LEFT}" y1="{y(v)}" '
           f'x2="{WIDTH - RIGHT}" y2="{y(v)}"/>'
           f'<text class="app-study-axis" x="{LEFT - 8}" y="{y(v) + 4}" text-anchor="end">{_minus(str(v))}</text>'
           for v in range(low, high + 1)]
    for i, c in enumerate(cohorts):
        out.append(f'<line class="app-study-drop" x1="{x(i)}" y1="{y(c["z_before"])}" x2="{x(i)}" y2="{y(c["z_after"])}"/>'
                   f'<circle class="app-study-before" cx="{x(i)}" cy="{y(c["z_before"])}" r="5"/>'
                   f'<circle class="app-study-after" cx="{x(i)}" cy="{y(c["z_after"])}" r="5"/>'
                   f'<text class="app-study-axis" data-minor="{"true" if i % 3 else "false"}" x="{x(i)}" y="{height - 8}" '
                   f'text-anchor="middle">{c["from"][:4]}</text>')
    label = f"{study.MODE_NAME[mode]}: z trung bình của các giả thuyết đẹp nhất lúc chọn và trong các kỳ sau đó"
    legend = ('<ul class="app-hub-legend app-study-legend"><li data-mark="before"><i aria-hidden="true"></i>lúc chọn, trên quá khứ</li>'
              '<li data-mark="after"><i aria-hidden="true"></i>các kỳ sau khi chọn</li></ul>')
    return (f'<figure class="app-hub-figure" data-tone="{mode}"><svg class="app-study-chart" viewBox="0 0 {WIDTH} {height}" '
            f'role="img" aria-label="{h(label)}">{"".join(out)}</svg>{legend}'
            f'<figcaption>{h("Mỗi cột là một đợt chọn; trục đứng là z trung bình, tính theo chiều của hiệu ứng lúc chọn.")}'
            "</figcaption></figure>")


def diary(rows: list[dict], launched: str) -> str:
    out = []
    for r in reversed(rows[-DIARY_DRAWS:]):
        new = [f"{study.MODE_NAME[mode]}: {study.describe(mode, r[f'new_{mode}'])}" for mode in MODES if r[f"new_{mode}"]]
        out.append(row(h(ui.day(r["date"])), [
            "trúng" if r["hits_de"] == "1" else "trượt",
            f"{h(r['hits_loto'])} số, chọn bừa {ui.decimal(float(r['base_loto']), 1)}",
            f"{h(r['settled_de'])} · {h(r['settled_loto'])}",
            f"±{ui.pct(float(r['margin_de']), 1)} · ±{ui.pct(float(r['margin_loto']), 2)}",
            h("; ".join(new)) if new else "—",
        ]))
    body = table("Nhật ký học các kỳ gần nhất", [
        "Kỳ", f"{study.TOP} số đầu bảng ĐB", f"{study.TOP} số đầu bảng LOTO về", "Căn cứ đã rõ (ĐB · LOTO)", "Sai số (ĐB · LOTO)",
        "Giả thuyết mới"], out, kind="days")
    rebuilt = sum(r["phase"] == "dung-lai" for r in rows[-DIARY_DRAWS:])
    text = (f"Sổ ghi mỗi tối từ kỳ sau {ui.day(launched)}." if not rebuilt else
            f"Các kỳ tới {ui.day(launched)} được dựng lại từ sổ kết quả, mỗi kỳ chỉ dùng dữ liệu trước nó; từ kỳ sau đó là sổ ghi "
            "mỗi tối, không sửa lại.")
    return body + note(text)


def idea_label(status: str, large: float) -> str:
    return {"co-bang-chung": "Có bằng chứng", "theo-doi": "Đáng theo dõi", "chua-du": "Chưa đủ dữ liệu",
            "loai": f"Hơn kém dưới {ui.pct(large, 0)}"}[status]


def idea_table(summary: dict, mode: str) -> tuple[str, list[tuple[str, dict]]]:
    block, large = summary["modes"][mode], summary["config"]["large"]
    base, name, rows, entries = block["base"], study.MODE_NAME[mode], [], []
    for item in sorted(block["ideas"], key=lambda r: (STATUS_ORDER.index(r["status"]), -abs(r["z"]))):
        ident = f"study-{mode}-{item['key']}"
        pro = item["prospective"]
        rows.append(row(f"{h(item['subject'][0].upper() + item['subject'][1:])}<small>{h(item['group'])}</small>", [
            pill(item["status"], idea_label(item["status"], large)), f"<b>{ui.pct(item['rate'])}</b>",
            f"{ui.pct(item['rate_low'])} – {ui.pct(item['rate_high'])}", ui.pct(item["reach"], 1),
        ], ident=ident))
        entries.append((ident, {
            "title": f"{name} · {item['subject']}",
            "sources": [{"title": "Sổ kết quả đã lưu",
                         "snippet": f"{ui.count(block['walk']['draws'])} kỳ từ {ui.day(block['walk']['from'])} đến "
                                    f"{ui.day(summary['as_of'])}."}],
            "reasoningTrace": {"steps": [
                "Trước mỗi kỳ, 100 số được chấm theo căn cứ này chỉ bằng các kỳ đã quay; hiệu ứng đo trên mọi số, không riêng "
                f"{study.TOP} số đầu bảng.",
                f"{study.TOP} số đứng đầu về {ui.pct(item['rate'])}, khoảng 95% từ {ui.pct(item['rate_low'])} đến "
                f"{ui.pct(item['rate_high'])}; chọn bừa về {ui.pct(base)}.",
                f"Trên toàn lịch sử z = {signed(item['z'], 2)}; {len(block['ideas'])} căn cứ được thử cùng lúc nên một z đơn lẻ "
                "quanh 2 là bình thường.",
                f"Trên {ui.count(pro['draws'])} kỳ sau {ui.day(summary['launched_on'])}: e cao nhất "
                f"{study.e_text(pro['log10_peak'])}, ngưỡng {study.e_text(pro['log10_threshold'])}.",
            ]},
        }))
    head = ["Căn cứ", "Kết luận", f"{study.TOP} số đứng đầu về", "Khoảng 95%", "Hơn kém tối đa"]
    what = (f"Đặc Biệt rơi vào {study.TOP} số ấy" if mode == "de" else "một số trong nhóm ấy có về LOTO")
    text = (f"«{study.TOP} số đứng đầu về» là xác suất {what}; chọn bừa là {ui.pct(base)}. «Hơn kém tối đa» là đầu xa nhất của "
            "khoảng 95% so với chọn bừa. Xếp theo độ lệch đo được, lớn trước. Bấm một con số để xem căn cứ của nó.")
    return folded(f"Kiến thức về {name}", head, rows, IDEA_ROWS, "căn cứ") + note(text), entries


def found_block(block: dict, mode: str) -> str:
    items = sorted(reversed(block["found"]), key=lambda r: STATUS_ORDER.index(r["status"]))
    if not items:
        return ""
    rows = [row(h(item["text"]), [
        pill(item["status"], FOUND_STATUS[item["status"]]), signed(item["z_after"], 2) if item["draws_after"] else "—",
        ui.count(item["draws_after"]), signed(item["z"], 2), h(ui.day(item["registered_at"])),
    ]) for item in items]
    return folded(f"Giả thuyết {study.MODE_NAME[mode]}", [
        "Giả thuyết", "Kết quả", "z trên kỳ sau", "Số kỳ đã kiểm", "z lúc ghi nhận", "Ghi nhận"], rows, FOUND_ROWS, "giả thuyết")


def experience_block(block: dict, mode: str) -> str:
    cohorts = block["experience"]["cohorts"]
    if not cohorts:
        return ""
    rows = [row(h(ui.day(c["from"])), [h(ui.day(c["to"])), ui.decimal(c["z_before"], 2), signed(c["z_after"], 2),
                                       f"{c['same_side']}/{c['count']}"]) for c in cohorts]
    name = study.MODE_NAME[mode]
    return experience_chart(block, mode) + more(f"Xem bảng số {name}", table(
        f"Kinh nghiệm {name} theo từng đợt", ["Chọn sau kỳ", "Kiểm tới kỳ", "z trung bình lúc chọn", "z trung bình sau đó",
                                              "Còn cùng chiều"], rows))


def forecast_table(summary: dict, mode: str) -> str:
    block, digits = summary["modes"][mode], POINT_DIGITS[mode]
    rows = []
    for item in block["next"]:
        why = "; ".join(f"{r['text']} ({signed(100 * r['delta'], digits)})" for r in item["reasons"])
        rows.append(row(f"<b>{h(item['number'])}</b>", [
            ui.pct(item["p"], digits), signed(100 * (item["p"] - block["base_one"]), digits), h(why)]))
    return table(f"{study.TOP} số {study.MODE_NAME[mode]} đứng đầu kỳ {ui.day(summary['target_date'])}",
                 ["Số", "Xác suất", "Chênh (điểm %)", "Căn cứ góp nhiều nhất"], rows, kind="numbers")


def learner_rows(registry: dict | None) -> list[str]:
    out = []
    for entry in (registry or {}).get("models", []):
        parts = entry["model_id"].split("/")
        if parts[0] != "xsmb" or parts[1] not in LEARNERS:
            continue
        training = entry.get("training") or {}
        draws = next((training[key] for key in ("settled_draws", "draws", "history_days", "days_used") if training.get(key)), None)
        through = next((training[key] for key in ("history_through", "data_through", "source_date", "trained_through_date")
                        if training.get(key)), None)
        mode = f" · {study.MODE_NAME[entry['mode']]}" if entry.get("mode") in study.MODE_NAME else ""
        reason = entry.get("deployment_reason") or ""
        out.append((LEARNERS.index(parts[1]), entry.get("mode") != "de", row(h(entry["role"] + mode), [
            pill(entry["deployment"], DEPLOYMENT.get(entry["deployment"], entry["deployment"])),
            f"{ui.count(draws)} kỳ" if draws else "—", h(ui.day(through)) if through else "—",
            h(reason[:1].upper() + reason[1:]),
        ])))
    return [text for _, _, text in sorted(out, key=lambda item: item[:2])]


def knowledge_note(kb: dict | None) -> str:
    rules = [r for r in (kb or {}).get("rules", []) if r.get("kind") == "lag"]
    if not rules:
        return ""
    best = max(rules, key=lambda r: r["prospective"]["e_max"] / r["threshold_e"])
    done = sum(r["status"] == "co-bang-chung" for r in rules)
    verdict = f"{done} luật đã có bằng chứng." if done else "Chưa luật nào có bằng chứng."
    return note(f"Kho tri thức giữ {len(rules)} luật dạng «số này về → số kia về kỳ sau», ghi nhận theo {len(kb['batches'])} lô từ "
                f"{ui.day(kb['batches'][0]['registered_at'])}. Luật tiến xa nhất là «{best['text']}»: e cao nhất "
                f"{ui.decimal(best['prospective']['e_max'], 2)}, ngưỡng {ui.count(best['threshold_e'])}. {verdict}")


def guide(summary: dict) -> str:
    large, config = ui.pct(summary["config"]["large"], 0), summary["config"]
    items = [
        ("Căn cứ", "Một cách chấm điểm 100 số trước kỳ quay: vắng lâu, về nhiều, vừa về, số lộn, bóng, chạm Đặc Biệt, cầu vị trí…"),
        (f"{study.TOP} số đứng đầu về", "Ước lượng từ mọi số của mọi kỳ đã học rồi quy về mười số điểm cao nhất, nên chắc hơn việc "
                                        "đếm riêng mười số ấy."),
        ("Khoảng 95%", "Khoảng tin cậy dùng được ở mọi thời điểm: xem mỗi ngày không làm nó sai."),
        ("Đã rõ", f"Cả khoảng 95% nằm trong ±{large} quanh mức chọn bừa: "
                  + "; ".join(f"{study.MODE_NAME[mode]} từ {ui.pct(study.base_rate(mode) * (1 - config['large']))} đến "
                              f"{ui.pct(study.base_rate(mode) * (1 + config['large']))}" for mode in MODES)
                  + ". Căn cứ ấy khó hơn hay kém chọn bừa nhiều hơn thế."),
        ("Giả thuyết ghép", f"Hai căn cứ khác nhóm cùng chỉ vào một số, hoặc một căn cứ chỉ tính riêng một thứ trong tuần. Mỗi kỳ "
                            f"bộ học ghi nhận nhiều nhất một giả thuyết Đặc Biệt và một giả thuyết LOTO có |z| từ "
                            f"{ui.decimal(config['min_z'], 1)}, rồi chỉ chấm chúng bằng các kỳ sau ngày ghi nhận."),
        ("z", "Số độ lệch chuẩn cách mức chọn bừa. Dấu + là số được chỉ tới về nhiều hơn; ở cột «kỳ sau», dấu + là còn đúng chiều "
              "lúc ghi nhận."),
        ("Còn dấu hiệu", "z trên các kỳ sau từ 1,96 trở lên. Nhiều giả thuyết dùng chung một căn cứ nên hay cùng đúng, cùng sai: vài "
                         "giả thuyết còn dấu hiệu chưa phải bằng chứng."),
        ("Bằng chứng trên kỳ mới", f"Chỉ tính kỳ sau {ui.day(summary['launched_on'])}. Mỗi căn cứ và giả thuyết có ngưỡng e riêng, đặt "
                                   "trước. Cộng cả hai loại, mọi giả thuyết ghi nhận về sau và dự báo trộn, xác suất báo nhầm dù chỉ "
                                   f"một lần không quá {ui.pct(summary['alpha'], 1)}."),
        ("Kinh nghiệm", f"Cứ một năm, lấy {study.COHORT_TOP} giả thuyết đẹp nhất tính tới hôm ấy và xem chúng làm được gì trong "
                        "một năm sau."),
        ("nat", "Đơn vị log-loss. Hơn dự báo đều 1 nat nghĩa là bộ học gán cho các kết quả đã về xác suất gấp 2,72 lần dự báo đều."),
    ]
    terms = "".join(f"<div><dt>{h(t)}</dt><dd>{h(d)}</dd></div>" for t, d in items)
    return f'<details class="app-hub-guide" id="app-study-guide"><summary>Cách đọc trang</summary><dl>{terms}</dl></details>'


def kpis(summary: dict) -> str:
    modes, launched = summary["modes"], ui.day(summary["launched_on"])
    ideas = {mode: modes[mode]["ideas"] for mode in MODES}
    found = {mode: modes[mode]["found"] for mode in MODES}
    settled = {mode: sum(item["settled"] for item in ideas[mode]) for mode in MODES}
    proven = sum(item["status"] == "co-bang-chung" for mode in MODES for item in [*ideas[mode], *found[mode]])
    lost = sum(item["status"] == "khong-giu" for mode in MODES for item in found[mode])
    kept = [ui.pct(max(modes[mode]["experience"]["kept"], 0.0), 0) for mode in MODES]
    names = " · ".join(study.MODE_NAME[mode] for mode in MODES)
    each = ", ".join(f"{study.MODE_NAME[mode]} {settled[mode]}/{len(ideas[mode])}" for mode in MODES)
    return ('<div class="app-hub-kpis">'
            + ui.kpi("Dữ liệu", ui.count(modes["loto"]["draws"]), f"kỳ quay, {ui.count(modes['loto']['observations'])} con LOTO đã đọc")
            + ui.kpi("Kiến thức", f"{sum(settled.values())}<small>/{sum(len(rows) for rows in ideas.values())}</small>",
                     f"căn cứ đã rõ là hơn kém chọn bừa dưới {ui.pct(summary['config']['large'], 0)}: {each}")
            + ui.kpi("Giả thuyết", ui.count(sum(len(rows) for rows in found.values())),
                     f"bộ học tự tìm; {ui.count(lost)} đã không giữ được hiệu ứng")
            + ui.kpi("Kinh nghiệm", f"{kept[0]}<small> · {kept[1]}</small>", f"phần hiệu ứng đẹp còn giữ được sau một năm ({names})")
            + ui.kpi("Bằng chứng", ui.count(proven),
                     f"căn cứ đạt ngưỡng trên {ui.count(modes['loto']['prospective']['draws'])} kỳ sau {launched}")
            + "</div>")


def render(summary: dict, journal: list[dict], registry: dict | None, kb: dict | None) -> str:
    words, modes = summary["reading"], summary["modes"]
    proven = any(item["status"] == "co-bang-chung" for mode in MODES for item in [*modes[mode]["ideas"], *modes[mode]["found"]])
    hero = ui.hero(
        eyebrow="DỰ BÁO · TỰ HỌC", title="Tự học hằng ngày",
        lead="Sau mỗi kỳ quay, bộ học đọc lại toàn bộ sổ kết quả, chấm lại từng căn cứ chọn số quen thuộc, tự tìm giả thuyết mới rồi "
             "kiểm chúng bằng các kỳ sau. Trang này ghi nó đã biết gì, chắc tới đâu và hôm nay học thêm được gì.",
        meta=[f"Học tới kỳ {ui.day(summary['as_of'])}", f"Dự báo kỳ {ui.day(summary['target_date'])}",
              f"Bằng chứng tính từ kỳ sau {ui.day(summary['launched_on'])}"],
        verdict=f'<p class="app-hub-kicker">Kết luận từ số đo</p><p data-evidence-split>{h(words["conclusion"])}</p>',
        tone="signal" if proven else "",
    )
    nav = ui.jump([("app-study-today", "Hôm nay", ""), ("app-study-knowledge", "Kiến thức", ""),
                   ("app-study-found", "Giả thuyết", ""), ("app-study-experience", "Kinh nghiệm", ""),
                   ("app-study-forecast", "Dự báo", ""), ("app-study-others", "Bộ học khác", "")])
    entries: list[tuple[str, dict]] = []
    groups = {"knowledge": "", "found": "", "experience": "", "forecast": ""}
    for mode in MODES:
        name = study.MODE_NAME[mode]
        ideas, values = idea_table(summary, mode)
        entries += values
        parts = {
            "knowledge": reading(words[f"knowledge_{mode}"]) + ideas,
            "found": reading(words[f"found_{mode}"]) + found_block(modes[mode], mode),
            "experience": reading(words[f"experience_{mode}"]) + experience_block(modes[mode], mode),
            "forecast": reading(words[f"forecast_{mode}"]) + forecast_table(summary, mode),
        }
        for key, body in parts.items():
            groups[key] += f'<div data-tone="{mode}">' + ui.group(name, "", body, ident=f"app-study-{key}-{mode}") + "</div>"
    consistent = "" if summary["journal_consistent"] else note(
        "Sổ nhật ký không khớp phép tính lại: lịch sử kết quả hoặc cách tính đã đổi sau khi ghi. Cần kiểm tra trước khi tin các "
        "con số của trang.")
    others = learner_rows(registry)
    sections = (
        ui.section("app-study-today", "01", "Hôm nay học được gì", "Một dòng cho mỗi kỳ quay, ghi ngay sau khi có kết quả.",
                   reading(words["today"]) + consistent + diary(journal, summary["launched_on"]))
        + ui.section("app-study-knowledge", "02", "Kiến thức tích luỹ",
                     "Mỗi căn cứ chọn số quen thuộc thật ra về bao nhiêu, và ta chắc tới đâu.",
                     precision_chart(summary) + groups["knowledge"])
        + ui.section("app-study-found", "03", "Giả thuyết tự tìm",
                     "Bộ học tự ghép căn cứ, đóng băng giả thuyết rồi chấm bằng các kỳ quay sau.", groups["found"])
        + ui.section("app-study-experience", "04", "Kinh nghiệm",
                     "Kết quả đẹp trên quá khứ giữ được bao nhiêu khi gặp các kỳ sau.", groups["experience"])
        + ui.section("app-study-forecast", "05", "Dự báo của bộ học",
                     "Trộn mọi căn cứ và giả thuyết theo thành tích, kèm cận chặn mức thua dự báo đều. Đang chạy bóng.",
                     gain_chart(summary) + groups["forecast"])
        + ui.section("app-study-others", "06", "Các bộ học khác của hệ thống", "Học tới kỳ nào và đang được dùng ở mức nào.",
                     (table("Các bộ học", ["Bộ học", "Trạng thái", "Đã học", "Tới ngày", "Vì sao"], others, kind="learners") if others
                      else '<p class="app-hub-empty">Chưa có sổ đăng ký mô hình.</p>') + knowledge_note(kb))
    )
    return (
        ui.head("Tự học hằng ngày — Phân tích XSMB", styles()) + '<body class="app-hub-page">\n' + app_shell_open(PAGE, wide=True)
        + f'<div class="app-hub" data-hub="study">{hero}{kpis(summary)}{nav}{sections}{guide(summary)}{values_block(entries)}'
        + ui.footer(f"Dữ liệu đến {ui.day(summary['as_of'])}. Mọi con số và câu kết luận in từ sổ của bộ học.")
        + "</div>" + app_shell_close(PAGE) + "\n</body>\n</html>\n"
    )


def build(data_dir: Path, docs_dir: Path) -> Path | None:
    summary = _json(data_dir / study.OUT)
    if summary is None:
        print("Chưa có sổ của bộ tự học — bỏ qua trang.")
        return None
    write_stylesheet(docs_dir)
    out = docs_dir / PAGE
    write_page(out, render(summary, study.read_journal(data_dir / study.JOURNAL), _json(data_dir / MODEL_REGISTRY),
                           _json(data_dir / KNOWLEDGE)))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--docs-dir", default="docs")
    args = parser.parse_args(argv)
    print("Wrote:", build(Path(args.data_dir), Path(args.docs_dir)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
