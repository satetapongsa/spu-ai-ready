"""Email verification, password reset and the executive role.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-11
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    # a fresh database already has all of it: 0001 creates every table and column in the models
    insp = sa.inspect(op.get_bind())
    cols = {c["name"] for c in insp.get_columns("users")}
    if "email_verified_at" not in cols:
        op.add_column("users", sa.Column("email_verified_at", TS, nullable=True))
    if "password_changed_at" not in cols:
        op.add_column("users", sa.Column("password_changed_at", TS, nullable=True))
    if "email_tokens" not in set(insp.get_table_names()):
        op.create_table(
            "email_tokens",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False, index=True),
            sa.Column("purpose", sa.String(10), nullable=False),
            sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
            sa.Column("created_at", TS, nullable=False),
            sa.Column("expires_at", TS, nullable=False),
            sa.Column("used_at", TS, nullable=True),
        )


def downgrade() -> None:
    op.drop_table("email_tokens")
    op.drop_column("users", "password_changed_at")
    op.drop_column("users", "email_verified_at")
