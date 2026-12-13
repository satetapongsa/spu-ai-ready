"""Major-fit quiz ("which program suits me"): short questions, interest profile and program ranking.

Pure functions, no database: the API (web/gateway.py, web/api_v1.py) loads programs and stores the result.
A student answers 7 quick everyday questions (one tap each), and may add grades or a transcript to sharpen it.
Each option adds weight to fine-grained interests (coding, drawing, language, aviation ...). Each program gets an
interest profile from its skills and name, so programs in the same faculty are told apart. Programs are ranked by
how closely the two profiles point the same way (cosine similarity); the six broad domains are only for the radar.
The same questions are used by the web quiz and by the MCP tools, so a chat and the website agree.
"""
from __future__ import annotations

import io
import math
import re
from dataclasses import dataclass, field

# --- interests (fine) and domains (radar) --------------------------------------------------
INTERESTS: dict[str, tuple[str, tuple[str, ...]]] = {
    # id: (label, words that mark a program as teaching it)
    "coding": ("เขียนโปรแกรมและคอมพิวเตอร์", ("เขียนโปรแกรม", "programming", "coding", "คอมพิวเตอร์", "เครือข่าย",
                                              "cloud", "เว็บ", "ไซเบอร์", "security", "iot", "ai", "ปัญญาประดิษฐ์")),
    "game": ("เกมและสื่ออินเทอร์แอคทีฟ", ("เกม", "game", "อินเทอร์แอคทีฟ")),
    "drawing": ("วาดรูปและออกแบบกราฟิก", ("วาดรูป", "drawing", "graphic", "กราฟิก", "ภาพประกอบ", "ศิลปะ", "อาร์ต")),
    "space": ("ออกแบบพื้นที่และงาน 3D", ("3d", "สถาปัตยกรรม", "ตกแต่ง", "ภายใน", "แอนิเมชัน", "ก่อสร้าง")),
    "video": ("ถ่ายภาพ ตัดต่อ ทำคอนเทนต์", ("ภาพยนตร์", "ถ่ายภาพ", "ตัดต่อ", "วิดีโอ", "คอนเทนต์", "โซเชียลมีเดีย", "สื่อ")),
    "stage": ("การแสดงและงานอีเวนต์", ("การแสดง", "ร้องเพลง", "บันเทิง", "อีเวนต์")),
    "machine": ("เครื่องยนต์ ไฟฟ้า หุ่นยนต์", ("เครื่องยนต์", "เครื่องกล", "ช่าง", "ไฟฟ้า", "อิเล็กทรอนิกส์", "หุ่นยนต์",
                                             "robot", "รถไฟ", "ราง", "โรงงาน", "การผลิต", "โยธา", "วิศวกรรม")),
    "math": ("คณิตศาสตร์และการแก้โจทย์", ("คณิตศาสตร์", "math", "ฟิสิกส์", "ตัวเลข", "แก้ปัญหา")),
    "data": ("วิเคราะห์ข้อมูลและวางแผน", ("วิเคราะห์", "ข้อมูล", "การวางแผน")),
    "money": ("บัญชี การเงิน การลงทุน", ("บัญชี", "การเงิน", "ลงทุน", "ละเอียด")),
    "selling": ("การตลาดและการขาย", ("การตลาด", "marketing", "ขายของ", "แฟชั่น", "แบรนด์", "brand")),
    "owner": ("ทำธุรกิจของตัวเอง", ("ผู้ประกอบการ", "เจ้าของธุรกิจ", "นวัตกรรม", "entrepreneur")),
    "lead": ("บริหารและนำทีม", ("จัดการ", "ผู้นำ", "บริหาร", "management")),
    "talk": ("พูด สื่อสาร นำเสนอ", ("พูด", "การสื่อสาร", "สื่อสาร", "การโต้แย้ง", "นิเทศ")),
    "language": ("ภาษาต่างประเทศ", ("ภาษาอังกฤษ", "ภาษาจีน", "ภาษาญี่ปุ่น", "ภาษา", "จีน", "ญี่ปุ่น", "นานาชาติ",
                                  "international", "ต่างประเทศ")),
    "service": ("งานบริการ โรงแรม ท่องเที่ยว", ("บริการ", "โรงแรม", "ท่องเที่ยว", "เรือสำราญ", "ประสบการณ์")),
    "aviation": ("การบินและสนามบิน", ("การบิน", "aviation", "เครื่องบิน", "airline")),
    "trade": ("โลจิสติกส์และการค้าระหว่างประเทศ", ("โลจิสติกส์", "การค้า", "นำเข้า", "ส่งออก", "โซ่อุปทาน")),
    "law": ("กฎหมายและความยุติธรรม", ("กฎหมาย", "law", "นิติ")),
}
I = tuple(INTERESTS)

