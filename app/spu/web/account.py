"""Sign-up, sign-in, consent, connector tokens and applications for applicants."""
from __future__ import annotations

import re

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from .. import config, services
from ..db import session_scope
from ..models import AccessToken, AdmissionRound, Program, User
from ..security import hash_password, limiter, password_problem, verify_or_dummy
from .common import check_csrf, client_ip, current_user, flash, render, require_user, safe_next

router = APIRouter()
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[a-zA-Z]{2,24}$")


def _go(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


@router.get("/register")
def register_form(request: Request):
    return render(request, "register.html", None, form={})


@router.post("/register")
def register(request: Request, email: str = Form(""), full_name: str = Form(""), password: str = Form(""),
             csrf: str = Form("")):
    check_csrf(request, csrf)
    email, full_name = email.strip().lower()[:254], " ".join(full_name.split())[:200]
    if not limiter.hit(f"register:{client_ip(request)}", 5, 3600):
        return render(request, "register.html", None, 429, error="สมัครถี่เกินไป กรุณาลองใหม่ภายหลัง", form={})
    error = None
    if not EMAIL.match(email):
        error = "รูปแบบอีเมลไม่ถูกต้อง"
    elif len(full_name) < 2:
        error = "กรุณากรอกชื่อ-นามสกุล"
    else:
        error = password_problem(password)
    with session_scope() as s:
        if not error and s.scalar(select(User.id).where(User.email == email)):
            error = "อีเมลนี้ถูกใช้แล้ว"  # acceptable for a demo; production would send a verification email instead
        if error:
            return render(request, "register.html", None, 400, error=error, form={"email": email, "full_name": full_name})
        u = User(email=email, full_name=full_name, password_hash=hash_password(password), role="applicant")
        s.add(u)
        s.flush()
        services.audit(s, f"user:{u.id}", "user.register")
        uid = u.id
    request.session.clear()
    request.session["uid"] = uid
    flash(request, "สร้างบัญชีแล้ว")
    return _go("/me")


@router.get("/login")
def login_form(request: Request, next: str = "/me"):
    return render(request, "login.html", None, next=safe_next(next))


@router.post("/login")
def login(request: Request, email: str = Form(""), password: str = Form(""), next: str = Form("/me"),
          csrf: str = Form("")):
    check_csrf(request, csrf)
    email = email.strip().lower()[:254]
    allowed = limiter.hit(f"login:{client_ip(request)}", config.RATE_LOGIN_PER_15MIN, 900) and \
        limiter.hit(f"login-email:{email}", config.RATE_LOGIN_PER_15MIN, 900)
    if not allowed:
        return render(request, "login.html", None, 429, error="ลองเข้าสู่ระบบหลายครั้งเกินไป กรุณารอ 15 นาที",
                      next=safe_next(next))
    with session_scope() as s:
        u = s.scalar(select(User).where(User.email == email))
        if not verify_or_dummy(password, u.password_hash if u and not u.deleted_at else None):
            return render(request, "login.html", None, 401, error="อีเมลหรือรหัสผ่านไม่ถูกต้อง", next=safe_next(next))
        services.audit(s, f"user:{u.id}", "user.login")
        uid, role = u.id, u.role
    request.session.clear()  # new session on sign-in (no fixation)
    request.session["uid"] = uid
    home = {"admin": "/admin", "staff": "/staff/applications"}.get(role, "/me")
    return _go(home if safe_next(next) == "/me" else safe_next(next))


@router.post("/logout")
def logout(request: Request, csrf: str = Form("")):
    check_csrf(request, csrf)
    request.session.clear()
    return _go("/")


@router.get("/me")
def me(request: Request):
    with session_scope() as s:
        user = require_user(request, s)
        tokens = s.scalars(select(AccessToken).where(AccessToken.user_id == user.id).order_by(AccessToken.id.desc()))
        programs = s.scalars(select(Program).where(Program.is_open.is_(True)).order_by(Program.name_th)).all()
        rounds = [services.round_dict(r) for r in s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at))]
        new_token = request.session.pop("new_token", None)
        return render(request, "me.html", user, consent=services.has_consent(s, user.id), tokens=list(tokens),
                      status_th=services.STATUS_TH,
                      apps=services.my_applications(s, user), programs=programs,
                      open_rounds=[r for r in rounds if r["state"] == "open"], new_token=new_token)


