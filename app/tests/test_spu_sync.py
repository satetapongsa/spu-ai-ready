"""Parsers for the university website pages (small snippets in the same markup as www.spu.ac.th)."""
from datetime import datetime, timezone

import pytest

from spu import aeo, answers, seo, spu_sync
from spu.models import ict
from spu.spu_catalog import CATALOG

PROGRAMS_HTML = """
<tbody id="ma-digitalmedia" style="--c:#cdf9b8"> <tr class="lt-fac"><th colspan="4" scope="rowgroup">
<a class="lt-fac-link" href="https://www.spu.ac.th/digitalmedia/">คณะดิจิทัลมีเดีย</a></th></tr>
<tr class="lt-row"> <th scope="row" class="lt-name">การออกแบบอินเทอร์แอคทีฟและเกม</th> <td data-col="ลักษณะการกู้ยืม">1</td>
<td data-col="ผู้จบ ม.6"><span class="ma-chip"><img src="x.png" alt="">เปิดรับ</span></td>
<td data-col="ผู้จบ ปวส."><span class="ma-chip">เปิดรับเฉพาะเทียบโอน</span></td> </tr>
</tbody>
<tbody id="ma-arch"> <tr class="lt-fac"><th colspan="4">คณะการออกแบบและสถาปัตยกรรมศาสตร์</th></tr>
<tr class="lt-row"> <th scope="row" class="lt-name">สถาปัตยกรรม</th> <td>1</td>
<td><span class="ma-chip is-no">ไม่เปิดรับ</span></td><td>ไม่เปิดรับ</td> </tr>
</tbody>"""

FEES_HTML = """
<span class="tu-card-txt"><strong>คณะดิจิทัลมีเดีย</strong> <span class="tu-card-en">Digital Media</span>
<span class="tu-card-tag">We are creative</span> <em>ดูรายละเอียด</em></span>
<article class="tu-major"><h4 class="tu-mname">การออกแบบอินเทอร์แอคทีฟและเกม</h4><div class="tu-row tu-full">
<div class="tu-label"><span>เต็มจำนวน</span></div><div class="tu-cell" data-col="เทอม 1"><b class="tu-price">38,000.-</b>
<span class="tu-from">จาก <s>43,000.-</s></span></div><div class="tu-cell" data-col="เทอม 2"><b class="tu-price">47,300.-</b>
<span class="tu-from">จาก <s>52,300.-</s></span></div><div class="tu-cell" data-col="Summer"><b>22,300</b></div><div class="tu-cell" data-col="ตลอดหลักสูตร"><b>407,400.-</b></div></div>
<div class="tu-row tu-loan"><div class="tu-cell" data-col="เทอม 1"><b>7,000.-</b></div></div></article>
<article class="tu-major"><h4 class="tu-mname">วิศวกรรมระบบราง</h4><div class="tu-row tu-full">
<div class="tu-cell" data-col="เทอม 1"><b class="tu-price">39,800.-</b></div><div class="tu-cell" data-col="เทอม 2"><b>45,400.-</b></div>
<div class="tu-cell" data-col="ตลอดหลักสูตร"><b>323,500.-</b></div></div></article>"""

TCAS_HTML = """<table><tr><td>รอบ</td><td>รูปแบบ</td><td>รับสมัคร</td><td>ประกาศผล</td><td>ยืนยันสิทธิ์</td></tr>
<tr><td><strong>1</strong></td><td>Portfolio</td><td>มหาวิทยาลัยกำหนด<br />วันนี้ – 15 ม.ค. 70</td><td>10 มี.ค. 70</td>
<td>10 &#8211; 11 มี.ค. 70</td><td>12 มี.ค. 70</td></tr>
<tr><td><strong>2</strong></td><td>Quota</td><td> มหาวิทยาลัยกำหนด<br />1 ก.พ. 70 – 30 เม.ย. 70</td><td>3 พ.ค. 70</td>
<td>3 &#8211; 4 พ.ค. 70</td><td>5 พ.ค. 70</td></tr>
<tr><td>3</td><td>Admission</td><td>ระบบ mytcas.com<br />7 &#8211; 8 พ.ค. 70<br /><span>12 &#8211; 13 พ.ค. 70 *เพิ่มเติม</span></td>
<td>22 พ.ค. 70</td><td>22 &#8211; 23 พ.ค. 70</td><td>28 พ.ค. 70</td></tr></table>"""


def test_parse_programs_reads_faculty_and_open_status():
    progs = spu_sync.parse_programs(PROGRAMS_HTML)
    assert [(p.name, p.faculty_slug, p.is_open) for p in progs] == [
        ("การออกแบบอินเทอร์แอคทีฟและเกม", "digitalmedia", True), ("สถาปัตยกรรม", "arch", False)]
    assert progs[1].faculty_name == "คณะการออกแบบและสถาปัตยกรรมศาสตร์"


