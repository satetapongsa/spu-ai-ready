"""Business rules shared by the web app and the MCP server: applications, tokens, consent, audit."""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from . import config
from .integrations.admissions import get_backend
from . import assessment as quiz
from .models import (AccessToken, AdmissionRound, Application, ApplicationDocument, Assessment, AuditLog, Consent,
                     EmailToken, Faculty, OAuthCode, OAuthRefreshToken, OutboxEvent, Program, User, utcnow)
from . import apply_form
from .recommend import ProgramProfile, recommend
from .security import new_token, token_hash

PURPOSE_ADMISSION = "admission"

STATUS_TH = {"draft": "ฉบับร่าง ยังไม่ส่ง", "submitted": "ส่งแล้ว รอตอบรับ", "received": "รอตอบรับ",
             "acknowledged": "ได้รับใบสมัครแล้ว", "confirmed": "ยืนยันเอกสารเข้ารับการศึกษาแล้ว",
             "under_review": "กำลังพิจารณา", "accepted": "ผ่านการคัดเลือก", "rejected": "ไม่ผ่านการคัดเลือก",
             "waitlisted": "สำรอง", "docs_pending": "รอเอกสารเพิ่มเติม", "cancelled": "ยกเลิก"}
# the three steps an applicant sees: waiting -> application received -> documents confirmed for enrolment
STAGES = [("received", "รอตอบรับ"), ("acknowledged", "ได้รับใบสมัครแล้ว"),
          ("confirmed", "ยืนยันเอกสารเข้ารับการศึกษาแล้ว")]
STAGE_OF = {"submitted": 0, "received": 0, "acknowledged": 1, "under_review": 1, "accepted": 1, "waitlisted": 1,
            "docs_pending": 1, "confirmed": 2}
# statuses admissions staff may set, from each status (only when applications are reviewed in this platform);
# one step back is allowed so a wrong click can be undone
REVIEW_FLOW = {"submitted": {"acknowledged", "docs_pending", "rejected"},
               "received": {"acknowledged", "docs_pending", "rejected"},
               "acknowledged": {"received", "confirmed", "docs_pending", "under_review", "accepted", "rejected",
                                "waitlisted"},
               "docs_pending": {"acknowledged", "confirmed", "under_review", "rejected"},
               "under_review": {"acknowledged", "docs_pending", "accepted", "rejected", "waitlisted"},
               "accepted": {"confirmed", "under_review"}, "waitlisted": {"accepted", "rejected", "under_review"},
               "rejected": {"acknowledged"}, "confirmed": {"acknowledged"}}
MANAGE_ROLES = ("staff", "executive", "admin")


def allowed_statuses(role: str, current: str) -> set[str]:
    """Statuses a manager may set next. Admins may set any status (to fix mistakes or close a case by hand);
    others follow REVIEW_FLOW. Drafts stay the applicant's own."""
    if current == "draft":
        return set()
    if role != "admin" and not get_backend().reviews_here:
        return set()
    if role == "admin":
        return set(STATUS_TH) - {"draft", current}
    return set(REVIEW_FLOW.get(current, set()))


class RuleError(Exception):
    """A request that breaks a business rule; the message is safe to show to the user."""


def audit(s: Session, actor: str, action: str, target: str = "", **detail) -> None:
    s.add(AuditLog(actor=actor, action=action, target=target, detail=detail))


# --- consent ------------------------------------------------------------------
def has_consent(s: Session, user_id: int) -> bool:
    last = s.scalar(select(Consent).where(Consent.user_id == user_id, Consent.purpose == PURPOSE_ADMISSION)
                    .order_by(Consent.id.desc()).limit(1))
    return bool(last and last.accepted and last.version == config.CONSENT_VERSION)


def set_consent(s: Session, user: User, accepted: bool) -> None:
    s.add(Consent(user_id=user.id, purpose=PURPOSE_ADMISSION, version=config.CONSENT_VERSION, accepted=accepted))
    audit(s, f"user:{user.id}", "consent.accept" if accepted else "consent.withdraw")


