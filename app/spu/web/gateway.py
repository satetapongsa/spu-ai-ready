"""API gateway for the MCP servers: /api/v1/gateway/*.

AI app -> MCP server -> this gateway -> business rules (services.py) -> PostgreSQL. The MCP tools never open the
database for their work; they call here, so a chat and the website share the same rules, limits and audit log.

Every call must carry X-Gateway-Key (shared secret between the web app and the MCP servers). Calls for a person
also carry that person's own bearer token (OAuth access token or personal token with the "applications" scope),
checked again here: the gateway never trusts a user id sent by the caller. X-Client-Subject is a hash the MCP
server makes from the user or IP, used only as the rate-limit key.
"""
from __future__ import annotations

import base64
import binascii
import hmac
import re
from typing import Literal, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import assessment as quiz
from .. import match as matcher
from .. import skills as skillcheck
from .. import apply_form, config, provenance, services
from ..db import session_scope
from ..knowledge import search
from ..models import AccessToken, AdmissionRound, Application, Faculty, Program, User
from ..security import limiter, token_hash

router = APIRouter(prefix="/api/v1/gateway", tags=["gateway"])
SUBJECT = re.compile(r"^[A-Za-z0-9:_.-]{1,80}$")


def gateway_caller(request: Request) -> str:
    """Checks the gateway key and returns the rate-limit subject."""
    key = request.headers.get("x-gateway-key", "")
    if not key or not hmac.compare_digest(key, config.GATEWAY_KEY):
        raise HTTPException(401, "gateway key ไม่ถูกต้อง")
    subject = request.headers.get("x-client-subject", "")
    return subject if SUBJECT.match(subject) else "anonymous"


def _limit(subject: str, scope: str, per_min: int) -> None:
    if not limiter.hit(f"gw:{scope}:{subject}", per_min, 60):
        raise HTTPException(429, "เรียกถี่เกินไป กรุณารอ 1 นาทีแล้วลองใหม่")


def _bearer_user(request: Request, s: Session, required: bool = True) -> User | None:
    auth = request.headers.get("authorization", "")
    raw = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    user = services.user_from_token(s, raw) if raw else None
    if user:
        row = s.scalar(select(AccessToken).where(AccessToken.token_hash == token_hash(raw)))
        if not row or config.OAUTH_SCOPE not in row.scope.split():
            user = None  # staff tokens are for the staff endpoint only
    if required and not user:
        raise HTTPException(401, f"ต้องเชื่อมต่อผ่าน {config.MCP_APPLICANT_URL} และเข้าสู่ระบบก่อน")
    return user


def _rule(e: Exception) -> HTTPException:
    return HTTPException(400, str(e))


def _site(url: str) -> str:
    return url if url.startswith("http") else config.SITE_URL + url


# --- public data (MCP resources and public tools) ------------------------------------------
@router.get("/faculties")
def faculties(subject: str = Depends(gateway_caller), faculty: Optional[str] = None):
    _limit(subject, "read", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        facs = services.faculties_with_programs(s)
        if faculty:
            f = faculty.strip().lower()[:60]
            facs = [x for x in facs if f in (x.slug, x.name_th.lower(), x.name_en.lower()) or f in x.name_th.lower()]
        st = provenance.current(s)
        return {"provenance": provenance.for_list(st, "programs", "tuition"), "note": provenance.note(st), "faculties": [
            {"slug": x.slug, "name_th": x.name_th, "name_en": x.name_en, "url": f"{config.SITE_URL}/faculties/{x.slug}",
             "programs": [{"id": p.id, "slug": p.slug, "name_th": p.name_th, "name_en": p.name_en, "degree": p.degree,
                           "tuition_per_term_thb": float(p.tuition_per_term),
                           "url": f"{config.SITE_URL}/programs/{p.slug}"} for p in x.programs if p.is_open]}
            for x in facs]}


@router.get("/programs/{key}")
def program(key: str, subject: str = Depends(gateway_caller)):
    _limit(subject, "read", config.RATE_PUBLIC_PER_MIN)
    key = key.strip()[:80]
    with session_scope() as s:
        q = select(Program).options(selectinload(Program.skills), selectinload(Program.faculty))
        p = s.scalar(q.where(Program.id == int(key)) if key.isdigit() else q.where(Program.slug == key))
        if not p:
            raise HTTPException(404, "ไม่พบหลักสูตรนี้ ใช้ list_programs เพื่อดู id หรือ slug")
        st = provenance.current(s)
        return {"program": services.program_dict(p), "provenance": provenance.for_program(p, st),
                "note": provenance.note(st)}


@router.get("/rounds")
def rounds(subject: str = Depends(gateway_caller)):
    _limit(subject, "read", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        st = provenance.current(s)
        return {"rounds": [{**services.round_dict(r), "provenance": provenance.for_round(r, st)}
                           for r in s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at))],
                "apply_url": f"{config.SITE_URL}/admissions", "provenance": provenance.for_list(st, "admissions"),
                "note": provenance.note(st)}


