"""Major-fit assessments and application proof documents.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-08
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    # a fresh database already has both tables: 0001 creates every table in the models
    have = set(sa.inspect(op.get_bind()).get_table_names())
    if "assessments" not in have:
        op.create_table(
            "assessments",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("public_id", sa.String(32), nullable=False, unique=True),
            sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True, index=True),
            sa.Column("source", sa.String(10), nullable=False),
            sa.Column("answers", sa.JSON, nullable=False),
            sa.Column("scores", sa.JSON, nullable=False),
            sa.Column("ranking", sa.JSON, nullable=False),
            sa.Column("created_at", TS, nullable=False, index=True),
        )
    if "application_documents" not in have:
        op.create_table(
            "application_documents",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("application_id", sa.Integer, sa.ForeignKey("applications.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            sa.Column("kind", sa.String(20), nullable=False),
            sa.Column("filename", sa.String(120), nullable=False),
            sa.Column("content_type", sa.String(40), nullable=False),
            sa.Column("size", sa.Integer, nullable=False),
            sa.Column("sha256", sa.String(64), nullable=False),
            sa.Column("data", sa.LargeBinary, nullable=False),
            sa.Column("uploaded_at", TS, nullable=False),
            sa.UniqueConstraint("application_id", "kind", name="uq_application_document_kind"),
        )


def downgrade() -> None:
    op.drop_table("application_documents")
    op.drop_table("assessments")
