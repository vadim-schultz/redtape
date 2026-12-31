"""Add the model column of a registry item description: the model that wrote the stored German text.

Revision ID: 20261231_item_summary_model
Revises: 20261229_item_registry
Create Date: 2026-12-31

The column is nullable and stays ``NULL`` until a description is stored. The downgrade drops it.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261231_item_summary_model"
down_revision: str | None = "20261229_item_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the nullable ``summary_model`` column of ``document``."""
    op.add_column("document", sa.Column("summary_model", sa.String(length=200), nullable=True))


def downgrade() -> None:
    """Drop the ``summary_model`` column of ``document``."""
    op.drop_column("document", "summary_model")