@router.get("/search")
def search_api(q: str, top_k: int = 5, category: Optional[Literal["program", "page", "web"]] = None,
               subject: str = Depends(gateway_caller)):
    _limit(subject, "search", config.RATE_PUBLIC_PER_MIN)
    q = q.strip()[:200]
    if len(q) < 2:
        raise HTTPException(400, "คำค้นสั้นเกินไป")
    with session_scope() as s:
        hits = search(s, q, max(1, min(top_k, 8)), category)
        st = provenance.current(s)
    return {"provenance": st, "note": provenance.note(st), "results": [{"title": h.title, "url": _site(h.url), "category": h.kind, "excerpt": h.text, "score": h.score}
                        for h in hits]}


class RecommendIn(BaseModel):
    interests: list[str] = Field(default_factory=list, max_length=10)
    skills: list[str] = Field(default_factory=list, max_length=10)
    career_goal: str = Field("", max_length=100)
    limit: int = Field(5, ge=3, le=5)


@router.post("/recommend")
def recommend_api(body: RecommendIn, subject: str = Depends(gateway_caller)):
    _limit(subject, "recommend", config.RATE_PUBLIC_PER_MIN)
    clean = lambda xs: [x.strip()[:60] for x in xs if x.strip()]  # noqa: E731
    interests, skills = clean(body.interests), clean(body.skills)
    if not interests and not skills:
        raise HTTPException(400, "ต้องมีความสนใจหรือทักษะอย่างน้อย 1 อย่าง ลองถามผู้ใช้เพิ่ม")
    with session_scope() as s:
        recs = services.recommend_programs(s, interests, skills, body.career_goal.strip() or None, body.limit)
    return {"recommendations": [{"program_id": r["program_id"], "name_th": r["name_th"], "faculty": r["faculty"],
                                 "score": r["score"], "reasons": r["reasons"],
                                 "url": f"{config.SITE_URL}/programs/{r['slug']}"} for r in recs]}


# --- major-fit assessment ----------------------------------------------------------------
@router.get("/assessment/questions")
def assessment_questions(subject: str = Depends(gateway_caller)):
    _limit(subject, "read", config.RATE_PUBLIC_PER_MIN)
    return {"questions": quiz.questions(), "domains": quiz.DOMAINS, "web_url": f"{config.SITE_URL}/quiz"}


class AssessIn(BaseModel):
    answers: dict


@router.post("/assessments")
def assess(request: Request, body: AssessIn, subject: str = Depends(gateway_caller)):
    _limit(subject, "assess", config.RATE_PRIVATE_PER_MIN)
    with session_scope() as s:
        user = _bearer_user(request, s, required=False)
        try:
            row = services.run_assessment(s, body.answers, user, source="mcp")
        except quiz.AnswerError as e:
            raise _rule(e)
        return services.assessment_dict(row)


