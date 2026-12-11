from __future__ import annotations

import html

import pandas as pd

from web.lab_ui import lab_card
from core.lottery_codes import lottery_code
from web.ui_locale import column_label, localize_mapping_for_display, value_label
from web.ui_theme import dataframe_table, definition_table, raw_details, render_table
from core.paths import TEMPLATES


def dashboard_styles() -> str:
    return '<style id="app-dashboard-style">' + TEMPLATES.joinpath(
        "dashboard_tables.css"
    ).read_text(encoding="utf-8") + '</style>'


def _text(value) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "Có" if value else "Không"
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value_label(value))


def _facts(items: list[tuple[str, object]]) -> str:
    return '<dl class="app-dash-facts">' + ''.join(
        f'<div><dt>{html.escape(label)}</dt><dd>{html.escape(_text(value))}</dd></div>'
        for label, value in items
    ) + '</dl>'


def _mark_table(table: str, kind: str) -> str:
    return table.replace('class="ui-table"', f'class="ui-table app-dash-table app-dash-{kind}"')


def _audit(payload: dict, *, metadata: dict | None = None) -> str:
    result = ""
    if metadata:
        result = ('<details class="app-dash-audit"><summary>Thông tin thẩm định và cấu hình</summary>'
                  + _mark_table(definition_table(localize_mapping_for_display(metadata)), "properties")
                  + '</details>')
    return '<div class="app-dash-proof">' + result + raw_details(payload) + '</div>'


def _caption(text: str) -> str:
    return f'<p class="app-dash-caption">{html.escape(text)}</p>'


def _channel(mode: str) -> str:
    return "LOTO" if mode == "loto" else "Đặc Biệt"


def forecast_card(frame, mode: str) -> str:
    if frame.empty or not {"number", "prob"}.issubset(frame.columns):
        table = '<p class="ui-table-empty">Chưa có dữ liệu.</p>'
    else:
        view = frame[["number", "prob"]].copy()
        view["number"] = view["number"].map(lottery_code)
        view["prob"] = view["prob"].astype(float).map(lambda value: f"{value:.6f}")
        view = view.rename(columns=column_label)
        view.insert(0, "#", range(1, len(view) + 1))
        table = _mark_table(dataframe_table(view, align=["right", "left", "right"], key_column=1), "ranking")
    note = ("Xác suất xuất hiện ít nhất một lần trong kỳ." if mode == "loto"
            else "Xác suất của hai chữ số cuối giải Đặc Biệt.")
    return lab_card(_caption(note) + table,
                    title=f"Xác suất {_channel(mode)} cao nhất", span=6,
                    aside=f'<span class="app-dash-tag">{len(frame)} ứng viên</span>',
                    ident=f"app-lab-{mode}")


def picks_card(payload: dict, mode: str) -> str:
    rows = []
    for count in (4, 8, 10):
        numbers = payload.get(f"top{count}")
        chips = ' '.join(f'<span class="app-dash-code">{html.escape(lottery_code(number))}</span>'
                        for number in numbers) if isinstance(numbers, list) else ''
        rows.append(f'<tr><td class="app-dash-pick-label">Top {count}</td>'
                    f'<td><div class="app-dash-codes">{chips or "Chưa có dữ liệu"}</div></td></tr>')
    table = (f'<div class="ui-table-wrap"><table class="ui-table app-dash-table app-dash-picks" data-picks-mode="{mode}">'
             '<thead><tr><th scope="col">Nhóm</th><th scope="col">Các số theo thứ tự công bố</th></tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table></div>')
    online = payload.get("online") or {}
    status = {"shadow": "Theo dõi đối chứng", "active": "Đang áp dụng"}.get(online.get("status"), "—")
    meta = payload.get("meta") or {}
    active = meta.get("active")
    stacked = "Đang áp dụng" if active is True else "Chưa áp dụng" if active is False else "—"
    body = _facts([("Kỳ dự báo", payload.get("target_date")), ("Ngày dữ liệu neo", payload.get("anchor_date"))])
    body += table + _facts([("Mô hình xếp chồng", stacked), ("Học trực tuyến", status),
                           ("Kỳ đã chốt", online.get("n_settled"))]) + _audit(payload)
    return lab_card(body, title=f"Danh sách gợi ý ({_channel(mode)})", span=6,
                    ident="app-lab-picks" if mode == "loto" else "app-dash-picks-de")


def weights_card(payload: dict, mode: str) -> str:
    weights = payload.get("weights") or {}
    labels = {"w_active": "Cầu đang chạy", "w_stable": "Cầu ổn định", "w_ml": "Học máy",
              "w_cau": "Cầu-kèo AI/ML", "w_stat": "Thống kê"}
    rows = [(labels.get(key, column_label(key)), _text(value)) for key, value in weights.items()]
    table = _mark_table(render_table(["Thành phần", "Trọng số"], rows,
                                    align=["left", "right"]), "weights")
    metadata = {key: value for key, value in payload.items() if key not in {"weights", "mode"}}
    body = _caption(payload.get("nguon", "Chưa có thông tin xuất xứ")) + table + _audit(payload, metadata=metadata)
    return lab_card(body, title=f"Trọng số ({_channel(mode)})", span=6,
                    ident="app-lab-weights" if mode == "loto" else "app-dash-weights-de")


