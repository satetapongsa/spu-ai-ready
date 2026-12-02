"""Admin pages: dashboard, program data, knowledge base documents, AEO files and logs. Admin role only."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import aeo, services
from ..db import session_scope
from ..ingest import IngestError, fetch_page
from ..knowledge import sync_program, upsert_document
from ..models import AeoFile, Application, AuditLog, KbDocument, Program, ProgramSkill, ToolCall, User, utcnow
from .common import check_csrf, flash, rate_limit, render, require_admin

router = APIRouter(prefix="/admin")


def _go(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


@router.get("")
def dashboard(request: Request):
    with session_scope() as s:
        user = require_admin(request, s)
        since = utcnow() - timedelta(days=7)
        by_tool = s.execute(select(ToolCall.tool, func.count(), func.avg(ToolCall.latency_ms))
                            .where(ToolCall.created_at >= since).group_by(ToolCall.tool).order_by(func.count().desc())).all()
        unanswered = s.execute(select(ToolCall.query, func.count()).where(
            ToolCall.created_at >= since, ToolCall.tool == "search_spu_info", ToolCall.result_count == 0,
            ToolCall.query != "").group_by(ToolCall.query).order_by(func.count().desc()).limit(15)).all()
        apps = dict(s.execute(select(Application.status, func.count()).group_by(Application.status)).all())
        users = s.scalar(select(func.count(User.id)).where(User.role == "applicant"))
        return render(request, "admin/dashboard.html", user, by_tool=by_tool, unanswered=unanswered, apps=apps,
                      users=users)


@router.get("/programs")
def programs(request: Request):
    with session_scope() as s:
        user = require_admin(request, s)
        progs = s.scalars(select(Program).options(selectinload(Program.faculty)).order_by(Program.faculty_id, Program.id))
        return render(request, "admin/programs.html", user, programs=list(progs))


@router.get("/programs/{pid}")
def program_form(request: Request, pid: int):
    with session_scope() as s:
        user = require_admin(request, s)
        p = s.get(Program, pid)
        if not p:
            raise HTTPException(404)
        return render(request, "admin/program_edit.html", user, p=p, skills=", ".join(k.skill for k in p.skills))


@router.post("/programs/{pid}")
def program_save(request: Request, pid: int, name_th: str = Form(...), name_en: str = Form(...),
                 degree: str = Form(...), years: int = Form(...), tuition_per_term: str = Form(...),
                 summary: str = Form(""), careers: str = Form(""), skills: str = Form(""), is_open: str = Form(""),
                 csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_admin(request, s)
        p = s.get(Program, pid)
        if not p:
            raise HTTPException(404)
        try:
            tuition = Decimal(tuition_per_term.replace(",", ""))
            if not (0 <= tuition < Decimal("1000000")) or not (1 <= years <= 8):
                raise InvalidOperation
        except InvalidOperation:
            flash(request, "ค่าเล่าเรียนหรือจำนวนปีไม่ถูกต้อง", "error")
            return _go(f"/admin/programs/{pid}")
        p.name_th, p.name_en, p.degree = name_th.strip()[:200], name_en.strip()[:200], degree.strip()[:120]
        p.years, p.tuition_per_term = years, tuition
        p.summary, p.careers, p.is_open = summary.strip()[:2000], careers.strip()[:1000], is_open == "on"
        p.skills = [ProgramSkill(skill=k.strip()[:80]) for k in skills.split(",") if k.strip()][:20]
        p.updated_at = utcnow()
        s.flush()
        sync_program(s, p)
        aeo.rebuild_all(s)
        services.audit(s, f"user:{user.id}", "program.update", p.slug)
    flash(request, "บันทึกแล้ว และสร้างไฟล์ AEO ใหม่แล้ว")
    return _go("/admin/programs")


@router.get("/documents")
def documents(request: Request):
    with session_scope() as s:
        user = require_admin(request, s)
        docs = s.execute(select(KbDocument, func.count()).join(KbDocument.chunks, isouter=True)
                         .group_by(KbDocument.id).order_by(KbDocument.source_type, KbDocument.id)).all()
        return render(request, "admin/documents.html", user, docs=docs)


@router.post("/documents")
def document_add(request: Request, title: str = Form(...), slug: str = Form(...), content: str = Form(...),
                 is_public: str = Form(""), csrf: str = Form("")):
    check_csrf(request, csrf)
    slug = "".join(c for c in slug.lower().strip() if c.isalnum() or c == "-")[:60]
    with session_scope() as s:
        user = require_admin(request, s)
        if not slug or len(content.strip()) < 20:
            flash(request, "กรุณากรอก slug และเนื้อหาอย่างน้อย 20 ตัวอักษร", "error")
            return _go("/admin/documents")
        upsert_document(s, url=f"/pages/{slug}", title=title.strip()[:300], content=content.strip()[:50000],
                        source_type="page", is_public=is_public == "on")
        aeo.rebuild_all(s)
        services.audit(s, f"user:{user.id}", "document.save", slug)
    flash(request, "บันทึกเอกสารแล้ว")
    return _go("/admin/documents")


@router.post("/documents/import")
def document_import(request: Request, url: str = Form(...), csrf: str = Form("")):
    check_csrf(request, csrf)
    rate_limit(request, "ingest", 10)
    with session_scope() as s:
        user = require_admin(request, s)
        try:
            title, text = fetch_page(url)
        except IngestError as e:
            flash(request, str(e), "error")
            return _go("/admin/documents")
        upsert_document(s, url=url.strip()[:500], title=title, content=text[:50000], source_type="web", is_public=True)
        aeo.rebuild_all(s)
        services.audit(s, f"user:{user.id}", "document.import", url.strip()[:120])
    flash(request, "นำเข้าหน้าเว็บแล้ว")
    return _go("/admin/documents")


@router.post("/documents/{doc_id}/toggle")
def document_toggle(request: Request, doc_id: int, csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_admin(request, s)
        d = s.get(KbDocument, doc_id)
        if not d:
            raise HTTPException(404)
        upsert_document(s, url=d.url, title=d.title, content=d.content, source_type=d.source_type,
                        is_public=not d.is_public)
        aeo.rebuild_all(s)
        services.audit(s, f"user:{user.id}", "document.visibility", d.url, public=d.is_public)
    return _go("/admin/documents")


@router.get("/aeo")
def aeo_files(request: Request):
    with session_scope() as s:
        user = require_admin(request, s)
        return render(request, "admin/aeo.html", user, files=list(s.scalars(select(AeoFile).order_by(AeoFile.name))))


@router.post("/aeo/rebuild")
def aeo_rebuild(request: Request, csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_admin(request, s)
        aeo.rebuild_all(s)
        services.audit(s, f"user:{user.id}", "aeo.rebuild")
    flash(request, "สร้างไฟล์ AEO ใหม่แล้ว")
    return _go("/admin/aeo")


@router.get("/logs")
def logs(request: Request):
    with session_scope() as s:
        user = require_admin(request, s)
        calls = s.scalars(select(ToolCall).order_by(ToolCall.id.desc()).limit(100)).all()
        audits = s.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(100)).all()
        return render(request, "admin/logs.html", user, calls=calls, audits=audits)
