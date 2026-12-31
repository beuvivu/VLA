from datetime import date, timedelta

import pytest

from ingest.regional_lottery import parse_xskt_html, shows_day


SAMPLE = """
<table>
<tr><th>05/10</th><th>Thừa Thiên Huế</th><th>Phú Yên</th></tr>
<tr><td>G.8</td><td>32</td><td>72</td></tr>
<tr><td>G.7</td><td>709</td><td>310</td></tr>
<tr><td>G.6</td><td>7306<br>5631<br>5808</td><td>2280<br>1256<br>2587</td></tr>
<tr><td>G.5</td><td>4366</td><td>0107</td></tr>
<tr><td>G.4</td><td>95101<br>34116<br>92655<br>35498<br>87124<br>62137<br>69034</td><td>53512<br>21300<br>89212<br>45173<br>25196<br>72586<br>65817</td></tr>
<tr><td>G.3</td><td>73217<br>56441</td><td>80504<br>76581</td></tr>
<tr><td>G.2</td><td>82982</td><td>45402</td></tr>
<tr><td>G.1</td><td>88389</td><td>74244</td></tr>
<tr><td>ĐB</td><td>921241</td><td>918260</td></tr>
</table>
"""


def test_parse_xskt_regional_table_preserves_leading_zeroes():
    rows = parse_xskt_html(SAMPLE, region="mt", selected_date=date(2026, 10, 5))
    assert len(rows) == 36
    assert {r.province for r in rows} == {"Thừa Thiên Huế", "Phú Yên"}
    assert any(r.prize == "G.5" and r.province == "Phú Yên" and r.value == "0107" for r in rows)
    assert any(r.prize == "ĐB" and r.value == "921241" for r in rows)


def test_parser_rejects_incomplete_table():
    broken = SAMPLE.replace("<td>921241</td>", "<td></td>")
    assert parse_xskt_html(broken, region="mt", selected_date=date(2026, 10, 5)) == []


NEW_YEAR = date(2027, 1, 1)


def _page(lead: str) -> str:
    return SAMPLE.replace("<th>05/10</th>", f"<th>{lead}</th>")


@pytest.mark.parametrize("lead", ["01/01", "1/1", "T6 01/01", "Thứ sáu 1/1/2027", "01/01/27", "01-01-2027", "1-1-2027"])
def test_every_way_the_page_writes_the_day_is_read(lead):
    rows = parse_xskt_html(_page(lead), region="mt", selected_date=NEW_YEAR)
    assert len(rows) == 36
    assert {row.date for row in rows} == {"2027-01-01"}


@pytest.mark.parametrize("lead", ["31/12", "T5 31/12", "31/12/2026", "31-12-2026", "01/01/2026", "1-1-26", "21/1", "1/10", "11/1"])
def test_another_days_table_is_never_read_as_new_years_day(lead):
    assert parse_xskt_html(_page(lead), region="mt", selected_date=NEW_YEAR) == []


def test_no_day_of_the_year_is_mistaken_for_another():
    days = [date(2028, 1, 1) + timedelta(days=n) for n in range(366)]
    for shown in days:
        for text in (shown.strftime("%d/%m"), f"{shown.day}/{shown.month}"):
            assert [day for day in days if shows_day(text, day)] == [shown]


def test_a_longer_number_is_not_a_day():
    assert not shows_day("131/12", date(2026, 12, 31))
    assert not shows_day("31/123", date(2026, 12, 31))


def test_yesterdays_board_below_an_unfinished_one_is_not_todays_result():
    unfinished = _page("01/01").replace("<td>921241</td>", "<td></td>")
    page = unfinished + _page("31/12")
    assert parse_xskt_html(page, region="mt", selected_date=NEW_YEAR) == []
    assert len(parse_xskt_html(page, region="mt", selected_date=date(2026, 12, 31))) == 36


def test_the_day_may_be_written_after_the_first_cell():
    page = _page("Giải").replace("<th>Phú Yên</th>", "<th>Phú Yên 01/01</th>")
    assert len(parse_xskt_html(page, region="mt", selected_date=NEW_YEAR)) == 36
    assert parse_xskt_html(page, region="mt", selected_date=date(2026, 12, 31)) == []
