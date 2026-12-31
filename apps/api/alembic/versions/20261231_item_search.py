"""Add the search tables of the registry items: their search text pointers and their vectors (D4b).

Revision ID: 20261231_item_search
Revises: 20261231_item_summary_model
Create Date: 2026-12-31

``document_search_text`` holds the pointer, the tsvectors and the content hash of each item text per locale; the text is
an R2 blob. ``document_embedding`` holds the vector of each item text per model and locale, the same width as the
candidate vectors. The downgrade drops both tables; the blobs stay in R2.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import HALFVEC
from sqlalchemy.dialects import postgresql

revision: str = "20261231_item_search"
down_revision: str | None = "20261231_item_summary_model"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EMBEDDING_DIM = 1024


def upgrade() -> None:
    """Create the search text table with its GIN indexes, and the embedding table with its HNSW index."""
    _create_search_text()
    _create_embedding()


def downgrade() -> None:
    """Drop the embedding table, then the search text table."""
    op.drop_table("document_embedding")
    op.drop_table("document_search_text")


def _create_search_text() -> None:
    """Create ``document_search_text``: one row per item and locale, with its pointer columns, not null."""
    op.create_table(
        "document_search_text",
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("document.id", ondelete="CASCADE"), nullable=False),
        sa.Column("locale", sa.String(16), nullable=False),
        sa.Column("tsv_native", postgresql.TSVECTOR(), nullable=False),
        sa.Column("tsv_simple", postgresql.TSVECTOR(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("text_storage_key", sa.String(255), nullable=False),
        sa.Column("text_content_sha256", sa.String(64), nullable=False),
        sa.Column("text_size_bytes", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("document_id", "locale"),
    )
    op.create_index("ix_document_search_text_tsv_native", "document_search_text", ["tsv_native"], postgresql_using="gin")
    op.create_index("ix_document_search_text_tsv_simple", "document_search_text", ["tsv_simple"], postgresql_using="gin")


def _create_embedding() -> None:
    """Create ``document_embedding``: one vector per item, model and locale, with an HNSW cosine index."""
    op.create_table(
        "document_embedding",
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("document.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("locale", sa.String(16), nullable=False),
        sa.Column("dim", sa.Integer(), nullable=False),
        sa.Column("text_hash", sa.String(64), nullable=False),
        sa.Column("embedding", HALFVEC(EMBEDDING_DIM), nullable=False),
        sa.PrimaryKeyConstraint("document_id", "model", "locale"),
    )
    op.create_index(
        "ix_document_embedding_hnsw",
        "document_embedding",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "halfvec_cosine_ops"},
    )
