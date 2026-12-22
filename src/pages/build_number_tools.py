from __future__ import annotations

import argparse
import html
from pathlib import Path

from core.paths import TEMPLATES
from pages.build_position_bridges import analysis_css, analysis_header
from soi_cau import number_sets
from web.page_output import write_page
from web.ui_theme import app_shell_close, app_shell_open, card, stylesheet_link, write_stylesheet
from web.web_security import json_for_html_script, security_meta_tags

PAGE = "tao-dan.html"
TABS = (
    ("dau-duoi-tong", "b1", "Đầu · đuôi · tổng"),
    ("cham-tong", "b2", "Chạm · tổng"),
    ("bo-so", "b3", "Bộ số"),
    ("ghep-cham", "b4", "Ghép chạm"),
    ("dan-mau", "b5", "Dàn mẫu"),
    ("loai", "b6", "Loại theo thống kê"),
    ("ghep-dan", "ghep", "Ghép hai dàn"),
    ("muc", "muc", "Mức số"),
    ("3d4d", "d34", "Dàn 3D/4D"),
    ("xien", "xien", "Ghép xiên"),
)
XIEN_LIMIT = 30000
SEPARATORS = ((",", "Dấu phẩy"), ("&", "Dấu &"), (" ", "Khoảng trắng"), (":", "Dấu hai chấm"))


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def _date(iso: str) -> str:
    y, m, d = iso[:10].split("-")
    return f"{d}/{m}/{y}"


def _int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def digits(name: str, legend: str) -> str:
    buttons = "".join(
        f'<button type="button" class="app-dan-digit" data-digit="{d}" aria-pressed="false">{d}</button>'
        for d in range(10)
    )
    return (
        f'<fieldset class="app-dan-digits" data-digits="{name}"><legend>{_e(legend)} '
        f'<output class="app-dan-picked">0</output></legend><div class="app-dan-digit-row">{buttons}</div>'
        '<div class="app-dan-picks"><button type="button" data-pick="even">Chẵn</button>'
        '<button type="button" data-pick="odd">Lẻ</button>'
        '<button type="button" data-pick="clear">Bỏ chọn</button></div></fieldset>'
    )


def field(name: str, label: str, placeholder: str = "", hint: str = "", *, area: bool = False) -> str:
    holder = f' placeholder="{_e(placeholder)}"' if placeholder else ""
    control = (f'<textarea data-field="{name}" rows="4"{holder} spellcheck="false"></textarea>' if area
               else f'<input type="text" data-field="{name}"{holder} autocomplete="off" spellcheck="false">')
    small = f"<small>{_e(hint)}</small>" if hint else ""
    return f'<label class="app-dan-field">{_e(label)}{control}{small}</label>'


def actions(*runs: tuple[str, str], reset: bool = True) -> str:
    buttons = "".join(f'<button type="button" data-run="{_e(op)}">{_e(label)}</button>' for op, label in runs)
    if reset:
        buttons += '<button type="button" data-reset>Xoá thẻ này</button>'
    return f'<div class="app-dan-actions">{buttons}</div>'


def help_text(text: str) -> str:
    return f'<p class="app-dan-help">{_e(text)}</p>'


def chip(attr: str, key: str, label: str, count: int, *, label_html: str | None = None) -> str:
    shown = label_html if label_html is not None else _e(label)
    return (f'<button type="button" class="app-dan-chip" data-{attr}="{_e(key)}" data-label="{_e(label)}" '
            f'aria-pressed="false">{shown} <span class="app-dan-chip-count">{count}</span></button>')


def criteria_counts(data: dict) -> dict[str, int]:
    criteria = data["criteria"]
    mode = criteria["modes"][data["default_gan_mode"]]
    counts = {key: len(criteria[key]) for key in ("lo_gan", "lo_lt", "de_gan")}
    counts.update({key: len(mode[key]) for key in ("cham_gan", "dau_gan", "duoi_gan", "tong_gan")})
    counts["lo_top"] = 0
    for group in data["presets"]:
        for item in group["items"]:
            counts.setdefault(item["key"], len(item["numbers"]))
    return counts


