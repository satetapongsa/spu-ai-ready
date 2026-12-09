"""Skill check ("am I ready for this program"): short questions with right answers, a score per skill, and how
well those skills fit what each faculty and program needs.

The major-fit quiz (assessment.py) asks what a student likes; this asks what a student can already do.
Pure functions, no database. Answer keys stay on the server: questions() never sends them out.
Six skills, two questions each, plus an optional self-rating (1-5) per skill. Each program needs a level (0-100) per
skill, taken from its faculty and nudged by words in its name. Readiness is how much of that need the scores cover.
This is a first concept: the levels are reasoned estimates, not a validated test.
"""
from __future__ import annotations

from dataclasses import dataclass

from .assessment import AnswerError, ProgramInfo

SKILLS: dict[str, tuple[str, str]] = {
    # id: (label, tip when it is below what a program needs)
    "logic": ("การคิดเชิงตรรกะ", "ฝึกโจทย์อนุกรม ตรรกะ และเกมแก้ปริศนาวันละนิด"),
    "numeracy": ("การคำนวณ", "ทบทวนเปอร์เซ็นต์ อัตราส่วน และโจทย์ปัญหาคณิตศาสตร์ ม.ปลาย"),
    "english": ("ภาษาอังกฤษ", "ฟังพอดแคสต์หรือดูคลิปภาษาอังกฤษพร้อมซับอังกฤษ และฝึกไวยากรณ์พื้นฐาน"),
    "digital": ("ทักษะดิจิทัล", "ลองคอร์สเขียนโปรแกรมพื้นฐานฟรี เช่น Python หรือ Scratch และเรียนรู้ความปลอดภัยออนไลน์"),
    "visual": ("มิติสัมพันธ์และการออกแบบ", "ฝึกสเก็ตช์ภาพ ลองโปรแกรมออกแบบหรือ 3D ฟรี และดูผลงานออกแบบบ่อย ๆ"),
    "communication": ("การสื่อสารและบริการ", "ฝึกพูดนำเสนอสั้น ๆ ทำกิจกรรมกลุ่ม หรืองานพาร์ตไทม์ที่ต้องเจอลูกค้า"),
}
S = tuple(SKILLS)

