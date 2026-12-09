"""Add the card text columns of candidate_translation: the translated title and description.

Revision ID: 20261209_candidate_translation_text
Revises: 20261207_document_resolution
Create Date: 2026-12-09

Both columns are nullable, so existing rows keep working and read as having no card text until the backfill fills
them. The downgrade drops the two columns only.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261209_candidate_translation_text"
down_revision: str | None = "20261207_document_resolution"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the nullable ``title`` and ``description`` columns to ``candidate_translation``."""
    op.add_column("candidate_translation", sa.Column("title", sa.String(length=300), nullable=True))
    op.add_column("candidate_translation", sa.Column("description", sa.Text(), nullable=True))


def downgrade() -> None:
    """Drop the card text columns of ``candidate_translation``."""
    op.drop_column("candidate_translation", "description")
    op.drop_column("candidate_translation", "title")
