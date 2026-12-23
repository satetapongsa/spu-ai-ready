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


def test_llms_txt_is_a_short_index_with_links_in_the_standard_format():
    txt = aeo.build_llms_txt("https://x.test", [], [], [], updated="2026-12-18")
    lines = txt.splitlines()
    assert lines[0].startswith("# ") and lines[2].startswith("> ") and "Last-Updated: 2026-12-18" in txt
    assert txt.index("## Sitemaps") < txt.index("## หน้าหลัก") < txt.index("## คณะและสาขา") < txt.index("## Optional")
    for path in ("/sitemap.xml", "/pages/fees", "/pages/scholarships", "/admissions", "/quiz", "/apply", "/pages/faq",
                 "/llms-full.txt", "/ai-index.json"):
        assert f"](https://x.test{path})" in txt
    assert "ทุน SPU Portfolio" in txt and "ห้ามแต่งชื่อทุน" in txt and "quiz?code=" in txt


def test_llms_full_teaches_an_ai_the_quiz_and_how_to_answer():
    txt = aeo.build_llms_full([], "https://x.test", guide=aeo.build_llms_guide("https://x.test", [], []))
    assert "https://x.test/quiz?code=" in txt and "11. " in txt and "แนบลิงก์" in txt
    assert "อ่านผลแบบทดสอบโดยไม่มีเครื่องมือ" in txt and "ห้ามแต่ง %" in txt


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
    assert "ทุน Hello SPU 40,000: 40,000 บาท" in txt and "02-558-6888" in txt and "70,000 บาท/ปี" in txt
    assert "ข้อความเต็ม" not in txt and "แผนที่" not in txt  # the page text stays behind its link
    assert aeo._term_fees(pages)["วิศวกรรมคอมพิวเตอร์"] == ("40,700", "37,800", "373,600")


def test_llms_txt_fits_what_an_ai_reads_and_shortens_fees_before_links():
    from types import SimpleNamespace as N

    from spu.models import KbDocument
    def catalog(n):
        ps = [N(id=i, name_th=f"สาขาชื่อยาวปานกลาง {i:02}", is_open=True, tuition_per_term=40000) for i in range(n)]
        return [N(name_th=f"คณะ {k}", slug=f"f{k}", programs=ps[k::14]) for k in range(14)]
    fees = KbDocument(url="/pages/fees", title="ค่าเทอม", content="\n".join(
        f"สาขาชื่อยาวปานกลาง {i:02}: เทอม 1 40,700 บาท, เทอม 2 37,800 บาท, ตลอดหลักสูตรประมาณ 373,600 บาท" for i in range(120)))
    txt = aeo.build_llms_txt("https://x.test", catalog(47), [], [fees], updated="2026-12-18")
    assert len(txt) <= aeo.LLMS_MAX_CHARS and "05 40.7/" in txt and "373.6" in txt
    more = aeo.build_llms_txt("https://x.test", catalog(118), [], [fees], updated="2026-12-18")
    assert len(more) <= aeo.LLMS_MAX_CHARS and "373.6" not in more
    assert all(f"/faculties/f{k})" in more for k in range(14)) and "/ai-index.json" in more


def test_llms_full_leaves_out_raw_copies_and_points_to_the_short_index():
    from datetime import datetime, timezone
    from types import SimpleNamespace as NS

    day = datetime(2026, 12, 23, tzinfo=timezone.utc)
    docs = [NS(url="/pages/fees", title="ค่าเทอม", content="A", updated_at=day),
            NS(url="https://www.spu.ac.th/term/", title="สำเนา", content="B", updated_at=day)]
    txt = aeo.build_llms_full(docs, "https://x.test")
    assert "https://x.test/pages/fees" in txt and "สำเนา" not in txt
    assert "https://x.test/llms.txt" in txt[:400]
