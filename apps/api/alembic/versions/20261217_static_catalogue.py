"""Keep a pointer to the source record and to the source description of each catalogue row in the object store.

Revision ID: 20261217_static_catalogue
Revises: 20261214_evidence_task_subject
Create Date: 2026-12-17

Expand step of the static content offload (S2). Every column is nullable, so existing rows keep their bytes in
``raw_payload`` and ``description_i18n`` until the backfill (S9) fills the pointers. The old columns stay in place
for the expand and contract steps; S14 drops them after the cutover. ``steckbrief_key`` is the FIM key derived from
the source record, so fanout no longer needs the record to find it. The downgrade drops only the columns this
revision adds.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261217_static_catalogue"
down_revision: str | None = "20261214_evidence_task_subject"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "catalogue_service"


def upgrade() -> None:
    """Add one pointer per blob (key, content hash, size) and the steckbrief key; the old columns stay."""
    op.add_column(TABLE, sa.Column("raw_payload_storage_key", sa.String(length=255), nullable=True))
    op.add_column(TABLE, sa.Column("raw_payload_sha256", sa.String(length=64), nullable=True))
    op.add_column(TABLE, sa.Column("raw_payload_size_bytes", sa.Integer(), nullable=True))
    op.add_column(TABLE, sa.Column("description_storage_key", sa.String(length=255), nullable=True))
    op.add_column(TABLE, sa.Column("description_sha256", sa.String(length=64), nullable=True))
    op.add_column(TABLE, sa.Column("description_size_bytes", sa.Integer(), nullable=True))
    op.add_column(TABLE, sa.Column("steckbrief_key", sa.String(length=14), nullable=True))


def downgrade() -> None:
    """Drop the pointer columns and the steckbrief key that this revision added."""
    op.drop_column(TABLE, "steckbrief_key")
    op.drop_column(TABLE, "description_size_bytes")
    op.drop_column(TABLE, "description_sha256")
    op.drop_column(TABLE, "description_storage_key")
    op.drop_column(TABLE, "raw_payload_size_bytes")
    op.drop_column(TABLE, "raw_payload_sha256")
    op.drop_column(TABLE, "raw_payload_storage_key")