# --- connector tokens -----------------------------------------------------------
def create_access_token(s: Session, user: User, name: str, days: int = 90) -> str:
    if not has_consent(s, user.id):
        raise RuleError("ต้องยินยอมให้ใช้ข้อมูลส่วนบุคคลเพื่อการรับสมัครก่อนสร้าง token")
    active = s.scalars(select(AccessToken).where(AccessToken.user_id == user.id, AccessToken.revoked_at.is_(None))).all()
    if len(active) >= 5:
        raise RuleError("มี token ที่ใช้งานอยู่ครบ 5 อันแล้ว กรุณายกเลิกอันเก่าก่อน")
    raw = new_token()
    s.add(AccessToken(user_id=user.id, name=name[:60] or "connector", token_hash=token_hash(raw), prefix=raw[:10],
                      expires_at=utcnow() + timedelta(days=days)))
    audit(s, f"user:{user.id}", "token.create", name=name[:60])
    return raw


def user_from_token(s: Session, raw: str | None) -> User | None:
    if not raw or not raw.startswith("spu_") or len(raw) > 100:
        return None
    t = s.scalar(select(AccessToken).where(AccessToken.token_hash == token_hash(raw)))
    if not t or t.revoked_at or t.expires_at < utcnow():
        return None
    user = s.get(User, t.user_id)
    if not user or user.deleted_at:
        return None
    t.last_used_at = utcnow()
    return user


def revoke_token(s: Session, user: User, token_id: int) -> None:
    t = s.get(AccessToken, token_id)
    if not t or t.user_id != user.id:
        raise RuleError("ไม่พบ token")
    if not t.revoked_at:
        t.revoked_at = utcnow()
        audit(s, f"user:{user.id}", "token.revoke", str(token_id))


# --- applications -------------------------------------------------------------
def clean_form(form: dict | None) -> dict:
    try:
        return apply_form.clean(form)
    except apply_form.FormError as e:
        raise RuleError(str(e))


def start_application(s: Session, user: User, program_id: int, round_id: int, form: dict | None = None,
                      actor: str = "web") -> tuple[Application, str]:
    """Create a draft and a one-time confirm link. Submitting is only possible by the user on the web."""
    if not has_consent(s, user.id):
        raise RuleError("ต้องยินยอมให้ใช้ข้อมูลส่วนบุคคลเพื่อการรับสมัครก่อน")
    prog = s.get(Program, program_id)
    if not prog or not prog.is_open:
        raise RuleError("ไม่พบหลักสูตรนี้ หรือหลักสูตรปิดรับสมัคร")
    rnd = s.get(AdmissionRound, round_id)
    now = utcnow()
    if not rnd or not (rnd.open_at <= now <= rnd.close_at):
        raise RuleError("รอบรับสมัครนี้ยังไม่เปิดหรือปิดไปแล้ว")
    data = clean_form(form)
    app = s.scalar(select(Application).where(Application.user_id == user.id, Application.program_id == program_id,
                                             Application.round_id == round_id))
    if app and app.status not in ("draft", "cancelled"):
        raise RuleError("ส่งใบสมัครหลักสูตรนี้ในรอบนี้ไปแล้ว")
    if app is None:
        app = Application(user_id=user.id, program_id=program_id, round_id=round_id, status="draft", form=data)
        s.add(app)
    else:  # the web form sends everything; a chat may send a few fields at a time
        if app.status == "cancelled":  # applying again after withdrawing starts a fresh draft, not the old record
            app.status_note, app.submitted_at, app.external_ref = "", None, None
        app.status = "draft"
        app.form = data if actor == "web" else {**(app.form or {}), **data}
    raw = new_token("cf_")
    app.confirm_token_hash = token_hash(raw)
    app.confirm_expires_at = now + timedelta(minutes=config.CONFIRM_LINK_MINUTES)
    s.flush()
    audit(s, f"user:{user.id}", "application.draft", str(app.id), via=actor)
    return app, f"{config.SITE_URL}/applications/confirm/{raw}"


