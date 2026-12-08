"""Admissions staff: review applications. Admin: user roles and the outbox to the admissions system."""
from __future__ import annotations

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from .. import services
from ..db import session_scope
from ..integrations.admissions import get_backend
from ..models import Application, AuditLog, OutboxEvent, Program, User, utcnow
from .common import check_csrf, flash, render, require_admin, require_staff

router = APIRouter()
PAGE = 25
ROLES = ("applicant", "staff", "admin")


def _go(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def _page(v: str | int | None) -> int:
    try:
        return max(1, min(int(v or 1), 10_000))
    except ValueError:
        return 1


@router.get("/staff/applications")
def applications(request: Request, status: str = "", program: str = "", page: str = "1"):
    p = _page(page)
    with session_scope() as s:
        user = require_staff(request, s)
        q = select(Application).where(Application.status != "draft")
        if status in services.STATUS_TH:
            q = q.where(Application.status == status)
        if program.isdigit():
            q = q.where(Application.program_id == int(program))
        total = s.scalar(select(func.count()).select_from(q.subquery()))
        rows = s.scalars(q.options(selectinload(Application.program), selectinload(Application.round))
                         .order_by(Application.submitted_at.desc().nulls_last(), Application.id.desc())
                         .offset((p - 1) * PAGE).limit(PAGE)).all()
        counts = dict(s.execute(select(Application.status, func.count()).group_by(Application.status)).all())
        programs = s.scalars(select(Program).order_by(Program.name_th)).all()
        return render(request, "staff/applications.html", user, apps=rows, counts=counts, programs=programs,
                      status=status, program=program, page=p, pages=max(1, -(-total // PAGE)), total=total,
                      status_th=services.STATUS_TH, reviews_here=get_backend().reviews_here)


@router.get("/staff/applications/{app_id}")
def application_detail(request: Request, app_id: int, status: str = "", note: str = ""):
    """status/note in the query only pre-fill the form (links from the staff MCP); saving still needs the POST."""
    with session_scope() as s:
        user = require_staff(request, s)
        app = s.get(Application, app_id)
        if not app or app.status == "draft":  # drafts are the applicant's private work
            return render(request, "error.html", user, 404, code=404, message="ไม่พบใบสมัคร")
        applicant = s.get(User, app.user_id)
        history = s.scalars(select(AuditLog).where(AuditLog.target == str(app.id),
                                                   AuditLog.action.like("application.%"))
                            .order_by(AuditLog.id)).all()
        services.audit(s, f"user:{user.id}", "application.view", str(app.id))
        next_statuses = sorted(services.REVIEW_FLOW.get(app.status, set()))
        return render(request, "staff/application.html", user, app=app, applicant=applicant, history=history,
                      documents=services.document_checklist(s, app.id), status_th=services.STATUS_TH, next_statuses=next_statuses,
                      reviews_here=get_backend().reviews_here,
                      pre_status=status if status in next_statuses else "", pre_note=note.strip()[:500])


@router.get("/staff/applications/{app_id}/documents/{kind}")
def document(request: Request, app_id: int, kind: str):
    from ..models import ApplicationDocument
    from .api_v1 import document_response

    with session_scope() as s:
        user = require_staff(request, s)
        app = s.get(Application, app_id)
        doc = s.scalar(select(ApplicationDocument).where(ApplicationDocument.application_id == app_id,
                                                         ApplicationDocument.kind == kind[:20]))
        if not app or app.status == "draft" or not doc:
            return render(request, "error.html", user, 404, code=404, message="ไม่พบเอกสาร")
        services.audit(s, f"user:{user.id}", "document.view", str(app.id), kind=doc.kind)
        return document_response(doc)


@router.post("/staff/applications/{app_id}/review")
def review(request: Request, app_id: int, status: str = Form(""), note: str = Form(""), csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_staff(request, s)
        try:
            services.review_application(s, user, app_id, status, note)
            flash(request, f"เปลี่ยนสถานะเป็น {services.STATUS_TH[status]} แล้ว")
        except services.RuleError as e:
            flash(request, str(e), "error")
    return _go(f"/staff/applications/{app_id}")


# --- admin: users -------------------------------------------------------------------
@router.get("/admin/users")
def users(request: Request, q: str = "", page: str = "1"):
    p, q = _page(page), q.strip()[:100]
    with session_scope() as s:
        admin = require_admin(request, s)
        stmt = select(User).where(User.deleted_at.is_(None))
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(User.email).like(like), func.lower(User.full_name).like(like)))
        total = s.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = s.scalars(stmt.order_by(User.id.desc()).offset((p - 1) * PAGE).limit(PAGE)).all()
        return render(request, "admin/users.html", admin, users=rows, q=q, page=p, pages=max(1, -(-total // PAGE)),
                      roles=ROLES)


@router.post("/admin/users/{uid}/role")
def set_role(request: Request, uid: int, role: str = Form(""), csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        admin = require_admin(request, s)
        u = s.get(User, uid)
        if not u or u.deleted_at or role not in ROLES:
            flash(request, "ไม่พบผู้ใช้หรือสิทธิ์ไม่ถูกต้อง", "error")
        elif u.id == admin.id:
            flash(request, "เปลี่ยนสิทธิ์ของตัวเองไม่ได้ ให้ผู้ดูแลคนอื่นทำ", "error")
        else:
            services.audit(s, f"user:{admin.id}", "user.role", str(u.id), old=u.role, new=role)
            u.role = role
            flash(request, f"เปลี่ยนสิทธิ์ {u.email} เป็น {role} แล้ว")
    return _go("/admin/users")


# --- admin: outbox ------------------------------------------------------------------
@router.get("/admin/integration")
def integration(request: Request):
    with session_scope() as s:
        admin = require_admin(request, s)
        counts = dict(s.execute(select(OutboxEvent.status, func.count()).group_by(OutboxEvent.status)).all())
        problems = s.scalars(select(OutboxEvent).where(or_(OutboxEvent.status == "failed", OutboxEvent.attempts > 0),
                                                       OutboxEvent.status != "sent")
                             .order_by(OutboxEvent.id.desc()).limit(50)).all()
        return render(request, "admin/integration.html", admin, counts=counts, problems=problems,
                      backend=get_backend().name)


@router.post("/admin/integration/{event_id}/retry")
def retry(request: Request, event_id: int, csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        admin = require_admin(request, s)
        ev = s.get(OutboxEvent, event_id)
        if ev and ev.status == "failed":
            ev.status, ev.attempts, ev.next_attempt_at = "pending", 0, utcnow()
            services.audit(s, f"user:{admin.id}", "outbox.retry", str(ev.id))
            flash(request, "ส่งซ้ำแล้ว worker จะส่งในรอบถัดไป")
    return _go("/admin/integration")
