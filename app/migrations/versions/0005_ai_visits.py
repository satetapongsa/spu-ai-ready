"""GEO counters for AI crawlers and AI referrals.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-16
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # a fresh database already has it: 0001 creates every table in the models
    if "ai_visits" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "ai_visits",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("day", sa.Date, nullable=False, index=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("agent", sa.String(40), nullable=False),
        sa.Column("path", sa.String(200), nullable=False),
        sa.Column("count", sa.Integer, nullable=False, server_default="0"),
        sa.UniqueConstraint("day", "kind", "agent", "path"),
    )


def downgrade() -> None:
    op.drop_table("ai_visits")
