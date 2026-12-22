from __future__ import annotations

import argparse
import html
from pathlib import Path

import numpy as np

from core.paths import TEMPLATES
from pages.build_position_bridges import analysis_css, analysis_header
from stats import special_trend as st
from web.page_output import write_page
from web.ui_theme import app_shell_close, app_shell_open, card, stylesheet_link, write_stylesheet
from web.web_security import json_for_html_script, security_meta_tags

PAGE = "xu-huong-dac-biet.html"
FOOT_ROWS = ("Số", "Tần số xuất hiện", "Không xuất hiện lâu nhất", "Trung bình không xuất hiện", "Liên tiếp tối đa")


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def _date(iso: str) -> str:
    y, m, d = iso[:10].split("-")
    return f"{d}/{m}/{y}"


def _int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def _per_digit(rows: int) -> str:
    return str(rows // 10) if rows % 10 == 0 else st.tenths(rows)


def table_inner(dates: list[str], digits: np.ndarray, omission: np.ndarray, window: int) -> str:
    stats = st.window_stats(omission, window)
    rows = stats["rows"]
    hits = omission[:rows] == 0
    first = np.where(hits.any(axis=0), hits.argmax(axis=0), rows)
    groups = "".join(f'<th scope="colgroup" colspan="10" data-pos="{p}">{_e(name)}</th>' for p, name in enumerate(st.POSITIONS))
    heads = "".join(f'<th scope="col" data-pos="{p}">{d}</th>' for p in range(5) for d in range(10))
    thead = (f'<thead><tr><th scope="col" rowspan="2">Lượt</th><th scope="col" rowspan="2">Ngày quay</th>'
             f'<th scope="col" rowspan="2">Kết quả</th>{groups}</tr><tr>{heads}</tr></thead>')
    body = []
    for i in range(rows):
        cells = []
        for p in range(5):
            for d in range(10):
                value = int(omission[i, p, d])
                if value == 0:
                    cells.append(f'<td data-pos="{p}" class="app-xh-hit"><b>{d}</b></td>')
                else:
                    kind = "app-xh-miss app-xh-fill" if i >= first[p, d] else "app-xh-miss"
                    cells.append(f'<td data-pos="{p}" class="{kind}"><span>{value}</span></td>')
        result = "".join(f'<span data-pos="{p}">{int(digits[i, p])}</span>' for p in range(5))
        body.append(f'<tr><td>{i + 1}</td><td>{_date(dates[i])}</td><td class="app-xh-result">{result}</td>{"".join(cells)}</tr>')
    values = (
        [d for _ in range(5) for d in range(10)],
        stats["freq"].reshape(-1).tolist(),
        stats["max_gap"].reshape(-1).tolist(),
        [st.tenths(v) for v in stats["avg_gap_tenths"].reshape(-1).tolist()],
        stats["max_run"].reshape(-1).tolist(),
    )
    foot = "".join(
        f'<tr><th scope="row" colspan="3">{_e(name)}</th>'
        + "".join(f'<td data-pos="{k // 10}">{v}</td>' for k, v in enumerate(row))
        + "</tr>"
        for name, row in zip(FOOT_ROWS, values, strict=True)
    )
    return f'{thead}<tbody>{"".join(body)}</tbody><tfoot>{foot}</tfoot>'


def heat_inner(values: np.ndarray, tiers: np.ndarray) -> str:
    head = '<thead><tr><th scope="col">Vị trí</th>' + "".join(f'<th scope="col">{d}</th>' for d in range(10)) + "</tr></thead>"
    body = "".join(
        f'<tr><th scope="row">{_e(name)}</th>'
        + "".join(f'<td class="app-xh-t{int(tiers[p, d])}">{int(values[p, d])}</td>' for d in range(10))
        + "</tr>"
        for p, name in enumerate(st.POSITIONS)
    )
    return f"{head}<tbody>{body}</tbody>"


def heat_parts(omission: np.ndarray, window: int) -> tuple[str, str, str]:
    stats = st.window_stats(omission, window)
    rows = stats["rows"]
    freq, gan = stats["freq"], stats["gan"]
    freq_tiers = np.vectorize(lambda f: st.freq_tier(int(f), rows))(freq)
    gan_tiers = np.vectorize(lambda g: st.gan_tier(int(g)))(gan)
    note = (f"Trong {_int(rows)} kỳ, mỗi chữ số ở một vị trí về trung bình {_per_digit(rows)} lần nếu kỳ quay công bằng; "
            f"số lần thật từ {int(freq.min())} đến {int(freq.max())}. Gan hiện tại dài nhất là {int(gan.max())} kỳ.")
    return heat_inner(freq, freq_tiers), heat_inner(gan, gan_tiers), note


def controls(data: dict) -> str:
    options = "".join(
        f'<option value="{w}"{" selected" if w == data["default_window"] else ""}>{_int(w)} kỳ</option>' for w in data["windows"]
    )
    positions = "".join(
        f'<label><input type="checkbox" data-pos-toggle="{p}" checked> {_e(name)}</label>' for p, name in enumerate(st.POSITIONS)
    )
    return (
        '<div class="app-xh-controls" id="app-xh-controls" data-no-evidence>'
        f'<label class="app-xh-field">Số kỳ<select id="app-xh-window">{options}</select></label>'
        f'<fieldset class="app-xh-checks"><legend>Vị trí</legend>{positions}</fieldset>'
        '<fieldset class="app-xh-checks"><legend>Hiển thị</legend>'
        '<label><input type="checkbox" id="app-xh-show-num" checked> Số</label>'
        '<label><input type="checkbox" id="app-xh-show-lines" checked> Biểu đồ</label>'
        '<label><input type="checkbox" id="app-xh-show-fill" checked> Màu sắc</label></fieldset>'
        '<label class="app-xh-field">Cỡ chữ <output id="app-xh-font-out">12px</output>'
        '<input type="range" id="app-xh-font" min="10" max="18" step="1" value="12"></label>'
        "</div>"
    )


def reading_card() -> str:
    items = (
        "Mỗi hàng là một kỳ quay, kỳ mới nhất ở trên. Năm nhóm cột là năm chữ số của giải Đặc Biệt, từ hàng chục nghìn tới "
        "hàng đơn vị; mỗi nhóm có mười cột cho chữ số 0 đến 9.",
        "Ô tròn là chữ số đã về ở vị trí ấy trong kỳ ấy. Các ô khác ghi số kỳ tính tới lần về gần nhất trước đó, đếm trên toàn "
        "sổ kết quả chứ không dừng ở mép bảng.",
        "Biểu đồ nối các ô tròn của cùng một vị trí. Màu sắc tô mỗi cột từ kỳ về gần nhất trở xuống; phần không tô ở đầu cột "
        "là số kỳ chữ số ấy đang chưa về.",
        "Không xuất hiện lâu nhất là số kỳ chưa về dài nhất trong bảng. Trung bình không xuất hiện chia các kỳ không về đều cho "
        "các quãng giữa những lần về: (số kỳ − số lần về) ÷ (số lần về + 1). Liên tiếp tối đa là số kỳ về liền nhau dài nhất.",
        "Bảng chỉ mô tả lịch sử. Mỗi chữ số có xác suất 1/10 ở mỗi vị trí trong mọi kỳ quay công bằng; chữ số về nhiều hay gan "
        "lâu không làm kỳ sau khác đi.",
    )
    return card('<ul class="app-xh-reading">' + "".join(f"<li>{_e(t)}</li>" for t in items) + "</ul>", title="Cách đọc", span=12)


def render(data: dict, dates: list[str], digits: np.ndarray, omission: np.ndarray) -> str:
    css = (TEMPLATES / "special_trend.css").read_text(encoding="utf-8")
    script = (TEMPLATES / "special_trend.js").read_text(encoding="utf-8")
    window = data["default_window"]
    freq_html, gan_html, note = heat_parts(omission, window)
    trend = (
        '<div class="app-xh-wrap" id="app-xh-wrap" role="region" aria-label="Bảng xu hướng năm vị trí" tabindex="0">'
        '<svg class="app-xh-lines" id="app-xh-lines" aria-hidden="true" focusable="false"></svg>'
        f'<table class="app-xh-table" id="app-xh-table">{table_inner(dates, digits, omission, window)}</table></div>'
    )
    legend = (
        '<p class="app-xh-legend"><span class="app-xh-swatch app-xh-f2"></span>Tần suất đỏ: về từ 1,25 lần mức trung bình '
        '<span class="app-xh-swatch app-xh-f0"></span>xám: từ 0,75 lần trở xuống '
        '<span class="app-xh-swatch app-xh-g2"></span>Gan đen: chưa về từ 20 kỳ '
        '<span class="app-xh-swatch app-xh-g1"></span>viền: từ 10 kỳ</p>'
    )
    heat = (
        f'<p class="app-xh-note" id="app-xh-heat-note">{_e(note)}</p>{legend}'
        '<div class="app-xh-heat">'
        f'<div class="app-xh-heat-wrap"><h3>Số lần về</h3><table class="app-xh-heat-table" id="app-xh-heat-freq">{freq_html}</table></div>'
        f'<div class="app-xh-heat-wrap"><h3>Gan hiện tại (kỳ)</h3><table class="app-xh-heat-table" id="app-xh-heat-gan">{gan_html}</table></div>'
        "</div>"
    )
    meta = (f"Dữ liệu tới kỳ {_date(data['as_of'])}", f"{_int(len(dates))} kỳ trong sổ", "Đếm trên toàn sổ kết quả")
    return f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  {security_meta_tags()}
  {stylesheet_link()}
  <title>Xu hướng Đặc Biệt — Phân tích XSMB</title>
  <style>
{analysis_css()}
{css}
  </style>
</head>
<body class="app-analysis-page app-xh-page">
{app_shell_open(PAGE)}
{analysis_header("Xu hướng Đặc Biệt", "Bảng xu hướng năm chữ số của giải Đặc Biệt: chữ số nào về ở vị trí nào, bao nhiêu kỳ chưa về, "
                 "đường nối các lần về và bản đồ nhiệt tần suất, gan.", meta, section="Thống kê / Đặc Biệt")}
<div class="ui-grid">
{card(controls(data), title="Tuỳ chọn", span=12)}
{card(trend, title="Bảng xu hướng năm vị trí", span=12, flush=True)}
{card(heat, title="Bản đồ nhiệt", span=12)}
{reading_card()}
</div>
<script id="app-xh-data" type="application/json">{json_for_html_script(data)}</script>
<script>{script}</script>
{app_shell_close(PAGE)}
</body>
</html>
"""


def build(data_dir: Path, docs_dir: Path) -> list[Path]:
    if not (data_dir / "xsmb.csv").exists():
        print("Chưa có data/xsmb.csv — bỏ qua trang xu hướng Đặc Biệt.")
        return []
    write_stylesheet(docs_dir)
    dates, digits = st.load(data_dir)
    data = st.payload(dates, digits)
    out = docs_dir / PAGE
    write_page(out, render(data, dates, digits, st.omissions(digits)))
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
