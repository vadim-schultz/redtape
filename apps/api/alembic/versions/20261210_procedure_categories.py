"""Add the per-procedure category table.

Revision ID: 20261210_procedure_categories
Revises: 20261209_card_translation_text
Create Date: 2026-12-10

One row per procedure, page and category code. The upgrade then backfills the table once from the LLM mentions
that already carry codes. The downgrade drops the table only.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_procedure_categories"
down_revision: str | None = "20261209_card_translation_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BACKFILL_SQL = """
INSERT INTO discovery_procedure_category
    (catalogue_service_id, artifact_id, category_code, extractor_version, created_at)
SELECT m.catalogue_service_id, m.artifact_id, c.code, max(m.extractor_version), now()
FROM discovery_candidate_mention AS m
CROSS JOIN LATERAL unnest(m.category_codes) AS page_code(code)
JOIN category AS c ON c.code = page_code.code
LEFT JOIN category AS parent ON parent.id = c.parent_id
WHERE m.extractor = 'llm'
  AND m.artifact_id IS NOT NULL
  AND c.is_active
  AND (c.parent_id IS NULL OR parent.is_active)
GROUP BY m.catalogue_service_id, m.artifact_id, c.code
ON CONFLICT DO NOTHING
"""
"""Copy each LLM mention's codes that the active vocabulary knows, per procedure and page, once."""


def upgrade() -> None:
    """Create the per-procedure category table and backfill it from the LLM mentions."""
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
    op.execute(BACKFILL_SQL)


def downgrade() -> None:
    """Drop the per-procedure category table."""
    op.drop_table("discovery_procedure_category")
