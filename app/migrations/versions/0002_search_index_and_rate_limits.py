"""HNSW vector index for search, and rate limit counters in PostgreSQL for hosts without Redis.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # UNLOGGED: counters are throw-away, skip the WAL for speed
    op.execute("""
        CREATE UNLOGGED TABLE IF NOT EXISTS rate_limits (
            bucket text PRIMARY KEY,
            count integer NOT NULL,
            expires_at timestamptz NOT NULL)""")
    op.execute("CREATE INDEX IF NOT EXISTS ix_rate_limits_expires ON rate_limits (expires_at)")
    # approximate nearest neighbour index: vector search stays fast as the knowledge base grows
    op.execute("CREATE INDEX IF NOT EXISTS ix_kb_chunks_embedding_hnsw ON kb_chunks "
               "USING hnsw (embedding vector_cosine_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_kb_documents_title_trgm ON kb_documents USING gin (title gin_trgm_ops)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_kb_documents_title_trgm")
    op.execute("DROP INDEX IF EXISTS ix_kb_chunks_embedding_hnsw")
    op.execute("DROP TABLE IF EXISTS rate_limits")
