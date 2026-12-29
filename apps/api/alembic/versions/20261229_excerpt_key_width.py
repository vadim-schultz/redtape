"""Widen the excerpt bundle key column to hold the longest bundle key.

Revision ID: 20261229_excerpt_key_width
Revises: 20261218_static_excerpt_bundle
Create Date: 2026-12-29

Chapter S12a. A bundle key is ``excerpt-bundle/v1/{jurisdiction}/{candidate key}/{sha256}.json``: 125 characters plus
a candidate key of up to 200. The 255-character column refused 484 candidates in the S12 excerpt run of 2026-12-28.
Widening a varchar is a catalogue change in Postgres and does not rewrite the table. The downgrade fails when a longer
key exists, so it never truncates a pointer.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261229_excerpt_key_width"
down_revision: str | None = "20261218_static_excerpt_bundle"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CANDIDATE = "discovery_document_candidate"
COLUMN = "excerpt_bundle_storage_key"


def upgrade() -> None:
    """Widen the bundle storage key from 255 to 512 characters."""
    op.alter_column(
        CANDIDATE, COLUMN, existing_type=sa.String(length=255), type_=sa.String(length=512), existing_nullable=True
    )


def downgrade() -> None:
    """Narrow the bundle storage key back to 255 characters; fails when a longer key is stored."""
    op.alter_column(
        CANDIDATE, COLUMN, existing_type=sa.String(length=512), type_=sa.String(length=255), existing_nullable=True
    )
