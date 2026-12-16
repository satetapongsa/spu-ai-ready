"""JSON API for the React web app (web/ folder, served from Cloudflare Pages).

The app calls /api/v1/* on its own domain; a Cloudflare Pages Function forwards those calls here, so the session
cookie is first-party and no CORS is needed. Same rules as the server-rendered pages:
- session cookie (httpOnly, SameSite=Lax, Secure in production), new session on sign-in
- every POST needs the X-CSRF-Token header from GET /api/v1/session, and a JSON body
- applicant data only for the signed-in owner; rate limits on sign-in, sign-up and deletion
"""
from __future__ import annotations

from urllib.parse import urlsplit

import hmac
from typing import Optional, Union

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import assessment as quiz
from .. import match as matcher
from .. import skills as skillcheck
from .. import accounts, apply_form, config, geo, mailer, provenance, services
from ..db import session_scope
from ..knowledge import KINDS, search
from ..models import AdmissionRound, Faculty, KbDocument, Program, ToolCall, User
from ..security import hash_password, limiter, password_problem, verify_or_dummy
from .. import spu_sync
from .. import aeo
from ..seo import program_faq
from ..seo import page_seo
from ..stats import QUIZ_TALLY, admissions_overview, mcp_usage
from .account import EMAIL
from .common import client_ip, csrf_token, current_user, rate_limit, start_session

router = APIRouter(prefix="/api/v1", tags=["web app"])


# --- helpers ---------------------------------------------------------------------
def _csrf(request: Request) -> None:
    sent = request.headers.get("x-csrf-token", "")
    tok = request.session.get("csrf")
    if not tok or not sent or not hmac.compare_digest(tok, sent):
        raise HTTPException(403, "CSRF token ไม่ถูกต้อง กรุณาโหลดหน้าใหม่")


def _user(request: Request, s: Session) -> User:
    u = current_user(request, s)
    if not u:
        raise HTTPException(401, "กรุณาเข้าสู่ระบบ")
    return u


def _user_dict(u: User | None) -> dict | None:
    if not u:
        return None
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role,
            "email_verified": bool(u.email_verified_at)}


def _rounds(s: Session) -> list[dict]:
    return [services.round_dict(r) for r in s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at))]


def _faculties(s: Session) -> list[dict]:
    return [{"slug": f.slug, "name_th": f.name_th, "name_en": f.name_en, "summary": f.summary,
             "programs": [services.program_dict(p) | {"faculty": f.name_th} for p in f.programs]}
            for f in services.faculties_with_programs(s)]


def _iso(t) -> str | None:
    return t.isoformat().replace("+00:00", "Z") if t else None


def _app_dict(a) -> dict:
    return {"id": a.id, "program": a.program.name_th, "program_slug": a.program.slug, "round": a.round.name,
            "program_id": a.program_id, "round_id": a.round_id,
            "status": a.status, "status_th": services.STATUS_TH.get(a.status, a.status),
            "stage": services.stage_of(a.status), "note": a.status_note, "reference": a.external_ref,
            "missing": apply_form.missing(a.form or {}) if a.status == "draft" else [],
            "created_at": _iso(a.created_at), "submitted_at": _iso(a.submitted_at), "updated_at": _iso(a.updated_at)}


FormDict = dict[str, Union[str, bool, int, float, None]]


def _form_of(body) -> dict:
    """The full form (new) or the three old fields (older clients)."""
    if len(body.form) > 60:
        raise HTTPException(422, "ข้อมูลในฟอร์มมากเกินไป")
    return body.form or {"school": body.school, "gpa": body.gpa, "phone": body.phone}


def _new_session(request: Request, uid: int) -> None:
    """Session for an account created in this request (its password has never changed)."""
    request.session.clear()  # no session fixation
    request.session["uid"] = uid
    request.session["pv"] = 0


