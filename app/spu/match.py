"""Find-my-faculty quiz: one short quiz that asks what a student likes and checks what they can already do.

It joins the two older checks into one page for students:
- 5 "vibe" questions from the major-fit quiz (assessment.py): one tap each, no right answer.
- 6 mini challenges from the skill check (skills.py), one per skill: each has a right answer.
Each open program gets a "like" score (how close its interest profile is to the student's) and a "ready" score
(how much of the program's skill needs the student covers). The match is 60% like + 40% ready, so what a student
enjoys leads and current skill adjusts it. Pure functions, no database, nothing stored. Answer keys stay here.
"""
from __future__ import annotations

import re

from . import assessment as quiz
from . import skills as skillcheck
from .assessment import AnswerError, ProgramInfo

VIBE_IDS = ("weekend", "friends", "future", "feed", "strength")
CHALLENGE_IDS = ("l1", "n1", "e2", "d1", "v1", "c1")  # one per skill, the quickest to answer
LIKE_WEIGHT = 0.6
RIGHT, WRONG, SKIPPED = 85, 35, 50  # skill score from one challenge

_VIBES = {q[0]: q for q in quiz.QUESTIONS if q[0] in VIBE_IDS}
_CHALLENGES = {q[0]: q for q in skillcheck.QUESTIONS if q[0] in CHALLENGE_IDS}

# the student's "type", from the strongest broad domain of their interests
TYPES = {
    "tech": ("สายเทค", "ชอบลองของใหม่ แก้ปัญหาด้วยคอมและเทคโนโลยี"),
    "engineering": ("สายช่างสร้างสรรค์", "ชอบลงมือสร้างของที่จับต้องได้ และคิดเป็นระบบ"),
    "business": ("สายธุรกิจ", "มองเห็นโอกาส ชอบวางแผน และเรื่องเงินกับตัวเลข"),
    "creative": ("สายครีเอทีฟ", "ไอเดียเยอะ ชอบทำสิ่งที่คนเห็นแล้วว้าว"),
    "communication": ("สายพูดเก่ง", "สื่อสารเก่ง เข้าใจคน และชอบเล่าเรื่อง"),
    "service": ("สายบินเที่ยว", "ชอบเจอคนใหม่ ๆ ดูแลคนอื่น และอยากไปทั่วโลก"),
}


def questions() -> dict:
    """The quiz in order without answer keys: vibe questions first, then the challenges."""
    vibe = [{"id": qid, "part": "vibe", "question": text, "options": [{"id": o, "label": label} for o, label, _ in opts]}
            for qid, text, opts in (_VIBES[i] for i in VIBE_IDS)]
    challenge = [{"id": qid, "part": "skill", "skill": skill, "skill_label": skillcheck.SKILLS[skill][0],
                  "question": text, "options": [{"id": o, "label": label} for o, label in opts]}
                 for qid, skill, text, opts, _ in (_CHALLENGES[i] for i in CHALLENGE_IDS)]
    return {"questions": vibe + challenge, "parts": {"vibe": "ชอบแบบไหน", "skill": "ลองโจทย์สั้น ๆ"}}


def _pick(raw: dict, valid: dict[str, set[str]]) -> dict[str, str]:
    out = {}
    for qid, oid in raw.items():
        qid, oid = str(qid).strip(), str(oid or "").strip()
        if qid not in valid:
            raise AnswerError(f"ไม่มีข้อ \"{qid[:20]}\"")
        if not oid:
            continue
        if oid not in valid[qid]:
            raise AnswerError(f"{qid}: ไม่มีตัวเลือก \"{oid[:20]}\"")
        out[qid] = oid
    return out


def skill_scores(picks: dict[str, str]) -> dict[str, int]:
    out = {}
    for qid, skill, _, _, right in (_CHALLENGES[i] for i in CHALLENGE_IDS):
        out[skill] = SKIPPED if qid not in picks else RIGHT if picks[qid] == right else WRONG
    return out