def panel_b1() -> str:
    return "".join((
        help_text("Chọn đầu, đuôi, tổng (tổng hai chữ số lấy hàng đơn vị, từ 0 đến 9) hoặc nhập bộ số. Kết hợp lấy số thoả "
                  "mọi điều kiện đã chọn, Lấy hết lấy số thoả ít nhất một điều kiện, Loại hết lấy phần còn lại của 100 số. "
                  "Ô Thêm và Bỏ áp sau cùng."),
        '<div class="app-dan-fields">', digits("dau", "Đầu"), digits("duoi", "Đuôi"), digits("tong", "Tổng"), "</div>",
        '<div class="app-dan-fields">',
        field("bo", "Bộ số", "VD: 24", "Mỗi số cho cả bộ tám số gồm số lộn và bóng."),
        field("them", "Thêm số", "VD: 88 80"), field("bo-out", "Bỏ số", "VD: 24"), "</div>",
        actions(("ket_hop", "Kết hợp"), ("lay_het", "Lấy hết"), ("loai_het", "Loại hết")),
    ))


def panel_b2() -> str:
    return "".join((
        help_text("Chạm là mọi số có mặt chữ số đã chọn ở hàng chục hoặc hàng đơn vị (19 số mỗi chạm). Chỉ chạm lấy đúng các "
                  "chạm, giao với bộ số nếu có nhập; ba nút còn lại giao, hợp hoặc lấy phần bù của các điều kiện đã nhập."),
        '<div class="app-dan-fields">', digits("cham", "Chạm"), digits("tong", "Tổng"), "</div>",
        '<div class="app-dan-fields">',
        field("bo", "Bộ số", "VD: 01 14 00"), field("them", "Thêm số", "VD: 00 99"), field("bo-out", "Bỏ số", "VD: 11 22"),
        "</div>",
        actions(("chay_cham", "Chỉ chạm"), ("ket_hop", "Kết hợp"), ("lay_het", "Lấy hết"), ("loai_het", "Loại hết")),
    ))


def panel_b3() -> str:
    return "".join((
        help_text("Bộ của số ab gồm ab, ba và các số thay một hay cả hai chữ số bằng bóng (cộng 5): bộ 03 là 03 30 08 80 53 35 "
                  "58 85. Gõ một số vào ô tra nhanh rồi bấm từng số trong bộ để thêm vào ô bộ số."),
        '<div class="app-dan-fields">', digits("cham", "Chạm"), digits("tong", "Tổng"), "</div>",
        '<div class="app-dan-fields">',
        field("bo", "Bộ số", "VD: 01 14 00"),
        field("tra", "Tra nhanh bộ số", "VD: 01"),
        '<div class="app-dan-lookup" data-bo-lookup aria-live="polite"></div>',
        "</div>",
        '<div class="app-dan-fields">', field("them", "Thêm số", "Thêm vào kết quả"),
        field("bo-out", "Bỏ số", "Loại khỏi kết quả"), "</div>",
        actions(("chi_bo", "Chỉ lọc bộ"), ("ket_hop", "Kết hợp bộ · tổng · chạm"), ("lay_het", "Lấy hết bộ · tổng · chạm")),
    ))


def panel_b4() -> str:
    return "".join((
        help_text("Ghép trong lấy mọi số tạo từ hai chữ số đã chọn (kể cả kép). Ghép ngoài lấy số có đúng một chữ số đã chọn, "
                  "ghép với chữ số chưa chọn theo cả hai chiều. Chạm ghép tổng lấy hợp của các chạm và các tổng cùng chữ số."),
        '<div class="app-dan-fields">', digits("cham", "Chữ số chạm"),
        field("them", "Thêm số", "VD: 00 99"), field("bo-out", "Bỏ số", "Loại khỏi kết quả"), "</div>",
        actions(("trong", "Ghép trong"), ("ngoai", "Ghép ngoài"), ("tong", "Chạm ghép tổng")),
    ))


def panel_b5(data: dict) -> str:
    groups = []
    for group in data["presets"]:
        chips = "".join(chip("preset", item["key"], item["label"], len(item["numbers"])) for item in group["items"])
        groups.append(f'<div class="app-dan-group"><h3>{_e(group["title"])}</h3><div class="app-dan-chips">{chips}</div></div>')
    return "".join((
        help_text("Bấm chọn một hay nhiều dàn mẫu. Lấy hết là hợp, Lấy trùng là giao của các mẫu đã chọn; Mẫu chọn cuối lấy "
                  "riêng mẫu vừa bấm sau cùng. Con số cạnh tên là số phần tử của mẫu."),
        *groups,
        '<p class="app-dan-help">Đã chọn <output class="app-dan-selected">0</output> mẫu.</p>',
        actions(("all", "Lấy hết"), ("trung", "Lấy trùng"), ("last", "Mẫu chọn cuối")),
    ))


