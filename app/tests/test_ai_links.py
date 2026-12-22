"""AI chats that only read web pages (Gemini, or any assistant without MCP): robots.txt lets them in, llms.txt and the
/quiz page carry the 11 questions, and a /quiz?code= link shows the result in plain HTML."""
import pytest

from spu import aeo, seo
from spu import match as m
from spu.assessment import AnswerError, ProgramInfo

PROGRAMS = [
    ProgramInfo(1, "computer-science", "วิทยาการคอมพิวเตอร์", "เทคโนโลยีสารสนเทศ", "informatics", ["เขียนโปรแกรม"]),
    ProgramInfo(3, "accounting", "การบัญชี", "บัญชี", "account", ["บัญชี"]),
    ProgramInfo(4, "aviation", "ธุรกิจการบิน", "การบิน", "avi", ["การบิน"]),
]
CODE = "1A2A3A4A5A6C7B8A9D10B11C"


def test_gemini_may_use_the_site_for_answers():
    txt = aeo.build_robots("https://x.test", allow_training=False)
    answer, training = txt.split("# AI training crawlers")
    assert "User-agent: Google-Extended" in answer and "Google-Extended" not in training
    assert "Disallow: /me" in answer.split("User-agent: Google-Extended")[1]


def test_answer_code_round_trips_and_gives_the_same_result():
    picks = m.parse_code("1A 2A 3A 4A 5A 6C 7B 8A 9D 10B 11C")
    assert m.parse_code(m.answer_code(picks)) == picks
    assert m.parse_code(CODE) == picks
    by_code = m.evaluate({"code": CODE}, PROGRAMS)
    by_picks = m.evaluate({"picks": picks}, PROGRAMS)
    assert [f["slug"] for f in by_code["top"]] == [f["slug"] for f in by_picks["top"]]
    assert by_code["result_path"] == "/quiz?code=" + CODE
    with pytest.raises(AnswerError):
        m.evaluate({"code": 123}, PROGRAMS)


def test_skipped_answers_show_as_a_dash():
    assert m.answer_code(m.parse_code("1A 2A 3A")).endswith("4- 5- 6- 7- 8- 9- 10- 11-")


def test_quiz_link_page_shows_the_result_without_javascript(monkeypatch):
    monkeypatch.setattr(seo, "program_infos", lambda s: PROGRAMS)
    r = seo.page_seo(None, "/quiz", CODE)
    assert r["robots"].startswith("noindex") and r["canonical"].endswith("/quiz")
    assert "วิทยาการคอมพิวเตอร์" in r["body_html"] and "เข้ากัน" in r["body_html"]
    assert '/apply?program=1"' in r["body_html"]


def test_bad_quiz_link_falls_back_to_the_questions(monkeypatch):
    monkeypatch.setattr(seo, "program_infos", lambda s: PROGRAMS)
    for code in ("12A", "<script>", "5Z"):
        r = seo.page_seo(None, "/quiz", code)
        assert r["robots"].startswith("index") and "11. " in r["body_html"] and "<script>" not in r["body_html"]


def test_llms_txt_teaches_an_ai_the_quiz_and_the_result_link():
    txt = aeo.build_llms_txt("https://x.test", [], [], [])
    assert "https://x.test/quiz?code=" in txt and "11. " in txt and "แนบลิงก์" in txt


def test_llms_txt_puts_the_key_facts_first_for_ais_that_read_only_the_start():
    txt = aeo.build_llms_txt("https://x.test", [], [], [], updated="2026-12-18")
    head = txt[:4000]
    assert "Last-Updated: 2026-12-18" in head and "สรุปข้อมูลสำคัญ" in head
    assert "ทุน SPU Portfolio" in head and "ห้ามตั้งชื่อทุนเอง" in head  # real names only, no made-up scholarships
    assert "  1. " in head and "  11. " in head and "quiz?code=1A2B" in head  # the quiz can be asked from the start
    assert "อ่านผลแบบทดสอบโดยไม่มีเครื่องมือ" in txt and "ห้ามแต่ง %" in txt


def test_llms_txt_links_the_sitemap_and_main_pages_near_the_top():
    head = aeo.build_llms_txt("https://x.test", [], [], [], updated="2026-12-18")[:800]
    for path in ("/sitemap.xml", "/pages/fees", "/pages/scholarships", "/quiz", "/apply", "/llms-full.txt"):
        assert f"https://x.test{path}" in head


def test_robots_txt_points_ai_readers_to_the_llm_files():
    txt = aeo.build_robots("https://x.test", allow_training=False)
    assert "https://x.test/llms.txt" in txt and "User-agent: Googlebot" in txt


def test_llms_txt_carries_other_scholarships_contact_loans_and_term_fees():
    from spu.models import KbDocument, utcnow
    pages = [KbDocument(url="/pages/other-scholarships", title="ทุนอื่น ๆ",
                        content="- ทุน Hello SPU 40,000: 40,000 บาท\n\nข้อความเต็ม"),
             KbDocument(url="/pages/contact", title="ติดต่อ", content="- โทรฝ่ายรับสมัคร 02-558-6888\n\nแผนที่"),
             KbDocument(url="/pages/student-loan", title="กยศ.", content="- กยศ. วงเงินกู้สูงสุด 70,000 บาท/ปี\n\nตาราง"),
             KbDocument(url="/pages/fees", title="ค่าเทอม",
                        content="หัว\nวิศวกรรมคอมพิวเตอร์: เทอม 1 40,700 บาท, เทอม 2 37,800 บาท, ตลอดหลักสูตรประมาณ 373,600 บาท")]
    for d in pages:
        d.updated_at = utcnow()
    txt = aeo.build_llms_txt("https://x.test", [], [], pages, updated="2026-12-18")
    head = txt[:txt.find("หมายเหตุ:")]
    assert "ทุน Hello SPU 40,000: 40,000 บาท" in head and "02-558-6888" in head and "70,000 บาท/ปี" in head
    assert "## ทุนอื่น ๆ" in txt and "## ติดต่อและการเดินทาง" in txt
    # short facts first, the long quiz last: a reader that stops at 6,000 characters still gets them
    quiz = txt.find("  1. ")
    assert -1 < max(txt.find("Hello SPU"), txt.find("02-558-6888"), txt.find("70,000 บาท/ปี")) < quiz
    assert aeo._term_fees(pages)["วิศวกรรมคอมพิวเตอร์"] == ("40,700", "37,800", "373,600")


def test_llms_txt_stays_under_the_size_gemini_opens():
    from spu.models import KbDocument, utcnow
    pages = [KbDocument(url=u, title=u, content="ข้อความยาว " * 5000, updated_at=utcnow()) for u in aeo.INLINE_PAGES]
    txt = aeo.build_llms_txt("https://x.test", [], [], pages, updated="2026-12-18")
    assert len(txt.encode()) <= aeo.LLMS_MAX_BYTES and "## ทุนการศึกษา" in txt