# (id, skill, question, [(option id, label)], right option id)
QUESTIONS: list[tuple[str, str, str, list[tuple[str, str]], str]] = [
    ("l1", "logic", "ตัวเลขถัดไปคืออะไร: 2, 6, 12, 20, 30, ?",
     [("a", "36"), ("b", "40"), ("c", "42"), ("d", "44")], "c"),
    ("l2", "logic", "ถ้าทุกคนในห้องนี้ชอบดนตรี และต้นอยู่ในห้องนี้ ข้อใดสรุปได้แน่นอน",
     [("a", "ต้นชอบดนตรี"), ("b", "ต้นเล่นดนตรีเป็น"), ("c", "ทุกคนที่ชอบดนตรีอยู่ห้องนี้"), ("d", "สรุปอะไรไม่ได้")], "a"),
    ("n1", "numeracy", "เสื้อราคา 1,200 บาท ลด 25% ต้องจ่ายเท่าไร",
     [("a", "300 บาท"), ("b", "900 บาท"), ("c", "950 บาท"), ("d", "1,175 บาท")], "b"),
    ("n2", "numeracy", "ซื้อของมา 500 บาท อยากได้กำไร 20% ต้องขายราคาเท่าไร",
     [("a", "520 บาท"), ("b", "580 บาท"), ("c", "600 บาท"), ("d", "700 บาท")], "c"),
    ("e1", "english", "She ___ to school every day.",
     [("a", "go"), ("b", "goes"), ("c", "going"), ("d", "gone")], "b"),
    ("e2", "english", "\"Boarding pass\" ใช้ที่ไหน",
     [("a", "โรงพยาบาล"), ("b", "ธนาคาร"), ("c", "สนามบิน"), ("d", "ห้องสมุด")], "c"),
    ("d1", "digital", "ถ้า x = 3 แล้วสั่ง x = x + 2 ซ้ำ 2 ครั้ง x มีค่าเท่าไร",
     [("a", "5"), ("b", "6"), ("c", "7"), ("d", "8")], "c"),
    ("d2", "digital", "รหัสผ่านข้อใดปลอดภัยที่สุด",
     [("a", "12345678"), ("b", "ชื่อเล่น + วันเกิด"), ("c", "password"), ("d", "Tg7#pq!2Lm")], "d"),
    ("v1", "visual", "ลูกเต๋าด้านตรงข้ามรวมกันได้ 7 ถ้าด้านบนคือ 2 ด้านล่างคือเลขอะไร",
     [("a", "3"), ("b", "4"), ("c", "5"), ("d", "6")], "c"),
    ("v2", "visual", "หมุนตัวอักษร N ไป 90 องศา จะดูคล้ายตัวอักษรใด",
     [("a", "Z"), ("b", "M"), ("c", "U"), ("d", "W")], "a"),
    ("c1", "communication", "ลูกค้าโกรธเพราะได้ของผิด สิ่งแรกที่ควรทำคืออะไร",
     [("a", "อธิบายว่าไม่ใช่ความผิดของเรา"), ("b", "ฟัง ขอโทษ แล้วเสนอทางแก้"),
      ("c", "ให้ไปติดต่อแผนกอื่น"), ("d", "เงียบไว้ก่อน รอให้ใจเย็น")], "b"),
    ("c2", "communication", "นำเสนองาน 3 นาที ควรเริ่มอย่างไร",
     [("a", "บอกประเด็นหลักที่จะเล่าให้ชัด"), ("b", "อ่านทุกตัวอักษรบนสไลด์"),
      ("c", "ขอโทษที่เตรียมมาไม่ดี"), ("d", "เริ่มจากตัวเลขรายละเอียดทั้งหมด")], "a"),
]
_KEY = {qid: (skill, {o for o, _ in opts}, right) for qid, skill, _, opts, right in QUESTIONS}
SELF_WEIGHT = 0.3  # how much a self-rating moves a skill score when given


def questions() -> dict:
    """The test without the answer key, in order, plus the self-rating scale."""
    return {
        "skills": [{"id": k, "label": v[0]} for k, v in SKILLS.items()],
        "questions": [{"id": qid, "skill": skill, "question": text,
                       "options": [{"id": o, "label": label} for o, label in opts]}
                      for qid, skill, text, opts, _ in QUESTIONS],
        "self_rating": {"min": 1, "max": 5, "optional": True,
                        "question": "ให้คะแนนตัวเองในแต่ละทักษะ 1-5 (ข้ามได้)"},
    }


@dataclass
class SkillAnswers:
    picks: dict[str, str]
    self_rating: dict[str, int]


def parse_answers(raw: dict) -> SkillAnswers:
    """Validate answers from the web or an AI tool call; the messages are safe to show."""
    if not isinstance(raw, dict):
        raise AnswerError("รูปแบบคำตอบไม่ถูกต้อง")
    picks_raw = raw.get("picks") or {}
    if not isinstance(picks_raw, dict):
        raise AnswerError("picks ต้องเป็น {ข้อ: ตัวเลือก}")
    picks = {}
    for qid, oid in picks_raw.items():
        qid, oid = str(qid).strip(), str(oid or "").strip()
        if qid not in _KEY:
            raise AnswerError(f"ไม่มีข้อ \"{qid[:20]}\"")
        if not oid:
            continue
        if oid not in _KEY[qid][1]:
            raise AnswerError(f"{qid}: ไม่มีตัวเลือก \"{oid[:20]}\" (เลือกได้: {', '.join(sorted(_KEY[qid][1]))})")
        picks[qid] = oid
    if len(picks) < len(QUESTIONS) // 2:
        raise AnswerError(f"ตอบอย่างน้อย {len(QUESTIONS) // 2} ข้อ เพื่อให้ประเมินได้")
    rating_raw = raw.get("self_rating") or {}
    if not isinstance(rating_raw, dict):
        raise AnswerError("self_rating ต้องเป็น {ทักษะ: 1-5}")
    rating = {}
    for k, v in rating_raw.items():
        if k not in SKILLS:
            raise AnswerError(f"self_rating: ไม่มีทักษะ \"{str(k)[:20]}\"")
        if v in (None, ""):
            continue
        try:
            n = int(v)
        except (TypeError, ValueError):
            raise AnswerError(f"{SKILLS[k][0]}: ให้คะแนน 1-5")
        if not 1 <= n <= 5:
            raise AnswerError(f"{SKILLS[k][0]}: ให้คะแนน 1-5")
        rating[k] = n
    return SkillAnswers(picks, rating)


