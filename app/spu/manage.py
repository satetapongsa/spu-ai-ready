"""Operations CLI. Run inside the app container: python -m spu.manage <command>

  migrate                  apply database migrations (alembic upgrade head)
  init                     migrate, load sample data if empty, create the admin from env, build AEO files
  serve                    init (waits for the database), then start the web server on $PORT
  reindex                  re-embed the knowledge base (after changing EMBEDDING_PROVIDER)
  rebuild-aeo              rebuild robots.txt, sitemap.xml, llms.txt, llms-full.txt
  set-role EMAIL ROLE      ROLE = applicant | staff | executive | admin
  import-catalog FILE      load faculties/programs from a JSON file exported from the university system
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from . import aeo, answers, bootstrap, config, indexnow, knowledge, spu_sync
from .db import session_scope
from .knowledge import reindex_all, sync_program
from .models import Faculty, Program, ProgramSkill, User

log = logging.getLogger("spu.manage")
ROOT = Path(__file__).resolve().parent.parent


def migrate() -> None:
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")


def init() -> None:
    migrate()
    with session_scope() as s:
        bootstrap.seed_if_empty(s)
        bootstrap.ensure_admin(s)
        knowledge.hide_private_documents(s)
        answers.write_faq(s)  # FAQ wording can change with a deploy, not only with a sync
        aeo.rebuild_all(s)
    log.info("init done")


def serve() -> None:
    """Start command for platforms without a pre-deploy step (Render free): init, then replace this process
    with uvicorn. Avoids shell quoting in the platform's start command."""
    for attempt in range(1, 11):
        try:
            init()
            break
        except Exception:
            if attempt == 10:
                raise
            log.exception("init failed (attempt %s/10), retrying in 6 s", attempt)
            time.sleep(6)
    try:  # tell search engines about the pages; never blocks the start for long
        with session_scope() as s:
            indexnow.submit_sitemap(s)
    except Exception:
        log.exception("IndexNow submit failed")
    port = os.getenv("PORT", "8300")
    workers = os.getenv("WEB_WORKERS", "1")
    args = ["uvicorn", "spu.web.main:app", "--host", "0.0.0.0", "--port", port, "--proxy-headers",
            "--forwarded-allow-ips", "*", "--workers", workers]
    log.info("starting web on port %s", port)
    os.execvp(args[0], args)


def set_role(email: str, role: str) -> None:
    if role not in config.ROLES:
        raise SystemExit("role must be one of: " + ", ".join(config.ROLES))
    with session_scope() as s:
        u = s.scalar(select(User).where(User.email == email.strip().lower(), User.deleted_at.is_(None)))
        if not u:
            raise SystemExit("no such user")
        u.role = role
        from .services import audit
        audit(s, "cli", "user.role", str(u.id), new=role)
    log.info("role updated")


def import_catalog(path: str) -> None:
    """JSON: {"faculties": [{"slug","name_th","name_en","summary",
              "programs": [{"slug","name_th","name_en","degree","years","tuition_per_term","summary","careers",
                            "skills": [...], "is_open": true}]}]}   Existing slugs are updated, nothing is deleted."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    n = 0
    with session_scope() as s:
        for f in data.get("faculties", []):
            fac = s.scalar(select(Faculty).where(Faculty.slug == f["slug"])) or Faculty(slug=f["slug"])
            fac.name_th, fac.name_en, fac.summary = f["name_th"][:200], f.get("name_en", "")[:200], f.get("summary", "")
            s.add(fac)
            s.flush()
            for p in f.get("programs", []):
                prog = s.scalar(select(Program).where(Program.slug == p["slug"])) or Program(slug=p["slug"])
                prog.faculty = fac
                prog.name_th, prog.name_en = p["name_th"][:200], p.get("name_en", "")[:200]
                prog.degree, prog.years = p.get("degree", "")[:120], int(p.get("years", 4))
                prog.tuition_per_term = Decimal(str(p["tuition_per_term"]))
                prog.summary, prog.careers = p.get("summary", ""), p.get("careers", "")
                prog.is_open = bool(p.get("is_open", True))
                prog.skills = [ProgramSkill(skill=str(k)[:80]) for k in p.get("skills", [])]
                s.add(prog)
                s.flush()
                sync_program(s, prog)
                n += 1
        aeo.rebuild_all(s)
    log.info("imported %s programs", n)


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(prog="python -m spu.manage")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("migrate", "init", "serve", "reindex", "rebuild-aeo", "indexnow", "spu-sync"):
        sub.add_parser(name)
    r = sub.add_parser("set-role")
    r.add_argument("email")
    r.add_argument("role")
    c = sub.add_parser("import-catalog")
    c.add_argument("file")
    a = ap.parse_args(argv)
    if a.cmd == "migrate":
        migrate()
    elif a.cmd == "init":
        init()
    elif a.cmd == "serve":
        serve()
    elif a.cmd == "reindex":
        with session_scope() as s:
            log.info("re-embedded %s chunks", reindex_all(s))
    elif a.cmd == "rebuild-aeo":
        with session_scope() as s:
            aeo.rebuild_all(s)
    elif a.cmd == "indexnow":
        with session_scope() as s:
            log.info("IndexNow: %s URLs sent", indexnow.submit_sitemap(s))
    elif a.cmd == "spu-sync":
        if spu_sync.run_once() is None:
            sys.exit(1)
    elif a.cmd == "set-role":
        set_role(a.email, a.role)
    elif a.cmd == "import-catalog":
        import_catalog(a.file)


if __name__ == "__main__":
    main(sys.argv[1:])
