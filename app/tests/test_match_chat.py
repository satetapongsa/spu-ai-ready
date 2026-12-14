"""The find-my-faculty quiz in AI chats: all 11 questions in one message and one-line answers."""
import asyncio

import pytest

from spu import match
from spu.assessment import AnswerError


def test_form_text_lists_all_questions_with_letters():
    text = match.form_text()
    qs = match.questions()["questions"]
    assert len(qs) == 11
    for n, q in enumerate(qs, 1):
        assert f"{n}. " in text and q["question"] in text
    assert "A) " in text and "right" not in text


def test_parse_numbered_and_plain_codes_agree():
    qs = match.questions()["questions"]
    numbered = match.parse_code("1B 2A 3C 4D 5A 6C 7B 8A 9- 10B 11C")
    plain = match.parse_code("BACDA CBA-BC")
    assert numbered == plain
    assert numbered["weekend"] == qs[0]["options"][1]["id"] and qs[8]["id"] not in numbered


def test_parse_code_accepts_loose_formats():
    assert match.parse_code("ข้อ1:b, 2) a, 3=c") == match.parse_code("1B 2A 3C")


@pytest.mark.parametrize("code", ["12A", "1Z 2A", "5<past-last>"])
def test_parse_code_refuses_unknown_items(code):
    qs = match.questions()["questions"]
    if code == "5<past-last>":  # the letter right after question 5's last option, however many it has
        code = "5" + chr(ord("A") + len(qs[4]["options"]))
    with pytest.raises(AnswerError):
        match.parse_code(code) if code != "1Z 2A" else match.evaluate({"picks": match.parse_code(code)}, [])


def test_quiz_form_resource_has_questions_and_no_raw_markers():
    from spu import mcp_server as m
    html = list(asyncio.run(m.mcp.read_resource(m.QUIZ_UI)))[0].content
    assert "__QUIZ__" not in html and "__SITE__" not in html and "weekend" in html
    assert "</script>" in html and html.count("</script>") == 1  # quiz data cannot close the script tag
