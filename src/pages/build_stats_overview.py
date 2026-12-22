from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import pandas as pd
from scipy.stats import chi2

from core.xsmb_domain import LOTO_BASELINE_RATE
from stats.special_trend import POSITIONS
from pages.build_stat_pages import load_draws
from web import hub_ui as ui
from web.evidence_catalog import values_block
from web.page_output import write_page
from web.ui_theme import app_shell_close, app_shell_open, write_stylesheet

PAGE = "thong-ke.html"
SIGNIFICANCE = Path("stats") / "significance"
WINDOWS = (30, 90, 365)
RECENT = 10
SHAPE_DRAWS = 100
LOTO_DRAWS = 30
TOP = 5
GAN_ROWS = 8
HAZARD_MIN_DENOM = 400
HAZARD_MAX_GAP = 21
ALPHA = 0.05
h = ui.h

PAGES_LINKED = (
    "bang-dac-biet.html", "cau-giai-dac-biet.html", "giai-dac-biet-theo-tong.html", "chu-ky-dac-biet.html",
    "xu-huong-dac-biet.html", "tan-suat-loto.html", "tan-suat-cap-loto.html", "dau-duoi-loto.html", "cap-lon-loto.html", "lo-gan.html",
)


def _json(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def _csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, dtype={"number_str": str})


def special_gaps(draws: list[dict]) -> dict[str, list[int]]:
    last, max_gap, hits = [-1] * 100, [0] * 100, [0] * 100
    for t, row in enumerate(draws):
        k = int(str(row["s"])[-2:])
        hits[k] += 1
        if last[k] >= 0:
            max_gap[k] = max(max_gap[k], t - last[k])
        last[k] = t
    n = len(draws)
    return {"last": last, "max": max_gap, "hits": hits, "current": [n if t < 0 else n - 1 - t for t in last]}


def position_gaps(draws: list[dict]) -> list[dict[str, int]]:
    n = len(draws)
    rows = []
    for position in range(len(POSITIONS)):
        last = [-1] * 10
        for t, row in enumerate(draws):
            last[int(str(row["s"])[position])] = t
        current = [n if t < 0 else n - 1 - t for t in last]
        top = min(range(10), key=lambda d: (-current[d], d))
        rows.append({"digit": top, "current": current[top], "last": last[top]})
    return rows


def position_table(draws: list[dict]) -> str:
    rows = "".join(
        f"<tr><th scope=\"row\">{h(name)}</th><td><b>{row['digit']}</b></td><td>{ui.count(row['current'])}</td>"
        f"<td>{ui.day(draws[row['last']]['d']) if row['last'] >= 0 else '—'}</td></tr>"
        for name, row in zip(POSITIONS, position_gaps(draws), strict=True)
    )
    return (
        f'<div class="app-hub-table-wrap" tabindex="0" role="region" aria-label="Chữ số gan theo vị trí">'
        f'<table class="app-hub-table"><thead><tr><th scope="col">Vị trí</th><th scope="col">Chữ số gan nhất</th>'
        f'<th scope="col">Chưa về (kỳ)</th><th scope="col">Về gần nhất</th></tr></thead><tbody>{rows}</tbody></table></div>'
        f'<p class="app-hub-note">Khi quay công bằng, mỗi chữ số có xác suất 1/10 ở mỗi vị trí, trung bình 9 kỳ chưa về '
        f"giữa hai lần về; với 50 cặp vị trí và chữ số, vài chữ số gan dài là điều luôn có.</p>"
    )


def loto_gaps(draws: list[dict]) -> dict[str, list[int]]:
    last, max_gap, hits = [-1] * 100, [0] * 100, [0] * 100
    for t, row in enumerate(draws):
        for k in sorted({int(x) for x in row["n"]}):
            hits[k] += 1
            if last[k] >= 0:
                max_gap[k] = max(max_gap[k], t - last[k] - 1)
            last[k] = t
    n = len(draws)
    return {"last": last, "max": max_gap, "hits": hits, "current": [n if t < 0 else n - 1 - t for t in last]}


def chi_square_p(counts: list[int]) -> float:
    total = sum(counts)
    if total <= 0:
        return 1.0
    expected = total / len(counts)
    stat = sum((c - expected) ** 2 / expected for c in counts)
    return float(chi2.sf(stat, len(counts) - 1))