def panel_b6(data: dict) -> str:
    mode = next(m for m in data["gan_modes"] if m["key"] == data["default_gan_mode"])
    options = "".join(
        f'<option value="{m["key"]}"{" selected" if m["key"] == data["default_gan_mode"] else ""}>'
        f'{_e(m["label"])} · chạm {m["cham"]}, khác {m["khac"]}</option>'
        for m in data["gan_modes"]
    )
    n = criteria_counts(data)
    cham = f'Chạm gan ≥ <span data-gan-cham>{mode["cham"]}</span> kỳ'
    khac = f'&gt; <span data-gan-khac>{mode["khac"]}</span> kỳ'
    dynamic = "".join((
        chip("criterion", "lo_gan", f'LOTO gan ≥ {data["lo_gan_min"]} kỳ', n["lo_gan"]),
        chip("criterion", "lo_lt", "LOTO về hai kỳ liền", n["lo_lt"]),
        chip("criterion", "lo_top", "LOTO hot (ô nhập)", n["lo_top"]),
        chip("criterion", "cham_gan", "Chạm gan", n["cham_gan"], label_html=cham),
        chip("criterion", "dau_gan", "Đầu gan", n["dau_gan"], label_html=f"Đầu gan {khac}"),
        chip("criterion", "duoi_gan", "Đuôi gan", n["duoi_gan"], label_html=f"Đuôi gan {khac}"),
        chip("criterion", "tong_gan", "Tổng gan", n["tong_gan"], label_html=f"Tổng gan {khac}"),
        chip("criterion", "de_gan", f'Đặc Biệt gan ≥ {data["de_gan_min"]} kỳ', n["de_gan"]),
    ))
    fixed = "".join(chip("criterion", item["key"], item["label"], n[item["key"]]) for item in data["fixed"])
    return "".join((
        help_text(f"Bỏ khỏi dàn gốc mọi số thuộc các tiêu chí đã chọn (để trống dàn gốc là 100 số). Tiêu chí theo dữ liệu tính "
                  f"trên {_int(data['draws'])} kỳ của sổ kết quả, tới kỳ {_date(data['as_of'])}; gan là số kỳ chưa về tính "
                  "tới kỳ ấy. Đặc Biệt, đầu, đuôi, tổng và chạm xét hai số cuối giải Đặc Biệt."),
        '<div class="app-dan-fields">',
        field("goc", "Dàn gốc", "Để trống = 100 số", area=True),
        '<div class="app-dan-group">',
        field("hot", "LOTO hot", "Dán danh sách số", "Chuẩn hoá bỏ ngày tháng và tách thành từng cặp hai chữ số."),
        '<div class="app-dan-actions"><button type="button" class="app-dan-secondary" data-normalize>Chuẩn hoá số</button></div>',
        f'<label class="app-dan-field">Mức gan<select data-field="gan-mode">{options}</select></label>',
        "</div></div>",
        f'<div class="app-dan-group"><h3>Theo dữ liệu tới kỳ {_date(data["as_of"])}</h3><div class="app-dan-chips">{dynamic}</div></div>',
        f'<div class="app-dan-group"><h3>Cố định</h3><div class="app-dan-chips">{fixed}</div></div>',
        '<p class="app-dan-describe" data-describe aria-live="polite"></p>',
        '<p class="app-dan-help">Đang chọn <output class="app-dan-selected">0</output> tiêu chí.</p>',
        actions(("loai", "Thực hiện loại")),
    ))


def _ghep_box(name: str, title: str) -> str:
    return (
        f'<div class="app-dan-box"><div class="app-dan-box-head"><span>{_e(title)}</span>'
        f'<output data-count="{name}">0 số</output></div>'
        f'<label class="app-dan-field">Các số của {_e(title.lower())}'
        f'<textarea data-field="{name}" rows="5" placeholder="VD: 01 12 23" spellcheck="false"></textarea></label>'
        f'<div class="app-dan-picks"><button type="button" data-sort="{name}">Sắp xếp</button>'
        f'<button type="button" data-clear="{name}">Xoá</button></div></div>'
    )


