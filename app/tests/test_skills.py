"""Skill check: answer key stays private, scoring, needs per program and readiness ranking (no database)."""
import pytest

from spu import skills
from spu.assessment import AnswerError, ProgramInfo

ALL_RIGHT = {qid: right for qid, _, _, _, right in skills.QUESTIONS}
ALL_WRONG = {qid: next(o for o, _ in opts if o != right) for qid, _, _, opts, right in skills.QUESTIONS}
PROGRAMS = [
    ProgramInfo(1, "computer-science", "วิทยาการคอมพิวเตอร์", "เทคโนโลยีสารสนเทศ", "informatics", []),
    ProgramInfo(2, "accounting", "การบัญชี", "บัญชี", "account", []),
    ProgramInfo(3, "english-comm", "ภาษาอังกฤษเพื่อการสื่อสาร", "ศิลปศาสตร์", "liberal-arts", []),
    ProgramInfo(4, "closed", "ปิดรับ", "ศิลปศาสตร์", "liberal-arts", [], is_open=False),
]


def test_questions_never_carry_the_answer_key():
    q = skills.questions()
    assert len(q["questions"]) == 12 and {s["id"] for s in q["skills"]} == set(skills.S)
    text = str(q)
    assert "right" not in text and "answer" not in text
    for item in q["questions"]:
        assert len(item["options"]) == 4 and item["skill"] in skills.SKILLS


def test_every_skill_has_two_questions_and_a_need_per_faculty():
    for k in skills.S:
        assert sum(1 for q in skills.QUESTIONS if q[1] == k) == 2
    for needs in skills.FACULTY_NEEDS.values():
        assert set(needs) == set(skills.S) and all(0 < n <= 100 for n in needs.values())


@pytest.mark.parametrize("raw, msg", [
    ({"picks": {"l1": "c"}}, "อย่างน้อย 6"),
    ({"picks": {**ALL_RIGHT, "l1": "<script>"}}, "ไม่มีตัวเลือก"),
    ({"picks": {**ALL_RIGHT, "zz": "a"}}, "ไม่มีข้อ"),
    ({"picks": ALL_RIGHT, "self_rating": {"logic": 9}}, "1-5"),
    ({"picks": ALL_RIGHT, "self_rating": {"magic": 3}}, "ไม่มีทักษะ"),
    ("nope", "รูปแบบ"),
])
def test_bad_answers_are_rejected_with_a_safe_message(raw, msg):
    with pytest.raises(AnswerError, match=msg):
        skills.parse_answers(raw)


def test_scores_blend_test_and_self_rating():
    per = skills.skill_scores(skills.parse_answers({"picks": ALL_RIGHT}))
    assert all(v["score"] == 100 and v["self"] is None for v in per.values())
    per = skills.skill_scores(skills.parse_answers({"picks": ALL_WRONG, "self_rating": {"logic": 5}}))
    assert per["logic"]["score"] == 30 and per["numeracy"]["score"] == 0


def test_demo_seed_faculty_slugs_use_the_same_needs():
    seeded = ProgramInfo(9, "x", "x", "x", "it", [])
    assert skills.program_needs(seeded) == skills.FACULTY_NEEDS["informatics"]


def test_program_name_raises_its_need():
    base = skills.FACULTY_NEEDS["liberal-arts"]["english"]
    assert skills.program_needs(PROGRAMS[2])["english"] == min(95, base + 15)


def test_readiness_and_gaps():
    needs = {"logic": 80, "numeracy": 40, "english": 0, "digital": 0, "visual": 0, "communication": 0}
    assert skills.readiness({k: 100 for k in skills.S}, needs) == 100
    scores = {"logic": 40, "numeracy": 40, "english": 0, "digital": 0, "visual": 0, "communication": 0}
    assert skills.readiness(scores, needs) == round(100 * (40 + 40) / 120)
    assert [g["skill"] for g in skills.gaps(scores, needs)] == ["logic"]


def test_evaluate_ranks_open_programs_and_checks_a_target():
    coder = {**ALL_WRONG, "l1": "c", "l2": "a", "d1": "c", "d2": "d", "e1": "b"}
    r = skills.evaluate({"picks": coder}, PROGRAMS, target_slug="english-comm")
    assert r["top"][0]["slug"] == "computer-science"
    assert "closed" not in [f["slug"] for f in r["top"]]
    assert r["target"]["slug"] == "english-comm" and r["target"]["gaps"][0]["skill"] in ("english", "communication")
    assert r["correct"] == 5 and r["total"] == 12
    with pytest.raises(AnswerError):
        skills.evaluate({"picks": coder}, PROGRAMS, target_slug="nope")