@router.get("/assessments/{public_id}")
def assessment(public_id: str, subject: str = Depends(gateway_caller)):
    _limit(subject, "read", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        try:
            return services.assessment_dict(services.find_assessment(s, public_id))
        except services.RuleError as e:
            raise HTTPException(404, str(e))


# --- skill check (nothing is stored) ------------------------------------------------------
@router.get("/skills/test")
def skills_test(subject: str = Depends(gateway_caller)):
    _limit(subject, "read", config.RATE_PUBLIC_PER_MIN)
    return {**skillcheck.questions(), "web_url": f"{config.SITE_URL}/quiz"}


class SkillsIn(BaseModel):
    answers: dict
    program: str | None = Field(None, max_length=120)


@router.post("/skills/assess")
def skills_assess(body: SkillsIn, subject: str = Depends(gateway_caller)):
    _limit(subject, "assess", config.RATE_PRIVATE_PER_MIN)
    with session_scope() as s:
        try:
            out = skillcheck.evaluate(body.answers, services.program_infos(s), body.program)
        except quiz.AnswerError as e:
            raise _rule(e)
    for f in [*out["top"], *([out["target"]] if out["target"] else [])]:
        f["url"] = f"{config.SITE_URL}/programs/{f['slug']}"
    return out


# --- find-my-faculty quiz: likes + quick skill challenges (nothing is stored) -------------------------
@router.get("/match/questions")
def match_questions(subject: str = Depends(gateway_caller)):
    _limit(subject, "read", config.RATE_PUBLIC_PER_MIN)
    return {**matcher.questions(), "web_url": f"{config.SITE_URL}/quiz"}


@router.post("/match")
def match_submit(body: SkillsIn, subject: str = Depends(gateway_caller)):
    _limit(subject, "assess", config.RATE_PRIVATE_PER_MIN)
    with session_scope() as s:
        try:
            out = matcher.evaluate(body.answers, services.program_infos(s), body.program)
        except quiz.AnswerError as e:
            raise _rule(e)
    for f in [*out["top"], *([out["target"]] if out["target"] else [])]:
        f["url"] = f"{config.SITE_URL}/programs/{f['slug']}"
    out["result_url"] = config.SITE_URL + out["result_path"]  # the same result on the website
    return out


# --- the signed-in applicant (bearer token required) -------------------------------------------
def _app_out(s: Session, a: Application) -> dict:
    return {"application_id": a.id, "program": a.program.name_th, "round": a.round.name, "status": a.status,
            "status_th": services.STATUS_TH.get(a.status, a.status), "note": a.status_note or None,
            "reference": a.external_ref, "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "documents": services.document_checklist(s, a.id),
            "missing_documents": services.missing_documents(s, a.id) if a.status == "draft" else [],
            "upload_url": f"{config.SITE_URL}/me#app-{a.id}"}


@router.get("/me")
def me(request: Request, subject: str = Depends(gateway_caller)):
    _limit(subject, "me", config.RATE_PRIVATE_PER_MIN * 3)
    with session_scope() as s:
        u = _bearer_user(request, s)
        return {"full_name": u.full_name, "consent": services.has_consent(s, u.id),
                "consent_url": f"{config.SITE_URL}/me",
                "applications": [_app_out(s, a) for a in services.my_applications(s, u)]}


FormDict = dict[str, Union[str, bool, int, float, None]]


class StartIn(BaseModel):
    program_id: int = Field(ge=1)
    round_id: int = Field(ge=1)
    school: str = Field("", max_length=200)
    gpa: str = Field("", max_length=4)
    form: FormDict = {}


@router.post("/me/applications")
def start(request: Request, body: StartIn, subject: str = Depends(gateway_caller)):
    _limit(subject, "apply", config.RATE_PRIVATE_PER_MIN)
    with session_scope() as s:
        u = _bearer_user(request, s)
        try:
            if len(body.form) > 60:
                raise services.RuleError("ข้อมูลในฟอร์มมากเกินไป")
            form = {"school": body.school, "gpa": body.gpa, **body.form}
            app, link = services.start_application(s, u, body.program_id, body.round_id, form, actor="mcp")
        except services.RuleError as e:
            raise _rule(e)
        return {**_app_out(s, app), "confirm_url": link, "missing": apply_form.missing(app.form or {})}


@router.get("/me/form")
def form(request: Request, program: Optional[str] = None, subject: str = Depends(gateway_caller)):
    """Everything the form inside a chat needs: fields, open programs by faculty, open rounds, the applicant's
    earlier answers (prefill) and which program to select. The national ID is not part of the chat form."""
    _limit(subject, "me", config.RATE_PRIVATE_PER_MIN * 3)
    with session_scope() as s:
        u = _bearer_user(request, s)
        rounds = [services.round_dict(r) for r in s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at))]
        faculties = [{"name_th": f.name_th, "programs": [{"id": p.id, "slug": p.slug, "name_th": p.name_th}
                                                         for p in f.programs if p.is_open]}
                     for f in services.faculties_with_programs(s)]
        chosen = None
        if program:
            key = program.strip()[:80]
            chosen = s.scalar(select(Program).where(Program.slug == key)) if not key.isdigit() else s.get(Program, int(key))
        prefill = services.form_prefill(s, u)
        prefill.pop("national_id", None)
        return {**apply_form.schema(chat=True), "faculties": [f for f in faculties if f["programs"]],
                "rounds": [r for r in rounds if r["state"] == "open"], "prefill": prefill,
                "selected_program_id": chosen.id if chosen and chosen.is_open else None,
                "applicant": {"full_name": u.full_name, "email": u.email},
                "consent": services.has_consent(s, u.id), "manage_url": f"{config.SITE_URL}/me"}


