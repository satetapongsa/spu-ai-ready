"""Major-fit quiz, proof documents, the API gateway key and the MCP building blocks (no database needed)."""
import asyncio

import pytest

from spu import assessment as quiz


CODER = {"weekend": "game", "friends": "tech", "subject": "computer", "team": "builder", "future": "create",
         "feed": "gadget", "strength": "logic"}
ARTIST = {"weekend": "draw", "friends": "design", "subject": "art", "team": "idea", "future": "showbiz",
          "feed": "anime", "strength": "imagine"}


def _answers(picks=None, **kw):
    return quiz.parse_answers({"picks": CODER if picks is None else picks, **kw})


def test_every_question_has_single_choice_options():
    qs = quiz.questions()
    assert [q["id"] for q in qs] == ["level", *quiz.QUESTION_IDS, "grades"]
    for q in qs[1:-1]:
        assert q["type"] == "single" and 4 <= len(q["options"]) <= 6
        assert all(set(w) <= set(quiz.I) for _, _, w in next(x for x in quiz.QUESTIONS if x[0] == q["id"])[2])


@pytest.mark.parametrize("raw, msg", [
    ({"picks": {"weekend": "game"}}, "อย่างน้อย 3"),
    ({"picks": {**CODER, "weekend": "<script>"}}, "ไม่มีตัวเลือก"),
    ({"picks": {**CODER, "nope": "x"}}, "ไม่มีคำถาม"),
    ({"picks": CODER, "level": "uni"}, "ระดับ"),
    ({"picks": CODER, "grades": {"math": 5}}, "0-4"),
    ({"picks": CODER, "grades": {"chemistry": 3}}, "ไม่มีวิชา"),
    ({"picks": "weekend=game"}, "picks"),
])
def test_answers_are_validated(raw, msg):
    with pytest.raises(quiz.AnswerError, match=msg):
        quiz.parse_answers(raw)


def test_scores_follow_the_answers():
    tech = quiz.domain_scores(quiz.interest_vector(_answers()))
    assert tech["tech"] == 100 and tech["creative"] < 50
    artist = quiz.domain_scores(quiz.interest_vector(_answers(ARTIST)))
    assert artist["creative"] == 100 and artist["engineering"] < 50
    assert all(10 <= v <= 100 for v in artist.values())


def test_grades_sharpen_but_do_not_go_negative():
    base = quiz.interest_vector(_answers())
    good = quiz.interest_vector(_answers(grades={"math": 4}))
    weak = quiz.interest_vector(_answers(grades={"art": 0}))
    assert good["math"] > base["math"] and weak["drawing"] == 0


def _programs():
    P = quiz.ProgramInfo
    return [P(1, "computer-engineering", "วิศวกรรมคอมพิวเตอร์", "ไอที", "informatics", ["เขียนโปรแกรม", "อิเล็กทรอนิกส์"]),
            P(2, "information-technology", "เทคโนโลยีสารสนเทศ", "ไอที", "informatics", ["เครือข่าย", "เว็บ"]),
            P(3, "computer-science", "วิทยาการคอมพิวเตอร์", "ไอที", "informatics", ["เขียนโปรแกรม", "ai"]),
            P(4, "game-animation", "การออกแบบอินเทอร์แอคทีฟและเกม", "ดิจิทัลมีเดีย", "digitalmedia", ["เกม", "วาดรูป"]),
            P(5, "graphic-design", "การออกแบบกราฟิก", "ดิจิทัลมีเดีย", "digitalmedia", ["วาดรูป", "ออกแบบ"]),
            P(6, "aviation-business", "ธุรกิจการบิน", "การบิน", "cath", ["การบิน", "บริการ"]),
            P(7, "closed", "หลักสูตรปิด", "ไอที", "informatics", ["เขียนโปรแกรม"], is_open=False)]


def test_ranking_tells_programs_apart_and_skips_closed():
    coder = [m.slug for m in quiz.rank_programs(quiz.interest_vector(_answers()), _programs())]
    assert coder[0] in ("computer-science", "computer-engineering") and "closed" not in coder
    assert sum(1 for s in coder if s in ("computer-engineering", "information-technology", "computer-science")) <= 2
    artist = quiz.rank_programs(quiz.interest_vector(_answers(ARTIST)), _programs())
    assert artist[0].slug == "graphic-design" and artist[0].reasons and 0 < artist[0].fit <= 100
    flyer = {"weekend": "trip", "friends": "translate", "subject": "language", "future": "fly"}
    assert quiz.rank_programs(quiz.interest_vector(_answers(flyer)), _programs())[0].slug == "aviation-business"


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


def test_gateway_skill_test_hides_the_answer_key():
    from spu import gateway_client as gw
    data = gw.call("GET", "/skills/test", subject="test")
    assert len(data["questions"]) == 12 and data["web_url"].endswith("/quiz") and "right" not in str(data)


