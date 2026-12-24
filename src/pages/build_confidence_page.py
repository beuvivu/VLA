from __future__ import annotations

import argparse
import html
import json
from datetime import date
from pathlib import Path

from core.atomic_io import atomic_write_text
from web.page_output import write_page
from web.ui_locale import mode_label
from web.ui_theme import app_shell_close, app_shell_open, stylesheet_link, write_stylesheet
from web.lab_ui import lab_card as card, lab_footer, lab_guide, lab_hero, lab_jump, lab_styles
from web.web_security import security_meta_tags

PAGE = "do-tin-cay.html"

_TIER_BADGE = {"High": "ui-badge-ok", "Medium": "ui-badge-warn", "Low/Noise": "ui-badge-mute"}
_TIER_WORD = {"High": "Cao", "Medium": "Trung bình", "Low/Noise": "Thấp / nhiễu"}


def _pct(value: float | None, digits: int = 1) -> str:
    if value is None or value != value:
        return "—"
    return f"{value * 100:.{digits}f}%".replace(".", ",")


def _num(value: float | None, digits: int = 3) -> str:
    if value is None or value != value:
        return "—"
    return f"{value:.{digits}f}".replace(".", ",")


def _count(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def _p(value: float, floor: float) -> str:
    return f"< {_num(floor, 3)}" if value <= floor else _num(value, 3)


def _badge(tier: str) -> str:
    return (f'<span class="ui-badge {_TIER_BADGE.get(tier, "ui-badge-mute")}">'
            f"{html.escape(_TIER_WORD.get(tier, tier))}</span>")


def _table(head: list[str], rows: list[list[str]], numeric: str = "ui-r2 ui-r3 ui-r4") -> str:
    thead = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return (f'<div class="ui-table-wrap"><table class="ui-table {numeric}">'
            f"<thead><tr>{thead}</tr></thead><tbody>{body}</tbody></table></div>")


def summary_cards(report: dict) -> str:
    cards = []
    for mode in ("loto", "de"):
        counts = report["counts"][mode]
        top = report["max_component"][mode]
        strongest = max(top.values())
        cards.append(
            '<article class="ui-kpi">'
            f'<span class="ui-kpi-label">{html.escape(mode_label(mode))} · kỳ '
            f'{html.escape(report["generated_for"])}</span>'
            f'<b class="ui-kpi-value">{counts["High"]} · {counts["Medium"]} · {counts["Low/Noise"]}</b>'
            '<span class="ui-kpi-sub">con ở tầng Cao · Trung bình · Thấp/nhiễu. '
            f"Thành phần mạnh nhất cả bảng: <b>{_pct(strongest)}</b>.</span>"
            "</article>"
        )
    null = report["null"]
    cards.append(
        '<article class="ui-kpi">'
        '<span class="ui-kpi-label">Đối chứng</span>'
        f'<b class="ui-kpi-value">{_count(null["sims"])}</b>'
        f'<span class="ui-kpi-sub">lịch sử công bằng giả lập, mỗi lịch sử {_count(null["draws"])} kỳ '
        f"× 27 giải. Dữ liệu thật: {_count(report['draws'])} kỳ "
        f"({html.escape(report['first_draw'])} → {html.escape(report['last_draw'])}).</span>"
        "</article>"
    )
    return f'<div class="ui-kpi-grid" data-evidence-split>{"".join(cards)}</div>'


def rules_card(report: dict) -> str:
    naive = report["naive_false_alarm"]
    th = report["thresholds"]
    return (
        '<p class="ui-muted">Mỗi con có ba thành phần: <b>Bayes</b> (hậu nghiệm xác suất về cao '
        "hơn tỉ lệ nền), <b>Markov</b> (xác suất về theo đúng trạng thái kỳ trước của con đó) và "
        "<b>Cầu</b> (cầu vị trí tốt nhất ghép ra con đó từ kỳ vừa quay). Tin cậy của một thành "
        "phần là tỉ lệ lịch sử công bằng mà <b>tín hiệu mạnh nhất của cả họ</b> còn yếu hơn nó — "
        "tức 1 − p đã hiệu chỉnh cho việc soi nhiều con, nhiều cặp, nhiều cầu cùng lúc.</p>"
        + _table(
            ["Tầng", "Điều kiện", "Score"],
            [
                [_badge("High"), f"cả ba thành phần &gt; {_pct(th['high'], 0)}", "thành phần yếu nhất"],
                [_badge("Medium"), f"ít nhất hai thành phần ≥ {_pct(th['medium'], 0)}",
                 "thành phần mạnh thứ hai"],
                [_badge("Low/Noise"), "còn lại — bỏ qua / gắn cờ nhiễu", "thành phần mạnh thứ hai"],
            ],
            numeric="",
        )
        + '<p class="ui-muted">Vì sao không dùng thẳng hậu nghiệm Bayes: trong các lịch sử '
        f"hoàn toàn ngẫu nhiên, <b>{_pct(naive['bayes_99'])}</b> có ít nhất một con đạt "
        f"hậu nghiệm &gt; 99%, <b>{_pct(naive['bayes_95'])}</b> có một con &gt; 95%; bản 60 kỳ "
        f"gần nhất (kiểu \"đang nóng\") cho con &gt; 85% ở <b>{_pct(naive['bayes60_85'])}</b> "
        "lịch sử. Con số ấy nói về việc chọn con đẹp nhất trong 100 con, không nói về kỳ tới.</p>"
    )


def matrix_card(report: dict, mode: str) -> str:
    rows = [r for r in report["matrix"] if r["mode"] == mode]
    ranked = sorted(rows, key=lambda r: (-r["score"], r["number"]))
    shown = [r for r in ranked if r["published"]]
    shown += [r for r in ranked if not r["published"]][: max(0, 10 - len(shown))]
    shown = sorted(shown, key=lambda r: (-r["score"], r["number"]))

    def line(r):
        mark = " <small>(đang công bố)</small>" if r["published"] else ""
        return [
            f"<b>{html.escape(r['number'])}</b>{mark}",
            _badge(r["tier"]),
            _pct(r["score"]),
            f"{_num(r['naive_bayes'], 3)} → <b>{_pct(r['c_bayes'])}</b>",
            f"{_num(r['markov_signal'], 2)} → <b>{_pct(r['c_markov'])}</b>",
            f"{_pct(r['cau_rate'], 2)} → <b>{_pct(r['c_cau'])}</b>",
        ]

    head = ["Số", "Tầng", "Score", "Bayes: hậu nghiệm → tin cậy", "Markov: z → tin cậy",
            "Cầu: tỉ lệ trúng → tin cậy"]
    numeric = "ui-r3 ui-r4 ui-r5 ui-r6"
    full = _table(head, [line(r) for r in sorted(rows, key=lambda r: r["number"])], numeric)
    return (
        _table(head, [line(r) for r in shown], numeric)
        + f'<details class="ui-details"><summary>Cả 100 con {html.escape(mode_label(mode))}</summary>'
        f"{full}</details>"
    )


def families_card(report: dict) -> str:
    fams = report["families"]
    floor = report.get("p_floor", 1.0 / 1001)
    strict = 0.05 / len(fams)
    rows = []
    for f in fams:
        if f["p"] < strict:
            verdict = "khác ngẫu nhiên, qua hiệu chỉnh"
        elif f["p"] < 0.05:
            verdict = "đạt ngưỡng đơn lẻ, KHÔNG qua hiệu chỉnh"
        else:
            verdict = "trong vùng ngẫu nhiên"
        rows.append([
            html.escape(f["label"]), _count(f["size"]),
            _num(f["observed"], 4), _num(f["null_median"], 4), _p(f["p"], floor),
            html.escape(verdict),
        ])
    return (
        _table(["Trục khảo sát", "Cỡ họ", "Thật", "Trung vị ngẫu nhiên", "p", "Kết luận"], rows,
               numeric="ui-r2 ui-r3 ui-r4 ui-r5")
        + f'<p class="ui-muted" data-evidence-split>p là tỉ lệ lịch sử công bằng có tín hiệu mạnh nhất của họ ≥ tín '
        f"hiệu thật. Soi {len(fams)} họ cùng lúc nên ngưỡng Bonferroni là "
        f"{_num(strict, 4)}.</p>"
    )


def oos_card(report: dict) -> str:
    rows = [
        [html.escape(r["label"]),
         _pct(r["in_sample"], 2) if r.get("in_sample") is not None else "—",
         f"{_pct(r['rate'], 2)} ({_count(r['hits'])}/{_count(r['n'])})",
         _pct(r["base"], 2), _num(r["z"], 2)]
        for r in report["out_of_sample"]
    ]
    if not rows:
        return '<p class="ui-table-empty">Chưa đủ lịch sử để tách mẫu.</p>'
    return (
        _table(["Tín hiệu chọn trên 2015–2023", "Trong mẫu", "Ngoài mẫu (2024 → nay)", "Nền", "z"],
               rows)
        + '<p class="ui-muted">Tín hiệu thật thì phải còn khi đổi sang dữ liệu nó chưa thấy. '
        "|z| &lt; 2 nghĩa là ngoài mẫu không phân biệt được với tỉ lệ nền.</p>"
    )


def intervention_card(report: dict) -> str:
    block = report.get("intervention")
    if not block:
        return '<p class="ui-table-empty">Chưa có bảng kết quả đầy đủ để kiểm.</p>'
    rows = [
        [html.escape(t["label"]), f'<span data-evidence-split>{html.escape(t["detail"])}</span>', _p(t["p"], 0.001), _p(t["p_holm"], 0.001)]
        for t in block["tests"]
    ]
    return (
        '<p class="ui-muted">Không phép kiểm nào chứng minh được "không có can thiệp". Câu hỏi '
        "trả lời được là: nếu có sắp đặt, nó có để lại dấu vết nào trên kết quả công bố mà người "
        "ngoài khai thác được không. Bốn dấu vết thường gặp nhất:</p>"
        + _table(["Dấu vết", "Số đo", "p", "p (Holm)"], rows, numeric="ui-r3 ui-r4")
        + '<p class="ui-muted">p (Holm) ≥ 0,05 ở mọi dòng nghĩa là kết quả công bố không mang dấu '
        "vết khai thác được. Một sắp đặt nhắm vào những con <b>được đặt nhiều</b> thì không hiện "
        "trên kết quả — và khi ấy, theo những cầu phổ biến là theo đúng những con dễ bị né nhất.</p>"
    )


def risk_card(report: dict) -> str:
    risk = report["risk"]
    dist = risk["numbers_hit"]
    total = sum(dist) or 1
    head = [str(i) for i in range(min(len(dist), 6))]
    cells = [_pct(dist[i] / total) for i in range(min(len(dist), 5))]
    tail = sum(dist[5:]) / total if len(dist) > 5 else 0.0
    if len(dist) > 5:
        head[5] = "≥ 5"
        cells.append(_pct(tail))
    de_line = (
        f" Mười con Đặc Biệt đang công bố chứa con về trong {_pct(risk['de_hit_share'])} số kỳ "
        "(đoán bừa 10 con: 10%)."
        if risk.get("de_hit_share") is not None else ""
    )
    origin = (
        f"đang công bố ở {html.escape(risk['picks_source'])}"
        if risk.get("picks_source") else "có Score cao nhất (chưa có dự báo công bố cho kỳ này)"
    )
    return (
        f'<p class="ui-muted">{_count(risk["scenarios"])} kỳ kế tiếp giả lập với '
        f"{len(risk['picks'])} con LOTO {origin} — "
        f"{', '.join(html.escape(p) for p in risk['picks'])}: số con trong nhóm có về.</p>"
        + _table(head, [cells], numeric="")
        + f'<p class="ui-muted">Trung bình {_num(risk["mean_occurrences"], 2)} lượt về mỗi kỳ.'
        f"{de_line} Hoà vốn cần trả ít nhất <b>{_num(risk['breakeven_loto'], 2)} lần</b> tiền "
        f"đặt cho mỗi lượt về LOTO và <b>{_num(risk['breakeven_de'], 0)} lần</b> cho Đặc Biệt; "
        "mọi mức trả thấp hơn cho kỳ vọng âm. Vì không con nào có xác suất khác tỉ lệ nền, "
        "<b>chọn con nào cũng không đổi được kỳ vọng</b>: rủi ro chỉ giảm khi giảm số tiền "
        "đặt, không giảm được bằng cách chọn số.</p>"
    )


def feedback_card(report: dict) -> str:
    fb = report.get("feedback") or {}
    words = {"chua_du": "chưa đủ kỳ", "vung_0": "vùng 0", "te_hon": "TỆ HƠN nền", "hon": "HƠN nền"}
    rows = []
    for check in fb.get("monitor", []):
        mode = check["mode"]
        scores = fb.get("modes", {}).get(mode, {})
        rows.append([
            html.escape(mode_label(mode)),
            f"{scores.get('days', 0)}",
            f"{_num(scores.get('logloss_model'), 6)} / {_num(scores.get('logloss_base'), 6)}",
            f"{_num(scores.get('brier_model'), 6)} / {_num(scores.get('brier_base'), 6)}",
            f"{check['days']} kỳ: {html.escape(words.get(check['state'], check['state']))}",
        ])
    if not rows:
        return '<p class="ui-table-empty">Chưa có kỳ đã công bố để chấm.</p>'
    return (
        _table(["", "Kỳ chấm", "Log-loss mô hình / nền", "Brier mô hình / nền",
                "Bộ theo dõi (z = 3)"], rows)
        + '<p class="ui-muted">Vòng phản hồi chấm đúng vector xác suất đã công bố trước kỳ quay '
        'với kết quả thật; chi tiết ở trang <a href="model-quality.html">Chất lượng mô hình</a>. '
        "Trọng số chỉ được đổi khi bản mới thắng cả mặc định lẫn dự báo hằng số trên dữ liệu "
        "chưa thấy — đổi theo biến động là cách chắc nhất để khớp nhiễu.</p>"
    )


_HOT_TAIL_WORDS = {
    "dang_thu": "Đang thu thập — chưa đủ kỳ để kết luận.",
    "xac_nhan": "XÁC NHẬN: đuôi nóng về nhiều hơn một cách có ý nghĩa trên các kỳ chưa từng thấy.",
    "bac_bo": "BÁC BỎ: trên các kỳ chưa từng thấy, đuôi nóng không hơn các đuôi khác.",
}


def hot_tail_card(report: dict) -> str:
    h = report.get("hot_tail")
    if not h:
        return '<p class="ui-table-empty">Chưa có dữ liệu.</p>'
    retro = h["retrospective"]
    span = (f"{html.escape(h['first'])} → {html.escape(h['last'])}" if h.get("first")
            else "chưa có kỳ nào")
    rows = [
        ["Hồi cứu (dẫn tới giả thuyết)", _count(retro["draws"]),
         f"{_num(retro['effect_pp'], 3)} điểm %", f"z {_num(retro['z'], 2)}, p {_num(retro['p_two_sided_mc'], 3)}"],
        ["Tiến cứu (kỳ chưa từng thấy)", f"{h['draws']}/{h['min_draws']}",
         f"{_num(h['mean_diff'] * 100, 3)} điểm %", f"z {_num(h['z'], 2)} (ngưỡng {_num(h['z_critical'], 3)})"],
    ]
    return (
        '<p class="ui-muted">Điều tra vì sao cả 10 con LOTO ngày 28-09-2026 đều đuôi 4 tìm ra '
        f"một tín hiệu: đuôi về nhiều nhất trong {h['window']} kỳ trước có xu hướng về nhiều hơn "
        "các đuôi khác ở kỳ sau. Tín hiệu ấy được tìm SAU khi nhìn dữ liệu, nên chưa phải bằng "
        f"chứng. Giả thuyết được chốt ngày {html.escape(h['registered_on'])} và chỉ chấm trên các kỳ "
        f"từ {html.escape(h['first_target'])} trở đi; kết luận sau {h['min_draws']} kỳ, một phía "
        f"α = {_num(h['alpha'], 2)}.</p>"
        + _table(["", "Số kỳ", "Đuôi nóng − trung bình các đuôi", "Kiểm định"], rows,
                 numeric="ui-r2 ui-r3")
        + f'<p class="ui-muted" data-evidence-split>Kỳ đã chấm: {span}. '
        f"<b>{html.escape(_HOT_TAIL_WORDS.get(h['state'], h['state']))}</b> Danh sách top LOTO "
        "đã giới hạn tối đa 3 con cùng đuôi, nên dù tín hiệu có thật, mười con không còn dồn "
        "vào một đuôi.</p>"
    )


_DIGIT_SUM_WORDS = {
    "dang_thu": "Đang thu thập — chưa đủ kỳ để kết luận.",
    "xac_nhan": "XÁC NHẬN có quy tắc trúng nhiều hơn chọn bừa trên các kỳ chưa từng thấy — "
                "vẫn phải qua kiểm mô hình trước khi được dùng trong xác suất.",
    "bac_bo": "BÁC BỎ: trên các kỳ chưa từng thấy, không quy tắc nào hơn chọn bừa.",
}


def digit_sum_card(report: dict) -> str:
    h = report.get("digit_sum")
    if not h:
        return '<p class="ui-table-empty">Chưa có dữ liệu.</p>'
    retro = h["retrospective"]
    rows = []
    for r in h["rules"]:
        size = r["draws"]
        rows.append([
            html.escape(r["label"]),
            f"{size}/{h['min_draws']}",
            f"{r['hits']} ({_pct(r['hit_rate'])})" if size else "—",
            _pct(r["expected_rate"]) if size else "—",
            _num(r["p_holm"], 3) if size else "—",
            _pct(retro["hit_rate"][r["rule"]]) + " / " + _pct(retro["expected_rate"][r["rule"]]),
        ])
    span = (f"{html.escape(h['first'])} → {html.escape(h['last'])}" if h.get("first")
            else "chưa có kỳ nào")
    upcoming = h.get("next") or {}
    picks = upcoming.get("picks") or {}
    labels = {r["rule"]: r["label"] for r in h["rules"]}

    def _fmt(key: str, values: list[int]) -> str:
        width = 1 if key in ("dau_db", "duoi_db") else 2
        return " ".join(f"{v:0{width}d}" for v in values)

    listing = "".join(
        f"<li><b>{html.escape(labels.get(key, key))}</b>: {html.escape(_fmt(key, values))}</li>"
        for key, values in picks.items()
    )
    return (
        '<p class="ui-muted">Năm quy tắc học từ loạt bài dự đoán tuần (tổng hai chữ số và '
        "bóng của các giải). Kiểm hồi cứu trên "
        f"{_count(retro['draws'])} kỳ, không quy tắc nào hơn chọn bừa (p Holm nhỏ nhất "
        f"{_num(retro['min_p_holm'], 3)}). Quy tắc được chốt ngày "
        f"{html.escape(h['registered_on'])}; từ kỳ {html.escape(h['first_target'])} mỗi kỳ mới "
        "được ghi vào sổ cái và chấm với kết quả thật, so với một bộ chọn ngẫu nhiên cùng cỡ ở "
        f"đúng kỳ ấy. Kết luận sau {h['min_draws']} kỳ, một phía, hiệu chỉnh Holm cho năm "
        f"quy tắc, α = {_num(h['alpha'], 2)}.</p>"
        + _table(["Quy tắc", "Số kỳ", "Trúng", "Chọn bừa", "p Holm", "Hồi cứu: trúng / chọn bừa"],
                 rows, numeric="ui-r2 ui-r3 ui-r4 ui-r5")
        + f'<p class="ui-muted" data-evidence-split>Kỳ đã chấm: {span}. '
        f"<b>{html.escape(_DIGIT_SUM_WORDS.get(h['state'], h['state']))}</b>"
        + (f" Sổ đã ghi {h['recorded']} kỳ; kết luận chốt trên {h['min_draws']} kỳ đầu và "
           "không tính lại." if h.get("recorded", 0) > h["min_draws"] else "")
        + "</p>"
        + (
            f'<p class="ui-muted">Bộ số các quy tắc đọc từ kỳ '
            f"{html.escape(str(upcoming.get('base_date', '')))} — mô tả quy tắc, không phải dự báo "
            f"có kỹ năng:</p><ul>{listing}</ul>"
            if listing else ""
        )
    )


def _version(family: str) -> str:
    return html.escape(family.rsplit("_v", 1)[-1])


def _ledger_note(item: dict) -> str:
    past = item["retired_definitions"]
    since = date.fromisoformat(item["first_target"]).strftime("%d/%m/%Y")
    before = (f" Bản {_version(past[-1]['family'])} đã chấm {_count(past[-1]['draws'])} kỳ; kết quả nằm trong phần chi tiết."
              if past else "")
    return f'<p class="ui-muted" data-agent-ledger>Bản {item["agent_policy"]}, chấm từ kỳ {since}.{before}</p>'


def _trust_table(item: dict, labels: dict[str, str], layers: tuple[str, ...]) -> str:
    rows = []
    for name in layers:
        info = item["diagnostics"][name]
        skill = info.get("validation_skill", {})
        rows.append([html.escape(labels[name]), _pct(info["trust"], 1), _count(info.get("validation_draws", 0)),
                     _pct(skill.get("logloss"), 3), _pct(skill.get("brier"), 3)])
    return (_table(["Tác tử", "Độ tin", "Kỳ thẩm định", "Kỹ năng logloss", "Kỹ năng Brier"], rows,
                   numeric="app-agent-trust ui-r2 ui-r3 ui-r4 ui-r5")
            + '<p class="ui-muted">Mỗi tác tử chỉ được tin theo kỹ năng thẩm định so với mức nền: '
              'độ tin = clip(20·s, 0, 1). Kỹ năng không dương thì tác tử phát đúng mức nền.</p>')


def _retired_table(item: dict, labels: dict[str, str]) -> str:
    past = item["retired_definitions"]
    if not past:
        return ""
    names = ("statistical", "probabilistic", "pattern", "constant")
    rows = [[f"Bản {_version(row['family'])}", _count(row["draws"]),
             *(_num(row["logloss"][name], 5) for name in names)] for row in past]
    return (_table(["Bản cũ", "Số kỳ", *(labels[name] for name in names)], rows,
                   numeric="app-agent-retired ui-r2 ui-r3 ui-r4 ui-r5 ui-r6")
            + '<p class="ui-muted">Logloss của các bản cũ; thấp hơn mức nền mới là có kỹ năng. '
              'Mỗi bản mới mở một sổ mới; sổ cũ được cất nguyên và không chấm lại.</p>')


def agents_card(report: dict | None, *, target_date: str) -> str:
    if report is None or report.get("target_date") != target_date:
        return '<p class="ui-muted">Đang chờ báo cáo ba tác tử đúng kỳ dự báo.</p>'
    from forecast.xsmb_agents.algorithms import LABELS, LAYERS

    parts = ['<p class="ui-muted">Ba tác tử đang chạy và tự học song song. '
             'Cột <b>công bố</b> là xác suất đang dùng; cột <b>ứng viên</b> là tổ hợp mới '
             'đang được kiểm. Năm số của mỗi phần do ba tác tử tự xếp, không tính xác suất đang công bố. '
             'Khi chưa tác tử nào được tin, chúng xếp theo điểm thô; điểm thô không làm xác suất tăng.</p>']
    for mode in ("de", "loto"):
        item = report["modes"][mode]
        rows, explanations = [], []
        for row in item["candidate_top5"]:
            explanation = "".join(f"<li>{html.escape(step)}</li>" for step in row["reasoning_path"])
            risks = " ".join(row["risk_factors"])
            band = row["calibration_band"]
            uncertainty = (f"{_pct(band['lower'], 2)} → {_pct(band['upper'], 2)} "
                           f"({band['draws']} kỳ; xấp xỉ theo nhóm)" if band else "Chưa đủ kỳ hiệu chuẩn")
            detail = (f'<details class="ui-details"><summary>{html.escape(row["number"])} · Căn cứ và sai số</summary>'
                      f'<ol>{explanation}</ol><p>{html.escape(uncertainty)}</p>'
                      f'<p>{html.escape(risks)}</p></details>')
            rows.append([f"<b>{html.escape(row['number'])}</b>",
                         _pct(row["published_probability"], 2),
                         _pct(row["candidate_probability"], 2)])
            explanations.append(detail)
        tuning = item["tuning"]
        parts.append(f'<h3>Hệ tự học · {html.escape(mode_label(mode))} · {item["n_settled"]} kỳ đã chấm</h3>')
        parts.append(_ledger_note(item))
        parts.append(_table(["Số", "Xác suất công bố", "Xác suất ứng viên"], rows,
                            numeric="app-agent-picks ui-r2 ui-r3"))
        parts.extend(explanations)
        weight_rows = []
        for name, label in LABELS.items():
            measured = item["confidence_matrix"].get(name, {})
            weight_rows.append([html.escape(label), _pct(item["weights"][name]),
                                _num(measured.get("brier"), 5), _num(measured.get("logloss"), 5)])
        parts.append('<details class="ui-details"><summary>Trọng số, trí nhớ và kết quả tự học</summary>'
                     + _table(["Tác tử / đối chứng", "Trọng số", "Brier", "Logloss"], weight_rows)
                     + f'<p class="ui-muted">η = {_num(tuning["eta"], 1)}; '
                     f'độ quên = {_num(tuning["discount"], 2)}. '
                     f'{len(item["knowledge"]["similar_contexts"])} ngữ cảnh tương tự đã truy xuất. '
                     'Brier/logloss càng thấp càng tốt. Dấu — là chưa có kết quả tiến cứu.</p>'
                     + _trust_table(item, LABELS, LAYERS) + _retired_table(item, LABELS) + '</details>')
    parts.append('<p><a class="ui-link" href="assets/xsmb-agents.json" download>'
                 'Tải xác suất và căn cứ của cả 100 số</a></p>')
    return "".join(parts)


def render(report: dict, agents: dict | None = None) -> str:
    blocks = [
        card(summary_cards(report), title="Kết luận cho kỳ kế tiếp", span=12, flush=True, ident="app-lab-conclusion"),
        card(agents_card(agents, target_date=report["generated_for"]), title="Hệ tự học ba tác tử XSMB",
             span=12, lift=True, ident="app-agents"),
        card(rules_card(report), title="Luật ba tầng và vì sao phải hiệu chỉnh", span=12, lift=True, ident="app-lab-rules"),
        card(matrix_card(report, "loto"), title="Ma trận suy luận · LOTO", span=12, lift=True, ident="app-lab-loto-matrix"),
        card(matrix_card(report, "de"), title="Ma trận suy luận · Đặc Biệt", span=12, lift=True, ident="app-lab-de-matrix"),
        card(families_card(report), title="Các trục cầu kèo so với ngẫu nhiên", span=12, lift=True),
        card(oos_card(report), title="Kiểm ngoài mẫu", span=12, lift=True, ident="app-lab-oos"),
        card(intervention_card(report), title="Giả thuyết kỳ quay bị sắp đặt", span=12, lift=True),
        card(hot_tail_card(report), title="Giả thuyết đang kiểm tiến cứu: đuôi nóng", span=12,
             lift=True),
        card(digit_sum_card(report), title="Giả thuyết đang kiểm tiến cứu: tổng – bóng – chạm",
             span=12, lift=True),
        card(risk_card(report), title="Rủi ro / lợi nhuận", span=12, lift=True, ident="app-lab-risk"),
        card(feedback_card(report), title="Vòng phản hồi", span=12, lift=True),
    ]
    return f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  {security_meta_tags()}
  {stylesheet_link()}
  {lab_styles()}
  <title>Độ tin cậy dự báo — Phân tích XSMB</title>
</head>
<body>
{app_shell_open(PAGE)}
<div class="app-lab app-lab-confidence" data-lab-layout="confidence">
{lab_hero(PAGE,
    "Độ tin cậy dự báo",
    "Tách tín hiệu khỏi nhiễu. Đối chiếu Bayes, Markov và cầu vị trí với lịch sử ngẫu nhiên, "
    "rồi kiểm tra trên những kỳ mô hình chưa từng thấy.",
    eyebrow="PHÒNG THẨM ĐỊNH TÍN HIỆU", core="ĐỐI CHỨNG",
    meta=f"Kỳ dự báo: {report['generated_for']} · Dữ liệu đến: {report['last_draw']}",
    action=("#app-lab-conclusion", "Đọc kết luận"),
)}
{lab_guide([
    ("Confidence Score", "Mức nổi bật của tín hiệu sau hiệu chỉnh đa kiểm. Đây không phải xác suất trúng và không đồng nghĩa mức tin thành phần ML."),
    ("Đối chứng ngẫu nhiên", "So tín hiệu mạnh nhất của cả họ với các lịch sử quay công bằng để tránh chọn một con nổi bật chỉ do thử quá nhiều lần."),
    ("Kiểm ngoài mẫu", "Đánh giá trên dữ liệu chưa dùng để chọn tín hiệu. Chỉ đọc kết luận cùng cỡ mẫu, mức nền và độ bất định."),
])}
{lab_jump([("app-lab-conclusion", "Kết luận"), ("app-agents", "Ba tác tử"), ("app-lab-rules", "Luật ba tầng"),
           ("app-lab-loto-matrix", "Ma trận LOTO"), ("app-lab-de-matrix", "Ma trận Đặc Biệt"),
           ("app-lab-oos", "Ngoài mẫu"), ("app-lab-risk", "Rủi ro")])}
<div class="ui-grid">{"".join(blocks)}</div>
{lab_footer()}</div>
{app_shell_close(PAGE)}
</body>
</html>
"""


def build(data_dir: Path, docs_dir: Path) -> Path:
    report = json.loads((data_dir / "evaluation" / "confidence" / "report.json").read_text(encoding="utf-8"))
    agents_path = data_dir / "forecast" / "agents" / "report.json"
    agents = json.loads(agents_path.read_text(encoding="utf-8")) if agents_path.exists() else None
    if agents and (agents.get("anchor_date") != report["last_draw"] or
                   agents.get("target_date") != report["generated_for"]):
        agents = None
    write_stylesheet(docs_dir)
    out = docs_dir / PAGE
    write_page(out, render(report, agents))
    public_path = docs_dir / "assets" / "xsmb-agents.json"
    if agents:
        atomic_write_text(public_path, json.dumps(agents, ensure_ascii=False, allow_nan=False) + "\n")
    elif public_path.exists():
        public_path.unlink()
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
