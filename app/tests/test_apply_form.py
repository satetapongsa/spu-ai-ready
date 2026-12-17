"""The application form shared by the web and the chat: checks, required fields and the chat page."""
import asyncio
import json

import pytest

from spu import apply_form as af

FULL = {"birth_date": "2008-02-26", "prefix": "นาย", "nationality": "ไทย", "first_name_th": "ทดสอบ",
        "last_name_th": "ระบบ", "first_name_en": "Test", "last_name_en": "System", "phone": "081-234-5678",
        "parent_phone": "0898765432", "house_no": "1/2", "province": "กรุงเทพมหานคร", "district": "จตุจักร",
        "subdistrict": "เสนานิคม", "postal_code": "10900", "education": "มัธยมศึกษาปีที่ 6",
        "school_province": "กรุงเทพมหานคร", "school": "โรงเรียนทดสอบ", "year_start": "2566", "year_end": "2568",
        "gpa": "3.5", "transfer": "ไม่ต้องการเทียบโอน", "student_loan": "ไม่ต้องการกู้ยืม",
        "scholarship": "ไม่ประสงค์รับทุน", "insurance_ack": True}


def test_full_form_is_clean_and_complete():
    out = af.clean(FULL)
    assert out["phone"] == "0812345678" and out["gpa"] == "3.50" and out["insurance_ack"] is True
    assert af.missing(out) == []
    assert af.full_name(out) == "นาย ทดสอบ ระบบ"


def test_unknown_fields_are_dropped_and_old_keys_kept():
    assert af.clean({"evil": "<script>", "note": "ok", "gpa": "4"}) == {"note": "ok", "gpa": "4.00"}


@pytest.mark.parametrize("field,value", [("province", "Atlantis"), ("phone", "12345"), ("gpa", "4.5"),
                                         ("first_name_en", "ทดสอบ"), ("postal_code", "1090"),
                                         ("birth_date", "2030-01-01"), ("national_id", "1234567890123")])
def test_bad_values_are_refused(field, value):
    with pytest.raises(af.FormError):
        af.clean({field: value})


def test_thai_id_checksum_and_masking():
    good = "1101700230708"  # a valid check digit, not a real person
    assert af.clean({"national_id": "1-1017-00230-70-8"})["national_id"] == good
    rows = af.labelled({"national_id": good}, mask_id=True)[0]["rows"]
    assert rows[0]["value"].endswith("0708") and "1101" not in rows[0]["value"]


def test_missing_lists_required_fields_and_follows_show_if():
    gaps = af.missing({**af.clean(FULL), "transfer": "ต้องการเทียบโอน"})
    assert gaps == ["ประเภทการเทียบโอน"]
    assert "เบอร์มือถือ" in af.missing({})


def test_chat_schema_never_asks_for_the_national_id():
    fields = {f["key"]: f for sec in af.schema(chat=True)["sections"] for f in sec["fields"]}
    assert fields["national_id"]["type"] == "note" and fields["birth_date"]["type"] == "date"
    assert "national_id" in {f["key"] for sec in af.schema()["sections"] for f in sec["fields"]}


def test_chat_pages_are_built_without_placeholders():
    from spu import mcp_server as m
    quiz = m._widget("faculty_quiz.html", QUIZ={"questions": [{"id": "x", "question": "</script><b>"}]})
    page = m._widget("apply_form.html")
    step = m._widget("next_step.html")
    for html in (quiz, page, step):
        assert "/*__" not in html and "__SITE__" not in html and "function sendToChat" in html
    assert "mountApplyForm" in page
    assert "</script><b>" not in quiz  # data cannot close the script tag
    assert '"letter"' not in quiz  # answers are plain choices, no A-F letters


def test_send_tool_refuses_without_the_click():
    from spu import mcp_server as m
    out = asyncio.run(m.submit_application_form(program_id=1, round_id=1, form={}, consent=True, confirm=False))
    assert "error" in out and "ยืนยัน" in out["error"]


def test_scholarships_follow_the_official_page_and_old_choices_are_asked_again():
    from spu import apply_form
    assert apply_form.SCHOLARSHIPS[0] == "ไม่ประสงค์รับทุน" and "ทุน SPU โควตา" in apply_form.SCHOLARSHIPS
    assert "ทุนช่วยเหลือค่าครองชีพ" not in apply_form.SCHOLARSHIPS
    old = {"scholarship": "ทุนช่วยเหลือค่าครองชีพ", "scholarship_2": "ทุนเรียนดี", "first_name_th": "สมชาย"}
    assert apply_form.usable_prefill(old) == {"scholarship_2": "ทุนเรียนดี", "first_name_th": "สมชาย"}