def panel_ghep() -> str:
    return "".join((
        help_text("Nhập hai dàn rồi chọn phép ghép. Đảo dàn 1 sang dàn 2 ghi số lộn của mọi số trong dàn 1 vào dàn 2."),
        '<div class="app-dan-two">', _ghep_box("d1", "Dàn 1"), _ghep_box("d2", "Dàn 2"), "</div>",
        '<div class="app-dan-picks"><button type="button" data-reverse>Đảo dàn 1 sang dàn 2</button></div>',
        actions(("trung", "Lấy trùng"), ("het", "Lấy hết"), ("loai", "Loại hết"), ("1loai2", "Dàn 1 bỏ dàn 2"),
                ("2loai1", "Dàn 2 bỏ dàn 1")),
    ))


def panel_muc() -> str:
    return "".join((
        help_text("Dán một hay nhiều dàn. Tạo mức 2D đếm mỗi số xuất hiện bao nhiêu lần: mức 0 là số không có mặt, mức k là "
                  "số có mặt đúng k lần. Hợp dàn bỏ số trùng; Tần suất chữ số đếm từng chữ số 0–9; Ngẫu nhiên rút số lượng "
                  "đã nhập (mặc định 64) và ghi luôn vào ô nhập."),
        '<div class="app-dan-fields">',
        field("muc", "Dàn số", "Dán các dàn, mỗi dàn một dòng", area=True),
        field("rand-n", "Số lượng ngẫu nhiên", "64"),
        "</div>",
        actions(("2d", "Tạo mức 2D"), ("union2d", "Hợp dàn"), ("1d", "Tần suất chữ số"), ("random", "Ngẫu nhiên")),
    ))


def panel_d34() -> str:
    return "".join((
        help_text("Ghép thẳng: càng 4D đứng trước càng 3D rồi tới dàn 2D gốc (để trống là 00–99); chỉ có càng 4D thì càng 3D "
                  "lấy đủ 0–9. Ghép chồng nối các cặp có chữ số trùng nhau: CD + DE thành 3D, BC + CD + DE thành 4D. "
                  "Tách dàn đọc lại càng và từng cặp vị trí của dàn 3D/4D."),
        '<div class="app-dan-group"><h3>Ghép thẳng từ càng</h3><div class="app-dan-fields">',
        field("c4", "Càng 4D", "VD: 12"), field("c3", "Càng 3D", "VD: 345"),
        field("goc", "Dàn 2D gốc", "Để trống = 00–99", area=True),
        "</div>", actions(("multiply", "Tạo dàn từ càng"), reset=False), "</div>",
        '<div class="app-dan-group"><h3>Ghép chồng 3D/4D</h3><div class="app-dan-fields">',
        field("bc", "Dàn BC", "Chỉ cần cho 4D", area=True), field("cd", "Dàn CD", area=True), field("de", "Dàn DE", area=True),
        "</div>", actions(("overlap3d", "Ghép 3D (CD + DE)"), ("overlap4d", "Ghép 4D (BC + CD + DE)"), reset=False), "</div>",
        '<div class="app-dan-group"><h3>Tách dàn 3D/4D</h3><div class="app-dan-fields">',
        field("tach", "Dàn 3D/4D", "VD: 123 4567", area=True),
        "</div>", actions(("extract", "Tách dàn")), "</div>",
    ))


def panel_xien() -> str:
    radios = "".join(
        f'<label><input type="radio" name="app-dan-xien-sep" data-field="sep" value="{_e(value)}"'
        f'{" checked" if i == 0 else ""}> {_e(name)}</label>'
        for i, (value, name) in enumerate(SEPARATORS)
    )
    return "".join((
        help_text(f"Ghép mọi bộ xiên 2, 3 hoặc 4 từ dàn LOTO (bỏ số trùng, theo thứ tự tăng dần). Kết quả quá "
                  f"{_int(XIEN_LIMIT)} bộ bị từ chối để trình duyệt không treo."),
        '<div class="app-dan-fields">', field("xien", "Dàn LOTO", "VD: 01 12 23 34", area=True),
        f'<fieldset class="app-dan-seps"><legend>Dấu nối trong một bộ</legend>{radios}</fieldset>', "</div>",
        actions(("x2", "Xiên 2"), ("x3", "Xiên 3"), ("x4", "Xiên 4")),
    ))


