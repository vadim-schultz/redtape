"""Add the per-procedure category table.

Revision ID: 20261210_procedure_categories
Revises: 20261209_card_translation_text
Create Date: 2026-12-10

One row per procedure, page and category code. The downgrade drops the table only.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_procedure_categories"
down_revision: str | None = "20261209_card_translation_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the per-procedure category table."""
    op.create_table(
        "discovery_procedure_category",
        sa.Column("catalogue_service_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("artifact_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("category_code", sa.String(length=64), nullable=False),
        sa.Column("extractor_version", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["catalogue_service_id"], ["catalogue_service.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["artifact_id"], ["discovery_artifact.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("catalogue_service_id", "artifact_id", "category_code"),
    )


def downgrade() -> None:
    """Drop the per-procedure category table."""
    op.drop_table("discovery_procedure_category")