# --- session and accounts -------------------------------------------------------------
@router.get("/session")
def session_info(request: Request):
    with session_scope() as s:
        u = current_user(request, s)
        return {"user": _user_dict(u), "csrf": csrf_token(request),
                "consent": services.has_consent(s, u.id) if u else False,
                "console_url": config.PUBLIC_BASE_URL if u and u.role in ("staff", "admin") else None,
                "can_manage": bool(u and u.role in services.MANAGE_ROLES)}


class RegisterIn(BaseModel):
    email: str = Field(max_length=254)
    full_name: str = Field(max_length=200)
    password: str = Field(max_length=200)


def _new_account(request: Request, s: Session, body: RegisterIn) -> User:
    """Checks shared by sign-up and quick apply; the caller starts the session after the commit."""
    if not limiter.hit(f"register:{client_ip(request)}", 5, 3600):
        raise HTTPException(429, "สมัครถี่เกินไป กรุณาลองใหม่ภายหลัง")
    email, full_name = body.email.strip().lower(), " ".join(body.full_name.split())
    if not EMAIL.match(email):
        raise HTTPException(400, "รูปแบบอีเมลไม่ถูกต้อง")
    if len(full_name) < 2:
        raise HTTPException(400, "กรุณากรอกชื่อ-นามสกุล")
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(400, problem)
    if s.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(400, "อีเมลนี้มีบัญชีอยู่แล้ว กรุณาเข้าสู่ระบบ")
    u = User(email=email, full_name=full_name, password_hash=hash_password(body.password), role="applicant")
    s.add(u)
    s.flush()
    services.audit(s, f"user:{u.id}", "user.register")
    return u


@router.post("/auth/register")
def register(request: Request, body: RegisterIn, background: BackgroundTasks):
    _csrf(request)
    with session_scope() as s:
        u = _new_account(request, s, body)
        mail = accounts.verification_mail(s, u)
        uid, out = u.id, _user_dict(u)
    if mail:
        background.add_task(mailer.send, *mail)  # after the commit, so the link already works
    _new_session(request, uid)
    return {"user": out, "csrf": csrf_token(request)}


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


@router.post("/auth/login")
def login(request: Request, body: LoginIn):
    _csrf(request)
    email = body.email.strip().lower()
    if not (limiter.hit(f"login:{client_ip(request)}", config.RATE_LOGIN_PER_15MIN, 900)
            and limiter.hit(f"login-email:{email}", config.RATE_LOGIN_PER_15MIN, 900)):
        raise HTTPException(429, "ลองเข้าสู่ระบบหลายครั้งเกินไป กรุณารอ 15 นาที")
    with session_scope() as s:
        u = s.scalar(select(User).where(User.email == email))
        if not verify_or_dummy(body.password, u.password_hash if u and not u.deleted_at else None):
            raise HTTPException(401, "อีเมลหรือรหัสผ่านไม่ถูกต้อง")
        services.audit(s, f"user:{u.id}", "user.login")
        out = _user_dict(u)
        start_session(request, u)
    return {"user": out, "csrf": csrf_token(request)}


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class EmailIn(BaseModel):
    email: str = Field(max_length=254)


class ResetIn(TokenIn):
    password: str = Field(max_length=200)


@router.post("/auth/verify/send")
def verify_send(request: Request, background: BackgroundTasks):
    """Send (again) the link that confirms the signed-in user's email address."""
    _csrf(request)
    with session_scope() as s:
        u = _user(request, s)
        if u.email_verified_at:
            return {"ok": True, "already": True}
        if not limiter.hit(f"verify-send:{u.id}", 3, 3600):
            raise HTTPException(429, "ส่งลิงก์ไปแล้วหลายครั้ง กรุณาตรวจกล่องจดหมาย (รวมถึงจดหมายขยะ) หรือรอ 1 ชั่วโมง")
        mail = accounts.verification_mail(s, u)
    if mail:
        background.add_task(mailer.send, *mail)
    return {"ok": True, "already": False}


