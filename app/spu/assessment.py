"""Major-fit assessment ("which program suits me"): questions, domain scores and program ranking.

Pure functions, no database: the API (web/gateway.py, web/api_v1.py) loads programs and stores the result.
A student answers who they are (level, track), their grades, the subjects they like and dislike, and their
hobbies. Each answer adds evidence to six study domains; each program has a domain profile from its faculty and
skills. The result is a score per domain (0-100, drawn as a radar chart) and the programs whose profile matches.
The same questions are used by the web quiz and by the MCP tools, so a chat and the website agree.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

# --- domains ---------------------------------------------------------------------------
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

# --- questions -------------------------------------------------------------------------
LEVELS = {"m6": "ม.6 (มัธยมปลาย)", "pvc": "ปวช.", "pvs": "ปวส."}
TRACKS = {
    "sci_math": ("วิทย์-คณิต", {"engineering": 1, "tech": 0.6}),
    "arts_math": ("ศิลป์-คำนวณ", {"business": 1, "tech": 0.4}),
    "arts_lang": ("ศิลป์-ภาษา", {"communication": 1, "service": 0.6}),
    "arts_general": ("ศิลป์-ทั่วไป / สังคม", {"communication": 0.8, "business": 0.4}),
    "voc_business": ("พาณิชยกรรม / บัญชี / การตลาด", {"business": 1}),
    "voc_industrial": ("ช่างอุตสาหกรรม (ไฟฟ้า ยนต์ กล)", {"engineering": 1, "tech": 0.3}),
    "voc_computer": ("คอมพิวเตอร์ / เทคโนโลยีสารสนเทศ", {"tech": 1, "engineering": 0.3}),
    "voc_arts": ("ศิลปกรรม / ออกแบบ", {"creative": 1}),
    "voc_tourism": ("ท่องเที่ยว / การโรงแรม", {"service": 1, "communication": 0.4}),
    "other": ("อื่น ๆ", {}),
}
SUBJECTS = {
    "math": ("คณิตศาสตร์", {"engineering": 1, "tech": 0.7, "business": 0.5}),
    "science": ("วิทยาศาสตร์", {"engineering": 1, "tech": 0.4}),
    "computer": ("คอมพิวเตอร์ / วิทยาการคำนวณ", {"tech": 1, "engineering": 0.3}),
    "english": ("ภาษาอังกฤษ", {"communication": 0.8, "service": 0.7, "business": 0.3}),
    "thai": ("ภาษาไทย", {"communication": 1}),
    "social": ("สังคมศึกษา", {"communication": 0.7, "business": 0.4, "service": 0.3}),
    "art": ("ศิลปะ / ดนตรี", {"creative": 1}),
}
HOBBIES = {
    "coding": ("เขียนโปรแกรม / ทำเว็บ ทำแอป", {"tech": 1, "engineering": 0.3}),
    "gaming": ("เล่นเกม", {"tech": 0.6, "creative": 0.5}),
    "drawing": ("วาดรูป / ออกแบบ", {"creative": 1}),
    "music": ("ดนตรี / ร้องเพลง", {"creative": 0.7, "communication": 0.3}),
    "media": ("ถ่ายรูป / ตัดต่อวิดีโอ / ทำคอนเทนต์", {"creative": 0.8, "communication": 0.5}),
    "making": ("ซ่อม ประดิษฐ์ ต่อหุ่นยนต์", {"engineering": 1, "tech": 0.4}),
    "selling": ("ขายของออนไลน์ / ทำธุรกิจ", {"business": 1}),
    "numbers": ("คิดเลข วางแผนการเงิน", {"business": 0.8, "engineering": 0.4}),
    "speaking": ("พูด นำเสนอ เป็นผู้นำกิจกรรม", {"communication": 1, "business": 0.4}),
    "reading": ("อ่าน เขียน เล่าเรื่อง", {"communication": 1}),
    "languages": ("เรียนภาษาต่างประเทศ", {"communication": 0.7, "service": 0.7}),
    "travel": ("ท่องเที่ยว พบผู้คนใหม่ ๆ", {"service": 1, "communication": 0.3}),
    "helping": ("ช่วยเหลือผู้อื่น / งานอาสา", {"service": 0.7, "communication": 0.5}),
    "sports": ("กีฬา / กิจกรรมกลางแจ้ง", {"service": 0.5}),
}
GRADES = (4.0, 3.5, 3.0, 2.5, 2.0, 1.5, 1.0)


def questions() -> list[dict]:
    """The quiz in order. Every question has fixed options so a chat can show them as numbered choices."""
    opt = lambda m: [{"id": k, "label": v[0] if isinstance(v, tuple) else v} for k, v in m.items()]  # noqa: E731
    return [
        {"id": "level", "type": "single", "required": True, "question": "ตอนนี้เรียนอยู่หรือจบระดับไหน",
         "options": opt(LEVELS)},
        {"id": "track", "type": "single", "required": True, "question": "แผนการเรียน หรือสาขาที่เรียนมา",
         "options": opt(TRACKS)},
        {"id": "grades", "type": "grades", "required": False,
         "question": "เกรดเฉลี่ยวิชาหลักแต่ละกลุ่ม (ข้ามได้ หรืออัปโหลดใบ ปพ.1 ให้ระบบอ่าน)",
         "subjects": opt(SUBJECTS), "scale": list(GRADES)},
        {"id": "gpax", "type": "number", "required": False, "question": "เกรดเฉลี่ยสะสม (GPAX) 0.00-4.00"},
        {"id": "liked", "type": "multi", "required": False, "max": 3, "question": "วิชาที่ชอบที่สุด (เลือกได้ 3)",
         "options": opt(SUBJECTS)},
        {"id": "disliked", "type": "multi", "required": False, "max": 3, "question": "วิชาที่ไม่ชอบ (เลือกได้ 3)",
         "options": opt(SUBJECTS)},
        {"id": "hobbies", "type": "multi", "required": False, "max": 5,
         "question": "งานอดิเรกหรือสิ่งที่ทำได้ดี (เลือกได้ 5)", "options": opt(HOBBIES)},
    ]


# --- answers ------------------------------------------------------------------------------
class AnswerError(ValueError):
    """Answers that do not fit the questions; the message is safe to show."""


@dataclass
class Answers:
    level: str
    track: str
    grades: dict[str, float] = field(default_factory=dict)
    gpax: float | None = None
    liked: list[str] = field(default_factory=list)
    disliked: list[str] = field(default_factory=list)
    hobbies: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"level": self.level, "track": self.track, "grades": self.grades, "gpax": self.gpax,
                "liked": self.liked, "disliked": self.disliked, "hobbies": self.hobbies}


def _ids(values, allowed: dict, name: str, limit: int) -> list[str]:
    out = []
    for v in values or []:
        v = str(v).strip()
        if v not in allowed:
            raise AnswerError(f"{name}: ไม่มีตัวเลือก \"{v[:30]}\"")
        if v not in out:
            out.append(v)
    if len(out) > limit:
        raise AnswerError(f"{name}: เลือกได้ไม่เกิน {limit} ข้อ")
    return out


def _grade(v, name: str) -> float:
    try:
        g = float(v)
    except (TypeError, ValueError):
        raise AnswerError(f"{name}: เกรดต้องเป็นตัวเลข 0-4")
    if not 0 <= g <= 4:
        raise AnswerError(f"{name}: เกรดต้องอยู่ระหว่าง 0-4")
    return round(g, 2)


def parse_answers(raw: dict) -> Answers:
    """Validate answers from the web or an AI tool call against the fixed option ids."""
    if not isinstance(raw, dict):
        raise AnswerError("รูปแบบคำตอบไม่ถูกต้อง")
    level, track = str(raw.get("level") or "").strip(), str(raw.get("track") or "").strip()
    if level not in LEVELS:
        raise AnswerError("กรุณาเลือกระดับการศึกษา: " + ", ".join(LEVELS))
    if track not in TRACKS:
        raise AnswerError("กรุณาเลือกแผนการเรียน: " + ", ".join(TRACKS))
    grades = {}
    for k, v in (raw.get("grades") or {}).items():
        if k not in SUBJECTS:
            raise AnswerError(f"grades: ไม่มีวิชา \"{str(k)[:30]}\"")
        if v not in (None, ""):
            grades[k] = _grade(v, SUBJECTS[k][0])
    gpax = raw.get("gpax")
    gpax = _grade(gpax, "GPAX") if gpax not in (None, "") else None
    return Answers(level, track, grades, gpax,
                   _ids(raw.get("liked"), SUBJECTS, "วิชาที่ชอบ", 3),
                   _ids(raw.get("disliked"), SUBJECTS, "วิชาที่ไม่ชอบ", 3),
                   _ids(raw.get("hobbies"), HOBBIES, "งานอดิเรก", 5))


# --- scoring ------------------------------------------------------------------------------
PRIOR = 1.0  # evidence weight that pulls a domain with little information towards the middle


def domain_scores(a: Answers) -> dict[str, int]:
    """0-100 per domain. 50 = no signal; each answer moves the domains it touches up or down."""
    num = {d: 0.0 for d in D}
    den = {d: PRIOR for d in D}

    def add(weights: dict[str, float], strength: float, importance: float) -> None:
        for d, w in weights.items():
            num[d] += strength * w * importance
            den[d] += abs(w) * importance

    add(TRACKS[a.track][1], 1.0, 0.8)
    for k, g in a.grades.items():
        add(SUBJECTS[k][1], (g - 2.5) / 1.5, 1.0)  # 4 -> +1, 2.5 -> 0, 1 -> -1
    for k in a.liked:
        add(SUBJECTS[k][1], 1.0, 1.5)
    for k in a.disliked:
        add(SUBJECTS[k][1], -1.0, 1.5)
    for k in a.hobbies:
        add(HOBBIES[k][1], 1.0, 1.2)
    return {d: max(0, min(100, round(50 + 50 * num[d] / den[d]))) for d in D}


# faculty slug from spu_sync -> study domains
FACULTY_DOMAINS: dict[str, dict[str, float]] = {
    "informatics": {"tech": 1, "engineering": 0.4},
    "engineer": {"engineering": 1, "tech": 0.5},
    "digitalmedia": {"creative": 1, "tech": 0.4},
    "arch": {"creative": 1, "engineering": 0.4},
    "gda": {"creative": 1, "business": 0.3},
    "commarts": {"communication": 1, "creative": 0.5},
    "business": {"business": 1, "communication": 0.3},
    "account": {"business": 1, "engineering": 0.3},
    "entrepreneur": {"business": 1, "creative": 0.3},
    "cath": {"service": 1, "communication": 0.5},
    "logistics": {"service": 0.8, "business": 0.5, "engineering": 0.3},
    "liberal-arts": {"communication": 1, "service": 0.4},
    "law": {"communication": 0.9, "business": 0.3},
    "graduate": {"business": 0.6, "communication": 0.6},
}
# words in a program's skills or name that move it towards a domain
SKILL_DOMAINS: list[tuple[str, str]] = [
    ("โปรแกรม", "tech"), ("program", "tech"), ("คอมพิวเตอร์", "tech"), ("ข้อมูล", "tech"), ("ai", "tech"),
    ("ไซเบอร์", "tech"), ("เกม", "tech"), ("game", "tech"), ("คณิต", "engineering"), ("หุ่นยนต์", "engineering"),
    ("ไฟฟ้า", "engineering"), ("ช่าง", "engineering"), ("เครื่องกล", "engineering"), ("วาด", "creative"),
    ("ออกแบบ", "creative"), ("ศิลป", "creative"), ("แอนิเมชัน", "creative"), ("ภาพยนตร์", "creative"),
    ("ดนตรี", "creative"), ("การตลาด", "business"), ("ธุรกิจ", "business"), ("บัญชี", "business"),
    ("การเงิน", "business"), ("ขาย", "business"), ("สื่อสาร", "communication"), ("ภาษา", "communication"),
    ("กฎหมาย", "communication"), ("พูด", "communication"), ("บริการ", "service"), ("การบิน", "service"),
    ("ท่องเที่ยว", "service"), ("โรงแรม", "service"), ("โลจิสติกส์", "service"),
]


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
    prof = {d: 0.0 for d in D}
    for d, w in FACULTY_DOMAINS.get(p.faculty_slug, {}).items():
        prof[d] += w
    text = " ".join([p.name_th, *p.skills]).lower()
    for word, d in SKILL_DOMAINS:
        if word in text:
            prof[d] += 0.35
    top = max(prof.values()) or 1.0
    return {d: v / top for d, v in prof.items()}


@dataclass
class Match:
    program_id: int
    slug: str
    name_th: str
    faculty: str
    fit: int  # 0-100
    reasons: list[str]


def rank_programs(scores: dict[str, int], programs: list[ProgramInfo], limit: int = 5) -> list[Match]:
    """Weighted mean of the student's domain scores over each program's profile; at most 2 per faculty."""
    out = []
    for p in programs:
        if not p.is_open:
            continue
        prof = program_profile(p)
        weight = sum(prof.values())
        if not weight:
            continue
        fit = sum(prof[d] * scores[d] for d in D) / weight
        strong = sorted((d for d in D if prof[d] >= 0.5), key=lambda d: -scores[d])[:2]
        reasons = [f"ด้าน{DOMAINS[d]} ได้ {scores[d]} คะแนน ตรงกับจุดเน้นของหลักสูตร" for d in strong if scores[d] >= 55]
        out.append(Match(p.id, p.slug, p.name_th, p.faculty, round(fit), reasons or ["ใกล้เคียงกับคำตอบโดยรวม"]))
    out.sort(key=lambda m: (-m.fit, m.name_th))
    picked, per_faculty = [], {}
    for m in out:
        if per_faculty.get(m.faculty, 0) >= 2:
            continue
        per_faculty[m.faculty] = per_faculty.get(m.faculty, 0) + 1
        picked.append(m)
        if len(picked) >= max(1, min(limit, 5)):
            break
    return picked


def summary(scores: dict[str, int]) -> str:
    top = sorted(D, key=lambda d: -scores[d])[:2]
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
