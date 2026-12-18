"""Keep a pointer to the excerpt bundle of each document candidate.

Revision ID: 20261218_static_excerpt_bundle
Revises: 20261217_static_document_text
Create Date: 2026-12-18

Expand step of the static content offload (S6). The three columns are nullable: a candidate written before this
revision holds no bundle pointer, and its mention and edge rows keep their excerpts in ``excerpt`` and ``condition``.
The downgrade drops only the three columns that this revision adds.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261218_static_excerpt_bundle"
down_revision: str | None = "20261217_static_document_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CANDIDATE = "discovery_document_candidate"
PREFIX = "excerpt_bundle"


def upgrade() -> None:
    """Add the storage key, content hash and size columns of the excerpt bundle to the candidate table."""
    op.add_column(CANDIDATE, sa.Column(f"{PREFIX}_storage_key", sa.String(length=255), nullable=True))
    op.add_column(CANDIDATE, sa.Column(f"{PREFIX}_sha256", sa.String(length=64), nullable=True))
    op.add_column(CANDIDATE, sa.Column(f"{PREFIX}_size_bytes", sa.Integer(), nullable=True))


def downgrade() -> None:
    """Drop the three bundle pointer columns that this revision adds."""
    op.drop_column(CANDIDATE, f"{PREFIX}_size_bytes")
    op.drop_column(CANDIDATE, f"{PREFIX}_sha256")
    op.drop_column(CANDIDATE, f"{PREFIX}_storage_key")