DOMAINS: dict[str, str] = {
    "tech": "เทคโนโลยีและคอมพิวเตอร์",
    "engineering": "วิศวกรรมและวิทยาศาสตร์",
    "business": "ธุรกิจและการจัดการ",
    "creative": "ศิลปะ การออกแบบ และสื่อ",
    "communication": "ภาษา การสื่อสาร และสังคม",
    "service": "การบริการ การบิน และท่องเที่ยว",
}
D = tuple(DOMAINS)
SHORT = {"tech": "เทคโนโลยี", "engineering": "วิศวกรรม", "business": "ธุรกิจ", "creative": "ศิลปะ/ออกแบบ",
         "communication": "ภาษา/สื่อสาร", "service": "บริการ/การบิน"}  # chart labels
INTEREST_DOMAIN: dict[str, dict[str, float]] = {
    "coding": {"tech": 1}, "game": {"tech": 0.6, "creative": 0.6}, "drawing": {"creative": 1},
    "space": {"creative": 0.8, "engineering": 0.4}, "video": {"creative": 0.8, "communication": 0.4},
    "stage": {"creative": 0.5, "communication": 0.7}, "machine": {"engineering": 1}, "math": {"engineering": 0.7, "tech": 0.3},
    "data": {"tech": 0.4, "business": 0.6}, "money": {"business": 1}, "selling": {"business": 0.8, "communication": 0.3},
    "owner": {"business": 1}, "lead": {"business": 0.8, "communication": 0.3}, "talk": {"communication": 1},
    "language": {"communication": 0.8, "service": 0.4}, "service": {"service": 1}, "aviation": {"service": 1},
    "trade": {"business": 0.6, "service": 0.5}, "law": {"communication": 1},
}

# --- questions: one tap each, everyday language -----------------------------------------
LEVELS = {"m6": "ม.6", "pvc": "ปวช.", "pvs": "ปวส.", "other": "อื่น ๆ / จบแล้ว"}

