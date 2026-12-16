"""Public site: programs, admissions, pages, search, recommendation, AEO files and a small JSON API."""
from __future__ import annotations

import time
from typing import Literal

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select, text
from pydantic import BaseModel, Field
from sqlalchemy.orm import selectinload

from .. import aeo, chat, config, services
from ..db import session_scope
from ..knowledge import search
from ..models import AdmissionRound, AeoFile, KbDocument, Program, ToolCall
from ..security import limiter, subject_hash
from .common import check_csrf, client_ip, current_user, rate_limit, render

router = APIRouter()


def _rounds(s):
    return list(s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at)))


@router.get("/")
def home(request: Request):
    with session_scope() as s:
        return render(request, "home.html", current_user(request, s),
                      faculties=services.faculties_with_programs(s),
                      rounds=[services.round_dict(r) for r in _rounds(s)],
                      org_ld=aeo.jsonld_script(aeo.org_jsonld(config.SITE_URL)))


@router.get("/programs")
def programs(request: Request):
    with session_scope() as s:
        return render(request, "programs.html", current_user(request, s), faculties=services.faculties_with_programs(s))


@router.get("/programs/{slug}")
def program_detail(request: Request, slug: str):
    with session_scope() as s:
        p = s.scalar(select(Program).where(Program.slug == slug)
                     .options(selectinload(Program.skills), selectinload(Program.faculty)))
        if not p:
            raise HTTPException(404)
        rounds = _rounds(s)
        ld = aeo.jsonld_script(aeo.program_jsonld(p, config.SITE_URL, aeo.current_round(rounds)))
        return render(request, "program.html", current_user(request, s), p=p, ld=ld,
                      rounds=[services.round_dict(r) for r in rounds])


@router.get("/admissions")
def admissions(request: Request):
    with session_scope() as s:
        return render(request, "admissions.html", current_user(request, s),
                      rounds=[services.round_dict(r) for r in _rounds(s)])


@router.get("/pages/{slug}")
def page(request: Request, slug: str):
    with session_scope() as s:
        d = s.scalar(select(KbDocument).where(KbDocument.url == f"/pages/{slug}", KbDocument.is_public.is_(True)))
        if not d:
            raise HTTPException(404)
        return render(request, "page.html", current_user(request, s), d=d)


@router.get("/search")
def search_page(request: Request, q: str = ""):
    q = q.strip()[:200]
    hits = []
    with session_scope() as s:
        if q:
            rate_limit(request, "search", config.RATE_PUBLIC_PER_MIN)
            hits = search(s, q)
        return render(request, "search.html", current_user(request, s), q=q, hits=hits)


@router.get("/recommend")
def recommend_form(request: Request):
    with session_scope() as s:
        return render(request, "recommend.html", current_user(request, s), results=None, form={})


def _split(text: str) -> list[str]:
    return [t.strip()[:60] for t in text.replace("\n", ",").split(",") if t.strip()][:10]


@router.post("/recommend")
def recommend_submit(request: Request, interests: str = Form(""), skills: str = Form(""),
                     career_goal: str = Form(""), csrf: str = Form("")):
    check_csrf(request, csrf)
    rate_limit(request, "recommend", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        results = services.recommend_programs(s, _split(interests), _split(skills), career_goal[:100] or None)
        return render(request, "recommend.html", current_user(request, s), results=results,
                      form={"interests": interests[:600], "skills": skills[:600], "career_goal": career_goal[:100]})


@router.get("/connect")
def connect(request: Request):
    with session_scope() as s:
        return render(request, "connect.html", current_user(request, s))


# --- AEO files -------------------------------------------------------------------
def _aeo(name: str) -> Response:
    with session_scope() as s:
        f = s.get(AeoFile, name)
        if not f:
            raise HTTPException(404)
        return Response(f.content, media_type=f.content_type.split(";")[0],
                        headers={"Cache-Control": "public, max-age=300",
                                 "Last-Modified": f.built_at.strftime("%a, %d %b %Y %H:%M:%S GMT")})


@router.get("/robots.txt", include_in_schema=False)
def robots():
    return _aeo("robots.txt")


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap():
    return _aeo("sitemap.xml")


@router.get("/llms.txt", include_in_schema=False)
def llms():
    return _aeo("llms.txt")


@router.get("/llms-full.txt", include_in_schema=False)
def llms_full():
    return _aeo("llms-full.txt")


@router.get("/ai-index.json", include_in_schema=False)
def ai_index():
    return _aeo("ai-index.json")


# --- JSON API ----------------------------------------------------------------------
@router.get("/api/programs")
def api_programs(request: Request):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        progs = s.scalars(select(Program).options(selectinload(Program.skills), selectinload(Program.faculty)))
        return JSONResponse({"programs": [services.program_dict(p) for p in progs], "note": config.SAMPLE_DATA_NOTE})


@router.get("/api/search")
def api_search(request: Request, q: str = ""):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        hits = search(s, q[:200])
        return {"query": q[:200], "results": [h.__dict__ for h in hits]}


@router.get("/chat")
def chat_page(request: Request):
    with session_scope() as s:
        return render(request, "chat.html", current_user(request, s), llm=chat.enabled())


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=chat.MAX_QUESTION)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


@router.post("/api/chat")
def api_chat(request: Request, body: ChatIn):
    """JSON only (FastAPI rejects other content types, so a cross-site form cannot post here)."""
    rate_limit(request, "chat", config.RATE_CHAT_PER_MIN)
    start = time.perf_counter()
    with session_scope() as s:
        ans = chat.answer(s, body.message, [t.model_dump() for t in body.history])
        # the question itself is not stored: people may type personal details into a chat box
        s.add(ToolCall(tool="chat", client="web", subject=subject_hash(client_ip(request)), query="",
                       result_count=len(ans.sources), status=ans.mode,
                       latency_ms=int((time.perf_counter() - start) * 1000)))
    return {"answer": ans.text, "sources": ans.sources, "mode": ans.mode}


@router.api_route("/healthz", methods=["GET", "HEAD"], include_in_schema=False)  # uptime monitors send HEAD
def healthz():
    return {"status": "ok"}


@router.get("/readyz", include_in_schema=False)
def readyz():
    """Ready to take traffic: database reachable and migrated, rate limit store reachable."""
    checks = {}
    try:
        with session_scope() as s:
            s.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "fail"
    checks["rate_limit"] = f"ok ({limiter.store})" if limiter.healthy() else "fail"
    ok = all(v.startswith("ok") for v in checks.values())
    return JSONResponse({"status": "ok" if ok else "fail", **checks}, status_code=200 if ok else 503)