def calibration_card(payload: dict, mode: str) -> str:
    params = payload.get("params") or {}
    labels = {"a": "Hệ số a", "b": "Độ lệch b", "temperature": "Nhiệt độ hiệu chỉnh"}
    rows = [(label, _text(params.get(key))) for key, label in labels.items()]
    selection = payload.get("selection") or {}
    chosen = selection.get("chosen")
    method = "Giữ nguyên xác suất" if chosen == "identity" else _text(chosen)
    body = _facts([("Phương pháp được chọn", method), ("Số ngày huấn luyện", selection.get("fit_days")),
                   ("Số ngày kiểm định riêng", selection.get("holdout_days"))])
    body += _mark_table(render_table(["Tham số", "Giá trị"], rows, align=["left", "right"]), "calibration")
    body += _audit(payload, metadata={key: value for key, value in payload.items() if key != "params"})
    return lab_card(body, title=f"Hiệu chỉnh ({_channel(mode)})", span=6,
                    ident=f"app-dash-calibration-{mode}")


def ml_prediction_table(frame) -> tuple[str, str]:
    if frame.empty:
        return '<p class="ui-table-empty">Chưa có bản dự báo để hiển thị. Vui lòng xem lại sau khi cập nhật.</p>', ""
    cols = [c for c in ["predict_for_date", "number", "prob_percent", "prob"] if c in frame.columns]
    view = frame[cols].copy()
    if "number" in view:
        view["number"] = view["number"].map(lottery_code)
    if "prob_percent" in view.columns:
        view["prob_percent"] = view["prob_percent"].astype(float).map(lambda x: f"{x:.3f}%")
    if "prob" in view.columns:
        view["prob"] = view["prob"].astype(float).map(lambda x: f"{x:.6f}")
    date = ""
    if "predict_for_date" in view.columns:
        date = str(view["predict_for_date"].iloc[0])
        view = view.drop(columns=["predict_for_date"])
    view = view.rename(columns=column_label)
    view.insert(0, "Hạng", range(1, len(view) + 1))
    align = ["right", "left"] + ["right"] * (len(view.columns) - 2)
    return _mark_table(dataframe_table(view, align=align, key_column=1), "ml"), date


def _ml_trust(frame) -> tuple[str, str, str]:
    trust = pd.to_numeric(frame.get("model_trust", pd.Series(dtype=float)), errors="coerce")
    if not (len(frame) > 0 and len(trust) == len(frame) and trust.between(0, 1).all()):
        return ("missing", "—", "Chưa có đủ mức tin thành phần ML trong báo cáo này. "
                "Không suy mức tin từ xác suất dự báo.")
    low, high = float(trust.min()), float(trust.max())
    value = (f"{low:.1%}" if low == high else f"{low:.1%}–{high:.1%}").replace(".", ",")
    if high == 0:
        return ("zero", value, "Mức tin thành phần ML bằng 0: xác suất được co hoàn toàn về xác suất nền. "
                "Thứ hạng có thể dùng xác suất thô để phá hòa; thứ hạng ấy không chứng minh lợi thế dự báo.")
    return ("active", value, "Mức tin thành phần ML điều khiển phép co xác suất thô về mức nền. "
            "Đây là trọng số của thành phần ML, không phải xác suất trúng hay Confidence Score.")


def ml_card(frame, mode: str, table: str, date: str) -> str:
    state, value, note = _ml_trust(frame)
    summary = (
        f'<div class="app-dash-ml-summary app-lab-summary" data-ml-trust-state="{state}">'
        '<dl class="app-dash-facts">'
        f'<div><dt>Kỳ dự báo</dt><dd class="app-lab-forecast-date">{html.escape(date or "—")}</dd></div>'
        f'<div><dt>Mức tin thành phần ML</dt><dd><strong data-ml-trust data-evidence="ml-{mode}-summary">'
        f'{html.escape(value)}</strong></dd></div>'
        f'<div><dt>Danh sách công bố</dt><dd>{len(frame)} số</dd></div></dl>'
        f'<p class="app-dash-caption app-lab-trust-note">{html.escape(note)}</p></div>'
    )
    return lab_card(summary + table, title=f"Thành phần ML ({_channel(mode)})", span=6,
                    aside=f'<span class="app-dash-tag">Top {len(frame)}</span>',
                    ident=f"app-dash-ml-{mode}")


def dashboard_group(index: int, title: str, note: str, cards: str) -> str:
    return (f'<section class="app-dash-group" aria-label="{html.escape(title)}">'
            f'<header class="app-dash-group-head"><span>{index:02d}</span><div><h2>{html.escape(title)}</h2>'
            f'<p>{html.escape(note)}</p></div></header><div class="ui-grid ai-signal-grid">{cards}</div></section>')
