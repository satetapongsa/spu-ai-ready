"""Business rules shared by the web app and the MCP server: applications, tokens, consent, audit."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import config
from .integrations.admissions import get_backend
from .models import (AccessToken, AdmissionRound, Application, AuditLog, Consent, Faculty, OAuthRefreshToken,
                     OutboxEvent, Program, User, utcnow)
from .recommend import ProgramProfile
from .security import new_token, token_hash

PURPOSE_ADMISSION = "admission"

STATUS_TH = {"draft": "ฉบับร่าง รอผู้สมัครยืนยัน", "submitted": "ส่งแล้ว รอส่งต่อระบบรับสมัคร",
             "received": "ระบบรับสมัครได้รับแล้ว", "under_review": "กำลังพิจารณา", "accepted": "ผ่านการคัดเลือก",
             "rejected": "ไม่ผ่านการคัดเลือก", "waitlisted": "สำรอง", "cancelled": "ยกเลิก"}
# statuses staff may set, from each status (only when applications are reviewed in this platform)
REVIEW_FLOW = {"received": {"under_review", "rejected"}, "under_review": {"accepted", "rejected", "waitlisted"},
               "waitlisted": {"accepted", "rejected"}}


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
FORM_FIELDS = {"school": 200, "gpa": 4, "phone": 20, "note": 500}


def clean_form(form: dict | None) -> dict:
    out = {}
    for k, limit in FORM_FIELDS.items():
        v = (form or {}).get(k)
        if v is not None and str(v).strip():
            out[k] = str(v).strip()[:limit]
    if "gpa" in out:
        try:
            g = float(out["gpa"])
        except ValueError:
            raise RuleError("GPA ต้องเป็นตัวเลข 0.00-4.00")
        if not 0 <= g <= 4:
            raise RuleError("GPA ต้องอยู่ระหว่าง 0.00-4.00")
        out["gpa"] = f"{g:.2f}"
    return out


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
    else:
        app.status, app.form = "draft", data or app.form
    raw = new_token("cf_")
    app.confirm_token_hash = token_hash(raw)
    app.confirm_expires_at = now + timedelta(minutes=config.CONFIRM_LINK_MINUTES)
    s.flush()
    audit(s, f"user:{user.id}", "application.draft", str(app.id), via=actor)
    return app, f"{config.PUBLIC_BASE_URL}/applications/confirm/{raw}"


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
    app = find_by_confirm_token(s, user, raw)
    app.status, app.submitted_at = "submitted", utcnow()
    app.confirm_token_hash, app.confirm_expires_at = None, None
    s.add(OutboxEvent(kind="application.submitted", aggregate_id=app.id, payload=submission_payload(user, app)))
    audit(s, f"user:{user.id}", "application.submit", str(app.id))
    return app


def submission_payload(user: User, app: Application) -> dict:
    return {"application_id": app.id, "submitted_at": app.submitted_at.isoformat().replace("+00:00", "Z"),
            "applicant": {"full_name": user.full_name, "email": user.email, **{k: v for k, v in app.form.items()}},
            "program": {"code": app.program.slug, "name_th": app.program.name_th},
            "round": {"id": app.round.id, "name": app.round.name},
            "consent": {"purpose": PURPOSE_ADMISSION, "version": config.CONSENT_VERSION}}


def cancel_draft(s: Session, user: User, app_id: int) -> None:
    app = s.get(Application, app_id)
    if not app or app.user_id != user.id:
        raise RuleError("ไม่พบใบสมัคร")
    if app.status != "draft":
        raise RuleError("ยกเลิกได้เฉพาะฉบับร่าง ใบสมัครที่ส่งแล้วกรุณาติดต่อฝ่ายรับสมัคร")
    app.status, app.confirm_token_hash, app.confirm_expires_at = "cancelled", None, None
    audit(s, f"user:{user.id}", "application.cancel", str(app.id))


def review_application(s: Session, staff: User, app_id: int, status: str, note: str) -> Application:
    if staff.role not in ("staff", "admin"):
        raise RuleError("ไม่มีสิทธิ์")
    if not get_backend().reviews_here:
        raise RuleError("ระบบเชื่อมกับระบบรับสมัครของมหาวิทยาลัยอยู่ สถานะต้องเปลี่ยนที่ระบบนั้น")
    app = s.get(Application, app_id)
    if not app:
        raise RuleError("ไม่พบใบสมัคร")
    if status not in REVIEW_FLOW.get(app.status, set()):
        raise RuleError(f"เปลี่ยนจาก {STATUS_TH[app.status]} เป็น {STATUS_TH.get(status, status)} ไม่ได้")
    old, app.status, app.status_note = app.status, status, note.strip()[:500]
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
    for a in s.scalars(select(Application).where(Application.user_id == user.id)):
        if a.status == "draft":
            a.status = "cancelled"
        a.form, a.confirm_token_hash, a.confirm_expires_at = {}, None, None
    s.add(Consent(user_id=user.id, purpose=PURPOSE_ADMISSION, version=config.CONSENT_VERSION, accepted=False))
    user.email = f"deleted-{user.id}@invalid"
    user.full_name, user.password_hash, user.deleted_at = "บัญชีที่ลบแล้ว", "!", now
    audit(s, f"user:{user.id}", "user.delete")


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
            "is_open": p.is_open, "url": f"{config.PUBLIC_BASE_URL}/programs/{p.slug}"}


def round_dict(r: AdmissionRound) -> dict:
    now = utcnow()
    state = "open" if r.open_at <= now <= r.close_at else ("upcoming" if now < r.open_at else "closed")
    return {"id": r.id, "name": r.name, "year": r.year, "open_at": r.open_at.isoformat().replace("+00:00", "Z"),
            "close_at": r.close_at.isoformat().replace("+00:00", "Z"), "state": state, "requirements": r.requirements}