def find_by_confirm_token(s: Session, user: User, raw: str) -> Application:
    app = s.scalar(select(Application).where(Application.confirm_token_hash == token_hash(raw or "")))
    if not app or app.user_id != user.id:
        raise RuleError("ลิงก์ยืนยันไม่ถูกต้อง")
    if app.status != "draft" or not app.confirm_expires_at or app.confirm_expires_at < utcnow():
        raise RuleError("ลิงก์ยืนยันหมดอายุหรือใช้ไปแล้ว กรุณาสร้างใบสมัครฉบับร่างใหม่")
    return app


def confirm_application(s: Session, user: User, raw: str) -> Application:
    """The user's own confirmation. The hand-off to the admissions system happens through the outbox,
    in the same transaction, so a submitted application is never lost if that system is down."""
    return _submit(s, user, find_by_confirm_token(s, user, raw), via="web")


def submit_draft(s: Session, user: User, app_id: int, via: str = "mcp") -> Application:
    """Submit from a chat: the AI app acts with the user's own OAuth sign-in and only after the user said yes.
    Same checks as the web: own draft, PDPA consent, round still open."""
    app = s.get(Application, app_id)
    if not app or app.user_id != user.id:
        raise RuleError("ไม่พบใบสมัคร")
    if app.status != "draft":
        raise RuleError(f"ใบสมัครนี้อยู่ในสถานะ {STATUS_TH.get(app.status, app.status)} ส่งซ้ำไม่ได้")
    if not has_consent(s, user.id):
        raise RuleError("ต้องยินยอมให้ใช้ข้อมูลส่วนบุคคลเพื่อการรับสมัครก่อน")
    now = utcnow()
    if not (app.round.open_at <= now <= app.round.close_at):
        raise RuleError("รอบรับสมัครนี้ปิดแล้ว")
    return _submit(s, user, app, via=via)


def _submit(s: Session, user: User, app: Application, via: str) -> Application:
    if config.REQUIRE_VERIFIED_EMAIL and not user.email_verified_at:
        raise RuleError("กรุณายืนยันอีเมลก่อนส่งใบสมัคร (ดูลิงก์ในอีเมล หรือกดส่งลิงก์ใหม่ที่หน้าบัญชี)")
    gaps = apply_form.missing(app.form or {})
    if gaps:
        raise RuleError("กรอกใบสมัครให้ครบก่อนส่ง ยังขาด: " + ", ".join(gaps))
    docs = missing_documents(s, app.id)
    if docs:
        raise RuleError("แนบเอกสารให้ครบก่อนส่ง (ไฟล์ PDF) ยังขาด: " + ", ".join(docs))
    app.status, app.submitted_at = "submitted", utcnow()
    app.confirm_token_hash, app.confirm_expires_at = None, None
    s.add(OutboxEvent(kind="application.submitted", aggregate_id=app.id, payload=submission_payload(user, app)))
    audit(s, f"user:{user.id}", "application.submit", str(app.id), via=via)
    return app


def submission_payload(user: User, app: Application) -> dict:
    return {"application_id": app.id, "submitted_at": app.submitted_at.isoformat().replace("+00:00", "Z"),
            "applicant": {"full_name": user.full_name, "email": user.email, **{k: v for k, v in app.form.items()}},
            "program": {"code": app.program.slug, "name_th": app.program.name_th},
            "round": {"id": app.round.id, "name": app.round.name},
            "consent": {"purpose": PURPOSE_ADMISSION, "version": config.CONSENT_VERSION}}


def submit_form(s: Session, user: User, program_id: int, round_id: int, form: dict, via: str) -> Application:
    """Save the whole form and send it in one step: the user pressed the final send button themself.
    Without the required files the form is kept as a draft (returned unsent) so nothing typed is lost."""
    app, _ = start_application(s, user, program_id, round_id, form, actor="web")
    if not apply_form.missing(app.form or {}) and missing_documents(s, app.id):  # a gap in the form is said first
        return app
    return _submit(s, user, app, via=via)


def form_prefill(s: Session, user: User, program_id: int | None = None, round_id: int | None = None) -> dict:
    """What the applicant typed last time: the draft for this program and round, else the newest application."""
    apps = my_applications(s, user)
    same = next((a for a in apps if a.program_id == program_id and a.round_id == round_id and a.form), None)
    latest = next((a for a in apps if a.form), None)
    src = same or latest
    return apply_form.usable_prefill(dict(src.form)) if src else {}