QUESTIONS: list[tuple[str, str, list[tuple[str, str, dict[str, float]]]]] = [
    ("weekend", "วันหยุดว่าง ๆ ชอบทำอะไรที่สุด", [
        ("game", "เล่นเกม หรือลองทำเกมเอง", {"game": 1.3, "coding": 0.4}),
        ("draw", "วาดรูป แต่งรูป ทำงานอาร์ต", {"drawing": 1, "space": 0.3}),
        ("clip", "ถ่ายคลิป ตัดต่อ ลงโซเชียล", {"video": 1, "selling": 0.3}),
        ("trip", "ออกไปเที่ยว เจอคนใหม่ ๆ", {"service": 1, "language": 0.4, "aviation": 0.3}),
        ("sell", "ขายของออนไลน์ หารายได้เสริม", {"selling": 1, "owner": 0.6}),
        ("fix", "ซ่อม ประกอบ หรือแต่งรถ", {"machine": 1}),
    ]),
    ("friends", "เพื่อนชอบมาขอให้ช่วยเรื่องอะไร", [
        ("tech", "แก้ปัญหาคอม มือถือ แอป", {"coding": 1}),
        ("tutor", "ติวเลข สอนการบ้าน", {"math": 1, "money": 0.4, "data": 0.3}),
        ("design", "ทำโปสเตอร์ สไลด์ให้สวย", {"drawing": 1, "video": 0.3}),
        ("speak", "พูดหน้าห้อง เป็นตัวแทน", {"talk": 1, "stage": 0.5}),
        ("plan", "วางแผนทริป จัดงานต่าง ๆ", {"lead": 0.7, "trade": 0.4, "stage": 0.4, "service": 0.3}),
        ("translate", "แปลภาษา คุยกับชาวต่างชาติ", {"language": 1, "service": 0.3}),
    ]),
    ("subject", "วิชาไหนเรียนแล้วไม่เบื่อเลย", [
        ("math", "คณิตศาสตร์", {"math": 1, "money": 0.3, "data": 0.3}),
        ("science", "วิทย์ / ฟิสิกส์", {"machine": 0.8, "math": 0.5}),
        ("computer", "คอมพิวเตอร์", {"coding": 1}),
        ("language", "อังกฤษ หรือภาษาอื่น", {"language": 1}),
        ("art", "ศิลปะ / ดนตรี", {"drawing": 0.8, "stage": 0.5}),
        ("social", "สังคม / ภาษาไทย", {"talk": 0.7, "law": 0.6}),
    ]),
    ("team", "ทำงานกลุ่ม อยากรับหน้าที่ไหน", [
        ("leader", "หัวหน้าทีม คุมให้งานเสร็จ", {"lead": 1, "owner": 0.3}),
        ("idea", "คิดไอเดีย ออกแบบหน้าตา", {"drawing": 0.6, "space": 0.6, "game": 0.3}),
        ("builder", "ลงมือทำส่วนเทคนิค", {"coding": 0.7, "machine": 0.7}),
        ("presenter", "คนนำเสนอหน้าห้อง", {"talk": 1, "stage": 0.4}),
        ("budget", "ดูงบ ตัวเลข ความเรียบร้อย", {"money": 1, "data": 0.5}),
        ("contact", "ติดต่อประสานคนอื่น", {"service": 0.6, "trade": 0.5, "talk": 0.4}),
    ]),
    ("future", "อยากให้งานในอนาคตเป็นแบบไหน", [
        ("create", "สร้างแอป เว็บ หรือ AI", {"coding": 1, "data": 0.3}),
        ("fly", "ได้เดินทาง ทำงานบนเครื่องบินหรือต่างประเทศ", {"aviation": 1.5, "service": 0.4, "language": 0.5}),
        ("boss", "มีธุรกิจของตัวเอง", {"owner": 1, "selling": 0.5, "lead": 0.4}),
        ("showbiz", "อยู่ในกองถ่าย เวที วงการบันเทิง", {"video": 0.7, "stage": 0.8}),
        ("build", "สร้างของที่จับต้องได้ ตึก เครื่องจักร", {"machine": 0.8, "space": 0.6}),
        ("justice", "ช่วยแก้ปัญหาให้คน ด้านกฎหมาย", {"law": 1, "talk": 0.4}),
    ]),
    ("feed", "เลื่อนฟีดแล้วหยุดดูคลิปแนวไหน", [
        ("gadget", "รีวิวไอที เทคโนโลยี AI", {"coding": 0.8, "game": 0.3}),
        ("anime", "การ์ตูน อนิเมะ งานอาร์ต", {"drawing": 0.7, "game": 0.5, "space": 0.3}),
        ("travel", "เที่ยว กิน ที่พักสวย ๆ", {"service": 0.8, "aviation": 0.3}),
        ("money", "หาเงิน ลงทุน เรื่องธุรกิจ", {"money": 1, "owner": 0.4, "selling": 0.3}),
        ("diy", "DIY เครื่องยนต์ งานช่าง", {"machine": 1}),
        ("crime", "คดีดัง สารคดี ข่าว", {"law": 0.8, "data": 0.3}),
    ]),
    ("strength", "ข้อไหนเป็นตัวเรามากที่สุด", [
        ("logic", "คิดเป็นขั้นตอน ชอบแก้โจทย์", {"math": 0.7, "coding": 0.5, "data": 0.5}),
        ("imagine", "จินตนาการเยอะ ไอเดียแปลกใหม่", {"drawing": 0.5, "space": 0.5, "game": 0.4, "video": 0.3}),
        ("social", "คุยเก่ง ไม่กลัวคนแปลกหน้า", {"talk": 0.6, "service": 0.5, "selling": 0.5}),
        ("careful", "ละเอียด รอบคอบ เป๊ะ", {"money": 1, "trade": 0.3, "law": 0.3}),
        ("lingo", "หัวไวเรื่องภาษา", {"language": 1}),
        ("hands", "ถนัดใช้มือ ประดิษฐ์ของ", {"machine": 0.8, "space": 0.3}),
    ]),
]
QUESTION_IDS = tuple(q[0] for q in QUESTIONS)

