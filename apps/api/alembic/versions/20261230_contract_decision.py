"""Drop the inline evidence and adjudication of each resolution decision.

Revision ID: 20261230_contract_decision
Revises: 20261230_contract_catalogue
Create Date: 2026-12-30

Contract step of the static content offload (S14). The upgrade drops the moved columns; the pointer columns and
the ids stay. The bytes stay in R2. The downgrade re-creates the columns empty, with the definition the model had
before the drop, so a downgrade past R2 restores the schema and no text: the text is read from the blob again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261230_contract_decision"
down_revision: str | None = "20261230_contract_catalogue"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "resolution_decision"


def upgrade() -> None:
    """Drop evidence, adjudication from resolution_decision."""
    op.drop_column(TABLE, "evidence")
    op.drop_column(TABLE, "adjudication")


def downgrade() -> None:
    """Re-create evidence, adjudication on resolution_decision empty, with the model's definition before the drop."""
    op.add_column(
        TABLE, sa.Column("evidence", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb"))
    )
    op.add_column(TABLE, sa.Column("adjudication", postgresql.JSONB(), nullable=True))