def test_parse_fees_and_fuzzy_name_match():
    fees, facs = spu_sync.parse_fees(FEES_HTML)
    game = fees["การออกแบบอินเทอร์แอคทีฟและเกม"]
    assert (game.term1, game.term1_before, game.term2, game.total) == (38000, 43000, 47300, 407400)
    assert (game.term2_before, game.summer) == (52300, 22300)
    # the paid amount is after the discount: say so, with the regular price beside it
    text = spu_sync._fee_text("x", game)
    assert "ยอดชำระเมื่อไม่กู้ กยศ." in text and "จากราคาปกติ 43,000" in text and "จากราคาปกติ 52,300" in text
    assert "Summer 22,300" in text and "เต็มจำนวน" not in text
    assert facs["คณะดิจิทัลมีเดีย"] == ("Digital Media", "We are creative")
    # the program table adds a note in brackets that the fee table leaves out
    assert spu_sync.fee_for("วิศวกรรมระบบราง (ทุนแลกเปลี่ยนเรียนที่จีน 1 ปี)", fees).total == 323500
    assert spu_sync.fee_for("นิติศาสตร์", fees) is None


def test_parse_rounds_dates_in_buddhist_years():
    rounds = spu_sync.parse_rounds(TCAS_HTML)
    assert [r.no for r in rounds] == [1, 2, 3]
    assert rounds[0].open_at is None and rounds[0].close_at.date() == datetime(2027, 1, 15).date()
    assert rounds[1].open_at.date() == datetime(2027, 2, 1).date() and rounds[1].close_at.month == 4
    assert rounds[2].open_at.day == 7 and rounds[2].close_at.day == 13  # first start, last end
    assert rounds[0].channel == "มหาวิทยาลัยกำหนด" and rounds[0].announce == "10 มี.ค. 70"


def test_period_start_month_taken_from_end():
    start, end = spu_sync.parse_period("1 พ.ค. – 15 มิ.ย. 70")
    assert (start.month, start.year, end.month, end.day) == (5, 2027, 6, 15)


def test_catalog_slugs_unique_and_url_safe():
    slugs = [v[0] for v in CATALOG.values()]
    assert len(slugs) == len(set(slugs))
    assert all(s.replace("-", "").isalnum() and s.isascii() and s == s.lower() for s in slugs)


HELLO_TEXT = """ทุน Hello SPU 40,000
ปีการศึกษา 2570
สมัครเรียน
02-558-6888
ทุนการศึกษาที่ได้รับ :
สนับสนุนทุน 40,000 บาท*
คณะและสาขาวิชาที่ให้ทุน
ทุกคณะ/สาขาวิชา (ยกเว้น SPU The Global Design Academy (SPUGDA))
กำหนดการสมัคร :
วันนี้ – 31 มกราคม 2570 สมัครและยื่นแฟ้มสะสมผลงาน (Portfolio)
2. มี GPA สะสม 3.00 ขึ้นไป ร่วมกับคุณสมบัติข้อใดข้อหนึ่งต่อไปนี้"""
MAP_TEXT = ("มหาวิทยาลัยศรีปทุม (บางเขน) ตั้งอยู่เลขที่ 2410/2 ถนนพหลโยธิน แขวงเสนานิคม เขตจตุจักร กรุงเทพฯ 10900 "
            "เดินทางสะดวกที่สุดด้วยรถไฟฟ้า BTS สายสุขุมวิท (สายสีเขียวอ่อน) ลงสถานีบางบัว (N15) ซึ่งอยู่หน้ามหาวิทยาลัย "
            "หรือรถโดยสารประจำทางสาย 26, 34, 39, 59, 503 และ 522 ที่จอดหน้ามหาวิทยาลัย")


def test_optional_pages_become_short_fact_lines():
    assert spu_sync.scholarship_line(HELLO_TEXT) == (
        "ทุน Hello SPU 40,000: 40,000 บาท · ทุกคณะ/สาขาวิชา (ยกเว้น SPU The Global Design Academy (SPUGDA)) · "
        "GPA 3.00 ขึ้นไป · สมัครถึง 31 มกราคม 2570")
    assert spu_sync.scholarship_line("ไม่มีจำนวนเงิน") is None
    assert spu_sync.loan_line("วงเงินกู้ยืมสูงสุด 70,000 บาท/ปี\nสาขาที่กู้ยืมได้\n45 สาขาวิชา ใน 13 คณะ/วิทยาลัย") == (
        "กยศ. วงเงินกู้สูงสุด 70,000 บาท/ปี กู้ได้ 45 สาขาวิชา ใน 13 คณะ/วิทยาลัย ตามประกาศของกองทุน")
    assert spu_sync.contact_lines(MAP_TEXT, "02-558-6888") == [
        "ที่ตั้ง: 2410/2 ถนนพหลโยธิน แขวงเสนานิคม เขตจตุจักร กรุงเทพฯ 10900",
        "รถไฟฟ้า BTS สายสุขุมวิท ลงสถานีบางบัว (N15) หน้ามหาวิทยาลัย",
        "รถเมล์สาย 26, 34, 39, 59, 503 และ 522", "โทรฝ่ายรับสมัคร 02-558-6888"]


