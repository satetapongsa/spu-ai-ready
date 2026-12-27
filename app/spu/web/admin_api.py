"""JSON API for the admin console in the React app (/admin): users and roles, logs, deleting personal data.

Admin role only, checked on every call. Every POST needs the CSRF header and is rate limited.
Deleting is permanent, so the request must repeat the target's email or application id.
"""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import aeo_audit, config, geo, provenance, services
from ..db import session_scope
from ..models import AeoFile, AiAnswer, Application, AuditLog, KbDocument, Program, ToolCall, User, ict, utcnow
from .api_v1 import _csrf, _iso, _user
from .common import rate_limit

router = APIRouter(prefix="/api/v1/admin", tags=["admin console"])
PAGE = 25
ROLE_TH = {"applicant": "ผู้สมัคร", "staff": "เจ้าหน้าที่รับสมัคร", "executive": "ผู้บริหาร", "admin": "ผู้ดูแลระบบ"}


def _admin(request: Request, s: Session) -> User:
    u = _user(request, s)
    if u.role != "admin":
        raise HTTPException(403, "หน้านี้สำหรับผู้ดูแลระบบเท่านั้น")
    return u


def _pages(total: int) -> int:
    return max(1, -(-total // PAGE))


# --- users and roles -----------------------------------------------------------------
@router.get("/users")
def users(request: Request, q: str = Query("", max_length=100), role: str = Query("", max_length=20),
          page: int = Query(1, ge=1, le=1000)):
    rate_limit(request, "admin", 120)
    with session_scope() as s:
        _admin(request, s)
        stmt = select(User).where(User.deleted_at.is_(None))  # erased accounts hold no personal data
        if q.strip():
            like = f"%{q.strip().lower()}%"
            stmt = stmt.where(or_(func.lower(User.email).like(like), func.lower(User.full_name).like(like)))
        if role in config.ROLES:
            stmt = stmt.where(User.role == role)
        total = s.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = s.scalars(stmt.order_by(User.id.desc()).offset((page - 1) * PAGE).limit(PAGE)).all()
        apps = dict(s.execute(select(Application.user_id, func.count()).where(Application.user_id.in_([u.id for u in rows]))
                              .group_by(Application.user_id)).all()) if rows else {}
        counts = dict(s.execute(select(User.role, func.count()).where(User.deleted_at.is_(None))
                                .group_by(User.role)).all())
        return {"users": [{"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role,
                           "verified": bool(u.email_verified_at), "deleted": bool(u.deleted_at),
                           "created_at": _iso(u.created_at), "applications": apps.get(u.id, 0)} for u in rows],
                "total": total, "page": page, "pages": _pages(total), "roles": ROLE_TH, "counts": counts}


class RoleIn(BaseModel):
    role: str = Field(max_length=20)


def _give_role(s: Session, admin: User, u: User | None, role: str) -> dict:
    if not u or u.deleted_at:
        raise HTTPException(404, "ไม่พบบัญชีนี้ ให้เจ้าของอีเมลสมัครสมาชิกก่อน")
    if role not in config.ROLES:
        raise HTTPException(400, "สิทธิ์ไม่ถูกต้อง")
    if u.id == admin.id:
        raise HTTPException(400, "เปลี่ยนสิทธิ์ของตัวเองไม่ได้ ให้ผู้ดูแลคนอื่นทำ")
    if u.role != role:
        services.audit(s, f"user:{admin.id}", "user.role", str(u.id), old=u.role, new=role)
        u.role = role
    return {"id": u.id, "email": u.email, "role": u.role}


@router.post("/users/{uid}/role")
def set_role(request: Request, uid: int, body: RoleIn):
    _csrf(request)
    rate_limit(request, "admin-write", 60)
    with session_scope() as s:
        admin = _admin(request, s)
        return _give_role(s, admin, s.get(User, uid), body.role)


class RoleByEmailIn(BaseModel):
    email: str = Field(max_length=254)
    role: str = Field(max_length=20)


@router.post("/roles")
def set_role_by_email(request: Request, body: RoleByEmailIn):
    """Give a role to an existing account by its email (the person signs up first)."""
    _csrf(request)
    rate_limit(request, "admin-write", 60)
    with session_scope() as s:
        admin = _admin(request, s)
        u = s.scalar(select(User).where(User.email == body.email.strip().lower()))
        return _give_role(s, admin, u, body.role)


class ConfirmIn(BaseModel):
    confirm: str = Field(max_length=254)


@router.post("/users/{uid}/delete")
def delete_user(request: Request, uid: int, body: ConfirmIn):
    _csrf(request)
    rate_limit(request, "admin-delete", 30)
    with session_scope() as s:
        admin = _admin(request, s)
        u = s.get(User, uid)
        if not u:
            raise HTTPException(404, "ไม่พบผู้ใช้")
        if body.confirm.strip().lower() != u.email.lower():
            raise HTTPException(400, "พิมพ์อีเมลของผู้ใช้ให้ตรงเพื่อยืนยันการลบ")
        try:
            n = services.purge_user(s, admin, uid)
        except services.RuleError as e:
            raise HTTPException(400, str(e))
    return {"ok": True, "applications_removed": n}


@router.post("/applications/{app_id}/delete")
def delete_application(request: Request, app_id: int, body: ConfirmIn):
    _csrf(request)
    rate_limit(request, "admin-delete", 30)
    if body.confirm.strip() != str(app_id):
        raise HTTPException(400, "พิมพ์เลขใบสมัครให้ตรงเพื่อยืนยันการลบ")
    with session_scope() as s:
        admin = _admin(request, s)
        try:
            services.purge_application(s, admin, app_id)
        except services.RuleError as e:
            raise HTTPException(400, str(e))
    return {"ok": True}


# --- logs ------------------------------------------------------------------------------
@router.get("/logs")
def logs(request: Request, kind: str = Query("audit", pattern="^(audit|tools)$"),
         action: Optional[str] = Query(None, max_length=40), page: int = Query(1, ge=1, le=1000)):
    rate_limit(request, "admin", 120)
    with session_scope() as s:
        _admin(request, s)
        if kind == "tools":
            stmt = select(ToolCall)
            if action:
                stmt = stmt.where(ToolCall.tool == action)
            total = s.scalar(select(func.count()).select_from(stmt.subquery())) or 0
            rows = s.scalars(stmt.order_by(ToolCall.id.desc()).offset((page - 1) * PAGE).limit(PAGE)).all()
            items = [{"id": c.id, "at": _iso(c.created_at), "tool": c.tool, "client": c.client, "query": c.query,
                      "results": c.result_count, "status": c.status, "ms": c.latency_ms} for c in rows]
            names = sorted(s.scalars(select(ToolCall.tool).distinct()))
        else:
            stmt = select(AuditLog)
            if action:
                stmt = stmt.where(AuditLog.action.like(f"{action.replace('%', '').replace('_', '')}%"))
            total = s.scalar(select(func.count()).select_from(stmt.subquery())) or 0
            rows = s.scalars(stmt.order_by(AuditLog.id.desc()).offset((page - 1) * PAGE).limit(PAGE)).all()
            ids = {int(r.actor[5:]) for r in rows if r.actor.startswith("user:") and r.actor[5:].isdigit()}
            who = dict(s.execute(select(User.id, User.email).where(User.id.in_(ids))).all()) if ids else {}
            items = [{"id": r.id, "at": _iso(r.created_at), "actor": r.actor,
                      "actor_email": who.get(int(r.actor[5:])) if r.actor[5:].isdigit() else None,
                      "action": r.action, "target": r.target, "detail": r.detail or {}} for r in rows]
            names = sorted({a.split(".")[0] for a in s.scalars(select(AuditLog.action).distinct())})
        return {"kind": kind, "items": items, "total": total, "page": page, "pages": _pages(total), "actions": names}


# --- AEO / GEO health ---------------------------------------------------------------------
@router.get("/geo")
def geo_overview(request: Request, days: int = Query(30, ge=1, le=365)):
    """Measured AI crawler and AI referral counts, plus how fresh the public data is. Nothing estimated."""
    rate_limit(request, "admin", 120)
    with session_scope() as s:
        _admin(request, s)
        files = [{"name": f.name, "built_at": _iso(f.built_at), "bytes": len(f.content.encode())}
                 for f in s.scalars(select(AeoFile).where(AeoFile.name != provenance.SYNC_STATE).order_by(AeoFile.name))]
        sitemap = s.get(AeoFile, "sitemap.xml")
        coverage = {
            "open_programs": s.scalar(select(func.count()).select_from(Program).where(Program.is_open.is_(True))) or 0,
            "public_pages": s.scalar(select(func.count()).select_from(KbDocument).where(
                KbDocument.is_public.is_(True), KbDocument.source_type == "page")) or 0,
            "sitemap_urls": sitemap.content.count("<loc>") if sitemap else 0,
            "faq": bool(s.scalar(select(KbDocument.id).where(KbDocument.url == "/pages/faq"))),
            "edge_counter": bool(config.EDGE_KEY),  # without the key the Worker's counts are refused
        }
        return {"traffic": geo.traffic_summary(s, days), "data": provenance.current(s), "files": files,
                "coverage": coverage, "site": config.SITE_URL}


@router.get("/geo/pages")
def geo_pages(request: Request):
    """AEO check of every sitemap page, and which standard questions have no good page on the site."""
    rate_limit(request, "admin-audit", 10)  # builds every page: heavier than the other calls
    with session_scope() as s:
        _admin(request, s)
        return {"pages": aeo_audit.audit(s), "gaps": geo.content_gaps(s), "site": config.SITE_URL}


class AnswerIn(BaseModel):
    question_id: str = Field(max_length=8)
    provider: str = Field(max_length=20)
    mode: Literal["no_mcp", "mcp"] = "no_mcp"
    model: str = Field("", max_length=40)
    answer: str = Field(min_length=1, max_length=20000)
    asked_on: Optional[date] = None


def _answer_dict(a: AiAnswer) -> dict:
    return {"id": a.id, "asked_on": a.asked_on.isoformat(), "provider": a.provider, "model": a.model, "mode": a.mode,
            "question_id": a.question_id, "preview": a.answer[:300], "mentions_spu": a.mentions_spu,
            "cites_official": a.cites_official, "cites_ours": a.cites_ours, "baht_checked": a.baht_checked,
            "baht_correct": a.baht_correct, "competitors": [c for c in a.competitors.split(",") if c]}


@router.get("/geo/answers")
def geo_answers(request: Request, page: int = Query(1, ge=1, le=1000)):
    rate_limit(request, "admin", 120)
    with session_scope() as s:
        _admin(request, s)
        fields = ("provider", "mode", "mentions_spu", "cites_official", "cites_ours", "baht_checked", "baht_correct",
                  "competitors")
        scored = [dict(zip(fields, row)) for row in s.execute(select(*(getattr(AiAnswer, f) for f in fields)))]
        asked = dict(s.execute(select(AiAnswer.question_id, func.count()).group_by(AiAnswer.question_id)).all())
        rows = s.scalars(select(AiAnswer).order_by(AiAnswer.id.desc()).offset((page - 1) * PAGE).limit(PAGE))
        return {"questions": [{"id": q, "lang": lang, "text": text, "answers": asked.get(q, 0)}
                              for q, lang, text, _topic in geo.QUESTIONS],
                "providers": geo.PROVIDERS, "summary": geo.summarize(scored),
                "items": [_answer_dict(a) for a in rows], "total": len(scored), "page": page,
                "pages": _pages(len(scored))}


@router.post("/geo/answers")
def add_geo_answer(request: Request, body: AnswerIn):
    """Score a pasted answer against the figures published now, and keep it."""
    _csrf(request)
    rate_limit(request, "admin-write", 30)
    today = ict(utcnow()).date()
    asked_on = body.asked_on or today
    if body.question_id not in geo.QUESTION_TOPIC or body.provider not in geo.PROVIDERS or asked_on > today:
        raise HTTPException(422, "คำถาม แอป หรือวันที่ไม่ถูกต้อง")
    if not body.answer.strip():
        raise HTTPException(422, "ยังไม่ได้วางคำตอบ")
    with session_scope() as s:
        admin = _admin(request, s)
        tuition, published = geo.figure_sets(s)
        score = geo.score_answer(body.answer, geo.known_for(body.question_id, tuition, published))
        row = AiAnswer(asked_on=asked_on, provider=body.provider, model=body.model.strip(), mode=body.mode,
                       question_id=body.question_id, answer=body.answer.strip(), mentions_spu=score.mentions_spu,
                       cites_official=score.cites_official, cites_ours=score.cites_ours,
                       baht_checked=score.baht_checked, baht_correct=score.baht_correct,
                       competitors=",".join(score.competitors)[:300])
        s.add(row)
        s.flush()
        services.audit(s, f"user:{admin.id}", "geo.answer.add", str(row.id), provider=row.provider,
                       question=row.question_id)
        return _answer_dict(row)


class DeleteAnswerIn(BaseModel):
    confirm: str = Field(max_length=20)


@router.post("/geo/answers/{answer_id}/delete")
def delete_geo_answer(request: Request, answer_id: int, body: DeleteAnswerIn):
    _csrf(request)
    rate_limit(request, "admin-write", 30)
    with session_scope() as s:
        admin = _admin(request, s)
        row = s.get(AiAnswer, answer_id)
        if not row:
            raise HTTPException(404, "ไม่พบคำตอบนี้")
        if body.confirm != str(answer_id):
            raise HTTPException(422, "ยืนยันไม่ตรงกับรายการ")
        services.audit(s, f"user:{admin.id}", "geo.answer.delete", str(answer_id), question=row.question_id)
        s.delete(row)
    return {"deleted": answer_id}
