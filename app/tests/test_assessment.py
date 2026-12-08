"""Major-fit quiz, proof documents, the API gateway key and the MCP building blocks (no database needed)."""
import asyncio

import pytest

from spu import assessment as quiz


def _answers(**kw):
    base = {"level": "m6", "track": "sci_math", "grades": {"math": 4, "computer": 4, "art": 1.5},
            "liked": ["computer", "math"], "disliked": ["art"], "hobbies": ["coding", "gaming"]}
    base.update(kw)
    return quiz.parse_answers(base)


def test_every_question_option_is_a_known_id():
    qs = {q["id"]: q for q in quiz.questions()}
    assert list(qs) == ["level", "track", "grades", "gpax", "liked", "disliked", "hobbies"]
    assert {o["id"] for o in qs["track"]["options"]} == set(quiz.TRACKS)
    assert {o["id"] for o in qs["hobbies"]["options"]} == set(quiz.HOBBIES)


@pytest.mark.parametrize("bad, msg", [
    ({"level": "uni"}, "ระดับ"), ({"track": "x"}, "แผนการเรียน"), ({"grades": {"math": 5}}, "0-4"),
    ({"grades": {"chemistry": 3}}, "ไม่มีวิชา"), ({"hobbies": ["coding", "gaming", "drawing", "music", "media", "making"]}, "ไม่เกิน 5"),
    ({"liked": ["<script>"]}, "ไม่มีตัวเลือก"),
])
def test_answers_are_validated(bad, msg):
    with pytest.raises(quiz.AnswerError, match=msg):
        _answers(**bad)


def test_scores_follow_the_answers():
    tech = quiz.domain_scores(_answers())
    assert tech["tech"] > 75 and tech["creative"] < 50
    artist = quiz.domain_scores(_answers(track="voc_arts", grades={"art": 4}, liked=["art"], disliked=["math"],
                                         hobbies=["drawing", "media"]))
    assert artist["creative"] > 75 and artist["engineering"] < 50
    assert all(0 <= v <= 100 for v in artist.values())
    empty = quiz.domain_scores(quiz.parse_answers({"level": "pvs", "track": "other"}))
    assert set(empty.values()) == {50}


def _programs():
    P = quiz.ProgramInfo
    return [P(1, "computer-engineering", "วิศวกรรมคอมพิวเตอร์", "วิศวะ", "engineer", ["เขียนโปรแกรม"]),
            P(2, "information-technology", "เทคโนโลยีสารสนเทศ", "ไอที", "informatics", ["เขียนโปรแกรม"]),
            P(3, "computer-science", "วิทยาการคอมพิวเตอร์", "ไอที", "informatics", ["ai"]),
            P(4, "data-science", "วิทยาการข้อมูล", "ไอที", "informatics", ["ข้อมูล"]),
            P(5, "graphic-design", "การออกแบบกราฟิก", "ดิจิทัลมีเดีย", "digitalmedia", ["วาดรูป"]),
            P(6, "closed", "หลักสูตรปิด", "ไอที", "informatics", ["เขียนโปรแกรม"], is_open=False)]


def test_ranking_puts_matching_programs_first_and_skips_closed():
    ranked = quiz.rank_programs(quiz.domain_scores(_answers()), _programs())
    slugs = [m.slug for m in ranked]
    assert slugs[0] in ("information-technology", "computer-science", "computer-engineering", "data-science")
    assert "closed" not in slugs and slugs.index("graphic-design") == len(slugs) - 1
    assert sum(1 for m in ranked if m.faculty == "ไอที") <= 2  # at most two per faculty
    assert ranked[0].reasons and 0 <= ranked[0].fit <= 100


def test_grades_from_transcript_text():
    text = "ค21101 คณิตศาสตร์พื้นฐาน 1.5 4\nค21102 คณิตศาสตร์เพิ่มเติม 1.0 3.5\nอ21101 ภาษาอังกฤษ 1.0 3\n" \
           "ว21101 วิทยาศาสตร์ 1.5 2.5\nผลการเรียนเฉลี่ยสะสม 3.42"
    grades, gpax = quiz.grades_from_text(text)
    assert grades == {"math": 4.0, "english": 3.0, "science": 2.5} and gpax == 3.42


def test_transcript_must_be_a_pdf():
    with pytest.raises(quiz.AnswerError, match="PDF"):
        quiz.read_transcript(b"\x89PNG\r\n\x1a\nxxxx")
    with pytest.raises(quiz.AnswerError, match="5 MB"):
        quiz.read_transcript(b"%PDF-" + b"0" * quiz.MAX_TRANSCRIPT_BYTES)


def test_documents_are_checked_by_content_not_name():
    from spu import services
    assert services.sniff_type(b"%PDF-1.7 ...") == "application/pdf"
    assert services.sniff_type(b"\xff\xd8\xff\xe0") == "image/jpeg"
    assert services.sniff_type(b"<html><script>") is None
    assert services.safe_filename("../../etc/passwd.pdf", "application/pdf") == "passwd.pdf"
    assert services.safe_filename('ใบ ปพ.1".exe', "image/png").endswith(".png")
    assert "/" not in services.safe_filename("a/b\\c.jpg", "image/jpeg")


def test_gateway_refuses_calls_without_the_key():
    from fastapi.testclient import TestClient
    from spu.web.main import app
    c = TestClient(app)
    r = c.get("/api/v1/gateway/assessment/questions")
    assert r.status_code == 401
    r = c.get("/api/v1/gateway/assessment/questions", headers={"X-Gateway-Key": "x" * 40})
    assert r.status_code == 401


def test_gateway_client_returns_quiz_questions_in_process():
    from spu import gateway_client as gw
    data = gw.call("GET", "/assessment/questions", subject="test")
    assert data["questions"][0]["id"] == "level" and "tech" in data["domains"]


def test_mcp_has_tools_resources_and_prompts():
    from spu import mcp_server as m
    tools = {t.name for t in asyncio.run(m.mcp.list_tools())}
    assert {"get_quiz_questions", "assess_major_fit", "get_assessment_result", "search_spu_info"} <= tools
    resources = {str(r.uri) for r in asyncio.run(m.mcp.list_resources())}
    assert {"spu://faculties", "spu://admission-rounds", "spu://quiz/questions"} <= resources
    templates = {t.uriTemplate for t in asyncio.run(m.mcp.list_resource_templates())}
    assert "spu://programs/{slug}" in templates
    prompts = {p.name for p in asyncio.run(m.mcp.list_prompts())}
    assert {"find_my_major", "apply_now", "compare_programs", "admission_help"} <= prompts
    text = asyncio.run(m.mcp.get_prompt("find_my_major")).messages[0].content.text
    assert "get_quiz_questions" in text and "assess_major_fit" in text


def test_submit_tool_refuses_without_user_confirmation():
    from spu import mcp_server as m
    out = asyncio.run(m.submit_application(application_id=1, user_confirmed=False))
    assert "error" in out and "ยืนยัน" in out["error"]