def stage_of(status: str) -> int | None:
    return STAGE_OF.get(status)


def manage_query(status: str = "", q: str = "", program_id: int | None = None):
    """All applications that were sent (drafts belong to the applicant), newest first, for admissions staff."""
    stmt = (select(Application).join(User, User.id == Application.user_id)
            .where(Application.status.not_in(["draft"]))
            .options(selectinload(Application.program), selectinload(Application.round)))
    if status:
        stmt = stmt.where(Application.status == status)
    if program_id:
        stmt = stmt.where(Application.program_id == program_id)
    if q:
        like = f"%{q.strip()[:80]}%"
        stmt = stmt.where(User.full_name.ilike(like) | User.email.ilike(like))
    return stmt.order_by(Application.updated_at.desc(), Application.id.desc())


def cancel_application(s: Session, user: User, app_id: int) -> Application:
    """The applicant withdraws an application at any time, sent or not, even after it was accepted.
    A hand-off that has not gone out yet is dropped so the admissions system never receives it."""
    app = s.get(Application, app_id)
    if not app or app.user_id != user.id:
        raise RuleError("ไม่พบใบสมัคร")
    if app.status == "cancelled":
        raise RuleError("ใบสมัครนี้ยกเลิกไปแล้ว")
    old = app.status
    app.status, app.confirm_token_hash, app.confirm_expires_at = "cancelled", None, None
    app.status_note, app.updated_at = "ผู้สมัครยกเลิกเอง", utcnow()
    s.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id == app.id, OutboxEvent.status == "pending",
                                        OutboxEvent.kind == "application.submitted"))
    audit(s, f"user:{user.id}", "application.cancel", str(app.id), old=old)
    return app


def review_application(s: Session, staff: User, app_id: int, status: str, note: str) -> Application:
    if staff.role not in MANAGE_ROLES:
        raise RuleError("ไม่มีสิทธิ์")
    if not get_backend().reviews_here and staff.role != "admin":  # admins may still override by hand
        raise RuleError("ระบบเชื่อมกับระบบรับสมัครของมหาวิทยาลัยอยู่ สถานะต้องเปลี่ยนที่ระบบนั้น")
    app = s.get(Application, app_id)
    if not app:
        raise RuleError("ไม่พบใบสมัคร")
    if status not in allowed_statuses(staff.role, app.status):
        raise RuleError(f"เปลี่ยนจาก {STATUS_TH[app.status]} เป็น {STATUS_TH.get(status, status)} ไม่ได้")
    old, app.status, app.status_note = app.status, status, (note or "").strip()[:500]
    app.updated_at = utcnow()
    audit(s, f"user:{staff.id}", "application.review", str(app.id), old=old, new=status)
    return app


def delete_account(s: Session, user: User) -> None:
    """PDPA erasure: remove personal data, keep anonymous records that other tables point to."""
    now = utcnow()
    for t in s.scalars(select(AccessToken).where(AccessToken.user_id == user.id, AccessToken.revoked_at.is_(None))):
        t.revoked_at = now
    for r in s.scalars(select(OAuthRefreshToken).where(OAuthRefreshToken.user_id == user.id,
                                                       OAuthRefreshToken.revoked_at.is_(None))):
        r.revoked_at = now
    s.execute(delete(ApplicationDocument).where(ApplicationDocument.application_id.in_(
        select(Application.id).where(Application.user_id == user.id))))
    for a in s.scalars(select(Assessment).where(Assessment.user_id == user.id)):
        a.user_id = None  # the quiz answers hold no personal data; unlink them from the person
    for a in s.scalars(select(Application).where(Application.user_id == user.id)):
        if a.status == "draft":
            a.status = "cancelled"
        a.form, a.confirm_token_hash, a.confirm_expires_at = {}, None, None
    s.execute(delete(EmailToken).where(EmailToken.user_id == user.id))
    s.add(Consent(user_id=user.id, purpose=PURPOSE_ADMISSION, version=config.CONSENT_VERSION, accepted=False))
    user.email = f"deleted-{user.id}@invalid"
    user.full_name, user.password_hash, user.deleted_at = "บัญชีที่ลบแล้ว", "!", now
    audit(s, f"user:{user.id}", "user.delete")


