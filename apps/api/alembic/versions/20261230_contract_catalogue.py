"""Drop the inline source record and description of the catalogue row.

Revision ID: 20261230_contract_catalogue
Revises: 20261229_drop_budget_ledger
Create Date: 2026-12-30

Contract step of the static content offload (S14). The upgrade drops the moved columns; the pointer columns and
the ids stay. The bytes stay in R2. The downgrade re-creates the columns empty, with the definition the model had
before the drop, so a downgrade past R2 restores the schema and no text: the text is read from the blob again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261230_contract_catalogue"
down_revision: str | None = "20261229_drop_budget_ledger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "catalogue_service"


def upgrade() -> None:
    """Drop raw_payload, description_i18n from catalogue_service."""
    op.drop_column(TABLE, "raw_payload")
    op.drop_column(TABLE, "description_i18n")


def downgrade() -> None:
    """Re-create raw_payload, description_i18n on catalogue_service empty, with the model's definition before the drop."""
    op.add_column(
        TABLE, sa.Column("raw_payload", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb"))
    )
    op.add_column(TABLE, sa.Column("description_i18n", postgresql.JSONB(), nullable=True))
