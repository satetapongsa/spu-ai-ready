"""Database engine, session and schema setup (tables, extensions, append-only triggers)."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config

# Neon (and any PgBouncer in transaction mode): the "-pooler" host cannot keep server-side prepared statements
_connect_args = {"prepare_threshold": None} if "-pooler." in config.DATABASE_URL else {}
engine = create_engine(config.DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=5, pool_recycle=280,
                       connect_args=_connect_args)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


@contextmanager
def session_scope() -> Iterator[Session]:
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


APPEND_ONLY = ("tool_calls", "audit_logs", "consents")


def init_db() -> None:
    from . import models  # noqa: F401  (register tables)

    with engine.begin() as c:
        c.execute(text("SELECT pg_advisory_xact_lock(42001)"))
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        c.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        Base.metadata.create_all(c)
        c.execute(text("CREATE INDEX IF NOT EXISTS ix_kb_chunks_text_trgm ON kb_chunks USING gin (text gin_trgm_ops)"))
        c.execute(text("""
            CREATE OR REPLACE FUNCTION spu_append_only() RETURNS trigger AS $$
            BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME; END; $$ LANGUAGE plpgsql"""))
        for t in APPEND_ONLY:
            c.execute(text(f"DROP TRIGGER IF EXISTS {t}_append_only ON {t}"))
            c.execute(text(f"CREATE TRIGGER {t}_append_only BEFORE UPDATE OR DELETE ON {t} "
                           f"FOR EACH ROW EXECUTE FUNCTION spu_append_only()"))