def tool_card(data: dict) -> str:
    bodies = {
        "b1": panel_b1(), "b2": panel_b2(), "b3": panel_b3(), "b4": panel_b4(), "b5": panel_b5(data),
        "b6": panel_b6(data), "ghep": panel_ghep(), "muc": panel_muc(), "d34": panel_d34(), "xien": panel_xien(),
    }
    tabs = "".join(
        f'<button type="button" role="tab" id="app-dan-tab-{slug}" data-tab="{slug}" aria-controls="app-dan-panel-{slug}" '
        f'aria-selected="{"true" if i == 0 else "false"}" tabindex="{0 if i == 0 else -1}">{_e(name)}</button>'
        for i, (slug, _, name) in enumerate(TABS)
    )
    panels = "".join(
        f'<div class="app-dan-panel" role="tabpanel" id="app-dan-panel-{slug}" aria-labelledby="app-dan-tab-{slug}" '
        f'data-tool="{tool}" tabindex="0"{"" if i == 0 else " hidden"}>{bodies[tool]}</div>'
        for i, (slug, tool, _) in enumerate(TABS)
    )
    body = f'<div class="app-dan-tabs" role="tablist" aria-label="Công cụ tạo dàn">{tabs}</div>{panels}'
    return card(body, title="Công cụ", span=12, flush=True).replace(
        '<section class="', '<section id="app-dan-tool" data-no-evidence class="', 1)


def result_card() -> str:
    body = (
        '<p class="app-dan-status" id="app-dan-status" role="status" aria-live="polite"></p>'
        '<textarea id="app-dan-output" rows="6" readonly aria-label="Dàn kết quả" spellcheck="false"></textarea>'
        '<div class="app-dan-actions"><button type="button" id="app-dan-copy">Sao chép</button>'
        '<button type="button" id="app-dan-to-ghep" class="app-dan-secondary">Đưa vào dàn 1</button>'
        '<button type="button" id="app-dan-clear" class="app-dan-secondary">Xoá kết quả</button></div>'
    )
    aside = '<span class="app-analysis-caption" id="app-dan-result-label">Chưa có kết quả</span>'
    return card(body, title="Kết quả", aside=aside, span=12, lift=True).replace(
        '<section class="', '<section id="app-dan-result" data-no-evidence class="app-dan-result ', 1)


def client_payload(data: dict) -> dict:
    criteria = data["criteria"]
    return {
        "as_of": data["as_of"],
        "presets": data["presets"],
        "gan_modes": data["gan_modes"],
        "default_gan_mode": data["default_gan_mode"],
        "criteria": {key: criteria[key] for key in ("lo_gan", "lo_lt", "de_gan", "modes")},
    }


def render(data: dict) -> str:
    css = (TEMPLATES / "number_tools.css").read_text(encoding="utf-8")
    script = (TEMPLATES / "number_tools.js").read_text(encoding="utf-8")
    meta = (f"Dữ liệu tới kỳ {_date(data['as_of'])}", f"{_int(data['draws'])} kỳ", "Tính ngay trên trình duyệt")
    return f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  {security_meta_tags()}
  {stylesheet_link()}
  <title>Công cụ tạo dàn — Phân tích XSMB</title>
  <style>
{analysis_css()}
{css}
  </style>
</head>
<body class="app-analysis-page app-dan-page">
{app_shell_open(PAGE)}
{analysis_header("Công cụ tạo dàn", "Lọc dàn theo đầu, đuôi, tổng, chạm, bộ số và dàn mẫu; loại số theo thống kê của sổ kết quả; "
                 "ghép hai dàn, tạo mức, dàn 3D/4D và bộ xiên.", meta, section="Công cụ / Miền Bắc")}
<div class="ui-grid">{tool_card(data)}{result_card()}</div>
<script id="app-dan-data" type="application/json">{json_for_html_script(client_payload(data))}</script>
<script>{script}</script>
{app_shell_close(PAGE)}
</body>
</html>
"""


def build(data_dir: Path, docs_dir: Path) -> list[Path]:
    if not (data_dir / "xsmb.csv").exists():
        print("Chưa có data/xsmb.csv — bỏ qua trang tạo dàn.")
        return []
    write_stylesheet(docs_dir)
    out = docs_dir / PAGE
    write_page(out, render(number_sets.payload(data_dir)))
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
