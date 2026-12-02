"""First start: create tables, load sample data when empty, create the admin account, build AEO files."""
from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select

from . import aeo, config, seed_data
from .db import init_db, session_scope
from .knowledge import sync_program, upsert_document
from .models import AdmissionRound, Faculty, Program, ProgramSkill, User, utcnow
from .security import hash_password, password_problem

log = logging.getLogger("spu")


def seed_if_empty(s) -> bool:
    if s.scalar(select(func.count(Faculty.id))):
        return False
    fac = {}
    for slug, th, en, summary in seed_data.FACULTIES:
        fac[slug] = Faculty(slug=slug, name_th=th, name_en=en, summary=summary)
        s.add(fac[slug])
    s.flush()
    for slug, f, th, en, degree, years, tuition, summary, careers, skills in seed_data.PROGRAMS:
        p = Program(slug=slug, faculty=fac[f], name_th=th, name_en=en, degree=degree, years=years,
                    tuition_per_term=Decimal(tuition), summary=summary, careers=careers,
                    skills=[ProgramSkill(skill=k) for k in skills])
        s.add(p)
        s.flush()
        sync_program(s, p)
    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    for name, start, days, req in seed_data.ROUNDS:
        open_at = today + timedelta(days=start)
        s.add(AdmissionRound(year=open_at.year, name=name, open_at=open_at,
                             close_at=open_at + timedelta(days=days, seconds=-1), requirements=req))
    for url, title, content, public in seed_data.PAGES:
        upsert_document(s, url=url, title=title, content=content, source_type="page", is_public=public)
    log.info("sample data loaded")
    return True


def ensure_admin(s) -> None:
    if not (config.ADMIN_EMAIL and config.ADMIN_PASSWORD):
        log.info("ADMIN_EMAIL / ADMIN_PASSWORD not set: no admin account created")
        return
    if s.scalar(select(User).where(User.email == config.ADMIN_EMAIL)):
        return
    if password_problem(config.ADMIN_PASSWORD):
        log.warning("ADMIN_PASSWORD too weak: admin account not created")
        return
    s.add(User(email=config.ADMIN_EMAIL, password_hash=hash_password(config.ADMIN_PASSWORD),
               full_name="ผู้ดูแลระบบ", role="admin"))
    log.info("admin account created")


def run() -> None:
    init_db()
    with session_scope() as s:
        seed_if_empty(s)
        ensure_admin(s)
        aeo.rebuild_all(s)
