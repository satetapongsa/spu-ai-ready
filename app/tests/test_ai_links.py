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