def test_an_optional_page_that_fails_is_skipped():
    def fetcher(slug):
        if slug == "map":
            raise spu_sync.SyncError("map: HTTP 500")
        return spu_sync.SourcePage(slug, f"{spu_sync.SOURCE}/{slug}/", "", "<p>x</p>")
    got = spu_sync.fetch_extras(fetcher)
    assert "map" not in got and "studentloan" in got and len(got) == len(spu_sync.EXTRA_SOURCES) - 1


def test_parse_fees_from_the_json_page():
    page = ('<script type="application/json" id="spu-term-data">{"year":"2570","D":[["วิศวกรรมคอมพิวเตอร์","informatics",'
            '"code",[40700,45700,37800,42800,15300,373600],[2,70000,4000,8500,15300,93600],0],["Game (GDA)","gda","",'
            '[169000,null,165000,null,null,1319600],0,0]]}</script>')
    fees, _ = spu_sync.parse_fees(page)
    eng, gda = fees["วิศวกรรมคอมพิวเตอร์"], fees["Game (GDA)"]
    assert (eng.term1, eng.term1_before, eng.term2, eng.term2_before, eng.summer, eng.total) == (
        40700, 45700, 37800, 42800, 15300, 373600)
    assert (gda.term1, gda.term1_before, gda.term2, gda.total, gda.summer) == (169000, 0, 165000, 1319600, 0)
    for bad in (page.replace("2570", "2571"), page.replace('"D"', '"X"'), page.replace("40700,", "")):
        with pytest.raises(spu_sync.SyncError):
            spu_sync.parse_fees(bad)


def test_graduate_fees_become_lines_and_never_stop_the_sync():
    page = ('<script type="application/json" id="spu-term-data">{"GR":[["ปริญญาโท","gm","บริหารธุรกิจมหาบัณฑิต",'
            '"การตลาดดิจิทัล","เสาร์-อาทิตย์",36,220000]]}</script>')
    assert spu_sync.graduate_fee_lines(page) == [
        "ปริญญาโท บริหารธุรกิจมหาบัณฑิต (การตลาดดิจิทัล): ตลอดหลักสูตร 220,000 บาท, 36 หน่วยกิต, เรียนเสาร์-อาทิตย์"]
    assert spu_sync.graduate_fee_lines(page.replace("36,", "")) == spu_sync.graduate_fee_lines("<p>x</p>") == []


def test_sync_stops_before_writing_when_the_fees_are_gone():
    pages = {"bachelor": PROGRAMS_HTML, "term": "<p>new layout</p>", "tcas": TCAS_HTML, "scholarships": ""}
    with pytest.raises(spu_sync.SyncError, match="tuition"):
        spu_sync.sync(None, lambda slug: spu_sync.SourcePage(slug, "", "", pages[slug]))


def test_round_without_a_closing_date_is_kept_and_marked():
    html = ('<tr><td class="no">1</td><td class="fm">Portfolio<span class="sm">ศรีปทุมเปิดรับอยู่</span></td>'
            '<td>มหาวิทยาลัยกำหนด<br><b>15 ส.ค. 69 – 15 ม.ค. 70</b></td><td>10 มี.ค. 70</td><td>10–11 มี.ค. 70</td></tr>'
            '<tr><td>2</td><td>Quota</td><td>มหาวิทยาลัยกำหนด<br><b>13 มี.ค. 70 เป็นต้นไป</b></td><td>3 พ.ค. 70</td>'
            '<td>3–4 พ.ค. 70</td></tr>'
            '<tr><td>4</td><td>Direct Admission <sup>3</sup></td><td>ระบบ<br><b>29 พ.ค. – 15 มิ.ย. 70</b></td>'
            '<td><span class="ln"><span class="nn">1</span>7 มิ.ย. 70</span><span class="ln"><span class="nn">2</span>18 มิ.ย. 70'
            '</span></td><td>-</td></tr>')
    one, two, four = spu_sync.parse_rounds(html)
    assert one.name == "Portfolio" and not one.open_ended
    assert two.open_ended and two.open_at.date() == datetime(2027, 3, 13).date()
    assert two.close_at.date() == datetime(2027, 5, 2).date()
    assert four.name == "Direct Admission" and four.announce == "(1) 7 มิ.ย. 70, (2) 18 มิ.ย. 70"


def test_dates_are_shown_in_thai_time():
    opens = datetime(2026, 8, 14, 17, tzinfo=timezone.utc)  # 15 Aug 00:00 in Thailand
    assert aeo._th(opens) == answers._th_date(opens) == seo._date(opens) == "15 ส.ค. 2569"
    assert aeo._th_range(datetime(2027, 5, 6, 17, tzinfo=timezone.utc), datetime(2027, 5, 13, 16, 59, tzinfo=timezone.utc)
                         ) == "7 พ.ค.-13 พ.ค. 2570"
    assert ict(opens).isoformat() == "2026-08-15T00:00:00+07:00"
