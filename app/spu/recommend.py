"""Content-based program recommendation from interests, skills and career goal. Pure functions, no storage."""
from __future__ import annotations

import re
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


def _expand(terms: list[str], weight: float = 1.0) -> list[tuple[str, str, float]]:
    """Return (original term, search variant, weight) triples."""
    out = []
    for t in terms:
        n = normalize(t)
        if not n:
            continue
        out.append((t.strip(), n, weight))
        for key, alts in SYNONYMS.items():
            if (re.search(rf"\b{re.escape(key)}\b", n) if key.isascii() else key in n):
                out.extend((t.strip(), normalize(a), weight) for a in alts)
    return out


INTEREST_WEIGHT = 1.5  # what a student likes says more about fit than what they can already do
TEXT_MATCH = 0.5       # a word found only in the program name or summary counts half


def _match(term: str, skill: str) -> float:
    s = normalize(skill)
    # a skill inside the term counts only when it covers most of it ("ประดิษฐ์" must not match "ปัญญาประดิษฐ์")
    if term in s or (s in term and len(s) >= 0.8 * len(term)):
        return 1.0
    if s in term:  # only part of the word: no fuzzy match either
        return 0.0
    ov = trigram_overlap(term, s)
    return ov if ov >= 0.35 else 0.0


def recommend(programs: list[ProgramProfile], interests: list[str], skills: list[str],
              career_goal: str | None = None, limit: int = 5) -> list[Recommendation]:
    limit = max(1, min(limit, 5))
    terms = _expand(interests, INTEREST_WEIGHT) + _expand(skills)
    max_score = sum(INTEREST_WEIGHT for i in interests if normalize(i)) + sum(1 for s in skills if normalize(s))
    user_vec = embed(" ".join(interests + skills + [career_goal or ""]))
    out = []
    best_for: dict[str, tuple[float, Recommendation]] = {}  # interest -> program that matches it best
    for p in programs:
        if not p.is_open:
            continue
        reasons: dict[str, str] = {}
        scores: dict[str, float] = {}
        text = normalize(f"{p.name_th} {p.summary}")
        for original, variant, weight in terms:
            best, best_skill = 0.0, ""
            for sk in p.skills:
                m = _match(variant, sk)
                if m > best:
                    best, best_skill = m, f"ทักษะ: {sk}"
            if not best and len(variant) >= 2 and variant == normalize(original) and variant in text:
                best, best_skill = TEXT_MATCH, "อยู่ในเนื้อหาหลักสูตร"
            if best * weight > scores.get(original, 0):
                scores[original], reasons[original] = best * weight, best_skill
        match_score = sum(scores.values())
        career_bonus = 0.0
        if career_goal and normalize(career_goal):
            career_bonus = max(trigram_overlap(career_goal, c) for c in (p.careers.split(",") or [""]))
        sim = cosine(user_vec, embed(f"{p.name_th} {' '.join(p.skills)} {p.summary} {p.careers}"))
        total = match_score / max(max_score, 1) * 0.6 + max(sim, 0) * 0.25 + career_bonus * 0.15
        if total <= 0.02:
            continue
        why = [f"ตรงกับ \"{k}\" ({v})" for k, v in reasons.items()]
        if career_bonus >= 0.2:
            why.append(f"อาชีพหลังจบเกี่ยวข้องกับ \"{career_goal}\"")
        rec = Recommendation(p.id, p.slug, p.name_th, p.faculty, round(total, 3), why[:4])
        out.append(rec)
        for i in interests:
            got = scores.get(i.strip(), 0)
            if got and got >= best_for.get(i.strip(), (0, None))[0]:
                best_for[i.strip()] = (got, rec)
    out.sort(key=lambda r: r.score, reverse=True)
    top = out[:limit]
    # every interest keeps its best program in the list, so "เกม" + "AI" shows a game program too
    for _, rec in best_for.values():
        if rec not in top:
            spare = [r for r in reversed(top) if r not in (x for _, x in best_for.values())]
            if not spare:
                break
            top.remove(spare[0])
            top.append(rec)
    top.sort(key=lambda r: r.score, reverse=True)
    return top
