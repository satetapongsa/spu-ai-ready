"""Knowledge base: store documents as chunks with embeddings, and hybrid search over public chunks."""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, replace

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from .integrations.embeddings import EmbeddingError, get_embedder
from .models import KbChunk, KbDocument, Program, utcnow

CHUNK_CHARS = 600
MIN_SCORE = 0.12
log = logging.getLogger("spu")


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


PRIVATE_PREFIXES = ("/internal/", "/admin/", "/me", "/applications/", "/exec")


def is_private_url(url: str) -> bool:
    return any(url.startswith(p) for p in PRIVATE_PREFIXES)


def hide_private_documents(s: Session) -> int:
    """Turn off any staff-only document that was made public (run at start, before the AI files are built)."""
    docs = [d for d in s.scalars(select(KbDocument).where(KbDocument.is_public.is_(True))) if is_private_url(d.url)]
    for d in docs:
        d.is_public = False
    return len(docs)


def upsert_document(s: Session, *, url: str, title: str, content: str, source_type: str,
                    is_public: bool = True) -> KbDocument:
    if is_private_url(url):
        is_public = False  # staff-only paths stay out of search, llms files and the sitemap, whoever flips them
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
    parts = chunk_text(content)
    emb = get_embedder()
    vectors = emb.embed([f"{title}\n{p}" for p in parts]) if parts else []
    for i, (part, vec) in enumerate(zip(parts, vectors)):
        doc.chunks.append(KbChunk(chunk_no=i, text=part, embedding=vec, embed_model=emb.model_id))
    s.flush()
    return doc


def tuition_th(p: Program) -> str:
    """Tuition as people read it; 0 means the university has not published it."""
    return (f"ค่าเล่าเรียนเฉลี่ยประมาณ {p.tuition_per_term:,.0f} บาทต่อภาคการศึกษา" if p.tuition_per_term
            else "ค่าเล่าเรียน: สอบถามมหาวิทยาลัย")


def program_text(p: Program) -> str:
    skills = ", ".join(sk.skill for sk in p.skills)
    return (f"{p.name_th} ({p.name_en}) {p.degree} {p.faculty.name_th}\n"
            f"ระยะเวลาเรียน {p.years} ปี {tuition_th(p)}\n"
            f"{p.summary}\nทักษะที่ได้: {skills}\nอาชีพหลังจบ: {p.careers}\n"
            f"สถานะการรับสมัคร: {'เปิดรับ' if p.is_open else 'ปิดรับ'}")


def sync_program(s: Session, p: Program) -> None:
    upsert_document(s, url=f"/programs/{p.slug}", title=p.name_th, content=program_text(p), source_type="program")


@dataclass
class Hit:
    title: str
    url: str
    text: str          # best passage of the chunk, about SNIPPET_CHARS long
    score: float
    kind: str = "page"  # program | page | web


CANDIDATES = 60
SNIPPET_CHARS = 280
KINDS = ("program", "page", "web")


def _terms(query: str) -> list[str]:
    return [w for w in re.split(r"[\s,.;:!?()\"']+", query.lower()) if len(w) >= 2]