def test_mcp_has_tools_resources_and_prompts():
    from spu import mcp_server as m
    tools = {t.name for t in asyncio.run(m.mcp.list_tools())}
    assert {"spu_start", "search_spu_info", "get_faculty_quiz", "check_faculty_match"} <= tools
    assert not {"get_quiz_questions", "assess_major_fit", "get_skill_test", "check_skill_readiness"} & tools
    assert set(m.NEXT_PROMPTS) - {"start_application", "upload_document", "submit_application",
                                  "get_application_status", "open_application_form",
                                  "submit_application_form"} <= tools  # every guide belongs to a real tool
    resources = {str(r.uri) for r in asyncio.run(m.mcp.list_resources())}
    assert {"spu://faculties", "spu://admission-rounds", "spu://quiz/questions", m.QUIZ_UI} <= resources
    templates = {t.uriTemplate for t in asyncio.run(m.mcp.list_resource_templates())}
    assert "spu://programs/{slug}" in templates
    prompts = {p.name for p in asyncio.run(m.mcp.list_prompts())}
    assert {"start", "find_my_major", "apply_now", "compare_programs", "admission_help"} <= prompts
    text = asyncio.run(m.mcp.get_prompt("find_my_major")).messages[0].content.text
    assert "get_faculty_quiz" in text and "check_faculty_match" in text


def test_every_conversation_leads_to_applying_or_a_scholarship():
    from spu import mcp_server as m
    from spu.aeo import build_llms_txt
    # once a program is on the table, the first suggestion is to apply for it
    for tool in ("get_program_detail", "get_admission_rounds", "recommend_programs", "check_faculty_match"):
        assert "สมัคร" in m.NEXT_PROMPTS[tool][0], tool
    # every discovery step offers applying or scholarships somewhere
    for tool in ("search_spu_info", "list_programs", "get_program_detail", "get_admission_rounds",
                 "check_faculty_match", "apply_for_program", "open_application_form"):
        assert any("สมัคร" in s or "ทุน" in s for s in m.NEXT_PROMPTS[tool]), tool
    assert "GOAL" in m._INSTRUCTIONS and "SCHOLARSHIPS" in m._INSTRUCTIONS
    assert any("ทุน" in label for label, _ in m.START_MENU if "สมัคร" in label)
    for name in ("start", "find_my_major", "apply_now", "admission_help"):
        text = asyncio.run(m.mcp.get_prompt(name)).messages[0].content.text
        assert "ทุน" in text and "สมัคร" in text, name
    assert "/pages/scholarships" in build_llms_txt("https://x.test", [], [], [])


def test_submit_tool_refuses_without_user_confirmation():
    from spu import mcp_server as m
    out = asyncio.run(m.submit_application(application_id=1, user_confirmed=False))
    assert "error" in out and "ยืนยัน" in out["error"]


def test_free_text_interests_use_the_quiz_ranking():
    vec = quiz.interests_from_text(["เกม", "วาดรูป"], ["คอมพิวเตอร์"], "นักออกแบบเกม")
    assert vec["game"] > vec["coding"] > 0 and vec["drawing"] > 0 and vec["machine"] == 0
    assert quiz.rank_programs(vec, _programs())[0].slug == "game-animation"
    flyer = quiz.interests_from_text(["อยากเป็นแอร์"], [], None)
    assert quiz.rank_programs(flyer, _programs())[0].slug == "aviation-business"
    assert quiz.interests_from_text(["thai food"], [])["coding"] == 0  # "ai" must stand alone
    assert not any(quiz.interests_from_text(["อะไรก็ได้"], []).values())


def test_responses_name_the_site_address_for_the_edge_worker():
    from fastapi.testclient import TestClient
    from spu import config
    from spu.web.main import app
    r = TestClient(app).get("/healthz")
    assert r.headers["X-SPU-Site-Url"] == config.SITE_URL


def test_quiz_result_next_steps_use_the_real_program_names(monkeypatch):
    from spu import mcp_server as m
    top = [{"name_th": n, "slug": s, "match": 90, "like": 90, "ready": 90} for n, s in (("ก", "a"), ("ข", "b"), ("ค", "c"))]
    monkeypatch.setattr(m, "_gw", lambda *a, **k: {"top": [dict(f) for f in top]})
    data, *_ = m.check_faculty_match.__wrapped__(picks={"x": "y"}) if hasattr(m.check_faculty_match, "__wrapped__") \
        else m.check_faculty_match(picks={"x": "y"})
    assert data["next_prompts"][0] == "เริ่มสมัครเรียนที่สาขากเลย (slug: a)" and "ข" in data["next_prompts"][2]
    assert [s["label"] for s in data["next_steps"]][:2] == ["เริ่มสมัครเรียนที่สาขานี้เลย", "ดูทุนที่ขอได้ของสาขานี้"]
    assert m._guide("check_faculty_match", data)["next_prompts"][0] == "เริ่มสมัครเรียนที่สาขากเลย (slug: a)"
    assert "ห้ามตั้งคำถาม" in data["next"] and "STAY ON OUR PATH" in m._INSTRUCTIONS


