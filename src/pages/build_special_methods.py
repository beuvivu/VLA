from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path

from core.paths import TEMPLATES
from forecast import special_methods as sm
from pages.build_position_bridges import analysis_css, analysis_header
from web.page_output import write_page
from web.ui_theme import app_shell_close, app_shell_open, card, stylesheet_link, write_stylesheet
from web.web_security import json_for_html_script, security_meta_tags

PAGE = "dan-dac-biet.html"
DEFAULT_METHOD = "consensus"
DEFAULT_LEVEL = 36
WINDOWS = ("30", "60", "90", "180", "365")
STATES = ("dàn 40 số đơn giản trúng ở kỳ gần nhất", "dàn 40 số đơn giản trượt ở kỳ gần nhất",
          "dàn 40 số đơn giản trượt hai kỳ liền")


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def _date(iso: str) -> str:
    y, m, d = iso[:10].split("-")
    return f"{d}/{m}/{y}"


def _int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def _tenths(value: int) -> str:
    return f"{_int(value // 10)},{value % 10}"


def _hundredths(value: float) -> int:
    return int(math.floor(value * 100 + 0.5))


def rate_tenths(hits: int, n: int) -> int:
    return (2000 * hits + n) // (2 * n)


def expected_text(expected: float) -> str:
    return _tenths((_hundredths(expected) + 5) // 10)


def ratio_text(hits: int, expected: float) -> str:
    h = _hundredths(expected)
    value = (20000 * hits + h) // (2 * h)
    return f"{value // 100},{value % 100:02d}"


def p_text(p: float) -> str:
    m = int(math.floor(1000 * p + 0.5))
    if m >= 1000:
        return "1"
    if m == 0:
        return "< 0,001"
    return "0," + f"{m:03d}".rstrip("0")


def method_of(data: dict, key: str) -> dict:
    return next(m for m in data["methods"] if m["key"] == key)


def summary_of(data: dict, key: str, level: int) -> dict:
    level = 0 if key == "msme" else level
    return next(row for row in data["summary"] if row["method"] == key and row["level"] == level)


def _pairs(codes: str) -> list[str]:
    return [codes[i:i + 2] for i in range(0, len(codes), 2)]


def dan_numbers(data: dict, key: str, level: int) -> list[str]:
    nxt = data["next"]
    if key == "msme":
        return _pairs(nxt["msme"]["numbers"])
    if key in ("consensus", "union"):
        return _pairs(nxt["sets"][key][str(level)])
    return sorted(_pairs(nxt["rank"][key])[:level])


def dan_note(data: dict, key: str, level: int) -> str:
    numbers = dan_numbers(data, key, level)
    count = len(numbers)
    chance = f"Chọn bừa {count} số thì mỗi kỳ trúng với xác suất {count}%."
    if key == "msme":
        info = data["next"]["msme"]
        m = _hundredths(info["confidence"])
        spread = f"{m // 100},{m % 100:02d}"
        return f"{count} số: {STATES[info['state']]}, độ tách điểm {spread}. {chance}"
    if key == "union":
        return f"{count} số: hợp top {level} của năm phương pháp. {chance}"
    if key == "consensus":
        return f"{count} số được nhiều phiếu nhất trong năm phương pháp. {chance}"
    text = f"{count} số có điểm cao nhất theo {method_of(data, key)['label']}. {chance}"
    v5 = data["next"]["v5"]
    if key == "v5" and v5 is not None:
        weights = (f"tần suất 30 kỳ × {v5['w30']}, kỳ 31–100 × {v5['w100']}, kỳ 101–365 × "
                   f"{str(v5['w365']).replace('.', ',')}, cùng thứ × {v5['wd']}, gan từ {v5['gt']} kỳ × {v5['gw']}")
        text += f" Bộ trọng số đang dùng: {weights}; bộ này đưa số về vào top 50 ở {v5['hits']}/{v5['tests']} kỳ thử."
    return text


def stats_rows(data: dict, key: str, level: int) -> list[tuple[str, int, int, float]]:
    row = summary_of(data, key, level)
    rows = [(f"{w} kỳ gần nhất", *row["windows"][w]) for w in WINDOWS]
    rows.append((f"Toàn bộ từ {_date(data['start'])}", row["hits"], row["n"], row["expected"]))
    return rows


def stats_inner(data: dict, key: str, level: int) -> str:
    head = ('<thead><tr><th scope="col">Khoảng</th><th scope="col">Số kỳ</th><th scope="col">Trúng</th>'
            '<th scope="col">Chọn bừa trúng</th><th scope="col">Tỉ lệ trúng</th><th scope="col">Tỉ lệ chọn bừa</th></tr></thead>')
    body = "".join(
        f'<tr><th scope="row">{_e(name)}</th><td>{_int(n)}</td><td>{_int(hits)}</td><td>{expected_text(expected)}</td>'
        f"<td>{_tenths(rate_tenths(hits, n))}%</td><td>{_tenths((20 * _hundredths(expected) + n) // (2 * n))}%</td></tr>"
        for name, hits, n, expected in stats_rows(data, key, level)
    )
    return f"{head}<tbody>{body}</tbody>"


def stats_note(data: dict, key: str, level: int) -> str:
    row = summary_of(data, key, level)
    return (f"p hai phía so với chọn bừa: {p_text(row['p'])}, sau hiệu chỉnh Holm: {p_text(row['p_holm'])}. "
            f"Chuỗi trượt dài nhất {row['longest_miss']} kỳ; chọn bừa có chuỗi dài như thế trở lên với xác suất "
            f"{p_text(row['p_longest'])} (sau Holm {p_text(row['p_longest_holm'])}). Đang trượt {row['current_miss']} kỳ.")


def track_rows(data: dict, key: str, level: int) -> list[tuple[str, str, bool, str]]:
    track = data["track"]
    out = []
    for i, (day, actual) in enumerate(zip(track["dates"], track["actual"], strict=True)):
        if key in sm.RANKED:
            rank = track["rank"][key][i]
            out.append((day, actual, rank < level, str(rank + 1)))
        elif key == "msme":
            out.append((day, actual, bool(track["msme"]["hit"][i]), str(track["msme"]["size"][i])))
        elif key == "union":
            out.append((day, actual, bool(track["union"][str(level)][i]), str(track["union_size"][str(level)][i])))
        else:
            out.append((day, actual, bool(track["consensus"][str(level)][i]), str(level)))
    return out


def track_inner(data: dict, key: str, level: int) -> str:
    extra = "Hạng của số về" if key in sm.RANKED else "Cỡ dàn"
    head = (f'<thead><tr><th scope="col">Ngày quay</th><th scope="col">Đặc Biệt</th><th scope="col">Kết quả</th>'
            f'<th scope="col">{extra}</th></tr></thead>')
    body = "".join(
        f'<tr><td>{_date(day)}</td><td class="app-dd-num">{actual}</td>'
        f'<td class="{"app-dd-hit" if hit else "app-dd-miss"}">{"Trúng" if hit else "Trượt"}</td><td>{value}</td></tr>'
        for day, actual, hit, value in track_rows(data, key, level)
    )
    return f"{head}<tbody>{body}</tbody>"


def _cell(data: dict, key: str, level: int, selected: tuple[str, int]) -> str:
    row = summary_of(data, key, level)
    kind = "app-dd-cell app-dd-flag" if row["p_holm"] < data["alpha"] else "app-dd-cell"
    pressed = "true" if (key, level) == selected else "false"
    return (f'<button type="button" class="{kind}" data-pp="{key}" data-muc="{level}" aria-pressed="{pressed}">'
            f'{ratio_text(row["hits"], row["expected"])}</button>')


def matrix_inner(data: dict, selected: tuple[str, int]) -> str:
    levels = data["levels"]
    head = ('<thead><tr><th scope="col">Phương pháp</th>'
            + "".join(f'<th scope="col">Dàn {k}</th>' for k in levels) + "</tr></thead>")
    rows = []
    for method in data["methods"]:
        key = method["key"]
        if key == "msme":
            cells = f'<td colspan="{len(levels)}">{_cell(data, key, 0, selected)}</td>'
        else:
            cells = "".join(f"<td>{_cell(data, key, k, selected)}</td>" for k in levels)
        rows.append(f'<tr><th scope="row">{_e(method["label"])}</th>{cells}</tr>')
    return f'{head}<tbody>{"".join(rows)}</tbody>'


def controls(data: dict) -> str:
    methods = "".join(
        f'<option value="{m["key"]}"{" selected" if m["key"] == DEFAULT_METHOD else ""}>{_e(m["label"])}</option>'
        for m in data["methods"]
    )
    levels = "".join(
        f'<option value="{k}"{" selected" if k == DEFAULT_LEVEL else ""}>Dàn {k} số</option>' for k in data["levels"]
    )
    return (
        '<div class="app-dd-controls" id="app-dd-controls" data-no-evidence>'
        f'<label class="app-dd-field">Phương pháp<select id="app-dd-method">{methods}</select></label>'
        f'<label class="app-dd-field">Cỡ dàn<select id="app-dd-level">{levels}</select></label>'
        "</div>"
        f'<p class="app-dd-text" id="app-dd-method-text">{_e(method_of(data, DEFAULT_METHOD)["text"])}</p>'
    )


def dan_block(data: dict) -> str:
    numbers = dan_numbers(data, DEFAULT_METHOD, DEFAULT_LEVEL)
    items = "".join(f"<li>{n}</li>" for n in numbers)
    return (
        f'<ul class="app-dd-dan" id="app-dd-dan" aria-label="Dàn cho kỳ {_date(data["target_date"])}">{items}</ul>'
        f'<p class="app-dd-text" id="app-dd-dan-note">{_e(dan_note(data, DEFAULT_METHOD, DEFAULT_LEVEL))}</p>'
        '<div class="app-dd-copy" data-no-evidence><button type="button" id="app-dd-copy">Chép dàn</button>'
        '<output id="app-dd-copy-status" aria-live="polite"></output></div>'
    )


def reading_card(data: dict) -> str:
    items = (
        "Mỗi phương pháp chấm điểm 100 số từ 00 đến 99 (hai số cuối giải Đặc Biệt) chỉ bằng các kỳ đã quay: gan, số lần về "
        "trong 30, 100, 365 kỳ, số lần về đúng thứ của kỳ tới, và với V4 là gan của đầu, đuôi, tổng. Dàn là những số điểm cao "
        "nhất. Dàn Đồng thuận và Dàn hợp gộp V1, V2, V3, V4 khuyến cáo và V5; Dàn động tự chọn cỡ từ 30 đến 50 số.",
        f"Thành tích đi tiến: với mỗi kỳ từ {_date(data['start'])}, phương pháp chỉ thấy các kỳ quay trước kỳ ấy, rồi đếm xem "
        "hai số cuối Đặc Biệt có nằm trong dàn không. Chọn bừa k số thì mỗi kỳ trúng với xác suất k%, nên đó là mức để so.",
        f"p hai phía đo khả năng một dàn chọn bừa cùng cỡ trúng lệch khỏi kỳ vọng ít nhất như thế. Hiệu chỉnh Holm tính cho cả "
        f"{len(data['summary'])} phép kiểm vì mọi phương pháp và mọi cỡ dàn được so cùng lúc.",
        "Chuỗi trượt là số kỳ liền dàn không trúng. Dàn càng nhỏ thì chuỗi trượt dài càng thường gặp, kể cả khi chọn bừa.",
        "Giải Đặc Biệt của một kỳ quay công bằng không phụ thuộc các kỳ trước, nên gan, tần suất hay thứ trong tuần không làm "
        "số nào dễ về hơn. Trang mô tả các phương pháp và đo chúng; dàn không phải lời khuyên đặt cược.",
    )
    return card('<ul class="app-dd-reading">' + "".join(f"<li>{_e(t)}</li>" for t in items) + "</ul>", title="Cách đọc", span=12)


def render(data: dict) -> str:
    css = (TEMPLATES / "special_methods.css").read_text(encoding="utf-8")
    script = (TEMPLATES / "special_methods.js").read_text(encoding="utf-8")
    selected = (DEFAULT_METHOD, DEFAULT_LEVEL)
    stats = ('<div class="app-dd-scroll" role="region" aria-label="Thành tích theo khoảng" tabindex="0">'
             f'<table class="app-dd-table" id="app-dd-stats">{stats_inner(data, *selected)}</table></div>'
             f'<p class="app-dd-text" id="app-dd-stats-note">{_e(stats_note(data, *selected))}</p>')
    track = ('<div class="app-dd-scroll app-dd-track-wrap" role="region" aria-label="Sáu mươi kỳ gần nhất" tabindex="0">'
             f'<table class="app-dd-table" id="app-dd-track">{track_inner(data, *selected)}</table></div>')
    matrix = (
        '<p class="app-dd-text">Mỗi ô là số lần trúng chia cho số lần trúng kỳ vọng của chọn bừa cùng cỡ dàn, trên toàn bộ '
        f'{_int(data["evaluated"])} kỳ đi tiến: 1 là ngang chọn bừa. Ô có viền đậm là ô khác chọn bừa sau hiệu chỉnh Holm. '
        "Bấm một ô để xem phương pháp và cỡ dàn ấy.</p>"
        '<div class="app-dd-scroll" role="region" aria-label="Mọi phương pháp và cỡ dàn" tabindex="0">'
        f'<table class="app-dd-table app-dd-matrix" id="app-dd-matrix">{matrix_inner(data, selected)}</table></div>'
    )
    meta = (f"Kỳ tới {_date(data['target_date'])}", f"Dữ liệu tới kỳ {_date(data['as_of'])}",
            f"Đi tiến {_int(data['evaluated'])} kỳ")
    return f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  {security_meta_tags()}
  {stylesheet_link()}
  <title>Dàn Đặc Biệt theo phương pháp — Phân tích XSMB</title>
  <style>
{analysis_css()}
{css}
  </style>
</head>
<body class="app-analysis-page app-dd-page">
{app_shell_open(PAGE)}
{analysis_header("Dàn Đặc Biệt theo phương pháp", "Mười hai cách chọn dàn hai số cuối giải Đặc Biệt từ gan, tần suất và thứ "
                 "trong tuần, kèm thành tích đi tiến của từng cách so với chọn bừa cùng cỡ dàn.", meta,
                 section="Dự báo / Tham khảo theo lịch sử")}
<div class="ui-grid">
{card(f'<p class="app-dd-verdict" id="app-dd-verdict">{_e(data["verdict"])}</p>', title="Kết luận từ số đo", span=12)}
{card(controls(data), title="Phương pháp", span=12)}
{card(dan_block(data), title=f"Dàn cho kỳ {_date(data['target_date'])}", span=12)}
{card(stats, title="Thành tích đi tiến", span=6)}
{card(track, title="60 kỳ gần nhất", span=6, flush=True)}
{card(matrix, title="Mọi phương pháp", span=12)}
{reading_card(data)}
</div>
<script id="app-dd-data" type="application/json">{json_for_html_script(data)}</script>
<script>{script}</script>
{app_shell_close(PAGE)}
</body>
</html>
"""


def build(data_dir: Path, docs_dir: Path) -> list[Path]:
    source = data_dir / sm.OUT
    if not source.exists():
        print("Chưa có data/forecast/special_methods/latest.json — bỏ qua trang dàn Đặc Biệt.")
        return []
    write_stylesheet(docs_dir)
    data = json.loads(source.read_text(encoding="utf-8"))
    out = docs_dir / PAGE
    write_page(out, render(data))
    return [out]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--docs-dir", default="docs")
    args = parser.parse_args(argv)
    for path in build(Path(args.data_dir), Path(args.docs_dir)):
        print("Wrote:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