@router.post("/auth/verify")
def verify_email(request: Request, body: TokenIn):
    _csrf(request)
    rate_limit(request, "verify", 20, 900)
    with session_scope() as s:
        try:
            u = accounts.verify(s, body.token)
        except accounts.LinkError as e:
            raise HTTPException(400, str(e))
        me = current_user(request, s)
        out = _user_dict(u) if me and me.id == u.id else None
    return {"ok": True, "user": out}


@router.post("/auth/forgot")
def forgot_password(request: Request, body: EmailIn, background: BackgroundTasks):
    """Always the same answer, whether or not the address has an account (no account discovery)."""
    _csrf(request)
    rate_limit(request, "forgot", 5, 3600)
    email = body.email.strip().lower()
    if EMAIL.match(email) and limiter.hit(f"forgot-email:{email}", 3, 3600):
        with session_scope() as s:
            mail = accounts.reset_mail(s, email)
        if mail:
            background.add_task(mailer.send, *mail)
    return {"ok": True}


@router.post("/auth/reset")
def reset_password(request: Request, body: ResetIn):
    _csrf(request)
    rate_limit(request, "reset", 10, 900)
    with session_scope() as s:
        try:
            accounts.reset_password(s, body.token, body.password)
        except accounts.LinkError as e:
            raise HTTPException(400, str(e))
    request.session.clear()  # sign in again with the new password
    return {"ok": True, "csrf": csrf_token(request)}


@router.post("/auth/logout")
def logout(request: Request):
    _csrf(request)
    request.session.clear()
    return {"user": None, "csrf": csrf_token(request)}


# --- public content -------------------------------------------------------------------
@router.get("/home")
def home(request: Request):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        st = provenance.current(s)
        return {"faculties": _faculties(s), "rounds": _rounds(s), "university": config.UNIVERSITY_NAME,
                "source": {"url": spu_sync.SOURCE, "synced_at": st["synced_at"]} if st["synced_at"] else None,
                "provenance": st}


@router.get("/programs/{slug}")
def program(request: Request, slug: str):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        p = s.scalar(select(Program).where(Program.slug == slug[:120])
                     .options(selectinload(Program.skills), selectinload(Program.faculty).selectinload(Faculty.programs)))
        if not p:
            raise HTTPException(404, "ไม่พบหลักสูตรนี้")
        related = [{"slug": o.slug, "name_th": o.name_th, "name_en": o.name_en, "summary": o.summary}
                   for o in p.faculty.programs if o.id != p.id and o.is_open]
        rounds = list(s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at)))
        faq = [{"q": q, "a": a} for q, a in program_faq(p, aeo.current_round(rounds))]
        st = provenance.current(s)
        return {"program": {**services.program_dict(p), "faculty_slug": p.faculty.slug}, "rounds": _rounds(s),
                "related": related, "faq": faq, "provenance": provenance.for_program(p, st)}


@router.get("/faculties/{slug}")
def faculty(request: Request, slug: str):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        f = s.scalar(select(Faculty).where(Faculty.slug == slug[:60])
                     .options(selectinload(Faculty.programs).selectinload(Program.skills)))
        if not f:
            raise HTTPException(404, "ไม่พบคณะนี้")
        return {"slug": f.slug, "name_th": f.name_th, "name_en": f.name_en, "summary": f.summary,
                "programs": [services.program_dict(p) for p in f.programs if p.is_open]}


@router.get("/admissions")
def admissions(request: Request):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        pages = s.execute(select(KbDocument.title, KbDocument.url).where(
            KbDocument.is_public.is_(True), KbDocument.source_type == "page").order_by(KbDocument.title)).all()
        return {"rounds": _rounds(s), "pages": [{"title": t, "url": u} for t, u in pages]}