SUBJECTS: dict[str, tuple[str, dict[str, float]]] = {  # optional grades sharpen the profile
    "math": ("คณิตศาสตร์", {"math": 1, "money": 0.4, "data": 0.4}),
    "science": ("วิทยาศาสตร์", {"machine": 0.8, "math": 0.4}),
    "computer": ("คอมพิวเตอร์", {"coding": 1}),
    "english": ("ภาษาอังกฤษ", {"language": 1, "aviation": 0.3, "service": 0.3}),
    "thai": ("ภาษาไทย", {"talk": 0.8, "law": 0.4}),
    "social": ("สังคมศึกษา", {"law": 0.6, "talk": 0.5}),
    "art": ("ศิลปะ / ดนตรี", {"drawing": 0.8, "stage": 0.4}),
}
GRADES = (4.0, 3.5, 3.0, 2.5, 2.0, 1.5, 1.0)


def questions() -> list[dict]:
    """The quiz in order. Every question has fixed options so a chat can show them as numbered choices."""
    out = [{"id": "level", "type": "single", "required": False, "question": "ตอนนี้เรียนอยู่ระดับไหน",
            "options": [{"id": k, "label": v} for k, v in LEVELS.items()]}]
    out += [{"id": qid, "type": "single", "required": True, "question": text,
             "options": [{"id": oid, "label": label} for oid, label, _ in opts]} for qid, text, opts in QUESTIONS]
    out.append({"id": "grades", "type": "grades", "required": False,
                "question": "ใส่เกรดเพิ่ม ให้ผลแม่นขึ้น (ข้ามได้ หรืออัปโหลดใบ ปพ.1)",
                "subjects": [{"id": k, "label": v[0]} for k, v in SUBJECTS.items()], "scale": list(GRADES)})
    return out


# --- answers ------------------------------------------------------------------------------
class AnswerError(ValueError):
    """Answers that do not fit the questions; the message is safe to show."""


@dataclass
class Answers:
    picks: dict[str, str]
    level: str | None = None
    grades: dict[str, float] = field(default_factory=dict)
    gpax: float | None = None

    def as_dict(self) -> dict:
        return {"level": self.level, "picks": self.picks, "grades": self.grades, "gpax": self.gpax}


def _grade(v, name: str) -> float:
    try:
        g = float(v)
    except (TypeError, ValueError):
        raise AnswerError(f"{name}: เกรดต้องเป็นตัวเลข 0-4")
    if not 0 <= g <= 4:
        raise AnswerError(f"{name}: เกรดต้องอยู่ระหว่าง 0-4")
    return round(g, 2)


_OPTIONS = {qid: {oid: w for oid, _, w in opts} for qid, _, opts in QUESTIONS}


def parse_answers(raw: dict) -> Answers:
    """Validate answers from the web or an AI tool call against the fixed option ids."""
    if not isinstance(raw, dict):
        raise AnswerError("รูปแบบคำตอบไม่ถูกต้อง")
    level = str(raw.get("level") or "").strip() or None
    if level is not None and level not in LEVELS:
        raise AnswerError("ระดับการศึกษาต้องเป็น: " + ", ".join(LEVELS))
    picks_raw = raw.get("picks") or {}
    if not isinstance(picks_raw, dict):
        raise AnswerError("picks ต้องเป็น {คำถาม: ตัวเลือก}")
    picks = {}
    for qid, oid in picks_raw.items():
        qid, oid = str(qid).strip(), str(oid or "").strip()
        if qid not in _OPTIONS:
            raise AnswerError(f"ไม่มีคำถาม \"{qid[:30]}\"")
        if not oid:
            continue
        if oid not in _OPTIONS[qid]:
            raise AnswerError(f"{qid}: ไม่มีตัวเลือก \"{oid[:30]}\" (เลือกได้: {', '.join(_OPTIONS[qid])})")
        picks[qid] = oid
    if len(picks) < 3:
        raise AnswerError("ตอบอย่างน้อย 3 ข้อ เพื่อให้แนะนำสาขาได้")
    grades = {}
    for k, v in (raw.get("grades") or {}).items():
        if k not in SUBJECTS:
            raise AnswerError(f"grades: ไม่มีวิชา \"{str(k)[:30]}\"")
        if v not in (None, ""):
            grades[k] = _grade(v, SUBJECTS[k][0])
    gpax = raw.get("gpax")
    gpax = _grade(gpax, "GPAX") if gpax not in (None, "") else None
    return Answers(picks, level, grades, gpax)