class SubmitFormIn(BaseModel):
    program_id: int = Field(ge=1)
    round_id: int = Field(ge=1)
    form: FormDict
    consent: bool
    confirm: bool


@router.post("/me/applications/submit-form")
def submit_form(request: Request, body: SubmitFormIn, subject: str = Depends(gateway_caller)):
    """The final button of the form in a chat: save the whole form and send it. Only the person's own click
    reaches here (the tool is hidden from the model), and the gateway checks their sign-in again."""
    _limit(subject, "apply", config.RATE_PRIVATE_PER_MIN)
    if not body.confirm:
        raise HTTPException(400, "ต้องให้ผู้สมัครกดยืนยันก่อนส่ง")
    if len(body.form) > 60:
        raise HTTPException(422, "ข้อมูลในฟอร์มมากเกินไป")
    form = {k: v for k, v in body.form.items() if k != "national_id"}  # never sent through a chat
    with session_scope() as s:
        u = _bearer_user(request, s)
        try:
            if not services.has_consent(s, u.id):
                if not body.consent:
                    raise services.RuleError("กรุณายินยอมให้ใช้ข้อมูลเพื่อการรับสมัคร (PDPA) ก่อน")
                services.set_consent(s, u, True)
            app = services.submit_form(s, u, body.program_id, body.round_id, form, via="mcp-form")
        except services.RuleError as e:
            raise _rule(e)
        return {**_app_out(s, app), "manage_url": f"{config.SITE_URL}/me"}


class SubmitIn(BaseModel):
    confirm: bool


@router.post("/me/applications/{app_id}/submit")
def submit(request: Request, app_id: int, body: SubmitIn, subject: str = Depends(gateway_caller)):
    _limit(subject, "apply", config.RATE_PRIVATE_PER_MIN)
    if not body.confirm:
        raise HTTPException(400, "ต้องให้ผู้สมัครยืนยันก่อนส่ง")
    with session_scope() as s:
        u = _bearer_user(request, s)
        try:
            app = services.submit_draft(s, u, app_id, via="mcp")
        except services.RuleError as e:
            raise _rule(e)
        return _app_out(s, app)


class DocIn(BaseModel):
    kind: Literal["transcript", "photo", "portfolio", "other"]
    filename: str = Field(max_length=200)
    content_base64: str = Field(max_length=7_000_000)  # 5 MB file after decoding


@router.post("/me/applications/{app_id}/documents")
def upload(request: Request, app_id: int, body: DocIn, subject: str = Depends(gateway_caller)):
    _limit(subject, "upload", config.RATE_PRIVATE_PER_MIN)
    try:
        data = base64.b64decode(body.content_base64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(400, "content_base64 ไม่ใช่ base64")
    with session_scope() as s:
        u = _bearer_user(request, s)
        try:
            doc = services.add_document(s, u, app_id, body.kind, body.filename, data, via="mcp")
        except services.RuleError as e:
            raise _rule(e)
        return {"document": services.document_dict(doc), "documents": services.document_checklist(s, app_id)}


@router.get("/facts")
def facts(subject: str = Depends(gateway_caller)):
    """Small counts for the overview resource."""
    from sqlalchemy import func

    _limit(subject, "read", config.RATE_PUBLIC_PER_MIN)
    with session_scope() as s:
        return {"university": config.UNIVERSITY_NAME, "site": config.SITE_URL,
                "faculties": s.scalar(select(func.count()).select_from(Faculty)) or 0,
                "open_programs": s.scalar(select(func.count()).select_from(Program).where(Program.is_open.is_(True))) or 0,
                "provenance": (st := provenance.current(s)), "note": provenance.note(st)}