def snippet(text: str, query: str, size: int = SNIPPET_CHARS) -> str:
    """Cut the chunk around the first place a query word appears, so the result shows why it matched."""
    low = text.lower()
    pos = min((low.find(w) for w in _terms(query) if w in low), default=0)
    start = max(0, pos - size // 3)
    if start:  # do not cut a word in half
        sp = text.rfind(" ", 0, start)
        start = sp + 1 if sp != -1 and start - sp < 40 else start
    out = text[start:start + size].strip()
    return ("..." if start else "") + out + ("..." if start + size < len(text) else "")


def passage_containing(cut: str, chunks: list[str]) -> str:
    """The whole chunk a snippet was cut from; the snippet itself when no chunk holds it."""
    core = cut.removeprefix("...").removesuffix("...")
    return next((c for c in chunks if core and core in c), cut)


def full_passages(s: Session, hits: list[Hit]) -> list[Hit]:
    """The same hits with the whole matched chunk as text (search results only carry a short snippet).
    Only public documents are read."""
    chunks: dict[str, list[str]] = {}
    for url, text in s.execute(select(KbDocument.url, KbChunk.text).join(KbChunk, KbChunk.doc_id == KbDocument.id)
                               .where(KbDocument.url.in_([h.url for h in hits]), KbDocument.is_public.is_(True))):
        chunks.setdefault(url, []).append(text)
    return [replace(h, text=passage_containing(h.text, chunks.get(h.url, []))) for h in hits]


def search(s: Session, query: str, top_k: int = 5, kind: str | None = None) -> list[Hit]:
    """Hybrid search over public documents.

    1. candidates: nearest chunks by vector (HNSW index) + chunks with similar words (trigram GIN index)
       + chunks of documents whose title contains the query
    2. rank: 0.55 x vector similarity + 0.35 x word similarity + 0.10 x title similarity, +0.15 on a title hit
    3. one best chunk per document, cut to a snippet around the matched words
    """
    query = (query or "").strip()[:300]
    if not query:
        return []
    kind = kind if kind in KINDS else None
    s.execute(select(func.set_config("pg_trgm.word_similarity_threshold", "0.3", True)))
    ids: set[int] = set(s.scalars(
        select(KbChunk.id).where(KbChunk.text.op("%>")(query))
        .order_by(func.word_similarity(query, KbChunk.text).desc()).limit(CANDIDATES)))
    ids |= set(s.scalars(
        select(KbChunk.id).join(KbDocument, KbDocument.id == KbChunk.doc_id)
        .where(KbDocument.title.ilike(f"%{_like(query)}%", escape="\\")).limit(CANDIDATES)))
    vec_sim = None
    try:
        qvec = get_embedder().embed([query])[0]
        ids |= set(s.scalars(select(KbChunk.id).order_by(KbChunk.embedding.cosine_distance(qvec)).limit(CANDIDATES)))
        vec_sim = 1 - KbChunk.embedding.cosine_distance(qvec)
    except EmbeddingError:
        log.warning("embedding provider unavailable: keyword-only search")
    if not ids:
        return []
    title_hit = case((KbDocument.title.ilike(f"%{_like(query)}%", escape="\\"), 0.15), else_=0.0)
    words = func.word_similarity(query, KbChunk.text)
    base = (0.55 * vec_sim + 0.35 * words) if vec_sim is not None else 0.9 * words
    score = (base + 0.10 * func.similarity(query, KbDocument.title) + title_hit).label("score")
    stmt = (select(KbDocument.title, KbDocument.url, KbChunk.text, KbDocument.source_type, score)
            .join(KbDocument, KbDocument.id == KbChunk.doc_id)
            .where(KbChunk.id.in_(ids), KbDocument.is_public.is_(True))
            .order_by(score.desc()))
    if kind:
        stmt = stmt.where(KbDocument.source_type == kind)
    hits, seen = [], set()
    for title, url, text, src, sc in s.execute(stmt).all():
        if not hits:
            floor = max(MIN_SCORE, float(sc) * 0.4)  # drop weak tail results far below the best match
        if sc < floor or url in seen:  # one best chunk per document
            continue
        seen.add(url)
        hits.append(Hit(title, url, snippet(text, query), round(float(sc), 3), src))
        if len(hits) == top_k:
            break
    return hits


def _like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


def reindex_all(s: Session) -> int:
    """Re-embed every chunk with the current provider (after changing EMBEDDING_PROVIDER)."""
    emb, n = get_embedder(), 0
    docs = s.scalars(select(KbDocument)).all()
    for d in docs:
        chunks = list(d.chunks)
        for c, vec in zip(chunks, emb.embed([f"{d.title}\n{c.text}" for c in chunks])):
            c.embedding, c.embed_model = vec, emb.model_id
            n += 1
        s.flush()
    return n
