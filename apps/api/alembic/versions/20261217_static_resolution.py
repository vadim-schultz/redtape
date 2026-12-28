"""Add the R2 pointer of each resolution decision's evidence blob.

Revision ID: 20261217_static_resolution
Revises: 20261217_static_document_text
Create Date: 2026-12-17

The three pointer columns are nullable. A decision written before this revision keeps its ``evidence`` and has no
pointer until the backfill (S9) fills it, so apply raises ``ResolutionBlobMissingError`` for those rows and changes no
document row. The downgrade drops the pointers only, and ``evidence`` stays the one copy of the evidence.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261217_static_resolution"
down_revision: str | None = "20261217_static_document_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the pointer columns of ``resolution_decision``; existing rows keep NULL pointers."""
    op.add_column("resolution_decision", sa.Column("storage_key", sa.String(length=255), nullable=True))
    op.add_column("resolution_decision", sa.Column("content_sha256", sa.String(length=64), nullable=True))
    op.add_column("resolution_decision", sa.Column("size_bytes", sa.Integer(), nullable=True))


def downgrade() -> None:
    """Drop the pointer columns of ``resolution_decision``."""
    op.drop_column("resolution_decision", "size_bytes")
    op.drop_column("resolution_decision", "content_sha256")
    op.drop_column("resolution_decision", "storage_key")
