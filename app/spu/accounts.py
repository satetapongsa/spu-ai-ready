"""Email verification and password reset.

Links carry a random token in the URL fragment (#t=...): fragments are never sent to a server or in a Referer
header, so the token does not end up in access logs. Only its SHA-256 is stored; a token works once, for a short
time, and asking for a new link kills the older ones of the same kind.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from . import config, mailer
from .models import AccessToken, EmailToken, OAuthRefreshToken, User, utcnow
from .security import hash_password, new_token, password_problem, token_hash
from .services import audit

VERIFY, RESET = "verify", "reset"
BAD_LINK = "ลิงก์ไม่ถูกต้อง หมดอายุ หรือใช้ไปแล้ว กรุณาขอลิงก์ใหม่"


class LinkError(ValueError):
    pass


def _issue(s: Session, user: User, purpose: str, ttl: timedelta) -> str:
    now = utcnow()
    s.execute(update(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose,
                                       EmailToken.used_at.is_(None)).values(used_at=now))
    raw = new_token("e_")
    s.add(EmailToken(user_id=user.id, purpose=purpose, token_hash=token_hash(raw), created_at=now, expires_at=now + ttl))
    return raw


def _take(s: Session, raw: str, purpose: str) -> tuple[EmailToken, User]:
    """The live token and its user, marked used. Raises LinkError for anything else."""
    if not raw or len(raw) > 200:
        raise LinkError(BAD_LINK)
    tok = s.scalar(select(EmailToken).where(EmailToken.token_hash == token_hash(raw), EmailToken.purpose == purpose)
                   .with_for_update())
    now = utcnow()
    if not tok or tok.used_at or tok.expires_at <= now:
        raise LinkError(BAD_LINK)
    user = s.get(User, tok.user_id)
    if not user or user.deleted_at:
        raise LinkError(BAD_LINK)
    tok.used_at = now
    return tok, user


def _link(path: str, raw: str) -> str:
    return f"{config.SITE_URL}{path}#t={raw}"


# --- what the routes call ------------------------------------------------------------------------------
def verification_mail(s: Session, user: User):
    """A new verification link for the user; returns the message to send after commit (None if already verified)."""
    if user.email_verified_at or user.deleted_at:
        return None
    raw = _issue(s, user, VERIFY, timedelta(hours=config.EMAIL_VERIFY_HOURS))
    link = _link("/verify-email", raw)
    audit(s, f"user:{user.id}", "email.verify.sent")
    return mailer.build(user.email, "ยืนยันอีเมลของคุณ | SPU AI Ready",
                        f"สวัสดีคุณ{user.full_name} กดปุ่มด้านล่างเพื่อยืนยันว่าอีเมลนี้เป็นของคุณ",
                        "ยืนยันอีเมล", link,
                        f"ลิงก์ใช้ได้ {config.EMAIL_VERIFY_HOURS} ชั่วโมง ถ้าคุณไม่ได้สมัคร ไม่ต้องทำอะไร"), link


def verify(s: Session, raw: str) -> User:
    _, user = _take(s, raw, VERIFY)
    user.email_verified_at = user.email_verified_at or utcnow()
    audit(s, f"user:{user.id}", "email.verified")
    return user


def reset_mail(s: Session, email: str):
    """Message + link for a reset, or None when no live account has this address (the caller answers the same)."""
    user = s.scalar(select(User).where(User.email == email.strip().lower(), User.deleted_at.is_(None)))
    if not user:
        return None
    raw = _issue(s, user, RESET, timedelta(minutes=config.PASSWORD_RESET_MINUTES))
    link = _link("/reset-password", raw)
    audit(s, f"user:{user.id}", "password.reset.sent")
    return mailer.build(user.email, "ตั้งรหัสผ่านใหม่ | SPU AI Ready",
                        "มีคำขอตั้งรหัสผ่านใหม่สำหรับบัญชีนี้ กดปุ่มด้านล่างเพื่อตั้งรหัสผ่านใหม่",
                        "ตั้งรหัสผ่านใหม่", link,
                        f"ลิงก์ใช้ได้ {config.PASSWORD_RESET_MINUTES} นาทีและใช้ได้ครั้งเดียว "
                        "ถ้าคุณไม่ได้ขอ ไม่ต้องทำอะไร รหัสผ่านเดิมยังใช้ได้"), link


def reset_password(s: Session, raw: str, password: str) -> User:
    problem = password_problem(password)
    if problem:
        raise LinkError(problem)  # checked before the token is spent, so a weak password does not burn the link
    _, user = _take(s, raw, RESET)
    now = utcnow()
    user.password_hash = hash_password(password)
    user.password_changed_at = now  # every session started before now stops working
    user.email_verified_at = user.email_verified_at or now  # the link reached this inbox: the address is real
    for t in s.scalars(select(AccessToken).where(AccessToken.user_id == user.id, AccessToken.revoked_at.is_(None))):
        t.revoked_at = now
    for r in s.scalars(select(OAuthRefreshToken).where(OAuthRefreshToken.user_id == user.id,
                                                       OAuthRefreshToken.revoked_at.is_(None))):
        r.revoked_at = now
    s.execute(update(EmailToken).where(EmailToken.user_id == user.id, EmailToken.used_at.is_(None)).values(used_at=now))
    audit(s, f"user:{user.id}", "password.reset")
    return user


def session_stamp(user: User) -> int:
    """Stored in the session at sign-in; a session with an older stamp than the last password change is dead."""
    at: datetime | None = user.password_changed_at
    return int(at.timestamp()) if at else 0