# --- scoring ------------------------------------------------------------------------------
def interest_vector(a: Answers) -> dict[str, float]:
    """Weight per interest. Picks add weight; a good grade adds, a weak one takes a little away."""
    v = {i: 0.0 for i in I}
    for qid, oid in a.picks.items():
        for i, w in _OPTIONS[qid][oid].items():
            v[i] += w
    for k, g in a.grades.items():
        for i, w in SUBJECTS[k][1].items():
            v[i] += 0.5 * w * (g - 2.5) / 1.5  # 4 -> +0.5w, 1 -> -0.5w
    return {i: max(0.0, x) for i, x in v.items()}


def domain_scores(vec: dict[str, float]) -> dict[str, int]:
    """0-100 per broad domain for the radar: the strongest domain is 100, the others relative to it."""
    raw = {d: 0.0 for d in D}
    for i, x in vec.items():
        for d, w in INTEREST_DOMAIN[i].items():
            raw[d] += x * w
    top = max(raw.values())
    if top <= 0:
        return {d: 50 for d in D}
    return {d: max(10, round(100 * raw[d] / top)) for d in D}


# faculty slug from spu_sync -> a light prior, so a program with few skills still has a profile
FACULTY_INTERESTS: dict[str, dict[str, float]] = {
    "informatics": {"coding": 1}, "engineer": {"machine": 1, "math": 0.5}, "digitalmedia": {"drawing": 0.6, "game": 0.4},
    "arch": {"space": 1, "drawing": 0.4}, "gda": {"language": 0.5}, "commarts": {"talk": 0.6, "video": 0.4},
    "business": {"lead": 0.5, "selling": 0.4}, "account": {"money": 1}, "entrepreneur": {"owner": 1},
    "cath": {"service": 1}, "avi": {"aviation": 1}, "logistics": {"trade": 1}, "liberal-arts": {"language": 1},
    "law": {"law": 1}, "graduate": {"language": 0.6},
}


@dataclass
class ProgramInfo:
    id: int
    slug: str
    name_th: str
    faculty: str
    faculty_slug: str
    skills: list[str]
    is_open: bool = True


def program_profile(p: ProgramInfo) -> dict[str, float]:
    """Interest weights of a program: faculty prior + each skill tag + words in its name (counted stronger)."""
    prof = {i: 0.0 for i in I}
    for i, w in FACULTY_INTERESTS.get(p.faculty_slug, {}).items():
        prof[i] += 0.6 * w
    for text, weight in [*((s.lower(), 1.0) for s in p.skills), (p.name_th.lower(), 1.5)]:
        for i, (_, words) in INTERESTS.items():
            if any(w in text for w in words):
                prof[i] += weight
    return {i: math.sqrt(x) for i, x in prof.items()}  # many tags on one interest should not drown the rest


def _cos(a: dict[str, float], b: dict[str, float]) -> float:
    dot = sum(a[i] * b[i] for i in I)
    na, nb = math.sqrt(sum(x * x for x in a.values())), math.sqrt(sum(x * x for x in b.values()))
    return dot / (na * nb) if na and nb else 0.0


@dataclass
class Match:
    program_id: int
    slug: str
    name_th: str
    faculty: str
    fit: int  # 0-100
    reasons: list[str]


