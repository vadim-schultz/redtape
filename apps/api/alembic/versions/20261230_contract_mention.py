"""Drop the inline excerpt and condition of each mention.

Revision ID: 20261230_contract_mention
Revises: 20261230_contract_search_text
Create Date: 2026-12-30

Contract step of the static content offload (S14). The upgrade drops the moved columns; the pointer columns and
the ids stay. The bytes stay in R2. The downgrade re-creates the columns empty, with the definition the model had
before the drop, so a downgrade past R2 restores the schema and no text: the text is read from the blob again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261230_contract_mention"
down_revision: str | None = "20261230_contract_search_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "discovery_candidate_mention"


def upgrade() -> None:
    """Drop excerpt, condition from discovery_candidate_mention."""
    op.drop_column(TABLE, "excerpt")
    op.drop_column(TABLE, "condition")


def downgrade() -> None:
    """Re-create excerpt, condition on discovery_candidate_mention empty, with the model's definition before the drop."""
    op.add_column(TABLE, sa.Column("excerpt", sa.Text(), nullable=False, server_default=""))
    op.alter_column(TABLE, "excerpt", server_default=None)
    op.add_column(TABLE, sa.Column("condition", sa.Text(), nullable=True))