def purge_application(s: Session, admin: User, app_id: int) -> None:
    """Admin only: remove one application and its files from the database for good (no anonymous copy kept)."""
    if admin.role != "admin":
        raise RuleError("ไม่มีสิทธิ์")
    app = s.get(Application, app_id)
    if not app:
        raise RuleError("ไม่พบใบสมัคร")
    s.execute(delete(ApplicationDocument).where(ApplicationDocument.application_id == app.id))
    s.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id == app.id, OutboxEvent.kind.like("application.%")))
    audit(s, f"user:{admin.id}", "application.purge", str(app.id), status=app.status)
    s.delete(app)


def purge_user(s: Session, admin: User, user_id: int) -> int:
    """Admin only: remove a person's data for good: applications, files, tokens and sign-in links are deleted,
    the name, email and password are wiped. The bare account row stays only because the PDPA consent history
    (append-only, the proof of consent) points to it; it holds no personal data. Quiz results stay, unlinked.
    Returns the number of applications removed."""
    if admin.role != "admin":
        raise RuleError("ไม่มีสิทธิ์")
    user = s.get(User, user_id)
    if not user:
        raise RuleError("ไม่พบผู้ใช้")
    if user.id == admin.id:
        raise RuleError("ลบบัญชีของตัวเองไม่ได้")
    if user.role == "admin":
        raise RuleError("ลบผู้ดูแลระบบไม่ได้ เปลี่ยนสิทธิ์เป็นอย่างอื่นก่อน")
    app_ids = list(s.scalars(select(Application.id).where(Application.user_id == user.id)))
    if app_ids:
        s.execute(delete(ApplicationDocument).where(ApplicationDocument.application_id.in_(app_ids)))
        s.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id.in_(app_ids),
                                            OutboxEvent.kind.like("application.%")))
        s.execute(delete(Application).where(Application.id.in_(app_ids)))
    for a in s.scalars(select(Assessment).where(Assessment.user_id == user.id)):
        a.user_id = None
    for model in (AccessToken, EmailToken, OAuthCode, OAuthRefreshToken):
        s.execute(delete(model).where(model.user_id == user.id))
    if not user.deleted_at:
        s.add(Consent(user_id=user.id, purpose=PURPOSE_ADMISSION, version=config.CONSENT_VERSION, accepted=False))
    user.email, user.full_name, user.password_hash = f"deleted-{user.id}@invalid", "บัญชีที่ลบแล้ว", "!"
    user.role, user.email_verified_at, user.deleted_at = "applicant", None, user.deleted_at or utcnow()
    audit(s, f"user:{admin.id}", "user.purge", str(user.id), applications=len(app_ids))
    return len(app_ids)


def my_applications(s: Session, user: User) -> list[Application]:
    return list(s.scalars(select(Application).where(Application.user_id == user.id)
                          .options(selectinload(Application.program), selectinload(Application.round))
                          .order_by(Application.id.desc())))


# --- read helpers ---------------------------------------------------------------
def program_profiles(s: Session) -> list[ProgramProfile]:
    progs = s.scalars(select(Program).options(selectinload(Program.skills), selectinload(Program.faculty)))
    return [ProgramProfile(p.id, p.slug, p.name_th, p.faculty.name_th, [k.skill for k in p.skills], p.summary,
                           p.careers, p.is_open) for p in progs]


def faculties_with_programs(s: Session) -> list[Faculty]:
    return list(s.scalars(select(Faculty).options(selectinload(Faculty.programs).selectinload(Program.skills))
                          .order_by(Faculty.id)))


def program_dict(p: Program) -> dict:
    return {"id": p.id, "slug": p.slug, "name_th": p.name_th, "name_en": p.name_en, "faculty": p.faculty.name_th,
            "degree": p.degree, "years": p.years, "tuition_per_term_thb": float(p.tuition_per_term),
            "summary": p.summary, "careers": p.careers, "skills": [k.skill for k in p.skills],
            "is_open": p.is_open, "url": f"{config.SITE_URL}/programs/{p.slug}"}


