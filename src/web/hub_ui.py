from __future__ import annotations

import html
from datetime import date

from core.paths import TEMPLATES
from web.ui_theme import stylesheet_link
from web.web_security import security_meta_tags

WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")

h = html.escape


def decimal(value: float, digits: int = 2) -> str:
    text = f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")
    return text.replace(" ", " ")


def count(value: float) -> str:
    return f"{int(round(value)):,}".replace(",", " ")


def pct(value: float, digits: int = 2) -> str:
    return decimal(100 * value, digits) + "%"


def p_value(value: float) -> str:
    if value < 0.001:
        return "< 0,001"
    return decimal(value, 3 if value < 0.01 else 2)


def day(iso: str) -> str:
    parts = str(iso)[:10].split("-")
    return "/".join(reversed(parts)) if len(parts) == 3 else str(iso)


def short_day(iso: str) -> str:
    return day(iso)[:5]


def weekday(iso: str) -> str:
    return WEEKDAYS[date.fromisoformat(str(iso)[:10]).weekday()]


def hub_styles() -> str:
    return '<style id="app-hub-style">' + (TEMPLATES / "hub_pages.css").read_text(encoding="utf-8") + "</style>"


def head(title: str, extra: str = "") -> str:
    return (
        '<!doctype html>\n<html lang="vi">\n<head>\n<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        f"{security_meta_tags()}\n{stylesheet_link()}\n{hub_styles()}{extra}\n"
        f"<title>{h(title)}</title>\n</head>\n"
    )


def hero(*, eyebrow: str, title: str, lead: str, meta: list[str], verdict: str = "", tone: str = "") -> str:
    chips = "".join(f'<li data-evidence-split>{h(m)}</li>' for m in meta if m)
    box = (
        f'<div class="app-hub-verdict" data-tone="{h(tone)}" id="app-hub-verdict">{verdict}</div>'
        if verdict else ""
    )
    return (
        '<header class="app-hub-hero" id="app-hub-top">'
        f'<p class="app-hub-eyebrow">{h(eyebrow)}</p>'
        f"<h1>{h(title)}</h1>"
        f'<p class="app-hub-lead">{h(lead)}</p>'
        f'<ul class="app-hub-meta">{chips}</ul>{box}</header>'
    )


def jump(items: list[tuple[str, str, str]]) -> str:
    links = "".join(
        f'<a href="#{h(ident)}" data-tone="{h(tone)}"><span>{h(num)}</span>{h(label)}</a>'
        for num, (ident, label, tone) in ((f"{i:02d}", item) for i, item in enumerate(items, 1))
    )
    return f'<nav class="app-hub-jump" aria-label="Mục lục trang">{links}</nav>'


def section(ident: str, number: str, title: str, lead: str, body: str, *, tone: str = "") -> str:
    return (
        f'<section class="app-hub-section" id="{h(ident)}" data-tone="{h(tone)}" aria-labelledby="{h(ident)}-h">'
        f'<header class="app-hub-section-head"><span class="app-hub-index" aria-hidden="true">{h(number)}</span>'
        f'<div><h2 id="{h(ident)}-h">{h(title)}</h2><p>{h(lead)}</p></div></header>{body}</section>'
    )


def group(title: str, lead: str, body: str, *, ident: str = "") -> str:
    attr = f' id="{h(ident)}"' if ident else ""
    note = f"<p>{h(lead)}</p>" if lead else ""
    return f'<div class="app-hub-group"{attr}><div class="app-hub-group-head"><h3>{h(title)}</h3>{note}</div>{body}</div>'


def link(href: str, label: str) -> str:
    return f'<a class="app-hub-link" href="{h(href)}">{h(label)}<span aria-hidden="true"> →</span></a>'


def kpi(label: str, value: str, sub: str, *, tone: str = "") -> str:
    return (f'<div class="app-hub-kpi" data-tone="{h(tone)}"><p class="app-hub-kicker">{h(label)}</p>'
            f'<p class="app-hub-kpi-value">{value}</p><p class="app-hub-note" data-evidence-split>{h(sub)}</p></div>')


def card(title: str, body: str, *, href: str = "", link_label: str = "Xem bảng đầy đủ", ident: str = "",
         wide: bool = False) -> str:
    attr = f' id="{h(ident)}"' if ident else ""
    span = ' data-wide="true"' if wide else ""
    anchor = link(href, link_label) if href else ""
    return f'<article class="app-hub-card"{attr}{span}><header><h4>{h(title)}</h4>{anchor}</header>{body}</article>'


def footer(text: str) -> str:
    return (
        f'<footer class="app-hub-footer"><p data-evidence-split>{h(text)}</p>'
        '<a href="#app-hub-top">Về đầu trang ↑</a></footer>'
    )


def spark(path: dict | None, *, label: str, width: int = 240, height: int = 56) -> str:
    if not path:
        return ""
    excess = [float(x) for x in path.get("excess", [])]
    lower = [float(x) for x in path.get("lower", [])]
    upper = [float(x) for x in path.get("upper", [])]
    n = len(excess)
    if n < 2 or len(lower) != n or len(upper) != n:
        return ""
    span = max(max(abs(v) for v in excess + lower + upper), 1e-9)
    pad = 4

    def x(i: int) -> float:
        return round(i * width / (n - 1), 2)

    def y(v: float) -> float:
        return round(height / 2 - v * (height / 2 - pad) / span, 2)

    band = " ".join(f"{x(i)},{y(upper[i])}" for i in range(n)) + " " + " ".join(
        f"{x(i)},{y(lower[i])}" for i in reversed(range(n))
    )
    line = " ".join(f"{x(i)},{y(v)}" for i, v in enumerate(excess))
    outside = excess[-1] > upper[-1] or excess[-1] < lower[-1]
    return (
        f'<svg class="app-hub-spark" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{h(label)}" data-outside="{str(outside).lower()}">'
        f'<polygon class="app-hub-spark-band" points="{band}"/>'
        f'<line class="app-hub-spark-zero" x1="0" y1="{y(0.0)}" x2="{width}" y2="{y(0.0)}"/>'
        f'<polyline class="app-hub-spark-line" points="{line}"/>'
        f'<circle class="app-hub-spark-end" cx="{x(n - 1)}" cy="{y(excess[-1])}" r="2.5"/></svg>'
    )