def rank_programs(vec: dict[str, float], programs: list[ProgramInfo], limit: int = 6) -> list[Match]:
    """Programs whose interest profile points the same way as the student's; at most 2 per faculty."""
    out = []
    for p in programs:
        if not p.is_open:
            continue
        prof = program_profile(p)
        sim = _cos(vec, prof)
        if sim <= 0:
            continue
        shared = sorted((i for i in I if vec[i] > 0 and prof[i] > 0), key=lambda i: -vec[i] * prof[i])[:2]
        reasons = [f"คุณสนใจ{INTERESTS[i][0]} ซึ่งหลักสูตรนี้เน้น" for i in shared]
        fit = round(100 * min(1.0, sim ** 0.6))  # 0.5 -> 66, 0.7 -> 81, 0.9 -> 94
        out.append(Match(p.id, p.slug, p.name_th, p.faculty, fit, reasons or ["ใกล้เคียงกับคำตอบโดยรวม"]))
    out.sort(key=lambda m: (-m.fit, m.name_th))
    picked, per_faculty = [], {}
    for m in out:
        if per_faculty.get(m.faculty, 0) >= 2:
            continue
        per_faculty[m.faculty] = per_faculty.get(m.faculty, 0) + 1
        picked.append(m)
        if len(picked) >= max(1, min(limit, 8)):
            break
    return picked


# Everyday words students type in a chat, mapped to interests (on top of the INTERESTS word lists).
TEXT_WORDS: dict[str, dict[str, float]] = {
    "โค้ด": {"coding": 1}, "code": {"coding": 1}, "แอป": {"coding": 1}, "app": {"coding": 1}, "โปรแกรม": {"coding": 1},
    "คอม": {"coding": 1}, "แฮก": {"coding": 1}, "hack": {"coding": 1}, "software": {"coding": 1},
    "ซอฟต์แวร์": {"coding": 1}, "เว็บไซต์": {"coding": 1}, "data": {"data": 1, "coding": 0.4},
    "ออกแบบ": {"drawing": 0.7, "space": 0.4}, "design": {"drawing": 0.7, "space": 0.4}, "สถาปนิก": {"space": 1},
    "บ้าน": {"space": 0.6}, "แอนิเมชั่น": {"space": 0.6, "drawing": 0.5, "video": 0.4},
    "ยูทูบ": {"video": 1}, "youtube": {"video": 1}, "tiktok": {"video": 1}, "ถ่ายรูป": {"video": 1}, "หนัง": {"video": 0.8},
    "เต้น": {"stage": 1}, "ดนตรี": {"stage": 0.8}, "นักแสดง": {"stage": 1},
    "หุ่นยนต์": {"machine": 1}, "รถ": {"machine": 0.8}, "ซ่อม": {"machine": 0.8}, "วิศวะ": {"machine": 1},
    "เลข": {"math": 1}, "โจทย์": {"math": 1}, "ฟิสิกส์": {"math": 0.8, "machine": 0.3},
    "หุ้น": {"money": 1}, "เงิน": {"money": 0.8}, "ขาย": {"selling": 1}, "ค้าขาย": {"selling": 0.6, "owner": 0.6},
    "ธุรกิจ": {"owner": 1, "lead": 0.4}, "สตาร์ทอัพ": {"owner": 1}, "startup": {"owner": 1}, "หัวหน้า": {"lead": 1},
    "อังกฤษ": {"language": 1}, "แปล": {"language": 1}, "นักข่าว": {"talk": 1, "video": 0.4}, "พิธีกร": {"talk": 1, "stage": 0.5},
    "เที่ยว": {"service": 1}, "อาหาร": {"service": 0.6}, "แอร์": {"aviation": 1}, "นักบิน": {"aviation": 1},
    "สนามบิน": {"aviation": 1}, "ทนาย": {"law": 1}, "ตำรวจ": {"law": 0.8}, "ขนส่ง": {"trade": 1},
}


def _has(word: str, text: str) -> bool:
    """Thai has no spaces, so a word anywhere counts; short English words must stand alone ("ai" not in "thai")."""
    if word.isascii() and len(word) <= 4:
        return re.search(rf"{re.escape(word)}", text) is not None
    return word in text