def skill_scores(a: SkillAnswers) -> dict[str, dict]:
    """Per skill: test % (right / asked), self-rating % if given, and the blended 0-100 score."""
    asked = {k: 0 for k in S}
    right = {k: 0 for k in S}
    for qid, (skill, _, key) in _KEY.items():
        asked[skill] += 1
        right[skill] += a.picks.get(qid) == key
    out = {}
    for k in S:
        test = round(100 * right[k] / asked[k])
        self_pct = round(100 * (a.self_rating[k] - 1) / 4) if k in a.self_rating else None
        score = test if self_pct is None else round((1 - SELF_WEIGHT) * test + SELF_WEIGHT * self_pct)
        out[k] = {"label": SKILLS[k][0], "test": test, "self": self_pct, "score": score,
                  "right": right[k], "asked": asked[k]}
    return out


# --- what each faculty needs (0-100 per skill; concept-level estimates) ------------------------
FACULTY_NEEDS: dict[str, dict[str, int]] = {
    #               logic numeracy english digital visual communication
    "informatics": dict(zip(S, (75, 60, 50, 80, 35, 40))),
    "engineer": dict(zip(S, (75, 80, 45, 55, 60, 35))),
    "digitalmedia": dict(zip(S, (50, 35, 45, 65, 80, 50))),
    "arch": dict(zip(S, (55, 55, 40, 45, 85, 45))),
    "gda": dict(zip(S, (45, 35, 65, 55, 80, 55))),
    "commarts": dict(zip(S, (45, 30, 55, 55, 55, 80))),
    "business": dict(zip(S, (55, 60, 55, 50, 35, 65))),
    "account": dict(zip(S, (65, 85, 45, 50, 25, 40))),
    "entrepreneur": dict(zip(S, (55, 60, 50, 50, 40, 70))),
    "cath": dict(zip(S, (40, 40, 75, 40, 35, 85))),
    "avi": dict(zip(S, (40, 40, 75, 40, 35, 85))),
    "logistics": dict(zip(S, (60, 65, 60, 55, 35, 55))),
    "liberal-arts": dict(zip(S, (45, 30, 85, 40, 35, 70))),
    "law": dict(zip(S, (80, 35, 50, 40, 25, 75))),
    "graduate": dict(zip(S, (55, 50, 80, 50, 40, 60))),
}
# short faculty slugs of the offline demo seed (seed_data.py) -> the slugs synced from spu.ac.th
FACULTY_ALIASES = {"it": "informatics", "eng": "engineer", "bus": "business", "acc": "account", "comm": "commarts",
                   "dm": "digitalmedia"}
DEFAULT_NEEDS = dict(zip(S, (55, 50, 55, 50, 45, 55)))
# words in a program name that raise one need (Thai and English names)
NAME_NEEDS: list[tuple[tuple[str, ...], str, int]] = [
    (("อังกฤษ", "english", "นานาชาติ", "international", "จีน", "ญี่ปุ่น", "chinese"), "english", 15),
    (("คอมพิวเตอร์", "ข้อมูล", "data", "ai", "ปัญญาประดิษฐ์", "ซอฟต์แวร์", "ไซเบอร์", "เกม", "game"), "digital", 10),
    (("ออกแบบ", "design", "แอนิเมชัน", "animation", "สถาปัตย", "ภายใน", "แฟชั่น"), "visual", 10),
    (("บัญชี", "การเงิน", "finance", "เศรษฐ"), "numeracy", 10),
    (("การบิน", "aviation", "โรงแรม", "ท่องเที่ยว", "hospitality", "นิเทศ", "การตลาด", "marketing"), "communication", 10),
    (("วิศวกรรม", "engineering", "ไฟฟ้า", "เครื่องกล", "โยธา", "หุ่นยนต์"), "numeracy", 10),
]