@router.post("/me/consent")
def consent(request: Request, accept: str = Form(""), csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_user(request, s)
        services.set_consent(s, user, accept == "yes")
    flash(request, "บันทึกความยินยอมแล้ว" if accept == "yes" else "ถอนความยินยอมแล้ว")
    return _go("/me")


@router.post("/me/tokens")
def create_token(request: Request, name: str = Form("connector"), csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_user(request, s)
        try:
            raw = services.create_access_token(s, user, " ".join(name.split())[:60])
        except services.RuleError as e:
            flash(request, str(e), "error")
            return _go("/me")
    request.session["new_token"] = raw  # shown once on the next page, then removed
    return _go("/me#tokens")


@router.post("/me/tokens/{token_id}/revoke")
def revoke(request: Request, token_id: int, csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_user(request, s)
        try:
            services.revoke_token(s, user, token_id)
            flash(request, "ยกเลิก token แล้ว")
        except services.RuleError as e:
            flash(request, str(e), "error")
    return _go("/me#tokens")


@router.post("/me/applications")
def new_application(request: Request, program_id: int = Form(...), round_id: int = Form(...), school: str = Form(""),
                    gpa: str = Form(""), phone: str = Form(""), csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_user(request, s)
        try:
            _, link = services.start_application(s, user, program_id, round_id,
                                                 {"school": school, "gpa": gpa, "phone": phone})
        except services.RuleError as e:
            flash(request, str(e), "error")
            return _go("/me#apply")
    return _go("/applications/confirm/" + link.rsplit("/", 1)[1])


@router.post("/me/applications/{app_id}/cancel")
def cancel_application(request: Request, app_id: int, csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_user(request, s)
        try:
            services.cancel_draft(s, user, app_id)
            flash(request, "ยกเลิกฉบับร่างแล้ว")
        except services.RuleError as e:
            flash(request, str(e), "error")
    return _go("/me#applications")


@router.post("/me/delete")
def delete_account(request: Request, password: str = Form(""), csrf: str = Form("")):
    check_csrf(request, csrf)
    if not limiter.hit(f"delete:{client_ip(request)}", 5, 900):
        flash(request, "ลองหลายครั้งเกินไป กรุณารอ 15 นาที", "error")
        return _go("/me#delete")
    with session_scope() as s:
        user = require_user(request, s)
        if user.role == "admin":
            flash(request, "บัญชีผู้ดูแลลบเองไม่ได้ ให้ผู้ดูแลคนอื่นเปลี่ยนสิทธิ์ก่อน", "error")
            return _go("/me#delete")
        if not verify_or_dummy(password, user.password_hash):
            flash(request, "รหัสผ่านไม่ถูกต้อง", "error")
            return _go("/me#delete")
        services.delete_account(s, user)
    request.session.clear()
    flash(request, "ลบบัญชีและข้อมูลส่วนบุคคลแล้ว")
    return _go("/")


@router.get("/applications/confirm/{token}")
def confirm_form(request: Request, token: str):
    with session_scope() as s:
        user = require_user(request, s)
        try:
            app = services.find_by_confirm_token(s, user, token)
        except services.RuleError as e:
            return render(request, "confirm.html", user, 400, error=str(e), app=None, token="")
        return render(request, "confirm.html", user, app=app, token=token, error=None)


@router.post("/applications/confirm/{token}")
def confirm(request: Request, token: str, agree: str = Form(""), csrf: str = Form("")):
    check_csrf(request, csrf)
    with session_scope() as s:
        user = require_user(request, s)
        if agree != "yes":
            flash(request, "กรุณาติ๊กยืนยันว่าข้อมูลถูกต้องก่อนส่ง", "error")
            return _go(f"/applications/confirm/{token}")
        try:
            services.confirm_application(s, user, token)
        except services.RuleError as e:
            flash(request, str(e), "error")
            return _go("/me")
    flash(request, "ส่งใบสมัครเรียบร้อยแล้ว")
    return _go("/me#applications")
