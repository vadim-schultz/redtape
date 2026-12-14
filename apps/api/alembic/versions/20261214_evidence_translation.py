"""Add the table of translated evidence texts, keyed by the hash of the German text and the locale.

Revision ID: 20261214_evidence_translation
Revises: 20261212_document_translation
Create Date: 2026-12-14

The table is additive: no existing row changes and nothing reads it until the API serves a translation. A German text
has a fixed key, so a row never goes stale. The downgrade drops the table and the translations in it; the German texts
they translate are unaffected.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261214_evidence_translation"
down_revision: str | None = "20261212_document_translation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create ``evidence_translation``, keyed by the SHA-256 of the German text and the locale."""
    op.create_table(
        "evidence_translation",
        sa.Column("text_sha256", sa.String(length=64), nullable=False),
        sa.Column("locale", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("text_sha256", "locale", name="pk_evidence_translation"),
    )


def downgrade() -> None:
    """Drop ``evidence_translation`` and the translations in it."""
    op.drop_table("evidence_translation")
