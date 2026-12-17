"""Add the pointer column of a metadata claim payload blob.

Revision ID: 20261217_static_claim
Revises: 20261214_evidence_task_subject
Create Date: 2026-12-17

The column is nullable and stays ``NULL`` for every claim written before the blob write. ``payload`` stays in place
for the expand step. A metadata claim written after this revision keeps ``payload`` at ``{}`` and holds its payload in
the blob behind ``payload_pointer``. The downgrade drops the pointer, so a metadata claim written after this revision
loses its payload on downgrade: its payload exists only in the blob.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261217_static_claim"
down_revision: str | None = "20261214_evidence_task_subject"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the nullable JSONB pointer column to ``discovery_claim``."""
    op.add_column(
        "discovery_claim",
        sa.Column("payload_pointer", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    """Drop the pointer column from ``discovery_claim``."""
    op.drop_column("discovery_claim", "payload_pointer")