@router.get("/pages/{slug}")
def page(request: Request, slug: str):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        d = s.scalar(select(KbDocument).where(KbDocument.url == f"/pages/{slug[:120]}", KbDocument.is_public.is_(True)))
        if not d:
            raise HTTPException(404, "ไม่พบหน้านี้")
        return {"title": d.title, "content": d.content, "updated_at": d.fetched_at.isoformat().replace("+00:00", "Z")}


@router.get("/search")
def search_api(request: Request, q: str = "", kind: Optional[str] = None):
    rate_limit(request, "search", config.RATE_PUBLIC_PER_MIN)
    q = q.strip()[:200]
    with session_scope() as s:
        hits = search(s, q, 8, kind if kind in KINDS else None) if q else []
        return {"query": q, "results": [h.__dict__ for h in hits]}


class RecommendIn(BaseModel):
    interests: list[str] = Field(default_factory=list, max_length=10)
    skills: list[str] = Field(default_factory=list, max_length=10)
    career_goal: str = Field("", max_length=100)


@router.post("/recommend")
def recommend_api(request: Request, body: RecommendIn):
    _csrf(request)
    rate_limit(request, "recommend", config.RATE_PUBLIC_PER_MIN)
    clean = lambda xs: [x.strip()[:60] for x in xs if x.strip()]  # noqa: E731
    with session_scope() as s:
        recs = services.recommend_programs(s, clean(body.interests), clean(body.skills), body.career_goal.strip() or None)
        return {"results": recs}


@router.get("/connect")
def connect_info():
    return {"mcp_public": config.MCP_PUBLIC_URL, "mcp_applicant": config.MCP_APPLICANT_URL,
            "llms_txt": f"{config.SITE_URL}/llms.txt"}


@router.get("/seo")
def seo(request: Request, path: str = "/", code: str | None = Query(None, max_length=200)):
    """Title, description, JSON-LD and plain HTML for one page; the edge worker puts it into index.html.
    code: answers from a /quiz?code= link, so the page shows that result without JavaScript."""
    rate_limit(request, "seo", config.RATE_PUBLIC_PER_MIN * 2)
    with session_scope() as s:
        return page_seo(s, path, code)


