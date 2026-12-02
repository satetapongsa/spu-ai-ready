"""Content-based program recommendation from interests, skills and career goal. Pure functions, no storage."""
from __future__ import annotations

from dataclasses import dataclass, field

from .embedding import cosine, embed, normalize, trigram_overlap

# Common Thai/English phrasings mapped to words that appear in program skills.
SYNONYMS = {
    "เขียนโปรแกรม": ["programming", "เขียนโปรแกรม", "coding"],
    "coding": ["programming", "เขียนโปรแกรม"],
    "คอม": ["คอมพิวเตอร์", "computer"],
    "เกม": ["game", "เกม", "game development"],
    "วาดรูป": ["drawing", "ออกแบบ", "graphic"],
    "ตัวเลข": ["คณิตศาสตร์", "math", "วิเคราะห์ข้อมูล"],
    "เลข": ["คณิตศาสตร์", "math"],
    "ขายของ": ["การตลาด", "marketing", "ขาย"],
    "ai": ["ปัญญาประดิษฐ์", "machine learning", "ai"],
    "แฮก": ["ความปลอดภัยไซเบอร์", "security"],
    "พูด": ["การสื่อสาร", "communication"],
    "เครื่องบิน": ["การบิน", "aviation"],
}


@dataclass
class ProgramProfile:
    id: int
    slug: str
    name_th: str
    faculty: str
    skills: list[str]
    summary: str
    careers: str
    is_open: bool = True


@dataclass
class Recommendation:
    program_id: int
    slug: str
    name_th: str
    faculty: str
    score: float
    reasons: list[str] = field(default_factory=list)


def _expand(terms: list[str]) -> list[tuple[str, str]]:
    """Return (original term, search variant) pairs."""
    out = []
    for t in terms:
        n = normalize(t)
        if not n:
            continue
        out.append((t.strip(), n))
        for key, alts in SYNONYMS.items():
            if key in n:
                out.extend((t.strip(), normalize(a)) for a in alts)
    return out


def _match(term: str, skill: str) -> float:
    s = normalize(skill)
    if term in s or s in term:
        return 1.0
    ov = trigram_overlap(term, s)
    return ov if ov >= 0.35 else 0.0


def recommend(programs: list[ProgramProfile], interests: list[str], skills: list[str],
              career_goal: str | None = None, limit: int = 5) -> list[Recommendation]:
    limit = max(1, min(limit, 5))
    terms = _expand(interests + skills)
    user_vec = embed(" ".join(interests + skills + [career_goal or ""]))
    out = []
    for p in programs:
        if not p.is_open:
            continue
        reasons: dict[str, str] = {}
        match_score = 0.0
        for original, variant in terms:
            best, best_skill = 0.0, ""
            for sk in p.skills:
                m = _match(variant, sk)
                if m > best:
                    best, best_skill = m, sk
            if best and original not in reasons:
                reasons[original] = best_skill
                match_score += best
        career_bonus = 0.0
        if career_goal and normalize(career_goal):
            career_bonus = max(trigram_overlap(career_goal, c) for c in (p.careers.split(",") or [""]))
        sim = cosine(user_vec, embed(f"{p.name_th} {' '.join(p.skills)} {p.summary} {p.careers}"))
        total = match_score / max(len(interests + skills), 1) * 0.6 + max(sim, 0) * 0.25 + career_bonus * 0.15
        if total <= 0.02:
            continue
        why = [f"ตรงกับ \"{k}\" (ทักษะ: {v})" for k, v in reasons.items()]
        if career_bonus >= 0.2:
            why.append(f"อาชีพหลังจบเกี่ยวข้องกับ \"{career_goal}\"")
        out.append(Recommendation(p.id, p.slug, p.name_th, p.faculty, round(total, 3), why[:4]))
    out.sort(key=lambda r: r.score, reverse=True)
    return out[:limit]