def special_shape(draws: list[dict]) -> dict[str, list[int]]:
    rows = draws[-SHAPE_DRAWS:]
    tails = [int(str(r["s"])[-2:]) for r in rows]
    return {
        "Đầu": [sum(1 for v in tails if v // 10 == d) for d in range(10)],
        "Đuôi": [sum(1 for v in tails if v % 10 == d) for d in range(10)],
        "Tổng": [sum(1 for v in tails if (v // 10 + v % 10) % 10 == d) for d in range(10)],
    }


def loto_shape(draws: list[dict]) -> dict[str, list[int]]:
    numbers = [int(x) for r in draws[-LOTO_DRAWS:] for x in r["n"]]
    return {
        "Đầu": [sum(1 for v in numbers if v // 10 == d) for d in range(10)],
        "Đuôi": [sum(1 for v in numbers if v % 10 == d) for d in range(10)],
    }


def reverse_pairs(draws: list[dict]) -> list[tuple[str, int]]:
    rows = draws[-LOTO_DRAWS:]
    out = []
    for a in range(10):
        for b in range(a + 1, 10):
            x, y = f"{a}{b}", f"{b}{a}"
            both = sum(1 for r in rows if x in r["n"] and y in r["n"])
            out.append((f"{x} · {y}", both))
    return sorted(out, key=lambda kv: (-kv[1], kv[0]))


def reverse_pair_chance() -> float:
    p_one = 1 - (1 - 1 / 100) ** 27
    p_none_either = (1 - 2 / 100) ** 27
    return 1 - 2 * (1 - p_one) + p_none_either


def bars(counts: list[int], expected: float, *, label: str, width: int = 300, height: int = 110) -> str:
    top = max(max(counts), expected) * 1.15 or 1
    slot = width / len(counts)
    gap = slot * 0.22
    base = height - 18
    parts = []
    for i, c in enumerate(counts):
        bar_h = round(c / top * (base - 6), 2)
        x = round(i * slot + gap / 2, 2)
        parts.append(
            f'<rect class="app-hub-bar" data-over="{str(c > expected).lower()}" x="{x}" y="{round(base - bar_h, 2)}" '
            f'width="{round(slot - gap, 2)}" height="{bar_h}" rx="3"/>'
            f'<text class="app-hub-bar-value" x="{round(x + (slot - gap) / 2, 2)}" y="{round(base - bar_h - 3, 2)}">{c}</text>'
            f'<text class="app-hub-bar-label" x="{round(x + (slot - gap) / 2, 2)}" y="{height - 4}">{i}</text>'
        )
    y_exp = round(base - expected / top * (base - 6), 2)
    parts.append(f'<line class="app-hub-bar-expected" x1="0" y1="{y_exp}" x2="{width}" y2="{y_exp}"/>')
    return (f'<svg class="app-hub-bars" viewBox="0 0 {width} {height}" role="img" aria-label="{h(label)}">'
            + "".join(parts) + "</svg>")


def kpi(label: str, value: str, sub: str, *, tone: str = "") -> str:
    return (f'<div class="app-hub-kpi" data-tone="{h(tone)}"><p class="app-hub-kicker">{h(label)}</p>'
            f'<p class="app-hub-kpi-value">{value}</p><p class="app-hub-note" data-evidence-split>{h(sub)}</p></div>')


def card(title: str, body: str, *, href: str = "", link_label: str = "Xem bảng đầy đủ", ident: str = "",
         wide: bool = False) -> str:
    attr = f' id="{h(ident)}"' if ident else ""
    span = ' data-wide="true"' if wide else ""
    link = ui.link(href, link_label) if href else ""
    return f'<article class="app-hub-card"{attr}{span}><header><h4>{h(title)}</h4>{link}</header>{body}</article>'


def family_link(page: str, kind: str) -> str:
    return f'<p class="app-hub-note">{ui.link(f"{page}#app-family-title", f"{kind} theo 15 bộ số")}</p>'


def significance(data_dir: Path) -> dict[tuple[str, int], pd.DataFrame]:
    out = {}
    for mode in ("de", "loto"):
        for window in WINDOWS:
            frame = _csv(data_dir / SIGNIFICANCE / f"number_significance_{mode}_{window}d.csv")
            if not frame.empty:
                frame["number_str"] = frame["number_str"].astype(str).str.zfill(2)
                out[(mode, window)] = frame
    return out


def flagged(tables: dict[tuple[str, int], pd.DataFrame]) -> int:
    return int(sum(int((t["q_value_fdr"] < ALPHA).sum()) for t in tables.values()))


def frequency_table(tables: dict[tuple[str, int], pd.DataFrame], mode: str) -> str:
    columns = []
    for window in WINDOWS:
        frame = tables.get((mode, window))
        if frame is None:
            continue
        top = frame.sort_values(["hits", "number_str"], ascending=[False, True], kind="stable").head(TOP)
        trials = int(frame["trials"].iloc[0])
        rows = "".join(
            f"<tr><td><b>{h(r.number_str)}</b></td><td>{ui.count(r.hits)}</td>"
            f"<td>{ui.decimal(float(r.trials) * float(r.baseline_rate), 1)}</td>"
            f"<td>{ui.p_value(float(r.q_value_fdr))}</td></tr>"
            for r in top.itertuples()
        )
        columns.append(
            f'<div class="app-hub-window"><p class="app-hub-kicker">{window} ngày · {trials} kỳ</p>'
            f'<div class="app-hub-table-wrap" tabindex="0" role="region" aria-label="{window} ngày">'
            f'<table class="app-hub-table"><thead><tr><th scope="col">Số</th><th scope="col">Về</th>'
            f'<th scope="col">Kỳ vọng</th><th scope="col">q</th></tr></thead><tbody>{rows}</tbody></table></div></div>'
        )
    if not columns:
        return '<p class="app-hub-empty">Chưa có bảng kiểm định tần suất.</p>'
    return f'<div class="app-hub-windows">{"".join(columns)}</div>'


def beyond_record(current: int, record: int, *, cycle: bool) -> bool:
    return current >= record if cycle else current > record


def gan_table(gaps: dict[str, list[int]], draws: list[dict], *, record_label: str, mean: float, cycle: bool) -> str:
    order = sorted(range(100), key=lambda k: (-gaps["current"][k], k))[:GAN_ROWS]
    rows = []
    for k in order:
        cur, rec = gaps["current"][k], gaps["max"][k]
        last = gaps["last"][k]
        beyond = gaps["hits"][k] >= 2 and beyond_record(cur, rec, cycle=cycle)
        flag = '<span class="app-hub-flag">vượt kỷ lục cũ</span>' if beyond else ""
        rows.append(
            f"<tr><td><b>{k:02d}</b></td><td>{ui.count(cur)}{flag}</td>"
            f"<td>{ui.count(rec) if gaps['hits'][k] >= 2 else '—'}</td>"
            f"<td>{ui.day(draws[last]['d']) if last >= 0 else '—'}</td></tr>"
        )
    return (
        f'<div class="app-hub-table-wrap" tabindex="0" role="region" aria-label="Gan hiện tại">'
        f'<table class="app-hub-table"><thead><tr><th scope="col">Số</th><th scope="col">Chưa về (kỳ)</th>'
        f'<th scope="col">{h(record_label)}</th><th scope="col">Về gần nhất</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>"
        f'<p class="app-hub-note">Khi quay công bằng, khoảng cách trung bình giữa hai lần về là '
        f"{ui.decimal(mean, 1)} kỳ; với 100 số, vài số gan dài là điều luôn có.</p>"
    )


def shape_block(shape: dict[str, list[int]], *, expected: float, scope: str) -> str:
    blocks = []
    for name, counts in shape.items():
        p = chi_square_p(counts)
        blocks.append(
            f'<figure class="app-hub-figure">{bars(counts, expected, label=f"{name} · {scope}")}'
            f"<figcaption><b>{h(name)}</b> · χ² p = {ui.p_value(p)}</figcaption></figure>"
        )
    return (f'<div class="app-hub-figures">{"".join(blocks)}</div>'
            f'<p class="app-hub-note">Cột là số lần ở từng chữ số 0–9 trong {h(scope)}; vạch ngang là kỳ vọng '
            f"{ui.decimal(expected, 1)}. p là phép χ² so với phân bố đều.</p>")


def recent_specials(draws: list[dict]) -> str:
    items = "".join(
        f'<li><small>{ui.short_day(r["d"])}</small><span>{h(str(r["s"])[:-2])}<b>{h(str(r["s"])[-2:])}</b></span></li>'
        for r in reversed(draws[-RECENT:])
    )
    return f'<ol class="app-hub-specials" aria-label="{RECENT} kỳ gần nhất">{items}</ol>'


def heat_grid(frame: pd.DataFrame | None) -> tuple[str, list[tuple[str, dict]]]:
    if frame is None or frame.empty:
        return '<p class="app-hub-empty">Chưa có bảng tần suất 30 ngày.</p>', []
    by_number = {r.number_str: r for r in frame.itertuples()}
    cells, entries = [], []
    for head in range(10):
        row = [f'<th scope="row">{head}x</th>']
        for tail in range(10):
            n = f"{head}{tail}"
            r = by_number.get(n)
            if r is None:
                row.append(f'<td data-z="0"><span>{n}</span></td>')
                continue
            z = float(r.z_score)
            level = max(-2, min(2, int(math.copysign(math.floor(abs(z)), z)))) if abs(z) >= 1 else 0
            ident = f"stat-loto30-{n}"
            row.append(f'<td data-z="{level}" data-evidence="{ident}"><span>{n}</span><sup>{int(r.hits)}</sup></td>')
            entries.append((ident, {
                "title": f"Số {n} · LOTO {int(r.window_days)} ngày",
                "sources": [{"title": "Sổ kết quả đã lưu",
                             "snippet": f"{int(r.trials)} kỳ từ {ui.day(r.start_date)} đến {ui.day(r.end_date)}."}],
                "reasoningTrace": {"steps": [
                    f"Số kỳ có {n} về ít nhất một nháy: {int(r.hits)}/{int(r.trials)}.",
                    f"Kỳ vọng khi quay công bằng: {ui.decimal(float(r.trials) * float(r.baseline_rate), 1)} kỳ "
                    f"(nền {ui.pct(float(r.baseline_rate), 1)}).",
                    f"z = {ui.decimal(z, 2)}; p = {ui.p_value(float(r.p_value))}; q sau hiệu chỉnh nhiều phép thử "
                    f"trên 100 số = {ui.p_value(float(r.q_value_fdr))}.",
                ]},
            }))
        cells.append("<tr>" + "".join(row) + "</tr>")
    tails = "".join(f'<th scope="col">x{t}</th>' for t in range(10))
    legend = "".join(
        f'<li data-z="{z}"><i aria-hidden="true"></i>{txt}</li>'
        for z, txt in ((-2, "ít hơn nhiều"), (-1, "ít hơn"), (0, "quanh kỳ vọng"), (1, "nhiều hơn"), (2, "nhiều hơn nhiều"))
    )
    table = (
        '<div class="app-hub-grid-wrap" tabindex="0" role="region" aria-label="Tần suất LOTO 30 ngày">'
        '<table class="app-hub-grid app-hub-heat"><caption>Số kỳ có về trong 30 ngày; màu theo độ lệch so với kỳ '
        f'vọng (z)</caption><thead><tr><td></td>{tails}</tr></thead><tbody>{"".join(cells)}</tbody></table></div>'
        f'<ul class="app-hub-legend app-hub-heat-legend">{legend}</ul>'
    )
    return table, entries


def hazard_chart(data_dir: Path, *, width: int = 520, height: int = 180) -> str:
    frame = _csv(data_dir / "stats" / "hazard" / "hazard_loto.csv")
    if frame.empty:
        return '<p class="app-hub-empty">Chưa có bảng khả năng về theo khoảng vắng.</p>'
    frame = frame[(frame["gap"] >= 1) & (frame["gap"] <= HAZARD_MAX_GAP) & (frame["denom"] >= HAZARD_MIN_DENOM)]
    if frame.empty:
        return '<p class="app-hub-empty">Chưa đủ dữ liệu.</p>'
    gaps = [int(g) for g in frame["gap"]]
    rate = [float(v) for v in frame["hazard"]]
    half = [1.96 * math.sqrt(max(r * (1 - r), 1e-12) / float(d)) for r, d in zip(rate, frame["denom"], strict=True)]
    lo_v = min(min(r - e for r, e in zip(rate, half, strict=True)), LOTO_BASELINE_RATE) - 0.005
    hi_v = max(max(r + e for r, e in zip(rate, half, strict=True)), LOTO_BASELINE_RATE) + 0.005
    left, bottom, top_pad = 40, height - 24, 10

    def x(g: int) -> float:
        return round(left + (g - gaps[0]) * (width - left - 10) / max(gaps[-1] - gaps[0], 1), 2)

    def y(v: float) -> float:
        return round(bottom - (v - lo_v) * (bottom - top_pad) / (hi_v - lo_v), 2)

    band = " ".join(f"{x(g)},{y(r + e)}" for g, r, e in zip(gaps, rate, half, strict=True)) + " " + " ".join(
        f"{x(g)},{y(r - e)}" for g, r, e in reversed(list(zip(gaps, rate, half, strict=True))))
    line = " ".join(f"{x(g)},{y(r)}" for g, r in zip(gaps, rate, strict=True))
    ticks = "".join(
        f'<text class="app-hub-axis" x="{x(g)}" y="{height - 6}">{g}</text>' for g in gaps if g == 1 or g % 5 == 0
    )
    y_labels = "".join(
        f'<text class="app-hub-axis" x="{left - 6}" y="{y(v) + 3}" text-anchor="end">{ui.pct(v, 0)}</text>'
        for v in (0.20, 0.22, 0.24, 0.26, 0.28) if lo_v <= v <= hi_v
    )
    svg = (
        f'<svg class="app-hub-hazard" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Tỉ lệ về kỳ sau theo số ngày đã vắng, kèm khoảng tin cậy 95% và mức nền">'
        f'<polygon class="app-hub-hazard-band" points="{band}"/>'
        f'<line class="app-hub-hazard-base" x1="{left}" y1="{y(LOTO_BASELINE_RATE)}" x2="{width - 10}" '
        f'y2="{y(LOTO_BASELINE_RATE)}"/>'
        f'<polyline class="app-hub-hazard-line" points="{line}"/>{ticks}{y_labels}</svg>'
    )
    inside = sum(1 for r, e in zip(rate, half, strict=True) if r - e <= LOTO_BASELINE_RATE <= r + e)
    note = (
        f"Trục ngang: số ngày con LOTO đã vắng; trục đứng: tỉ lệ con ấy về ở kỳ kế tiếp. Vạch ngang là nền "
        f"{ui.pct(LOTO_BASELINE_RATE)}; vùng tô là khoảng tin cậy 95%. Ở {inside}/{len(gaps)} khoảng vắng, nền nằm "
        "trong khoảng tin cậy: vắng lâu không làm con số dễ về hơn."
        if inside == len(gaps) else
        f"Trục ngang: số ngày con LOTO đã vắng; trục đứng: tỉ lệ về ở kỳ kế tiếp. Ở {inside}/{len(gaps)} khoảng "
        "vắng, nền nằm trong khoảng tin cậy 95% (khi quay công bằng, khoảng 1 trong 20 khoảng nằm ngoài là bình thường)."
    )
    return f'<figure class="app-hub-figure app-hub-wide-figure">{svg}<figcaption data-evidence-split>{h(note)}</figcaption></figure>'


def verdict_card(title: str, text: str, href: str, label: str) -> str:
    return card(title, f'<p class="app-hub-rule" data-evidence-split>{h(text)}</p>', href=href, link_label=label)


def relations(data_dir: Path) -> str:
    cards = [card("Khả năng về theo số ngày đã vắng", hazard_chart(data_dir), wide=True, ident="app-stat-hazard")]
    manifest = _json(data_dir / "stats" / "conditional" / "manifest.json")
    if manifest:
        count = int(manifest.get("fdr_05_count", 0))
        rows = int(manifest.get("rows", 0))
        text = (f"Bảng {ui.count(rows)} ô «Đặc Biệt hôm nay → LOTO hôm sau»: "
                + ("không ô nào có q < 0,05 sau hiệu chỉnh nhiều phép thử." if count == 0
                   else f"{count} ô có q < 0,05 sau hiệu chỉnh nhiều phép thử."))
        cards.append(verdict_card("Hôm trước → hôm sau", text, "research-lab.html", "Phòng nghiên cứu"))
    weekday = _json(data_dir / "stats" / "weekday" / "weekday_loto_summary.json")
    if weekday and weekday.get("verdict"):
        cards.append(verdict_card("LOTO theo thứ trong tuần", str(weekday["verdict"]), "index.html#theo-thu", "Trang chủ"))
    venue = _json(data_dir / "stats" / "venue" / "xsmb_venue_effects.json")
    text = venue_text(venue)
    if text:
        cards.append(verdict_card("Đài quay và thứ", text, "research-lab.html", "Phòng nghiên cứu"))
    return f'<div class="app-hub-cards">{"".join(cards)}</div>'


def venue_text(venue: dict | None) -> str:
    if not venue:
        return ""
    verdict = venue.get("reading")
    if isinstance(verdict, str) and verdict:
        return verdict
    return ""


def randomness(data_dir: Path, tables: dict[tuple[str, int], pd.DataFrame]) -> tuple[str, str, str]:
    diag = _json(data_dir / SIGNIFICANCE / "global_diagnostics.json")
    count_flagged = flagged(tables)
    pieces = []
    tone = "flat"
    if diag:
        de_p, all_p = float(diag["de_uniform_p_value"]), float(diag["all_prizes_uniform_p_value"])
        pieces.append(
            f"Trên {ui.count(diag['draw_days'])} kỳ từ {ui.day(diag['start_date'])} đến {ui.day(diag['end_date'])}: "
            f"phân bố hai số cuối Đặc Biệt χ² p = {ui.p_value(de_p)}, phân bố LOTO của 27 giải p = {ui.p_value(all_p)}."
        )
        if min(de_p, all_p) < ALPHA:
            tone = "signal"
    if tables:
        pieces.append(
            f"{count_flagged} số có q < 0,05 trong {len(tables)} bảng tần suất (Đặc Biệt và LOTO; 30, 90, 365 ngày)"
            " sau hiệu chỉnh nhiều phép thử."
        )
        if count_flagged:
            tone = "signal"
    if not pieces:
        return "", "", ""
    conclusion = ("Chưa thấy lệch khỏi quay công bằng." if tone == "flat"
                  else "Có phép thử dưới ngưỡng 0,05; xem bảng chi tiết trước khi kết luận.")
    text = " ".join(pieces) + " " + conclusion
    box = f'<p class="app-hub-kicker">Kết luận từ số đo</p><p data-evidence-split>{h(text)}</p>'
    detail = ""
    if diag:
        detail = (
            '<div class="app-hub-cards">'
            + card("Phân bố đều của Đặc Biệt", f'<p class="app-hub-kpi-value">p = {ui.p_value(float(diag["de_uniform_p_value"]))}</p>'
                   f'<p class="app-hub-note">χ² = {ui.decimal(float(diag["de_uniform_chi2"]), 1)} trên 99 bậc tự do; '
                   f'độ đều (entropy chuẩn hoá) {ui.decimal(float(diag["de_entropy_normalized"]), 3)}.</p>',
                   href="cau-giai-dac-biet.html", link_label="Tần suất Đặc Biệt")
            + card("Phân bố đều của LOTO", f'<p class="app-hub-kpi-value">p = {ui.p_value(float(diag["all_prizes_uniform_p_value"]))}</p>'
                   f'<p class="app-hub-note">χ² = {ui.decimal(float(diag["all_prizes_uniform_chi2"]), 1)} trên 99 bậc tự do, '
                   "đếm mọi giải.</p>", href="tan-suat-loto.html", link_label="Tần suất LOTO")
            + card("Tương quan kỳ liền kề", f'<p class="app-hub-kpi-value">r = {ui.decimal(float(diag["de_lag1_numeric_corr"]), 3)}</p>'
                   '<p class="app-hub-note">Hệ số tương quan giữa hai số cuối Đặc Biệt của hai kỳ liền nhau; quanh 0 '
                   "là không có quan hệ tuyến tính.</p>", href="do-tin-cay.html", link_label="Độ tin cậy dự báo")
            + card("Số lệch sau hiệu chỉnh", f'<p class="app-hub-kpi-value">{count_flagged}</p>'
                   f'<p class="app-hub-note">Số có q < 0,05 trong {len(tables)} bảng tần suất. Đếm thô p < 0,05 sẽ luôn '
                   "ra khoảng 5 số trên 100 dù kỳ quay công bằng.</p>", href="research-lab.html",
                   link_label="Phòng nghiên cứu")
            + "</div>"
        )
    return box, tone, detail


def render(draws: list[dict], data_dir: Path) -> str:
    last = draws[-1]
    tables = significance(data_dir)
    s_gaps, l_gaps = special_gaps(draws), loto_gaps(draws)
    verdict, tone, tests = randomness(data_dir, tables)
    hero = ui.hero(
        eyebrow="THỐNG KÊ · MIỀN BẮC",
        title="Tổng quan thống kê",
        lead="Toàn cảnh số liệu kết quả miền Bắc trên một trang, đọc theo thứ tự: Đặc Biệt, LOTO, quan hệ giữa các kỳ, "
             "rồi kiểm định ngẫu nhiên. Mỗi khối đặt số đo hiện tại cạnh mức kỳ vọng khi quay công bằng và dẫn tới "
             "bảng đầy đủ.",
        meta=[f"{ui.count(len(draws))} kỳ · {ui.day(draws[0]['d'])} → {ui.day(last['d'])}",
              f"Đặc Biệt gần nhất: {last['s']}"],
        verdict=verdict, tone=tone,
    )
    s_top = min(range(100), key=lambda k: (-s_gaps["current"][k], k))
    l_top = min(range(100), key=lambda k: (-l_gaps["current"][k], k))
    kpis = (
        '<div class="app-hub-kpis">'
        + kpi("Kỳ trong sổ", ui.count(len(draws)), f"Từ {ui.day(draws[0]['d'])}")
        + kpi("Đặc Biệt gần nhất", f"{h(last['s'][:-2])}<b>{h(last['s'][-2:])}</b>",
              f"{ui.weekday(last['d'])}, {ui.day(last['d'])}", tone="de")
        + kpi("Đặc Biệt gan nhất", f"{s_top:02d}",
              f"{ui.count(s_gaps['current'][s_top])} kỳ chưa về · chu kỳ dài nhất trước đó "
              f"{ui.count(s_gaps['max'][s_top])} kỳ", tone="de")
        + kpi("Lô gan nhất", f"{l_top:02d}",
              f"{ui.count(l_gaps['current'][l_top])} kỳ chưa về · gan cực đại trước đó {ui.count(l_gaps['max'][l_top])} kỳ",
              tone="loto")
        + "</div>"
    )
    nav = ui.jump([("app-stat-de", "Đặc Biệt", "de"), ("app-stat-loto", "LOTO", "loto"),
                   ("app-stat-relations", "Giữa các kỳ", ""), ("app-stat-tests", "Kiểm định", "")])
    de_body = (
        ui.group("Kỳ gần nhất", "", '<div class="app-hub-cards">'
                 + card(f"{RECENT} kỳ gần nhất", recent_specials(draws), href="bang-dac-biet.html",
                        link_label="Bảng Đặc Biệt", wide=True) + "</div>")
        + ui.group("Tần suất hai số cuối", "Các số về nhiều nhất trong ba cửa sổ; q là p sau hiệu chỉnh trên 100 số.",
                   '<div class="app-hub-cards">'
                   + card("Về nhiều nhất", frequency_table(tables, "de") + family_link("cau-giai-dac-biet.html", "Đặc Biệt"),
                          href="cau-giai-dac-biet.html", wide=True) + "</div>")
        + ui.group("Đầu · đuôi · tổng", "", '<div class="app-hub-cards">'
                   + card(f"{SHAPE_DRAWS} kỳ gần nhất", shape_block(special_shape(draws), expected=SHAPE_DRAWS / 10,
                                                                   scope=f"{SHAPE_DRAWS} kỳ gần nhất"),
                          href="giai-dac-biet-theo-tong.html", wide=True) + "</div>")
        + ui.group("Chu kỳ", "Đặc Biệt lâu chưa về nhất, đặt cạnh chu kỳ dài nhất của chính số ấy.",
                   '<div class="app-hub-cards">' + card("Gan hiện tại", gan_table(
                       s_gaps, draws, record_label="Chu kỳ dài nhất", mean=100.0, cycle=True), href="chu-ky-dac-biet.html", wide=True)
                   + "</div>")
        + ui.group("Năm chữ số", "Chữ số lâu chưa về nhất ở từng vị trí của giải Đặc Biệt, đếm trên toàn sổ.",
                   '<div class="app-hub-cards">' + card("Gan theo vị trí", position_table(draws),
                                                         href="xu-huong-dac-biet.html", link_label="Xu hướng Đặc Biệt",
                                                         wide=True) + "</div>")
    )
    grid, evidence = heat_grid(tables.get(("loto", 30)))
    expected_pair = reverse_pair_chance() * LOTO_DRAWS
    pairs = reverse_pairs(draws)[:TOP]
    pair_rows = "".join(f"<tr><td><b>{h(p)}</b></td><td>{c}</td></tr>" for p, c in pairs)
    pair_body = (
        f'<div class="app-hub-table-wrap" tabindex="0" role="region" aria-label="Cặp lộn cùng về">'
        f'<table class="app-hub-table"><thead><tr><th scope="col">Cặp lộn</th><th scope="col">Kỳ cùng về</th></tr>'
        f"</thead><tbody>{pair_rows}</tbody></table></div>"
        f'<p class="app-hub-note">Trong {LOTO_DRAWS} kỳ gần nhất. Khi quay công bằng, một cặp lộn cùng về trung bình '
        f"{ui.decimal(expected_pair, 1)} kỳ.</p>"
        f'<p class="app-hub-note">{ui.link("tan-suat-cap-loto.html", "Tần suất cặp LOTO")}</p>'
        + family_link("cap-lon-loto.html", "LOTO")
    )
    loto_body = (
        ui.group("Tần suất 30 ngày", "Mỗi ô là số kỳ con ấy có về; bấm một ô để xem kỳ vọng, p và q của nó.",
                 '<div class="app-hub-cards">' + card("Bản đồ 00–99", grid, href="tan-suat-loto.html", wide=True)
                 + card("Về nhiều nhất", frequency_table(tables, "loto"), href="tan-suat-loto.html", wide=True)
                 + "</div>")
        + ui.group("Đầu · đuôi", "", '<div class="app-hub-cards">'
                   + card(f"{LOTO_DRAWS} kỳ gần nhất", shape_block(loto_shape(draws), expected=LOTO_DRAWS * 27 / 10,
                                                                   scope=f"{LOTO_DRAWS} kỳ gần nhất"),
                          href="dau-duoi-loto.html", wide=True) + "</div>")
        + ui.group("Lô gan và cặp", "", '<div class="app-hub-cards">'
                   + card("Lô gan hiện tại", gan_table(l_gaps, draws, record_label="Gan cực đại",
                                                       mean=1 / LOTO_BASELINE_RATE - 1, cycle=False), href="lo-gan.html")
                   + card("Cặp lộn cùng về", pair_body, href="cap-lon-loto.html", link_label="Cặp lộn LOTO")
                   + "</div>")
    )
    sections = (
        ui.section("app-stat-de", "01", "Đặc Biệt", "Hai số cuối giải Đặc Biệt: gần đây, tần suất, hình dạng, chu kỳ.",
                   de_body, tone="de")
        + ui.section("app-stat-loto", "02", "LOTO", "Hai số cuối của 27 giải: tần suất, đầu đuôi, gan và cặp.",
                     loto_body, tone="loto")
        + ui.section("app-stat-relations", "03", "Quan hệ giữa các kỳ",
                     "Kỳ trước có báo trước kỳ sau? Các phép đo trên toàn lịch sử.", relations(data_dir))
        + ui.section("app-stat-tests", "04", "Kiểm định ngẫu nhiên",
                     "Các phép thử phân bố đều và hiệu chỉnh nhiều phép thử.",
                     tests or '<p class="app-hub-empty">Chưa có số đo kiểm định.</p>')
    )
    main = hero + kpis + nav + sections + values_block(evidence)
    return (
        ui.head("Tổng quan thống kê — Phân tích XSMB")
        + '<body class="app-hub-page">\n'
        + app_shell_open(PAGE, wide=True)
        + f'<div class="app-hub" data-hub="stats">{main}'
        + ui.footer(f"Dữ liệu đến {ui.day(last['d'])}. Mọi con số tính từ sổ kết quả và các bảng số đo đã lưu.")
        + "</div>" + app_shell_close(PAGE) + "\n</body>\n</html>\n"
    )


def build(data_dir: Path, docs_dir: Path) -> Path:
    draws = load_draws(data_dir.parent)
    if not draws:
        raise SystemExit("không nạp được kỳ nào từ data/xsmb.csv")
    write_stylesheet(docs_dir)
    out = docs_dir / PAGE
    write_page(out, render(draws, data_dir))
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--docs-dir", default="docs")
    args = parser.parse_args()
    print("Wrote:", build(Path(args.data_dir).resolve(), Path(args.docs_dir)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
