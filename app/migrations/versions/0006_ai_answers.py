"""GEO: answers of AI apps to the standard questions.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-27
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # a fresh database already has it: 0001 creates every table in the models
    if "ai_answers" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "ai_answers",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("asked_on", sa.Date, nullable=False, index=True),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("model", sa.String(40), nullable=False, server_default=""),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("question_id", sa.String(8), nullable=False, index=True),
        sa.Column("answer", sa.Text, nullable=False),
        sa.Column("mentions_spu", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("cites_official", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("cites_ours", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("baht_checked", sa.Integer, nullable=False, server_default="0"),
        sa.Column("baht_correct", sa.Integer, nullable=False, server_default="0"),
        sa.Column("competitors", sa.String(300), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("ai_answers")
