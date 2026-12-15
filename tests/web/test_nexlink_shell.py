import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
ASSETS = ROOT / 'src/web/assets/nexlink'
RAIL = ['home', 'tags', 'chart', 'layers', 'robot', 'code', 'plus', 'exit']


def test_reference_vectors_are_preserved_in_the_rendered_shell():
    from web.nexlink_icons import nexlink_icon
    manifest = json.loads((ASSETS / 'provenance.json').read_text())
    assert manifest['source'] == 'https://nexlink.layoutdrop.com/demo/index.html'
    assert manifest['sha256']['home.svg'] == 'e1abae9be24be1865761b149c227a30da5a6dce986d20b4628987d6b481ab399'
    assert manifest['sha256']['crown.svg'] == '48517fa2181c1844f19cc6bbc94a064683b8a6285adaa6caa5824817c3b945bf'
    for name, digest in manifest['sha256'].items():
        assert hashlib.sha256((ASSETS / name).read_bytes()).hexdigest() == digest
        original = ET.parse(ASSETS / name).getroot()
        rendered = ET.fromstring(nexlink_icon(name.removesuffix('.svg')))
        assert original.get('viewBox') == rendered.get('viewBox')
        for attr in ('width', 'height'):
            assert original.get(attr) == rendered.get(attr)
        assert rendered.get('aria-hidden') == 'true'
        def geometry(svg):
            return [(e.tag.split('}')[-1], {k:v for k,v in e.attrib.items()
                     if k not in ('fill','stroke')}) for e in svg.iter() if e is not svg]
        assert geometry(original) == geometry(rendered), name


def test_rail_follows_the_reader_workflow_and_keeps_utilities_separate():
    from web.app_shell import rail_html
    soup = BeautifulSoup(rail_html('index.html'), 'html.parser')
    assert [n['data-nexlink-icon'] for n in soup.select('.app-rail svg')] == RAIL
    assert len(soup.select('.app-rail-divider')) == 3
    assert len(soup.select('[role=tab]')) == 6
    assert not soup.select('.app-rail-list a, .app-rail-list button:not([role=tab])')
    assert soup.select_one('[role=tablist] [aria-selected=true][tabindex="0"]')
    for link in soup.select('a[href]'):
        assert (ROOT / 'docs' / link['href'].split('#')[0]).is_file()


def test_submenus_separate_statistics_bridges_and_forecasts():
    from web.app_shell import panel_html

    for page, group, section in [
        ('thong-ke.html', 'Thống kê', 'Tổng quan'),
        ('cau-giai-dac-biet.html', 'Thống kê', 'Đặc Biệt'),
        ('chu-ky-dac-biet.html', 'Thống kê', 'Đặc Biệt'),
        ('lo-gan.html', 'Thống kê', 'LOTO'),
        ('du-doan-ky-toi.html', 'Dự báo', 'Kỳ tới'),
        ('soi-cau-dac-biet-bo-so.html', 'Soi cầu', 'Cầu Đặc Biệt'),
        ('giai-db-ngay-mai.html', 'Dự báo', 'Tham khảo theo lịch sử'),
    ]:
        soup = BeautifulSoup(panel_html(page), 'html.parser')
        assert soup.select_one('#app-panel-title').get_text() == group
        link = soup.select_one('a[aria-current=page]')
        assert link['href'] == page
        section_node = link.find_parent('section')
        assert section_node is not None, page
        heading = section_node.find('h3')
        assert heading.get_text() == section
        assert section_node['aria-labelledby'] == heading['id']
        assert not link.find_parent('nav').has_attr('hidden')


def test_header_has_the_reference_controls_and_real_dropdown_links():
    from web.app_shell import header_html
    soup = BeautifulSoup(header_html('index.html'), 'html.parser')
    assert [n['data-nexlink-icon'] for n in soup.select('.app-header-inner > .app-toggle svg')] == ['chevrons']
    assert [n['data-nexlink-icon'] for n in soup.select('#app-theme svg')] == ['sun', 'moon']
    assert [n['data-nexlink-icon'] for n in soup.select('.app-header-tools > a svg, .app-header-tools > .app-dropdown > button svg')] == ['inbox', 'bell', 'calendar']
    assert soup.select_one('#app-profile-toggle[aria-expanded=false]')
    assert soup.select_one('#app-notifications-toggle[aria-expanded=false]')
    assert soup.select_one('#app-fullscreen')
    for link in soup.select('a[href]'):
        assert (ROOT / 'docs' / link['href'].split('#')[0]).is_file()


def test_the_app_menu_offers_the_lead_page_of_every_navigation_group():
    from web.app_shell import header_html
    from web.ui_theme import SITE_NAV_SECTIONS

    lead = [groups[0][1][0] for _, groups in SITE_NAV_SECTIONS]
    assert len(lead) == 6
    assert ('thong-ke.html', 'Tổng quan thống kê') in [(h, n) for h, n, _ in lead]
    assert ('du-doan-ky-toi.html', 'Dự đoán kỳ tới') in [(h, n) for h, n, _ in lead]
    for current in ('index.html', 'thong-ke.html', 'du-doan-ky-toi.html', 'lo-gan.html'):
        menu = BeautifulSoup(header_html(current), 'html.parser').select_one('#app-profile-menu')
        links = menu.select('a[href]')
        assert [(a['href'], a.get_text(strip=True)) for a in links] == [(h, n) for h, n, _ in lead]
        assert [a['href'] for a in menu.select('a[aria-current=page]')] == [h for h, _, _ in lead if h == current]
        assert [b['id'] for b in menu.select('.app-profile-actions button')] == ['app-profile-all', 'app-fullscreen']
        for a in links:
            assert (ROOT / 'docs' / a['href']).is_file()


def test_the_updates_menu_leads_to_the_next_draw_forecast():
    from web.app_shell import header_html

    menu = BeautifulSoup(header_html('index.html'), 'html.parser').select_one('#app-notifications-menu')
    assert [a['href'] for a in menu.select('a[href]')] == [
        'index.html#ket-qua', 'du-doan-ky-toi.html', 'model-quality.html', 'index.html#backtest']