@router.get("/stats/mcp")
def mcp_stats(request: Request):
    """How many times AI platforms called each MCP tool (last 30 days). Aggregate counts only."""
    rate_limit(request, "stats", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        return mcp_usage(s)


# --- executive dashboard ---------------------------------------------------------------
@router.get("/exec/overview")
def exec_overview(request: Request, days: int = 30):
    """Totals and trends for executives (and admins). No names, contacts, documents or typed questions."""
    if days not in (7, 30, 90):
        raise HTTPException(400, "days ต้องเป็น 7, 30 หรือ 90")
    rate_limit(request, "exec", 30)
    with session_scope() as s:
        u = _user(request, s)
        if u.role not in config.EXEC_ROLES:
            raise HTTPException(403, "หน้านี้สำหรับผู้บริหาร ให้ผู้ดูแลระบบให้สิทธิ์ executive ก่อน")
        return admissions_overview(s, days)


# --- applicant area ---------------------------------------------------------------------
@router.get("/me")
def me(request: Request):
    with session_scope() as s:
        u = _user(request, s)
        programs = s.scalars(select(Program).where(Program.is_open.is_(True)).order_by(Program.name_th)).all()
        return {"user": _user_dict(u), "consent": services.has_consent(s, u.id),
                "applications": [_app_dict(a) | {"documents": services.document_checklist(s, a.id)}
                                 for a in services.my_applications(s, u)],
                "document_kinds": services.DOC_KINDS,
                "programs": [{"id": p.id, "name_th": p.name_th} for p in programs],
                "open_rounds": [r for r in _rounds(s) if r["state"] == "open"]}


@router.get("/me/statuses")
def my_statuses(request: Request):
    """Small and cheap, polled every few seconds by the applicant's page to show status changes right away."""
    rate_limit(request, "poll", 60)
    with session_scope() as s:
        u = _user(request, s)
        return {"applications": [{"id": a.id, "status": a.status, "status_th": services.STATUS_TH.get(a.status, a.status),
                                  "stage": services.stage_of(a.status), "note": a.status_note,
                                  "updated_at": _iso(a.updated_at)} for a in services.my_applications(s, u)]}


@router.get("/apply/form")
def apply_form_schema(request: Request):
    """The application form (sections, fields, choices) shared by the web and the chat form."""
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    return apply_form.schema() | {"stages": [label for _, label in services.STAGES]}


@router.get("/me/form")
def my_form(request: Request, program: Optional[int] = None, round: Optional[int] = None):
    """What this applicant typed before, to fill the form again (owner only, never cached)."""
    with session_scope() as s:
        u = _user(request, s)
        return {"form": services.form_prefill(s, u, program, round), "email": u.email}


class ConsentIn(BaseModel):
    accept: bool


@router.post("/me/consent")
def consent(request: Request, body: ConsentIn):
    _csrf(request)
    with session_scope() as s:
        services.set_consent(s, _user(request, s), body.accept)
    return {"consent": body.accept}


class ApplyIn(BaseModel):
    program_id: int
    round_id: int
    form: FormDict = {}
    school: str = Field("", max_length=200)
    gpa: str = Field("", max_length=4)
    phone: str = Field("", max_length=20)


@router.post("/me/applications")
def apply(request: Request, body: ApplyIn):
    _csrf(request)
    with session_scope() as s:
        u = _user(request, s)
        try:
            _, link = services.start_application(s, u, body.program_id, body.round_id, _form_of(body))
        except services.RuleError as e:
            raise HTTPException(400, str(e))
    return {"confirm_token": link.rsplit("/", 1)[1]}


class QuickApplyIn(ApplyIn):
    consent: bool
    account: Optional[RegisterIn] = None  # needed only when nobody is signed in


@router.post("/apply")
def quick_apply(request: Request, body: QuickApplyIn, background: BackgroundTasks):
    """One step from a quiz result to a draft: create the account (if needed), record consent, save the draft."""
    _csrf(request)
    if not body.consent:
        raise HTTPException(400, "กรุณายินยอมให้ใช้ข้อมูลเพื่อการรับสมัคร (PDPA) ก่อน")
    with session_scope() as s:
        u = current_user(request, s)
        created = u is None
        if created:
            if not body.account:
                raise HTTPException(400, "กรุณากรอกชื่อ อีเมล และตั้งรหัสผ่าน")
            u = _new_account(request, s, body.account)
        if not services.has_consent(s, u.id):
            services.set_consent(s, u, True)
        try:
            app, link = services.start_application(s, u, body.program_id, body.round_id, _form_of(body))
        except services.RuleError as e:  # session_scope rolls back the new account too
            raise HTTPException(400, str(e))
        uid, out, app_id = u.id, _user_dict(u), app.id
        docs = services.document_checklist(s, app.id)
        mail = accounts.verification_mail(s, u) if created else None
    if mail:
        background.add_task(mailer.send, *mail)
    if created:
        _new_session(request, uid)
    return {"user": out, "csrf": csrf_token(request), "application_id": app_id,
            "confirm_token": link.rsplit("/", 1)[1], "documents": docs}


@router.get("/applications/confirm/{token}")
def confirm_view(request: Request, token: str):
    with session_scope() as s:
        u = _user(request, s)
        try:
            a = services.find_by_confirm_token(s, u, token[:200])
        except services.RuleError as e:
            raise HTTPException(400, str(e))
        return {"application": _app_dict(a), "form": a.form}


class ConfirmIn(BaseModel):
    agree: bool


@router.post("/applications/confirm/{token}")
def confirm(request: Request, token: str, body: ConfirmIn):
    _csrf(request)
    if not body.agree:
        raise HTTPException(400, "กรุณาติ๊กยืนยันว่าข้อมูลถูกต้องก่อนส่ง")
    with session_scope() as s:
        u = _user(request, s)
        try:
            a = services.confirm_application(s, u, token[:200])
        except services.RuleError as e:
            raise HTTPException(400, str(e))
        return {"application": _app_dict(a)}


@router.post("/me/applications/{app_id}/cancel")
def cancel(request: Request, app_id: int):
    _csrf(request)
    with session_scope() as s:
        try:
            services.cancel_application(s, _user(request, s), app_id)
        except services.RuleError as e:
            raise HTTPException(400, str(e))
    return {"ok": True}


class DeleteIn(BaseModel):
    password: str = Field(max_length=200)


@router.post("/me/delete")
def delete_account(request: Request, body: DeleteIn):
    _csrf(request)
    if not limiter.hit(f"delete:{client_ip(request)}", 5, 900):
        raise HTTPException(429, "ลองหลายครั้งเกินไป กรุณารอ 15 นาที")
    with session_scope() as s:
        u = _user(request, s)
        if u.role == "admin":
            raise HTTPException(400, "บัญชีผู้ดูแลลบเองไม่ได้")
        if not verify_or_dummy(body.password, u.password_hash):
            raise HTTPException(400, "รหัสผ่านไม่ถูกต้อง")
        services.delete_account(s, u)
    request.session.clear()
    return {"ok": True}


# --- major-fit quiz (no sign-in needed) --------------------------------------------------------
@router.get("/quiz/questions")
def quiz_questions(request: Request):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    return {"questions": quiz.questions(), "domains": quiz.DOMAINS}


class QuizIn(BaseModel):
    answers: dict


@router.post("/quiz")
def quiz_submit(request: Request, body: QuizIn):
    _csrf(request)
    rate_limit(request, "quiz", config.RATE_PRIVATE_PER_MIN)
    with session_scope() as s:
        try:
            row = services.run_assessment(s, body.answers, current_user(request, s), source="web")
        except quiz.AnswerError as e:
            raise HTTPException(400, str(e))
        return services.assessment_dict(row)


@router.get("/quiz/result/{public_id}")
def quiz_result(request: Request, public_id: str):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        try:
            return services.assessment_dict(services.find_assessment(s, public_id))
        except services.RuleError as e:
            raise HTTPException(404, str(e))


# --- skill check: is the student ready for a program (no sign-in, nothing stored) ---------------
@router.get("/skills/test")
def skills_test(request: Request):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    return skillcheck.questions()


class SkillsIn(BaseModel):
    answers: dict
    program: str | None = Field(None, max_length=120)


@router.post("/skills/assess")
def skills_assess(request: Request, body: SkillsIn):
    _csrf(request)
    rate_limit(request, "quiz", config.RATE_PRIVATE_PER_MIN)
    with session_scope() as s:
        try:
            return skillcheck.evaluate(body.answers, services.program_infos(s), body.program)
        except quiz.AnswerError as e:
            raise HTTPException(400, str(e))


# --- find-my-faculty: likes + quick skill challenges in one quiz (no sign-in, nothing stored) --------
@router.get("/match/questions")
def match_questions(request: Request):
    rate_limit(request, "api", config.RATE_PUBLIC_PER_MIN)
    return matcher.questions()


@router.post("/match")
def match_submit(request: Request, body: SkillsIn):
    _csrf(request)
    rate_limit(request, "quiz", config.RATE_PRIVATE_PER_MIN)
    with session_scope() as s:
        try:
            out = matcher.evaluate(body.answers, services.program_infos(s), body.program)
        except quiz.AnswerError as e:
            raise HTTPException(400, str(e))
        # anonymous tally for the executive dashboard: the best-fit program and type only, no answers, no person
        first = out["top"][0]["slug"] if out["top"] else ""
        s.add(ToolCall(tool=QUIZ_TALLY, client="web", subject="", query=f"{first}|{out['type']['id']}"[:300],
                       result_count=len(out["top"]), status="ok"))
        return out


def _read_upload(file: UploadFile, limit: int) -> bytes:
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(400, f"ไฟล์ใหญ่เกิน {limit // (1024 * 1024)} MB")
    return data


@router.post("/quiz/transcript")
def quiz_transcript(request: Request, file: UploadFile = File(...)):
    """Reads grades from a transcript PDF in memory; the file is not stored."""
    _csrf(request)
    rate_limit(request, "transcript", config.RATE_PRIVATE_PER_MIN)
    try:
        grades, gpax = quiz.read_transcript(_read_upload(file, quiz.MAX_TRANSCRIPT_BYTES))
    except quiz.AnswerError as e:
        raise HTTPException(400, str(e))
    return {"grades": grades, "gpax": gpax}


# --- application documents (proof files 1-4) --------------------------------------------------
@router.post("/me/applications/{app_id}/documents")
def doc_upload(request: Request, app_id: int, kind: str = Form(..., max_length=20), file: UploadFile = File(...)):
    _csrf(request)
    rate_limit(request, "upload", config.RATE_PRIVATE_PER_MIN)
    data = _read_upload(file, services.DOC_MAX_BYTES)
    with session_scope() as s:
        u = _user(request, s)
        try:
            services.add_document(s, u, app_id, kind, file.filename or "", data)
        except services.RuleError as e:
            raise HTTPException(400, str(e))
        return {"documents": services.document_checklist(s, app_id)}


@router.post("/me/applications/{app_id}/documents/{kind}/delete")
def doc_delete(request: Request, app_id: int, kind: str):
    _csrf(request)
    with session_scope() as s:
        u = _user(request, s)
        try:
            services.remove_document(s, u, app_id, kind[:20])
        except services.RuleError as e:
            raise HTTPException(400, str(e))
        return {"documents": services.document_checklist(s, app_id)}


def document_response(doc) -> Response:
    """Always a download, never rendered inline, so an uploaded file cannot run in the site's origin."""
    return Response(doc.data, media_type=doc.content_type, headers={
        "Content-Disposition": f"attachment; filename=\"document-{doc.id}{doc.filename[doc.filename.rfind('.'):]}\"",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


@router.get("/me/applications/{app_id}/documents/{kind}")
def doc_download(request: Request, app_id: int, kind: str):
    from ..models import Application, ApplicationDocument

    with session_scope() as s:
        u = _user(request, s)
        app = s.get(Application, app_id)
        doc = s.scalar(select(ApplicationDocument).where(ApplicationDocument.application_id == app_id,
                                                         ApplicationDocument.kind == kind[:20])) if app else None
        if not app or app.user_id != u.id or not doc:
            raise HTTPException(404, "ไม่พบเอกสาร")
        return document_response(doc)


# --- admissions management (staff, executives, admins) -----------------------------------------------
MANAGE_PAGE = 25


def _manager(request: Request, s: Session) -> User:
    u = _user(request, s)
    if u.role not in services.MANAGE_ROLES:
        raise HTTPException(403, "หน้านี้สำหรับเจ้าหน้าที่รับสมัครและผู้บริหาร")
    return u


def _manage_row(a, user: User, viewer: User) -> dict:
    return _app_dict(a) | {"applicant": apply_form.full_name(a.form or {}) or user.full_name, "email": user.email,
                           "phone": (a.form or {}).get("phone", ""),
                           "next": sorted(services.allowed_statuses(viewer.role, a.status))}


@router.get("/manage/applications")
def manage_list(request: Request, status: str = Query("", max_length=20), q: str = Query("", max_length=80),
                program: Optional[int] = None, page: int = Query(1, ge=1, le=1000)):
    from sqlalchemy import func

    from ..models import Application

    rate_limit(request, "manage", 120)
    with session_scope() as s:
        viewer = _manager(request, s)
        stmt = services.manage_query(status, q, program)
        total = s.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        apps = s.scalars(stmt.offset((page - 1) * MANAGE_PAGE).limit(MANAGE_PAGE)).all()
        users = {u.id: u for u in s.scalars(select(User).where(User.id.in_({a.user_id for a in apps})))}
        counts = dict(s.execute(select(Application.status, func.count()).where(Application.status != "draft")
                                .group_by(Application.status)).all())
        latest = s.scalar(select(func.max(Application.updated_at)))
        return {"applications": [_manage_row(a, users[a.user_id], viewer) for a in apps], "total": total, "page": page,
                "pages": max(1, -(-total // MANAGE_PAGE)), "counts": counts, "version": _iso(latest),
                "status_th": services.STATUS_TH, "stages": services.STAGES,
                "reviews_here": services.get_backend().reviews_here}


@router.get("/manage/applications/{app_id}")
def manage_detail(request: Request, app_id: int):
    from ..models import Application

    with session_scope() as s:
        staff = _manager(request, s)
        a = s.get(Application, app_id)
        if not a or a.status == "draft":
            raise HTTPException(404, "ไม่พบใบสมัคร")
        services.audit(s, f"user:{staff.id}", "application.view", str(a.id))  # who looked at personal data
        return _manage_row(a, s.get(User, a.user_id), staff) | {
            "form": apply_form.labelled(a.form or {}), "faculty": a.program.faculty.name_th if a.program.faculty else "",
            "documents": services.document_checklist(s, a.id)}


class StatusIn(BaseModel):
    status: str = Field(max_length=20)
    note: str = Field("", max_length=500)


@router.post("/manage/applications/{app_id}/status")
def manage_status(request: Request, app_id: int, body: StatusIn):
    _csrf(request)
    rate_limit(request, "manage-write", 60)
    with session_scope() as s:
        staff = _manager(request, s)
        try:
            a = services.review_application(s, staff, app_id, body.status, body.note)
        except services.RuleError as e:
            raise HTTPException(400, str(e))
        return _manage_row(a, s.get(User, a.user_id), staff)


@router.get("/manage/applications/{app_id}/documents/{kind}")
def manage_document(request: Request, app_id: int, kind: str):
    from ..models import Application, ApplicationDocument

    with session_scope() as s:
        staff = _manager(request, s)
        app = s.get(Application, app_id)
        doc = s.scalar(select(ApplicationDocument).where(ApplicationDocument.application_id == app_id,
                                                         ApplicationDocument.kind == kind[:20])) if app else None
        if not app or app.status == "draft" or not doc:
            raise HTTPException(404, "ไม่พบเอกสาร")
        services.audit(s, f"user:{staff.id}", "document.download", str(app_id), kind=doc.kind)
        return document_response(doc)


# --- GEO counters (sent by the Cloudflare Worker) ------------------------------------------------
class GeoHitIn(BaseModel):
    user_agent: str = Field("", max_length=500)
    referer: str = Field("", max_length=500)
    path: str = Field(..., max_length=200)


@router.post("/geo/hit", include_in_schema=False)
def geo_hit(request: Request, body: GeoHitIn):
    """One request from an AI crawler or a visit referred by an AI app. Only the Worker may send it (EDGE_KEY);
    without the key nothing is counted, so counts cannot be pumped from outside. No IP is stored."""
    import hmac

    sent = request.headers.get("x-spu-edge-key", "")
    if not config.EDGE_KEY or not sent or not hmac.compare_digest(sent, config.EDGE_KEY):
        raise HTTPException(404)
    rate_limit(request, "geo", 600)
    hit = geo.classify(body.user_agent, body.referer, urlsplit(config.SITE_URL).netloc)
    path = geo.clean_path(body.path)
    if not hit or not path:
        return {"counted": False}
    with session_scope() as s:
        geo.record(s, hit[0], hit[1][:40], path)
    return {"counted": True, "kind": hit[0]}
