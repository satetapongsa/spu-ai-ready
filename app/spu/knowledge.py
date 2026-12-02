"""Knowledge base: store documents as chunks with embeddings, and hybrid search over public chunks."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .embedding import embed
from .models import KbChunk, KbDocument, Program, utcnow

CHUNK_CHARS = 600
MIN_SCORE = 0.12


def chunk_text(text: str, size: int = CHUNK_CHARS) -> list[str]:
    """Split on paragraphs, then pack paragraphs into chunks of about `size` characters."""
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text or "") if p.strip()]
    chunks: list[str] = []
    cur = ""
    for p in paras:
        while len(p) > size:  # very long paragraph: hard split
            chunks.append(p[:size])
            p = p[size:]
        if cur and len(cur) + len(p) + 1 > size:
            chunks.append(cur)
            cur = p
        else:
            cur = f"{cur}\n{p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks


def upsert_document(s: Session, *, url: str, title: str, content: str, source_type: str,
                    is_public: bool = True) -> KbDocument:
    h = hashlib.sha256(f"{title}\n{content}\n{is_public}".encode()).hexdigest()
    doc = s.scalar(select(KbDocument).where(KbDocument.url == url))
    if doc and doc.content_hash == h:
        return doc
    if doc is None:
        doc = KbDocument(url=url, title=title, content=content, source_type=source_type,
                         is_public=is_public, content_hash=h)
        s.add(doc)
    else:
        doc.title, doc.content, doc.is_public, doc.content_hash = title, content, is_public, h
        doc.fetched_at = utcnow()
        doc.chunks.clear()
    for i, part in enumerate(chunk_text(content)):
        doc.chunks.append(KbChunk(chunk_no=i, text=part, embedding=embed(f"{title}\n{part}")))
    s.flush()
    return doc


def program_text(p: Program) -> str:
    skills = ", ".join(sk.skill for sk in p.skills)
    return (f"{p.name_th} ({p.name_en}) {p.degree} {p.faculty.name_th}\n"
            f"ระยะเวลาเรียน {p.years} ปี ค่าเล่าเรียนประมาณ {p.tuition_per_term:,.0f} บาทต่อภาคการศึกษา\n"
            f"{p.summary}\nทักษะที่ได้: {skills}\nอาชีพหลังจบ: {p.careers}\n"
            f"สถานะการรับสมัคร: {'เปิดรับ' if p.is_open else 'ปิดรับ'}")


def sync_program(s: Session, p: Program) -> None:
    upsert_document(s, url=f"/programs/{p.slug}", title=p.name_th, content=program_text(p), source_type="program")


@dataclass
class Hit:
    title: str
    url: str
    text: str
    score: float


def search(s: Session, query: str, top_k: int = 5) -> list[Hit]:
    """Hybrid search: 0.6 x vector similarity + 0.4 x trigram word similarity, public documents only."""
    query = (query or "").strip()[:300]
    if not query:
        return []
    vscore = 1 - KbChunk.embedding.cosine_distance(embed(query))
    tscore = func.word_similarity(query, KbChunk.text)
    score = (0.6 * vscore + 0.4 * tscore).label("score")
    rows = s.execute(
        select(KbDocument.title, KbDocument.url, KbChunk.text, score)
        .join(KbDocument, KbDocument.id == KbChunk.doc_id)
        .where(KbDocument.is_public.is_(True))
        .order_by(score.desc())
        .limit(top_k * 3)
    ).all()
    hits, seen = [], set()
    for title, url, text, sc in rows:
        if sc < MIN_SCORE or url in seen:  # one best chunk per document
            continue
        seen.add(url)
        hits.append(Hit(title, url, text, round(float(sc), 3)))
        if len(hits) == top_k:
            break
    return hits
