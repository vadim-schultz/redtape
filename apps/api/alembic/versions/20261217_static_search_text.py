"""Add the R2 pointer of each candidate's search text.

Revision ID: 20261217_static_search_text
Revises: 20261217_static_claim
Create Date: 2026-12-17

The three pointer columns are nullable. A row written before this revision keeps its ``text`` and has no pointer until
the backfill (S9) fills it, so readers fall back to ``text`` for those rows. The downgrade drops the pointers only, and
``text`` stays the one copy of the search text.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261217_static_search_text"
down_revision: str | None = "20261217_static_claim"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the pointer columns of ``candidate_search_text``; existing rows keep NULL pointers."""
    op.add_column("candidate_search_text", sa.Column("text_storage_key", sa.String(length=255), nullable=True))
    op.add_column("candidate_search_text", sa.Column("text_content_sha256", sa.String(length=64), nullable=True))
    op.add_column("candidate_search_text", sa.Column("text_size_bytes", sa.Integer(), nullable=True))


def downgrade() -> None:
    """Drop the pointer columns of ``candidate_search_text``."""
    op.drop_column("candidate_search_text", "text_size_bytes")
    op.drop_column("candidate_search_text", "text_content_sha256")
    op.drop_column("candidate_search_text", "text_storage_key")
