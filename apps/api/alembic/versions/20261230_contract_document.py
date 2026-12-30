"""Drop the inline description of each document.

Revision ID: 20261230_contract_document
Revises: 20261230_contract_edge
Create Date: 2026-12-30

Contract step of the static content offload (S14). The upgrade drops the moved column; the pointer columns and
the ids stay. The bytes stay in R2. The downgrade re-creates the column empty, with the definition the model had
before the drop, so a downgrade past R2 restores the schema and no text: the text is read from the blob again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261230_contract_document"
down_revision: str | None = "20261230_contract_edge"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "document"


def upgrade() -> None:
    """Drop description_i18n from document."""
    op.drop_column(TABLE, "description_i18n")


def downgrade() -> None:
    """Re-create description_i18n on document empty, with the model's definition before the drop."""
    op.add_column(
        TABLE, sa.Column("description_i18n", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb"))
    )
