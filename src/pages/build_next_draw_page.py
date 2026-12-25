from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd

from core.paths import TEMPLATES
from core.xsmb_domain import LOTO_BASELINE_RATE
from web import hub_ui as ui
from web.evidence_catalog import values_block
from web.page_output import write_page
from web.ui_theme import app_shell_close, app_shell_open, write_stylesheet

PAGE = "du-doan-ky-toi.html"
BOARD_DIR = Path("evaluation") / "prediction_board"
RECORD = Path("evaluation") / "board_record" / "record.json"
WEEKDAY = Path("stats") / "weekday" / "weekday_loto_summary.json"
CONDITIONAL = Path("stats") / "conditional"
RULES = Path("forecast") / "special_rules" / "latest.json"
CONSENSUS_MAX_NUMBERS = 2
VN = "Asia/Ho_Chi_Minh"
h = ui.h

SECTIONS: tuple[tuple[str, str, str, tuple[tuple[str, str, tuple[str, ...]], ...]], ...] = (
    ("de", "Đặc Biệt", "Hai số cuối giải Đặc Biệt của kỳ tới.", (
        ("Mô hình xác suất",
         "Mỗi mô hình cho xác suất từng số 00–99; khi chưa có kỹ năng đã kiểm, xác suất co về nền 1%.",
         ("ensemble-de", "cau-keo-de", "ml-de", "agents-de")),
        ("Soi cầu",
         "Danh sách dựng từ cặp vị trí chữ số trên bảng kết quả; mỗi mục kèm số cầu hoặc số ngày cầu chạy.",
         ("best-db", "bridge-dac-biet", "bridge-dac-biet-theo-thu", "bridge-bo-so", "path-de-stable",
          "path-de-active")),
        ("Dàn số",
         "Mỗi mục là một dàn hai số cuối do một phương pháp chọn từ gan, tần suất và thứ trong tuần. Bấm một mục để xem "
         "đủ các số của dàn và thành tích đi tiến của phương pháp.",
         ("special-methods",)),
    )),
    ("loto", "LOTO", "Hai số cuối của 27 giải kỳ tới.", (
        ("Mô hình xác suất",
         f"Xác suất về ít nhất một nháy; nền khi quay công bằng là {ui.pct(LOTO_BASELINE_RATE)}.",
         ("ensemble-loto", "cau-keo-loto", "ml-loto", "agents-loto")),
        ("Nhiều nháy và xiên",
         "Con về từ hai nháy và cặp cùng về; xác suất chọn bừa của chính sự kiện ấy nhỏ hơn nhiều.",
         ("vip", "xien")),
        ("Soi cầu",
         "Danh sách dựng từ cặp vị trí chữ số; mục gộp số với số lộn được chấm theo nháy cộng gộp hai chiều.",
         ("best-lo", "best-nhay2", "bridge-loto", "bridge-hai-nhay", "bridge-bach-thu", "bridge-loto-theo-thu",
          "path-loto-active", "path-loto-stable")),
    )),
)
EXTRA: tuple[str, ...] = ("fun-draw",)
SECTION_OF_KIND = {"de": "de", "loto": "loto", "loto2": "loto", "pair": "loto"}


def placed_ids() -> list[str]:
    return [i for _, _, _, groups in SECTIONS for _, _, ids in groups for i in ids] + list(EXTRA)


