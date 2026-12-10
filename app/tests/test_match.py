"""Find-my-faculty quiz: likes + one challenge per skill, answer keys private, one program per faculty."""
import pytest

from spu import match, skills
from spu.assessment import AnswerError, ProgramInfo

PROGRAMS = [
    ProgramInfo(1, "computer-science", "วิทยาการคอมพิวเตอร์", "เทคโนโลยีสารสนเทศ", "informatics", ["เขียนโปรแกรม"]),
    ProgramInfo(2, "it", "เทคโนโลยีสารสนเทศ", "เทคโนโลยีสารสนเทศ", "informatics", ["เครือข่าย"]),
    ProgramInfo(3, "accounting", "การบัญชี", "บัญชี", "account", ["บัญชี"]),
    ProgramInfo(4, "aviation", "ธุรกิจการบิน", "การบิน", "avi", ["การบิน"]),
    ProgramInfo(5, "closed", "ปิดรับ", "ศิลปศาสตร์", "liberal-arts", [], is_open=False),
]
TECHY = {"weekend": "game", "friends": "tech", "future": "create", "feed": "gadget", "strength": "logic"}
RIGHT = {qid: key for qid, _, _, _, key in skills.QUESTIONS if qid in match.CHALLENGE_IDS}


def test_questions_are_short_and_carry_no_answer_key():
    q = match.questions()["questions"]
    assert len(q) == 11 and [x["part"] for x in q].count("skill") == 6
    assert {x["skill"] for x in q if x["part"] == "skill"} == set(skills.S)
    assert "right" not in str(q)


def test_a_techy_student_gets_a_tech_program_first_and_one_per_faculty():
    r = match.evaluate({"picks": {**TECHY, **RIGHT}}, PROGRAMS)
    assert r["type"]["id"] == "tech" and r["correct"] == 6
    assert r["top"][0]["faculty"] == "เทคโนโลยีสารสนเทศ"
    faculties = [f["faculty"] for f in r["top"]]
    assert len(faculties) == len(set(faculties)) and "closed" not in {f["slug"] for f in r["top"]}
    assert 0 <= r["top"][0]["match"] <= 100


def test_wrong_answers_lower_readiness_and_show_gaps():
    wrong = {qid: "a" if key != "a" else "b" for qid, key in RIGHT.items()}
    good = match.evaluate({"picks": {**TECHY, **RIGHT}}, PROGRAMS, "computer-science")["target"]
    weak = match.evaluate({"picks": {**TECHY, **wrong}}, PROGRAMS, "computer-science")["target"]
    assert weak["ready"] < good["ready"] and weak["gaps"]


def test_bad_answers_are_refused():
    with pytest.raises(AnswerError):
        match.evaluate({"picks": {"weekend": "game"}}, PROGRAMS)  # too few vibe answers
    with pytest.raises(AnswerError):
        match.evaluate({"picks": {**TECHY, "l1": "z"}}, PROGRAMS)
    with pytest.raises(AnswerError):
        match.evaluate({"picks": {**TECHY, "nope": "a"}}, PROGRAMS)
    with pytest.raises(AnswerError):
        match.evaluate({"picks": TECHY}, PROGRAMS, "no-such-program")
