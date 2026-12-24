"""Shared web helpers: templates, current user, CSRF, flash messages, rate limits."""
from __future__ import annotations

import hmac
import secrets
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from .. import config
from ..accounts import session_stamp
from ..models import User, ict
from ..security import client_ip_from, limiter

BASE = Path(__file__).parent
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; font-src 'self'; "
       "form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
templates = Jinja2Templates(directory=str(BASE / "templates"))
templates.env.globals.update(config=config)


def baht(v) -> str:
    return f"{float(v):,.0f}"


def thdate(dt) -> str:
    dt = dt and ict(dt)
    months = "ม.ค. ก.พ. มี.ค. เม.ย. พ.ค. มิ.ย. ก.ค. ส.ค. ก.ย. ต.ค. พ.ย. ธ.ค.".split()
    return f"{dt.day} {months[dt.month - 1]} {dt.year + 543}" if dt else "-"


def thdatetime(dt) -> str:
    return f"{thdate(dt)} {ict(dt):%H:%M} น." if dt else "-"


templates.env.filters.update(baht=baht, thdate=thdate, thdatetime=thdatetime)


def client_ip(request: Request) -> str:
    return client_ip_from(request.headers, request.client.host if request.client else "unknown")


def csrf_token(request: Request) -> str:
    tok = request.session.get("csrf")
    if not tok:
        tok = secrets.token_urlsafe(32)
        request.session["csrf"] = tok
    return tok


def check_csrf(request: Request, sent: str) -> None:
    tok = request.session.get("csrf")
    if not tok or not sent or not hmac.compare_digest(tok, sent):
        raise HTTPException(status_code=403, detail="CSRF token ไม่ถูกต้อง กรุณาโหลดหน้าใหม่แล้วลองอีกครั้ง")


def flash(request: Request, message: str, kind: str = "ok") -> None:
    request.session.setdefault("flash", []).append([kind, message])


def current_user(request: Request, s: Session) -> User | None:
    uid = request.session.get("uid")
    user = s.get(User, uid) if isinstance(uid, int) else None
    if user is None or user.deleted_at:
        return None
    # a password change ends every session that started before it
    stamp = request.session.get("pv", 0)
    if user.password_changed_at and (not isinstance(stamp, int) or stamp < session_stamp(user)):
        return None
    return user


def start_session(request: Request, user: User) -> None:
    """Sign in: a fresh session (no fixation) that remembers when the password last changed."""
    request.session.clear()
    request.session["uid"] = user.id
    request.session["pv"] = session_stamp(user)


def require_user(request: Request, s: Session) -> User:
    user = current_user(request, s)
    if not user:
        raise HTTPException(status_code=303, headers={"Location": f"/login?next={request.url.path}"})
    return user


def require_admin(request: Request, s: Session) -> User:
    user = require_user(request, s)
    if user.role != "admin":
        raise HTTPException(status_code=404)
    return user


def require_staff(request: Request, s: Session) -> User:
    user = require_user(request, s)
    if user.role not in ("staff", "admin"):
        raise HTTPException(status_code=404)
    return user


def rate_limit(request: Request, scope: str, limit: int, window_s: int = 60) -> None:
    if not limiter.hit(f"{scope}:{client_ip(request)}", limit, window_s):
        raise HTTPException(status_code=429, detail="มีคำขอมากเกินไป กรุณารอสักครู่")


def render(request: Request, name: str, user: User | None = None, status_code: int = 200, **ctx):
    messages = request.session.pop("flash", [])
    return templates.TemplateResponse(request, name, {"user": user, "csrf": csrf_token(request), "messages": messages,
                                                      **ctx}, status_code=status_code)


def safe_next(path: str | None) -> str:
    """Only allow local redirects after login (no open redirect)."""
    if path and path.startswith("/") and not path.startswith("//") and "\\" not in path and path.isprintable():
        return path
    return "/me"