def evaluate(raw: dict, programs: list[ProgramInfo], target_slug: str | None = None, limit: int = 3) -> dict:
    if not isinstance(raw, dict) or not isinstance(raw.get("picks") or {}, dict):
        raise AnswerError("รูปแบบคำตอบไม่ถูกต้อง")
    if raw.get("code") is not None:  # a one-line answer such as "1B 2A 3C" (chat, or a /quiz?code= link)
        if not isinstance(raw["code"], str):
            raise AnswerError("รูปแบบคำตอบไม่ถูกต้อง")
        raw = {**raw, "picks": {**parse_code(raw["code"]), **(raw.get("picks") or {})}}
    valid = {qid: {o for o, _, _ in opts} for qid, _, opts in _VIBES.values()}
    valid |= {qid: {o for o, _ in opts} for qid, _, _, opts, _ in _CHALLENGES.values()}
    picks = _pick(raw.get("picks") or {}, valid)
    vibe = {k: v for k, v in picks.items() if k in _VIBES}
    if len(vibe) < 3:
        raise AnswerError("ตอบส่วน \"ชอบแบบไหน\" อย่างน้อย 3 ข้อ เพื่อให้แนะนำได้")

    vec = quiz.interest_vector(quiz.Answers(vibe))
    domains = quiz.domain_scores(vec)
    scores = skill_scores(picks)

    def fit(p: ProgramInfo) -> dict:
        prof = quiz.program_profile(p)
        like = round(100 * min(1.0, max(0.0, quiz._cos(vec, prof)) ** 0.6))
        needs = skillcheck.program_needs(p)
        ready = skillcheck.readiness(scores, needs)
        shared = sorted((i for i in quiz.I if vec[i] > 0 and prof[i] > 0), key=lambda i: -vec[i] * prof[i])[:2]
        return {"program_id": p.id, "slug": p.slug, "name_th": p.name_th, "faculty": p.faculty,
                "match": round(LIKE_WEIGHT * like + (1 - LIKE_WEIGHT) * ready), "like": like, "ready": ready,
                "reasons": [quiz.INTERESTS[i][0] for i in shared],
                "gaps": skillcheck.gaps(scores, needs)[:2]}

    fits = sorted((fit(p) for p in programs if p.is_open), key=lambda f: (-f["match"], -f["like"], f["name_th"]))
    top, per_faculty = [], {}
    for f in fits:
        if per_faculty.get(f["faculty"], 0) >= 1:  # one per faculty: the student sees different faculties
            continue
        per_faculty[f["faculty"]] = 1
        top.append(f)
        if len(top) >= max(1, min(limit, 6)):
            break

    target = None
    if target_slug:
        p = next((p for p in programs if p.slug == target_slug), None)
        if p is None:
            raise AnswerError("ไม่พบหลักสูตรนี้")
        target = fit(p)

    kind = max(domains, key=lambda d: domains[d])
    right = sum(1 for qid, _, _, _, key in _CHALLENGES.values() if picks.get(qid) == key)
    return {
        "type": {"id": kind, "name": TYPES[kind][0], "about": TYPES[kind][1]},
        "likes": quiz.top_interests(vec, 3),
        "skills": [{"id": k, "label": skillcheck.SKILLS[k][0], "score": scores[k], "tip": skillcheck.SKILLS[k][1]}
                   for k in skillcheck.S],
        "correct": right, "total": len(CHALLENGE_IDS),
        "top": top, "target": target,
        "answer_code": answer_code(picks), "result_path": result_path(picks),
        "note": "เป็นแบบทดสอบเบื้องต้นไว้ดูแนวทาง ไม่ใช่ผลสอบคัดเลือก ระบบไม่เก็บคำตอบ",
    }


# --- the same 11 questions for AI chats: shown all at once, answered in one reply ("1B 2A 3C ...") --------------
LETTERS = "ABCDEF"
MAX_CODE = 200


def form_text() -> str:
    """All 11 questions as one numbered message, options lettered A, B, C ... (the same order as the website)."""
    lines = ["แบบทดสอบหาคณะที่ใช่ 11 ข้อ (ชุดเดียวกับหน้าเว็บ) ตอบทีเดียวทุกข้อ แล้วพิมพ์คำตอบในข้อความเดียว",
             "เช่น 1B 2A 3C 4D 5A 6C 7B 8A 9D 10B 11C (ข้อ 6-11 ข้ามได้ ใส่ - เช่น 9-)", ""]
    part = None
    for n, q in enumerate(questions()["questions"], 1):
        if q["part"] != part:
            part = q["part"]
            lines.append("ส่วนที่ 1: ชอบแบบไหน (ไม่มีถูกผิด)" if part == "vibe"
                         else "ส่วนที่ 2: ลองโจทย์สั้น ๆ ข้อละ 1 ทักษะ (ผิดได้ ข้ามได้)")
        tag = f"[{q['skill_label']}] " if part == "skill" else ""
        lines.append(f"{n}. {tag}{q['question']}")
        lines.extend(f"   {LETTERS[i]}) {o['label']}" for i, o in enumerate(q["options"]))
    return "\n".join(lines)


def answer_code(picks: dict[str, str]) -> str:
    """The one-line form of a set of answers ("1B 2A 3- ..."), the reverse of parse_code; "-" for a skipped one."""
    out = []
    for n, q in enumerate(questions()["questions"], 1):
        ids = [o["id"] for o in q["options"]]
        chosen = picks.get(q["id"])
        out.append(f"{n}{LETTERS[ids.index(chosen)] if chosen in ids else '-'}")
    return " ".join(out)


def result_path(picks: dict[str, str]) -> str:
    """Web address (path) that shows this result again: /quiz?code=1B2A3-... (no spaces, safe in any link)."""
    return "/quiz?code=" + answer_code(picks).replace(" ", "")


def parse_code(code: str) -> dict[str, str]:
    """Turn a one-line answer like "1B 2A 3-C" or "BACDA CB-DBC" into {question id: option id}.

    Numbered pairs win; otherwise the letters are read in order. "-" or "?" skips a question.
    """
    qs = questions()["questions"]
    text = (code or "")[:MAX_CODE].upper().replace("ข้อ", " ")
    # any letter after a number counts, so "5G" is refused instead of silently dropped
    pairs = re.findall(r"(\d{1,2})\s*[-.:)=]?\s*([A-Z?\-])(?![A-Z])", text)
    if pairs:
        chosen = {int(n): letter for n, letter in pairs}
    else:
        letters = re.findall(r"[A-F?\-]", re.sub(r"[^A-F?\-]", "", text))
        chosen = {i: letter for i, letter in enumerate(letters, 1)}
    picks = {}
    for n, letter in chosen.items():
        if not 1 <= n <= len(qs):
            raise AnswerError(f"ไม่มีข้อ {n} (มี {len(qs)} ข้อ)")
        if letter in "?-":
            continue
        opts = qs[n - 1]["options"]
        i = LETTERS.find(letter)
        if not 0 <= i < len(opts):
            raise AnswerError(f"ข้อ {n} ไม่มีตัวเลือก {letter}")
        picks[qs[n - 1]["id"]] = opts[i]["id"]
    return picks
