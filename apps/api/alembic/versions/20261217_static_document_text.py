"""Keep a pointer to the description blob of each document and to the notes blob of each requirement.

Revision ID: 20261217_static_document_text
Revises: 20261217_static_claim
Create Date: 2026-12-17

Expand step of the static content offload (S7). Every column is nullable, so rows written before the blob write keep
their bytes in ``description_i18n`` and ``notes_i18n`` and hold no pointer. Writes after this revision dual write: the
columns keep their values next to the blob, so the downgrade loses no text. S14 drops the columns after the cutover.
The downgrade drops only the six pointer columns that this revision adds.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261217_static_document_text"
down_revision: str | None = "20261217_static_search_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DOCUMENT = "document"
REQUIREMENT = "document_requirement"


def upgrade() -> None:
    """Add one pointer per blob (key, content hash, size) to ``document`` and to ``document_requirement``."""
    _add_pointer(DOCUMENT, "description")
    _add_pointer(REQUIREMENT, "notes")


def downgrade() -> None:
    """Drop the pointer columns that this revision added."""
    _drop_pointer(REQUIREMENT, "notes")
    _drop_pointer(DOCUMENT, "description")


def _add_pointer(table: str, prefix: str) -> None:
    """Add the storage key, content hash and size columns of one blob to ``table``."""
    op.add_column(table, sa.Column(f"{prefix}_storage_key", sa.String(length=255), nullable=True))
    op.add_column(table, sa.Column(f"{prefix}_sha256", sa.String(length=64), nullable=True))
    op.add_column(table, sa.Column(f"{prefix}_size_bytes", sa.Integer(), nullable=True))


def _drop_pointer(table: str, prefix: str) -> None:
    """Drop the storage key, content hash and size columns of one blob from ``table``."""
    op.drop_column(table, f"{prefix}_size_bytes")
    op.drop_column(table, f"{prefix}_sha256")
    op.drop_column(table, f"{prefix}_storage_key")