def round_dict(r: AdmissionRound) -> dict:
    now = utcnow()
    state = "open" if r.open_at <= now <= r.close_at else ("upcoming" if now < r.open_at else "closed")
    return {"id": r.id, "name": r.name, "year": r.year, "open_at": r.open_at.isoformat().replace("+00:00", "Z"),
            "close_at": r.close_at.isoformat().replace("+00:00", "Z"), "state": state, "requirements": r.requirements}


# --- application documents (proof files 1-4) ---------------------------------------------
DOC_KINDS = {"transcript": "ใบแสดงผลการเรียน (ปพ.1)", "photo": "รูปถ่ายหน้าตรง",
             "portfolio": "แฟ้มสะสมผลงาน / เกียรติบัตร", "other": "เอกสารอื่น ๆ"}
# must be attached, as PDF, before an application can be sent; the other two are optional (PDF, JPG or PNG)
REQUIRED_DOCS = ("transcript", "photo")
DOC_MAX_BYTES = 5 * 1024 * 1024
DOC_EDITABLE = ("draft", "submitted", "received", "docs_pending")
_MAGIC = ((b"%PDF-", "application/pdf"), (b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"))


def sniff_type(data: bytes) -> str | None:
    """File type from its first bytes; the name and the browser's content type prove nothing."""
    return next((t for magic, t in _MAGIC if data.startswith(magic)), None)


def safe_filename(name: str, content_type: str) -> str:
    base = re.split(r"[\\/]", name or "")[-1]
    base = re.sub(r"[^\w.\- ก-๙]", "_", base).strip(". ")[:100]
    ext = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}[content_type]
    stem = base.rsplit(".", 1)[0] if "." in base else base
    return (stem or "document") + ext


def _own_app(s: Session, user: User, app_id: int) -> Application:
    app = s.get(Application, app_id)
    if not app or app.user_id != user.id:
        raise RuleError("ไม่พบใบสมัคร")
    return app


def add_document(s: Session, user: User, app_id: int, kind: str, filename: str, data: bytes,
                 via: str = "web") -> ApplicationDocument:
    app = _own_app(s, user, app_id)
    if kind not in DOC_KINDS:
        raise RuleError("ประเภทเอกสารไม่ถูกต้อง: " + ", ".join(DOC_KINDS))
    if app.status not in DOC_EDITABLE:
        raise RuleError("ใบสมัครนี้อยู่ระหว่างพิจารณาแล้ว แนบเอกสารเพิ่มไม่ได้")
    if not data:
        raise RuleError("ไฟล์ว่าง")
    if len(data) > DOC_MAX_BYTES:
        raise RuleError("ไฟล์ใหญ่เกิน 5 MB")
    ctype = sniff_type(data)
    if kind in REQUIRED_DOCS and ctype != "application/pdf":
        raise RuleError(f"{DOC_KINDS[kind]} ต้องเป็นไฟล์ PDF เท่านั้น")
    if not ctype:
        raise RuleError("รองรับเฉพาะไฟล์ PDF, JPG หรือ PNG")
    doc = s.scalar(select(ApplicationDocument).where(ApplicationDocument.application_id == app.id,
                                                     ApplicationDocument.kind == kind))
    if doc is None:
        doc = ApplicationDocument(application_id=app.id, kind=kind)
        s.add(doc)
    doc.filename, doc.content_type, doc.size = safe_filename(filename, ctype), ctype, len(data)
    doc.sha256, doc.data, doc.uploaded_at = hashlib.sha256(data).hexdigest(), data, utcnow()
    s.flush()
    audit(s, f"user:{user.id}", "document.upload", str(app.id), kind=kind, size=len(data), via=via)
    return doc


def remove_document(s: Session, user: User, app_id: int, kind: str) -> None:
    app = _own_app(s, user, app_id)
    if app.status not in DOC_EDITABLE:
        raise RuleError("ใบสมัครนี้อยู่ระหว่างพิจารณาแล้ว แก้เอกสารไม่ได้")
    s.execute(delete(ApplicationDocument).where(ApplicationDocument.application_id == app.id,
                                                ApplicationDocument.kind == kind))
    audit(s, f"user:{user.id}", "document.remove", str(app.id), kind=kind)


def documents_of(s: Session, app_id: int) -> list[ApplicationDocument]:
    return list(s.scalars(select(ApplicationDocument).where(ApplicationDocument.application_id == app_id)
                          .order_by(ApplicationDocument.kind)))


def document_dict(d: ApplicationDocument) -> dict:
    return {"id": d.id, "kind": d.kind, "kind_th": DOC_KINDS.get(d.kind, d.kind), "filename": d.filename,
            "content_type": d.content_type, "size": d.size,
            "uploaded_at": d.uploaded_at.isoformat().replace("+00:00", "Z")}


def document_checklist(s: Session, app_id: int) -> list[dict]:
    have = {d.kind: d for d in documents_of(s, app_id)}
    return [{"kind": k, "kind_th": v, "uploaded": k in have, "required": k in REQUIRED_DOCS,
             "pdf_only": k in REQUIRED_DOCS,
             **({"file": document_dict(have[k])} if k in have else {})} for k, v in DOC_KINDS.items()]


def missing_documents(s: Session, app_id: int) -> list[str]:
    """Required files not attached yet, or attached before the PDF rule (an image): both must be (re)sent as PDF."""
    have = {d.kind: d.content_type for d in documents_of(s, app_id)}
    return [DOC_KINDS[k] for k in REQUIRED_DOCS if have.get(k) != "application/pdf"]


# --- major-fit assessment --------------------------------------------------------------------
def program_infos(s: Session) -> list[quiz.ProgramInfo]:
    progs = s.scalars(select(Program).options(selectinload(Program.skills), selectinload(Program.faculty)))
    return [quiz.ProgramInfo(p.id, p.slug, p.name_th, p.faculty.name_th, p.faculty.slug, [k.skill for k in p.skills],
                             p.is_open) for p in progs]


def recommend_programs(s: Session, interests: list[str], skills: list[str], career_goal: str | None,
                       limit: int = 5) -> list[dict]:
    """Free-text recommendation with the same interest ranking as the quiz; keyword matching only when no word
    maps to an interest."""
    vec = quiz.interests_from_text(interests, skills, career_goal)
    if any(vec.values()):
        return [{"program_id": m.program_id, "slug": m.slug, "name_th": m.name_th, "faculty": m.faculty,
                 "score": round(m.fit / 100, 2), "reasons": m.reasons}
                for m in quiz.rank_programs(vec, program_infos(s), limit)]
    return [r.__dict__ for r in recommend(program_profiles(s), interests, skills, career_goal, limit)]


def run_assessment(s: Session, raw: dict, user: User | None = None, source: str = "web") -> Assessment:
    """Score the answers, rank the open programs and keep the result (no name or contact details)."""
    answers = quiz.parse_answers(raw)
    vec = quiz.interest_vector(answers)
    scores = quiz.domain_scores(vec)
    ranking = [m.__dict__ for m in quiz.rank_programs(vec, program_infos(s))]
    scores = scores | {"_interests": quiz.top_interests(vec)}
    row = Assessment(public_id=secrets.token_urlsafe(12), user_id=user.id if user else None, source=source,
                     answers=answers.as_dict(), scores=scores, ranking=ranking)
    s.add(row)
    s.flush()
    return row


def assessment_dict(a: Assessment) -> dict:
    ranking = [r | {"url": f"{config.SITE_URL}/programs/{r['slug']}"} for r in a.ranking]
    return {"assessment_id": a.public_id, "created_at": a.created_at.isoformat().replace("+00:00", "Z"),
            "scores": [{"domain": d, "label": quiz.DOMAINS[d], "short": quiz.SHORT[d], "score": a.scores.get(d, 50)}
                       for d in quiz.D],
            "summary": quiz.summary(a.scores), "interests": a.scores.get("_interests", []),
            "top": ranking[:3], "also": ranking[3:],
            "result_url": f"{config.SITE_URL}/quiz/result/{a.public_id}"}


def find_assessment(s: Session, public_id: str) -> Assessment:
    a = s.scalar(select(Assessment).where(Assessment.public_id == (public_id or "")[:32]))
    if not a:
        raise RuleError("ไม่พบผลการประเมินนี้")
    return a
