"""Initial ClientOps AI enterprise schema with pgvector support.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.database import Base, EmbeddingVector  # noqa: F401
import app.models  # noqa: F401

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "postgresql":
        op.execute(
            sa.text(
                "CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_cosine "
                "ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 50)"
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("DROP INDEX IF EXISTS ix_document_chunks_embedding_cosine"))
    Base.metadata.drop_all(bind=bind)