def program_needs(p: ProgramInfo) -> dict[str, int]:
    needs = dict(FACULTY_NEEDS.get(FACULTY_ALIASES.get(p.faculty_slug, p.faculty_slug), DEFAULT_NEEDS))
    name = f"{p.name_th} {p.slug}".lower()
    for words, skill, plus in NAME_NEEDS:
        if any(w in name for w in words):
            needs[skill] = min(95, needs[skill] + plus)
    return needs


def readiness(scores: dict[str, int], needs: dict[str, int]) -> int:
    """0-100: how much of each need the scores cover, weighted by how much the program needs that skill."""
    total = sum(needs.values())
    covered = sum(n * min(1.0, scores[k] / n) for k, n in needs.items() if n > 0)
    return round(100 * covered / total) if total else 0


def gaps(scores: dict[str, int], needs: dict[str, int], margin: int = 10) -> list[dict]:
    """Skills more than `margin` points below what the program needs, biggest gap first, with a tip."""
    out = [{"skill": k, "label": SKILLS[k][0], "score": scores[k], "need": n, "gap": n - scores[k], "tip": SKILLS[k][1]}
           for k, n in needs.items() if n - scores[k] > margin]
    return sorted(out, key=lambda g: -g["gap"])


@dataclass
class Fit:
    program_id: int
    slug: str
    name_th: str
    faculty: str
    readiness: int
    needs: dict[str, int]
    gaps: list[dict]

    def as_dict(self) -> dict:
        return {"program_id": self.program_id, "slug": self.slug, "name_th": self.name_th, "faculty": self.faculty,
                "readiness": self.readiness, "needs": self.needs, "gaps": self.gaps}


def fit_program(scores: dict[str, int], p: ProgramInfo) -> Fit:
    needs = program_needs(p)
    return Fit(p.id, p.slug, p.name_th, p.faculty, readiness(scores, needs), needs, gaps(scores, needs))


def rank(scores: dict[str, int], programs: list[ProgramInfo], limit: int = 5) -> list[Fit]:
    """Open programs the student is most ready for; at most 2 per faculty so the list is varied."""
    fits = sorted((fit_program(scores, p) for p in programs if p.is_open),
                  key=lambda f: (-f.readiness, sum(g["gap"] for g in f.gaps), f.name_th))
    picked, per_faculty = [], {}
    for f in fits:
        if per_faculty.get(f.faculty, 0) >= 2:
            continue
        per_faculty[f.faculty] = per_faculty.get(f.faculty, 0) + 1
        picked.append(f)
        if len(picked) >= max(1, min(limit, 8)):
            break
    return picked


def evaluate(raw: dict, programs: list[ProgramInfo], target_slug: str | None = None, limit: int = 5) -> dict:
    """The whole result: skill scores, strengths, best-fitting programs and, if asked, one target program."""
    a = parse_answers(raw)
    per = skill_scores(a)
    scores = {k: v["score"] for k, v in per.items()}
    target = None
    if target_slug:
        p = next((p for p in programs if p.slug == target_slug), None)
        if p is None:
            raise AnswerError("ไม่พบหลักสูตรนี้")
        target = fit_program(scores, p).as_dict()
    strong = [SKILLS[k][0] for k in sorted(S, key=lambda k: -scores[k])[:2] if scores[k] >= 50]
    return {
        "skills": [{"id": k, **per[k]} for k in S],
        "strengths": strong,
        "correct": sum(v["right"] for v in per.values()),
        "total": len(QUESTIONS),
        "top": [f.as_dict() for f in rank(scores, programs, limit)],
        "target": target,
        "note": "เป็นแบบประเมินเบื้องต้น ใช้ดูแนวทาง ไม่ใช่ผลสอบคัดเลือก",
    }