def _json(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def last_draw(data_dir: Path) -> tuple[str, str]:
    path = data_dir / "xsmb.csv"
    if not path.exists():
        return "", ""
    frame = pd.read_csv(path, dtype=str, usecols=["date", "special"]).dropna()
    if frame.empty:
        return "", ""
    frame = frame.sort_values("date", kind="stable")
    return str(frame["date"].iloc[-1]), str(frame["special"].iloc[-1]).strip()


def special_history(data_dir: Path) -> list[str]:
    path = data_dir / "xsmb.csv"
    if not path.exists():
        return []
    frame = pd.read_csv(path, dtype=str, usecols=["date", "special"]).dropna()
    return [str(s).strip().zfill(5)[-2:] for s in frame.sort_values("date", kind="stable")["special"]]


def load_board(data_dir: Path, after: str) -> dict | None:
    folder = data_dir / BOARD_DIR
    if not folder.exists():
        return None
    for path in sorted(folder.glob("*.json"), reverse=True):
        board = _json(path)
        if not board or str(board.get("target_date", "")) != path.stem:
            continue
        return board if not after or path.stem > after else None
    return None


def rule_text(rule: dict) -> str:
    on, numbers = rule.get("on"), rule.get("numbers") or []
    if on == "special_digit":
        return "Mục trúng khi hàng chục hoặc hàng đơn vị của Đặc Biệt là một trong các chữ số chạm."
    if on == "special":
        if len(numbers) == 1:
            return "Số trúng khi hai số cuối Đặc Biệt đúng là số ấy."
        if len(numbers) == 2:
            return "Mục trúng khi hai số cuối Đặc Biệt là số hoặc số lộn của nó."
        return f"Mục trúng khi hai số cuối Đặc Biệt thuộc nhóm {len(numbers)} số của mục."
    if rule.get("all"):
        return "Cặp trúng khi cả hai số cùng về trong 27 giải."
    need = int(rule.get("need", 1))
    nhay = "ít nhất một nháy" if need == 1 else "từ hai nháy"
    if len(numbers) == 2:
        return f"Mục trúng khi số và số lộn cộng gộp về {nhay} trong 27 giải."
    return f"Số trúng khi về {nhay} trong 27 giải."


def list_rule(items: list[dict]) -> str:
    rule = items[0]["rule"]
    sizes = {len(i["rule"].get("numbers") or []) for i in items}
    if rule.get("on") == "special" and len(sizes) > 1 and max(sizes) > 2:
        return "Mục trúng khi hai số cuối Đặc Biệt nằm trong các số của mục."
    return rule_text(rule)


def split_label(label: str) -> tuple[str, str]:
    if label.endswith(")") and " (" in label:
        main, detail = label.rsplit(" (", 1)
        return main, detail[:-1]
    return label, ""


def _items(entry: dict) -> str:
    chips = []
    for item in entry["items"]:
        main, detail = split_label(str(item["label"]))
        prob = item.get("prob")
        extra = (
            f'<small>{h(detail)}</small>' if detail
            else f'<small>{ui.pct(float(prob))}</small>' if prob else ""
        )
        body = f"<b>{h(main)}</b>{extra}"
        if item.get("query"):
            body = f'<a href="{h(entry["page"] + "?" + urlencode(item["query"]))}">{body}</a>'
        chips.append(f"<li>{body}</li>")
    return f'<ol class="app-hub-chips" aria-label="{h(entry["title"])}">{"".join(chips)}</ol>'


def _bases(entry: dict) -> str:
    bases = sorted({round(float(i["base"]), 6) for i in entry["items"] if i.get("base") is not None})
    if not bases:
        return ""
    if len(bases) == 1:
        return f"Chọn bừa: {ui.pct(bases[0])} mỗi mục."
    return f"Chọn bừa: {ui.pct(bases[0])} – {ui.pct(bases[-1])} mỗi mục."


def record_line(row: dict | None, record: dict | None) -> str:
    if not row or not record:
        return '<p class="app-hub-record" data-record="none">Chưa có kỳ nào được chấm cho danh sách này.</p>'
    text = (
        f"{ui.count(row['draws'])} kỳ đã chấm: trúng {ui.count(row['hits'])} mục, chọn bừa kỳ vọng "
        f"{ui.decimal(float(row['expected']), 1)} · p = {ui.p_value(float(row['p']))}, sau Holm "
        f"{ui.p_value(float(row['p_holm']))} · {row['verdict']}."
    )
    tone = "flat" if float(row["p_holm"]) >= float(record["method"]["alpha"]) else "signal"
    graph = ui.spark(row.get("path"), label=f"Mục trúng trừ kỳ vọng cộng dồn qua {row['draws']} kỳ, "
                                            "cùng dải chọn bừa 95% phủ suốt mọi kỳ")
    return (f'<div class="app-hub-record" data-record="{tone}">{graph}'
            f'<p data-evidence-split>{h(text)}</p></div>')


def list_card(entry: dict | None, ident: str, rows: dict[str, dict], record: dict | None,
              missing: dict[str, dict]) -> str:
    row = rows.get(ident)
    if entry is None:
        gone = missing.get(ident)
        if not gone and not row:
            return ""
        title = (gone or row or {}).get("title", ident)
        reason = gone["reason"] if gone else "không có trong sổ kỳ này"
        return (
            f'<article class="app-hub-card" id="app-next-{h(ident)}" data-list="{h(ident)}" data-empty="true">'
            f'<header><h4>{h(title)}</h4></header>'
            f'<p class="app-hub-empty">Kỳ này không có danh sách: {h(reason)}.</p>'
            f"{record_line(row, record)}</article>"
        )
    return (
        f'<article class="app-hub-card" id="app-next-{h(ident)}" data-list="{h(ident)}">'
        f'<header><h4>{h(entry["title"])}</h4>{ui.link(entry["page"], "Trang nguồn")}</header>'
        f'<p class="app-hub-rule">{h(list_rule(entry["items"]))} {h(_bases(entry))}</p>'
        f"{_items(entry)}{record_line(row, record)}</article>"
    )


def consensus(lists: list[dict], mode: str) -> dict[str, list[dict]]:
    named: dict[str, list[dict]] = defaultdict(list)
    for entry in lists:
        if SECTION_OF_KIND.get(entry["kind"]) != mode:
            continue
        seen: set[str] = set()
        for item in entry["items"]:
            rule = item["rule"]
            numbers = rule.get("numbers") or []
            on_mode = rule.get("on") == ("special" if mode == "de" else "loto")
            if not on_mode or len(numbers) > CONSENSUS_MAX_NUMBERS:
                continue
            for n in numbers:
                if n not in seen:
                    seen.add(n)
                    named[n].append({"title": entry["title"], "prob": item.get("prob")})
    return dict(named)


def _level(k: int) -> int:
    return min(k, 4)


def consensus_grid(board: dict, mode: str, label: str) -> tuple[str, list[tuple[str, dict]]]:
    named = consensus(board["lists"], mode)
    total = sum(
        1 for e in board["lists"]
        if SECTION_OF_KIND.get(e["kind"]) == mode
        and any(i["rule"].get("on") == ("special" if mode == "de" else "loto")
                and len(i["rule"].get("numbers") or []) <= CONSENSUS_MAX_NUMBERS for i in e["items"])
    )
    vector = (board.get("vectors") or {}).get(mode)
    base = 0.01 if mode == "de" else None
    cells, entries = [], []
    for head in range(10):
        row = [f'<th scope="row">{head}x</th>']
        for tail in range(10):
            n = f"{head}{tail}"
            who = named.get(n, [])
            k = len(who)
            ident = f"next-{mode}-{n}"
            attrs = f' data-evidence="{ident}"' if k else ""
            badge = f"<sup>{k}</sup>" if k else ""
            row.append(f'<td data-level="{_level(k)}"{attrs}><span>{n}</span>{badge}</td>')
            if k:
                steps = [
                    f"Số {n} được {k}/{total} danh sách {label} của kỳ này nêu đích danh: "
                    + "; ".join(w["title"] + (f" ({ui.pct(float(w['prob']))})" if w["prob"] else "")
                                for w in who) + "."
                ]
                if vector:
                    p = float(vector[int(n)])
                    ref = base if base is not None else sum(vector) / 100
                    steps.append(f"Xác suất tổ hợp đã công bố cho số {n}: {ui.pct(p)} "
                                 f"(trung bình 100 số: {ui.pct(ref)}).")
                steps.append("Đếm số danh sách chỉ là mô tả: các danh sách dùng chung dữ liệu, và chưa có phép "
                             "đo nào cho thấy số được nhiều danh sách cùng nêu về nhiều hơn.")
                entries.append((ident, {
                    "title": f"Số {n} · {label} kỳ {ui.day(board['target_date'])}",
                    "sources": [{"title": "Sổ phỏng đoán của kỳ",
                                 "snippet": "Mọi danh sách các trang công bố cho kỳ tới, chụp trước giờ khoá 18:10."}],
                    "reasoningTrace": {"steps": steps},
                }))
        cells.append("<tr>" + "".join(row) + "</tr>")
    tails = "".join(f'<th scope="col">x{t}</th>' for t in range(10))
    top = sorted(named.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:5]
    leaders = ", ".join(f"{n} ({len(w)})" for n, w in top) if top else "chưa có"
    legend = "".join(
        f'<li data-level="{lv}"><i aria-hidden="true"></i>{txt}</li>'
        for lv, txt in ((1, "1 danh sách"), (2, "2"), (3, "3"), (4, "từ 4"))
    )
    html_out = (
        f'<div class="app-hub-consensus" data-mode="{mode}">'
        f'<div class="app-hub-grid-wrap" tabindex="0" role="region" aria-label="Bản đồ đồng thuận {h(label)}">'
        f'<table class="app-hub-grid"><caption>Số danh sách {h(label)} nêu đích danh từng số '
        f"(hàng: chữ số đầu, cột: chữ số đuôi)</caption>"
        f'<thead><tr><td></td>{tails}</tr></thead><tbody>{"".join(cells)}</tbody></table></div>'
        f'<div class="app-hub-consensus-side"><p class="app-hub-kicker">Được nêu nhiều nhất</p>'
        f'<p class="app-hub-leaders" data-evidence-split>{h(leaders)}</p>'
        f'<ul class="app-hub-legend">{legend}</ul>'
        f'<p class="app-hub-note">Tính trên {total} danh sách nêu đích danh số; danh sách theo bộ số, theo dàn và theo chạm '
        "không vào bản đồ. Nhiều danh sách cùng nêu một số không phải bằng chứng số ấy dễ về hơn: các danh sách "
        "dùng chung dữ liệu, và thành tích chung của chúng ghi ở đầu trang.</p></div></div>"
    )
    return html_out, entries


def family_verdict(record: dict | None) -> tuple[str, str]:
    if not record or not record.get("family"):
        return "", ""
    fam = record["family"]
    text = (
        f"Qua {ui.count(record['draws'])} kỳ đã quay ({ui.day(record['first'])} → {ui.day(record['last'])}), "
        f"{fam['lists']} danh sách trúng tổng {ui.count(fam['hits'])} mục, chọn bừa kỳ vọng "
        f"{ui.decimal(float(fam['expected']), 1)} · p = {ui.p_value(float(fam['p']))}: {fam['verdict']}."
    )
    exits = ""
    if "band_exits" in fam:
        exits = (f" Số danh sách có đường trúng ra ngoài dải chọn bừa 95%: {fam['band_exits']} "
                 f"(khi quay công bằng kỳ vọng {ui.decimal(float(fam['band_exits_expected']), 1)}).")
    tone = "flat" if float(fam["p"]) >= float(record["method"]["alpha"]) else "signal"
    return (f'<p class="app-hub-kicker">Kết luận từ số đo</p><p data-evidence-split>{h(text + exits)}</p>',
            tone)


def evidence_text(log10: float) -> str:
    if log10 >= 6:
        return f"10^{ui.decimal(log10, 0)}"
    value = 10.0**log10
    return ui.decimal(value, 2 if value < 10 else 1 if value < 100 else 0)


def _raised(text: str) -> str:
    base, _, power = text.partition("^")
    return f"{h(base)}<sup>{h(power)}</sup>" if power else h(base)


def share_text(share: float) -> str:
    if share < 0.0001:
        return "< 0,01%"
    return "> 99,9%" if share > 0.999 else ui.pct(share, 2 if share < 0.01 else 1)


def rules_verdict(found: dict) -> str:
    evidence, fresh, lead = found["evidence"], found["prospective"], found["leaders"][0]
    limit, since = evidence_text(evidence["log10_threshold"]), ui.day(found["launched_on"])
    named = lead["share"] >= 0.5
    told = f": {h(lead['text'])}. Kỳ tới: {h(rule_call(lead))}." if named else ", nhưng lúc này không cách nào trội hẳn."
    if found["state"] == "co-quy-luat":
        return (f"<b>Có quy luật{told}</b> Riêng {ui.count(fresh['draws'])} kỳ sau {since} đã cho bằng chứng "
                f"{_raised(evidence_text(fresh['log10_peak']))}, vượt mức {limit}.")
    if found["state"] == "dau-hieu":
        return (f"<b>Có dấu hiệu của một quy luật{told}</b> Bằng chứng trên cả sổ là "
                f"{_raised(evidence_text(evidence['log10_e']))}, vượt mức {limit}. Quy luật chỉ được xác nhận khi riêng "
                f"các kỳ sau {since} cũng cho bằng chứng từ {limit}; qua {ui.count(fresh['draws'])} kỳ mới, bằng chứng là "
                f"{_raised(evidence_text(fresh['log10_e']))}.")
    return (f"<b>Chưa thấy quy luật nào giúp chọn trúng Đặc Biệt.</b> Máy dò thử {ui.decimal(found['rules'] / 1e6, 1)} "
            f"triệu cách lấy số trên {ui.count(found['draws'])} kỳ. Bằng chứng đang là "
            f"{evidence_text(evidence['log10_e'])}, phải từ {limit} mới coi là có quy luật.")


def rules_evidence(found: dict) -> list[tuple[str, dict]]:
    source = [{"title": "Sổ kết quả chuẩn", "snippet": f"{ui.count(found['draws'])} kỳ, đến {ui.day(found['as_of'])}."}]
    limit, config = evidence_text(found["evidence"]["log10_threshold"]), found["config"]
    tried = f"{ui.decimal(found['rules'] / 1e6, 1)} triệu"
    entries = [
        ("rules-tried", "Quy luật đã xét", [
            *(f"{row['name']}: {ui.count(row['rules'])}." for row in found["families"]),
            f"Vị trí lấy từ 1 đến {config['lags']} kỳ trước; mỗi chữ số có thể cộng thêm 0–9 hoặc đổi sang bóng.",
        ]),
        ("rules-evidence", "Bằng chứng", [
            "Trước mỗi kỳ, máy dò cho xác suất từng số 00–99. Có kết quả thì bằng chứng được nhân với 100 lần xác suất "
            "nó đã cho con số vừa về.",
            "Cho mọi số cùng 1% thì bằng chứng đứng yên ở 1. Có quy luật thật thì bằng chứng lớn dần qua các kỳ.",
            f"Khi kỳ quay công bằng, khả năng bằng chứng có lúc vượt {limit} không quá "
            f"{ui.pct(10 ** -found['evidence']['log10_threshold'], 1)}, dù thử bao nhiêu quy luật.",
            f"Từ kỳ đầu sổ đến nay, mức cao nhất từng đạt là {evidence_text(found['evidence']['log10_peak'])}.",
        ]),
        ("rules-any", "Khả năng đang có quy luật", [
            f"Trước khi xem số liệu, máy dò giả định mỗi {config['block']} kỳ có {ui.pct(config['birth'], 1)} khả năng "
            "xuất hiện một quy luật mới, chia cho mọi quy luật; quy luật đơn giản được phần lớn hơn.",
            f"Riêng giả định ấy đã cho {ui.pct(found['evidence']['any_rule_before'], 1)} tới hôm nay. Kết quả "
            f"{ui.count(found['draws'])} kỳ đưa nó thành {share_text(found['evidence']['any_rule'])}.",
        ]),
    ]
    entries += [(f"rules-{k}", row["text"], [
        f"Tính từ {ui.day(row['since'])}, quy luật này trúng {ui.count(row['hits'])}/{ui.count(row['draws'])} kỳ; chọn bừa "
        f"kỳ vọng {ui.decimal(row['expected'], 1)}.",
        f"Khả năng nó là quy luật thật: {share_text(row['share'])}, đã tính việc nó được chọn ra từ {tried} quy luật.",
        f"Kỳ tới: {rule_call(row)}.",
    ]) for k, row in enumerate(found["leaders"], 1)]
    return [(ident, {"title": title, "sources": source, "reasoningTrace": {"steps": steps}})
            for ident, title, steps in entries]


def rule_call(row: dict) -> str:
    return row["says"] if row["rate"] > row["base"] or row["says"].startswith("không") else f"ít về {row['says']}"


def rule_detector(data_dir: Path, target: str) -> tuple[str, list[tuple[str, dict]]]:
    found = _json(data_dir / RULES)
    if not found or found["target_date"] != target:
        return "", []
    evidence, limit = found["evidence"], evidence_text(found["evidence"]["log10_threshold"])
    kpis = [
        ("rules-tried", "Quy luật đã xét", h(f"{ui.decimal(found['rules'] / 1e6, 1)} triệu"),
         f"trên {ui.count(found['draws'])} kỳ, xét lại sau mỗi kỳ quay"),
        ("rules-evidence", "Bằng chứng", _raised(evidence_text(evidence["log10_e"])),
         f"1 là không nghiêng về bên nào, từ {limit} là có quy luật"),
        ("rules-any", "Khả năng đang có quy luật", h(share_text(evidence["any_rule"])), "cộng mọi quy luật đã xét"),
    ]
    tiles = "".join(ui.kpi(label, f'<span data-evidence="{ident}">{value}</span>', sub)
                    for ident, label, value, sub in kpis)
    rows = "".join(
        f'<tr data-evidence-row="rules-{k}"><th scope="row">{h(row["text"])}</th><td>{h(share_text(row["share"]))}</td>'
        f'<td>{h(rule_call(row))}</td><td>{ui.count(row["hits"])}/{ui.count(row["draws"])}</td>'
        f'<td>{ui.decimal(row["expected"], 1)}</td><td>{ui.day(row["since"])}</td></tr>'
        for k, row in enumerate(found["leaders"], 1))
    columns = "".join(f'<th scope="col">{h(name)}</th>' for name in
                      ("Quy luật", "Khả năng là thật", "Kỳ tới", "Trúng / số kỳ", "Chọn bừa", "Tính từ"))
    ahead = [item for item in found["next"] if item["p"] > 0.01] or found["next"]
    chips = "".join(
        f'<li><b>{h(item["number"])}</b><small>{ui.pct(item["p"], 3 if item["p"] < 0.02 else 1)}</small></li>'
        for item in ahead)
    total = (f"Cộng lại {ui.pct(sum(item['p'] for item in ahead), 2)} khả năng trúng; chọn bừa {len(ahead)} số là "
             f"{len(ahead)}%.")
    if len(ahead) < len(found["next"]):
        total += " Mọi số khác dưới 1%."
    whole, *recent = [row for row in found["reach"] if row["rate"]] or [None]
    power = "" if whole is None else (
        f"Một cầu ghép hai vị trí trúng đều từ {ui.pct(whole['rate'], 1)} trên cả sổ"
        + "".join(f", {'hoặc ' if row is recent[-1] else ''}{ui.pct(row['rate'], 1)} trong {row['draws']} kỳ gần nhất"
                  for row in recent)
        + ", sẽ bị phát hiện với xác suất 90% (chọn bừa là 1%). Cầu yếu hơn thế chưa phân biệt được với may rủi.")
    body = (
        f'<div class="app-hub-verdict app-next-rules" data-state="{h(found["state"])}" '
        f'data-tone="{"flat" if found["state"] == "chua-co" else "signal"}">'
        f"<p data-evidence-split>{rules_verdict(found)}</p></div>"
        f'<div class="app-hub-kpis">{tiles}</div><div class="app-hub-cards">'
        + ui.card(f"{len(found['leaders'])} quy luật mạnh nhất lúc này",
                  '<div class="app-hub-table-wrap" tabindex="0" role="region" aria-label="Quy luật mạnh nhất">'
                  f'<table class="app-hub-table app-next-rules-table"><thead><tr>{columns}</tr></thead>'
                  f"<tbody>{rows}</tbody></table></div>"
                  + (f'<p class="app-hub-note" data-evidence-split>{h(power)}</p>' if power else ""), wide=True)
        + ui.card("Số máy dò nghiêng về",
                  f'<ol class="app-hub-chips" aria-label="Số máy dò nghiêng về">{chips}</ol>'
                  f'<p class="app-hub-note" data-evidence-split>{h(total)}</p>', wide=True)
        + "</div>")
    return (ui.group("Có quy luật nào không?", "Máy dò xét lại từ đầu sau mỗi kỳ quay.", body,
                     ident="app-next-rules"), rules_evidence(found))


def special_reference(data_dir: Path, special: str) -> str:
    if not special:
        return ""
    tail = special.zfill(5)[-2:]
    history = special_history(data_dir)
    seen = sum(1 for s in history[:-1] if s == tail)
    body = (
        f'<p class="app-hub-rule">Đặc Biệt kỳ vừa quay có hai số cuối <b>{h(tail)}</b>; hai số ấy đã về '
        f"{ui.count(seen)} lần trước đó. Trang dưới liệt kê từng lần và kết quả của đúng ngày kế tiếp.</p>"
        f"{ui.link('giai-db-ngay-mai.html', 'Đặc Biệt ngày mai')}"
    )
    return (f'<article class="app-hub-card" id="app-next-history-de" data-list="history-de">'
            f"<header><h4>Sau Đặc Biệt {h(tail)}</h4></header>{body}</article>")


def weekday_reference(data_dir: Path, target: str) -> str:
    summary = _json(data_dir / WEEKDAY)
    if not summary or (summary.get("next_draw") or {}).get("date") != target:
        return ""
    index = int(summary["next_draw"]["weekday"])
    day = next((w for w in summary.get("weekdays", []) if int(w["index"]) == index), None)
    if not day or not day.get("top"):
        return ""
    rows = "".join(
        f"<tr><td><b>{h(t['number'])}</b></td><td>{ui.pct(float(t['rate']), 1)}</td>"
        f"<td>{ui.p_value(float(t['q_value']))}</td></tr>"
        for t in day["top"][:5]
    )
    return (
        f'<article class="app-hub-card" id="app-next-weekday" data-list="weekday">'
        f"<header><h4>LOTO {h(day['name'])} trong lịch sử</h4>{ui.link('index.html#theo-thu', 'Trang chủ')}</header>"
        f'<p class="app-hub-rule">{ui.count(day["draws"])} kỳ {h(day["name"])}. Nền {ui.pct(float(summary["baseline_rate"]), 1)}; '
        f"con đứng đầu khi quay công bằng thường đạt {ui.pct(float(day['fair_top_median']), 1)} "
        f"(95%: {ui.pct(float(day['fair_top_p95']), 1)}).</p>"
        f'<div class="app-hub-table-wrap" tabindex="0" role="region" aria-label="LOTO {h(day["name"])}">'
        f'<table class="app-hub-table"><thead><tr><th scope="col">Số</th><th scope="col">Tỉ lệ có về</th>'
        f'<th scope="col">q</th></tr></thead><tbody>{rows}</tbody></table></div>'
        f'<p class="app-hub-note" data-evidence-split>{h(summary.get("verdict", ""))}</p></article>'
    )


def conditional_reference(data_dir: Path, last: str) -> str:
    manifest = _json(data_dir / CONDITIONAL / "manifest.json")
    path = data_dir / CONDITIONAL / "current_special_next_loto.csv"
    if not manifest or str(manifest.get("anchor_date", ""))[:10] != last or not path.exists():
        return ""
    frame = pd.read_csv(path, dtype={"special_str": str, "number_str": str})
    if frame.empty:
        return ""
    frame = frame.sort_values(["p_value", "hits", "number_str"], ascending=[True, False, True],
                              kind="stable").head(5)
    rows = "".join(
        f"<tr><td><b>{h(str(r.number_str))}</b></td><td>{ui.count(r.hits)}/{ui.count(r.trials)}"
        f" · {ui.pct(float(r.p_raw), 1)}</td><td>{ui.pct(float(r.baseline), 1)}</td>"
        f"<td>{ui.pct(float(r.p_eb), 1)}</td><td>{ui.p_value(float(r.q_value_fdr))}</td></tr>"
        for r in frame.itertuples()
    )
    special = str(manifest.get("current_special_2d", ""))
    flagged = int(manifest.get("fdr_05_count", 0))
    verdict = (
        f"Không ô nào trong {ui.count(manifest.get('rows', 0))} ô của bảng có q < 0,05: tỉ lệ thô đầu bảng nằm trong "
        "dao động của kỳ quay công bằng." if flagged == 0 else f"{flagged} ô trong bảng có q < 0,05."
    )
    return (
        f'<article class="app-hub-card" id="app-next-conditional" data-list="conditional">'
        f"<header><h4>LOTO hôm sau khi Đặc Biệt về {h(special)}</h4>"
        f"{ui.link('research-lab.html', 'Phòng nghiên cứu')}</header>"
        f'<p class="app-hub-rule">Các kỳ trong lịch sử ngay sau ngày Đặc Biệt có hai số cuối {h(special)}. '
        "«Nền» là tỉ lệ có về của chính số ấy sau mọi Đặc Biệt. «Sau co» kéo tỉ lệ thô về nền; khi chưa ô nào của "
        "cả bảng qua hiệu chỉnh đa kiểm thì nó bằng nền.</p>"
        f'<div class="app-hub-table-wrap" tabindex="0" role="region" aria-label="LOTO hôm sau">'
        f'<table class="app-hub-table"><thead><tr><th scope="col">Số</th><th scope="col">Có về / số kỳ</th>'
        f'<th scope="col">Nền</th><th scope="col">Sau co</th><th scope="col">q</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
        f'<p class="app-hub-note" data-evidence-split>{h(verdict)}</p></article>'
    )


def render_waiting(record: dict | None, last: str) -> str:
    verdict, tone = family_verdict(record)
    body = ui.hero(
        eyebrow="DỰ ĐOÁN · KỲ TỚI",
        title="Dự đoán kỳ tới",
        lead="Danh sách cho kỳ quay kế tiếp được tính sau khi kết quả kỳ vừa quay đã chốt; trang không dùng lại "
             "số của kỳ đã quay.",
        meta=[f"Dữ liệu đến {ui.day(last)}" if last else "", "Danh sách kỳ tới: đang chờ tính"],
        verdict=verdict, tone=tone,
    )
    return _page(f'<div class="app-hub-waiting" data-state="waiting">{body}</div>', last)


def render(board: dict, record: dict | None, data_dir: Path, last: str, special: str) -> str:
    target = board["target_date"]
    by_id = {e["id"]: e for e in board["lists"]}
    rows = {r["id"]: r for r in (record or {}).get("lists", [])}
    missing = {m["id"]: m for m in board.get("missing", [])}
    placed = set(placed_ids())
    stray = [e for e in board["lists"] if e["id"] not in placed]
    verdict, tone = family_verdict(record)
    stamp = pd.Timestamp(board["generated_at"]).tz_convert(VN)
    lock = pd.Timestamp(board["locks_at"]).tz_convert(VN)
    hero = ui.hero(
        eyebrow="DỰ ĐOÁN · KỲ TỚI",
        title=f"Kỳ quay {ui.weekday(target)}, {ui.day(target)}",
        lead="Mọi danh sách các trang công bố cho kỳ tới, gom về một chỗ theo thứ tự Đặc Biệt rồi LOTO. Mỗi danh "
             "sách đi kèm luật trúng của chính nó, xác suất khi chọn bừa và thành tích đã chấm trên các kỳ đã quay.",
        meta=[f"Dữ liệu đến {ui.day(last)}", f"Sổ ghi lúc {stamp:%H:%M} {stamp:%d/%m}",
              f"Khoá lúc {lock:%H:%M} {lock:%d/%m}"],
        verdict=verdict, tone=tone,
    )
    nav = ui.jump([("app-next-de", "Đặc Biệt", "de"), ("app-next-loto", "LOTO", "loto"),
                   ("app-next-sim", "Bảng mô phỏng", ""), ("app-next-guide", "Cách đọc", "")])
    evidence: list[tuple[str, dict]] = []
    parts = []
    for number, (mode, title, lead, groups) in enumerate(SECTIONS, 1):
        grid, entries = consensus_grid(board, mode, title)
        detector, found = rule_detector(data_dir, target) if mode == "de" else ("", [])
        evidence += [*found, *entries]
        body = [detector, ui.group("Bản đồ đồng thuận", "", grid, ident=f"app-next-{mode}-map")]
        for g_title, g_lead, ids in groups:
            cards = "".join(list_card(by_id.get(i), i, rows, record, missing) for i in ids)
            if cards:
                body.append(ui.group(g_title, g_lead, f'<div class="app-hub-cards">{cards}</div>'))
        extra = [list_card(e, e["id"], rows, record, missing) for e in stray if SECTION_OF_KIND.get(e["kind"]) == mode]
        if extra:
            body.append(ui.group("Danh sách khác", "", f'<div class="app-hub-cards">{"".join(extra)}</div>'))
        refs = (special_reference(data_dir, special) if mode == "de"
                else weekday_reference(data_dir, target) + conditional_reference(data_dir, last))
        if refs:
            body.append(ui.group("Tham khảo theo lịch sử", "Thống kê mô tả trên các kỳ đã quay, không vào mô hình.",
                                 f'<div class="app-hub-cards">{refs}</div>'))
        parts.append(ui.section(f"app-next-{mode}", f"{number:02d}", title, lead, "".join(body), tone=mode))
    others = [e for e in stray if SECTION_OF_KIND.get(e["kind"]) not in ("de", "loto")]
    sim = "".join(list_card(by_id.get(i), i, rows, record, missing) for i in EXTRA)
    sim += "".join(list_card(e, e["id"], rows, record, missing) for e in others)
    parts.append(ui.section(
        "app-next-sim", f"{len(SECTIONS) + 1:02d}", "Bảng mô phỏng",
        "Bảng 27 giải rút hai số cuối theo xác suất mô hình; tiền tố là số ngẫu nhiên.",
        f'<div class="app-hub-cards">{sim}</div>'))
    parts.append(guide(record))
    main = hero + nav + "".join(parts) + values_block(evidence)
    return _page(main, last)


def guide(record: dict | None) -> str:
    method = (record or {}).get("method", {})
    sims = ui.count(method.get("simulations", 0)) if method else "nhiều"
    items = [
        ("Luật trúng", "Mỗi danh sách chấm theo đúng luật của trang đã in nó: LOTO về ít nhất một nháy, Lô VIP từ hai "
                       "nháy, cầu lộn cộng gộp nháy hai chiều, xiên cần cả hai số, cầu Đặc Biệt chạm so hàng chục "
                       "hoặc hàng đơn vị, dàn số cần hai số cuối Đặc Biệt nằm trong dàn."),
        ("Chọn bừa", "Xác suất chính xác của đúng sự kiện ấy khi 27 giải rơi đều trên 00–99."),
        ("Thành tích", f"Mục trúng trên các kỳ đã quay so với {sims} kỳ quay công bằng mô phỏng, chấm theo kỳ vì các "
                       "mục trong một danh sách không độc lập; p hai phía, hiệu chỉnh Holm trên mọi danh sách."),
        ("Biểu đồ nhỏ", "Mục trúng trừ kỳ vọng, cộng dồn qua các kỳ; vùng tô là dải chứa trọn 95% đường của kỳ quay "
                        "công bằng trên mọi kỳ cùng lúc."),
        ("Bản đồ đồng thuận", "Số danh sách nêu đích danh từng số. Là mô tả, không phải xác suất."),
    ]
    terms = "".join(f"<div><dt>{h(t)}</dt><dd>{h(d)}</dd></div>" for t, d in items)
    return (f'<details class="app-hub-guide" id="app-next-guide"><summary>Cách đọc trang</summary>'
            f"<dl>{terms}</dl></details>")


def styles() -> str:
    return '\n<style id="app-next-style">' + (TEMPLATES / "next_draw.css").read_text(encoding="utf-8") + "</style>"


def _page(main: str, last: str) -> str:
    return (
        ui.head("Dự đoán kỳ tới — Phân tích XSMB", styles())
        + '<body class="app-hub-page">\n'
        + app_shell_open(PAGE, wide=True)
        + f'<div class="app-hub" data-hub="next">{main}'
        + ui.footer(f"Dữ liệu đến {ui.day(last)}. Mọi con số đọc từ sổ phỏng đoán và sổ thành tích đã ghi.")
        + "</div>"
        + app_shell_close(PAGE)
        + "\n</body>\n</html>\n"
    )


def build(data_dir: Path, docs_dir: Path) -> Path:
    last, special = last_draw(data_dir)
    record = _json(data_dir / RECORD)
    board = load_board(data_dir, last)
    write_stylesheet(docs_dir)
    out = docs_dir / PAGE
    page = render(board, record, data_dir, last, special) if board else render_waiting(record, last)
    write_page(out, page)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--docs-dir", default="docs")
    args = parser.parse_args()
    print("Wrote:", build(Path(args.data_dir), Path(args.docs_dir)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
