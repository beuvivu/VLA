from __future__ import annotations

import argparse
import html
from collections.abc import Sequence
from pathlib import Path

from core.paths import REPO_ROOT
from web.page_output import write_page
from web.ui_theme import app_shell_close, app_shell_open, stylesheet_link
from web.web_security import json_for_html_script, security_meta_tags

PAGE_NAME = "404.html"

RETIRED_PAGES: tuple[tuple[str, str, str], ...] = (
    ("landing.html", "index.html", "Trang chủ"),
    ("bang-dac-biet-thang.html", "bang-dac-biet.html?xem=thang", "Bảng Đặc Biệt · Theo tháng"),
    ("bang-dac-biet-nam.html", "bang-dac-biet.html?xem=nam", "Bảng Đặc Biệt · Theo năm"),
    ("cau-dac-biet-theo-bo-so.html", "chu-ky-dac-biet.html", "Chu kỳ giải Đặc Biệt"),
    ("thong-ke-tong-hop.html", "tan-suat-loto.html", "Tần suất LOTO"),
    ("statistics.html", "index.html", "Trang chủ · khối thống kê"),
    ("ml_top10_loto.html", "dashboard.html#app-dash-ml-loto", "Bảng điều khiển AI/ML · Thành phần ML LOTO"),
    ("ml_top10_de.html", "dashboard.html#app-dash-ml-de", "Bảng điều khiển AI/ML · Thành phần ML Đặc Biệt"),
    ("landing_desktop.html", "index.html", "Trang chủ"),
)

REDIRECT_HEAD = "(function(){var map="
REDIRECT_TAIL = (
    ";var name=location.pathname.split('/').pop();"
    "if(Object.prototype.hasOwnProperty.call(map,name)){var t=map[name];"
    "location.replace(t.indexOf('#')<0?t+location.hash:t);}"
    "})();"
)


def redirect_map() -> dict[str, str]:
    return {old: new for old, new, _ in RETIRED_PAGES}


def redirect_script() -> str:
    return REDIRECT_HEAD + json_for_html_script(redirect_map()) + REDIRECT_TAIL


def render_page() -> str:
    links = "".join(
        f'<li><a href="{html.escape(new)}">{html.escape(label)}</a>'
        f' <span class="ui-muted">thay cho {html.escape(old)}</span></li>'
        for old, new, label in RETIRED_PAGES
    )
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{security_meta_tags()}
<script id="app-retired-pages">{redirect_script()}</script>
{stylesheet_link()}
<title>Không tìm thấy trang</title>
</head><body>
{app_shell_open(PAGE_NAME)}
<h1>Không tìm thấy trang</h1>
<p>Địa chỉ này không có trang nào. Nếu đây là một trang cũ, nội dung của nó đã được gộp vào trang mới bên dưới.</p>
<ul class="app-retired-pages">{links}</ul>
<p><a href="index.html">Về trang chủ</a></p>
{app_shell_close(PAGE_NAME)}
</body></html>
"""


def build(docs_dir: Path) -> Path:
    target = Path(docs_dir) / PAGE_NAME
    write_page(target, render_page())
    return target


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docs-dir", default=str(REPO_ROOT / "docs"))
    args = parser.parse_args(argv)
    print(build(Path(args.docs_dir)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
