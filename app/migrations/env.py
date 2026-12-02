"""Alembic environment. New schema change: edit spu/models.py, then
    alembic revision --autogenerate -m "describe the change"   and review the generated file."""
from alembic import context
from sqlalchemy import text

from spu import models  # noqa: F401  (registers every table on Base.metadata)
from spu.db import Base, engine

target_metadata = Base.metadata


def run_migrations_online() -> None:
    with engine.connect() as conn:
        conn.execute(text("SELECT pg_advisory_lock(42001)"))  # several containers may start at once
        try:
            context.configure(connection=conn, target_metadata=target_metadata, compare_type=True)
            with context.begin_transaction():
                context.run_migrations()
            conn.commit()
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(42001)"))
            conn.commit()


if context.is_offline_mode():
    raise SystemExit("offline mode is not supported; run against a database")
run_migrations_online()