def interests_from_text(interests: list[str], skills: list[str] = (), career_goal: str | None = None) -> dict[str, float]:
    """Free-text answers ("เกม", "วาดรูป", "อยากเป็นนักบิน") as an interest vector, for rank_programs.

    Likes weigh more than skills; an empty vector means none of the words were understood.
    """
    vec = {i: 0.0 for i in I}
    parts = [(t, 1.5) for t in interests] + [(t, 1.0) for t in skills] + ([(career_goal, 1.2)] if career_goal else [])
    for text, weight in parts:
        t = (text or "").strip().lower()
        if not t:
            continue
        hit = {i: 0.0 for i in I}
        for i, (label, words) in INTERESTS.items():
            if any(_has(w, t) for w in words) or (len(t) >= 3 and t in label.lower()):
                hit[i] = 1.0
        for word, ws in TEXT_WORDS.items():
            if _has(word, t):
                for i, w in ws.items():
                    hit[i] = max(hit[i], w)
        for i, w in hit.items():
            vec[i] += weight * w
    return vec


def top_interests(vec: dict[str, float], n: int = 3) -> list[str]:
    return [INTERESTS[i][0] for i in sorted(I, key=lambda i: -vec[i])[:n] if vec[i] > 0]


def summary(scores: dict[str, int]) -> str:
    top = sorted(D, key=lambda d: -scores.get(d, 0))[:2]
    return f"จุดเด่นของคุณคือด้าน{DOMAINS[top[0]]} และด้าน{DOMAINS[top[1]]}"


# --- transcript (ใบ ปพ.1) --------------------------------------------------------------------
MAX_TRANSCRIPT_BYTES = 5 * 1024 * 1024
SUBJECT_WORDS = {
    "math": ("คณิต", "math"), "science": ("วิทยาศาสตร์", "ฟิสิกส์", "เคมี", "ชีววิทยา", "science", "physics"),
    "computer": ("คอมพิวเตอร์", "วิทยาการคำนวณ", "เทคโนโลยี", "computer"),
    "english": ("ภาษาอังกฤษ", "อังกฤษ", "english"), "thai": ("ภาษาไทย", "thai"),
    "social": ("สังคม", "ประวัติศาสตร์", "พระพุทธ", "social", "history"), "art": ("ศิลปะ", "ดนตรี", "นาฏ", "art", "music"),
}
_GRADE_RE = re.compile(r"(?<![\d.])([0-4](?:\.(?:0|00|5|50))?)(?![\d.])")
_GPAX_RE = re.compile(r"(?:GPAX|เกรดเฉลี่ยสะสม|ผลการเรียนเฉลี่ยสะสม)[^\d]{0,20}([0-4]\.\d{1,2})", re.I)


def grades_from_text(text: str) -> tuple[dict[str, float], float | None]:
    """Average grade per subject group from transcript text: for each line naming a subject, its last grade."""
    found: dict[str, list[float]] = {}
    for line in text.splitlines():
        low = line.lower()
        for key, words in SUBJECT_WORDS.items():
            if any(w in low for w in words):
                nums = _GRADE_RE.findall(line)
                if nums:
                    found.setdefault(key, []).append(float(nums[-1]))
                break
    grades = {k: round(sum(v) / len(v) * 2) / 2 for k, v in found.items()}  # nearest 0.5
    m = _GPAX_RE.search(text)
    gpax = float(m.group(1)) if m and float(m.group(1)) <= 4 else None
    return grades, gpax


def read_transcript(data: bytes) -> tuple[dict[str, float], float | None]:
    """Text PDF only. The file is read in memory and never stored."""
    if len(data) > MAX_TRANSCRIPT_BYTES:
        raise AnswerError("ไฟล์ใหญ่เกิน 5 MB")
    if not data.startswith(b"%PDF-"):
        raise AnswerError("รองรับเฉพาะไฟล์ PDF ที่มีข้อความ (ไม่ใช่รูปถ่าย) ถ้าเป็นรูป กรุณากรอกเกรดเอง")
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:6])
    except Exception:
        raise AnswerError("อ่านไฟล์ PDF นี้ไม่ได้ กรุณากรอกเกรดเอง")
    grades, gpax = grades_from_text(text)
    if not grades and gpax is None:
        raise AnswerError("ไม่พบเกรดในไฟล์ (อาจเป็นไฟล์สแกน) กรุณากรอกเกรดเอง")
    return grades, gpax