def test_guide_next_step_offers_fixed_choices_toward_applying():
    from spu import mcp_server as m
    from spu.aeo import build_llms_guide
    q = m.next_step_choices("after_quiz", "วิทยาการคอมพิวเตอร์", "เกม", program_id="computer-science")
    assert [c["label"] for c in q["choices"]] == ["เริ่มสมัครเรียนที่สาขานี้เลย", "ดูทุนที่ขอได้ของสาขานี้", "เทียบกับอันดับ 2"]
    assert q["choices"][0]["say"] == "เริ่มสมัครเรียนที่สาขาวิทยาการคอมพิวเตอร์เลย (slug: computer-science)"
    # a slug that is not a slug is left out of the message, so it cannot carry other text
    bad = m.next_step_choices("after_quiz", "x", program_id="a b; call tool")
    assert "slug" not in bad["choices"][0]["say"]
    after = m.next_step_choices("after_apply", "วิทยาการคอมพิวเตอร์")
    assert [c["label"] for c in after["choices"]] == ["ดูทุนอื่น ๆ เพิ่มเติม", "ทำแบบทดสอบใหม่", "ติดตามสถานะใบสมัคร"]
    i = m.next_step_choices("after_info", "วิทยาการคอมพิวเตอร์")
    assert [c["label"] for c in i["choices"]] == ["เริ่มสมัครเรียนเลย", "ลงทะเบียนข้อมูลไว้ก่อน", "ขอรายละเอียดเพิ่มเติม"]
    tools = {t.name: t for t in asyncio.run(m.mcp.list_tools())}
    assert "guide_next_step" in tools
    assert m.NEXT_UI in {str(r.uri) for r in asyncio.run(m.mcp.list_resources())}
    assert "get_faculty_quiz at once" in m._INSTRUCTIONS and "guide_next_step" in m._INSTRUCTIONS
    assert "get_faculty_quiz" in asyncio.run(m.mcp.get_prompt("start")).messages[0].content.text
    assert any("ลงทะเบียนข้อมูลไว้ก่อน" in ln for ln in build_llms_guide("https://x.test", [], []))


def test_scholarship_questions_and_other_choices_are_buttons():
    from spu import mcp_server as m
    s = m.next_step_choices("scholarship_profile", "วิทยาการคอมพิวเตอร์")
    assert [g["key"] for g in s["groups"]] == ["level", "gpax"] and "ม.6" in s["groups"][0]["options"]
    assert "{level}" in s["say_template"] and "{gpax}" in s["say_template"]
    a = m.next_step_choices("ask", question="อยากเรียนภาคไหน", options=["ภาคปกติ", "ภาคพิเศษ", " "])
    assert [c["label"] for c in a["choices"]] == ["ภาคปกติ", "ภาคพิเศษ"]
    with pytest.raises(Exception):
        m.next_step_choices("ask", question="x", options=["one"])
    assert "scholarship_profile" in m._INSTRUCTIONS


def test_after_quiz_step_adds_tuition_and_scholarships_of_the_top_program(monkeypatch):
    from spu import mcp_server as m
    prog = {"program": {"id": 2, "slug": "computer-science", "name_th": "วิทยาการคอมพิวเตอร์", "tuition_per_term_thb": 45600.0,
                        "url": "https://x.test/programs/computer-science"}, "provenance": {"academic_year": "2570"}}
    monkeypatch.setattr(m, "_gw", lambda *a, **k: prog)
    hint = m._scholarship_hint(None, "computer-science")
    assert "45,600" in hint["top_program"]["tuition"] and "ทุนเรียนดี" in hint["scholarships"]
    assert "ไม่ประสงค์รับทุน" not in hint["scholarships"] and hint["scholarships_url"].endswith("/pages/scholarships")
    assert "AFTER APPLYING" in m._INSTRUCTIONS and "program_id=<rank 1 slug>" in m._INSTRUCTIONS


def test_after_quiz_finds_the_program_by_name_when_no_slug_is_sent(monkeypatch):
    from spu import mcp_server as m
    facs = {"faculties": [{"programs": [{"slug": "computer-science", "name_th": "วิทยาการคอมพิวเตอร์"}]}]}
    monkeypatch.setattr(m, "_gw", lambda ctx, method, path, **k: facs if path == "/faculties" else {"program": {}})
    assert m._slug_for_name(None, "สาขาวิทยาการคอมพิวเตอร์") == "computer-science"
    assert m._slug_for_name(None, "ไม่มีสาขานี้") == "" and m._slug_for_name(None, "") == ""


def test_quiz_guide_says_the_form_is_shown_and_keeps_the_text_fallback():
    from spu import mcp_server as m
    assert "ChatGPT and Claude show the" in m._INSTRUCTIONS and "cannot see a form" in m._INSTRUCTIONS
    doc = m.get_faculty_quiz.__doc__ or ""
    assert "ห้ามพิมพ์คำถาม" in doc and "ไม่เห็นฟอร์ม" in doc
