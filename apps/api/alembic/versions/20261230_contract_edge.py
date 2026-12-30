"""Drop the inline excerpt and condition of each edge.

Revision ID: 20261230_contract_edge
Revises: 20261230_contract_mention
Create Date: 2026-12-30

Contract step of the static content offload (S14). The upgrade drops the moved columns; the pointer columns and
the ids stay. The bytes stay in R2. The downgrade re-creates the columns empty, with the definition the model had
before the drop, so a downgrade past R2 restores the schema and no text: the text is read from the blob again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261230_contract_edge"
down_revision: str | None = "20261230_contract_mention"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "discovery_candidate_edge"


def upgrade() -> None:
    """Drop condition, excerpt from discovery_candidate_edge."""
    op.drop_column(TABLE, "condition")
    op.drop_column(TABLE, "excerpt")


def downgrade() -> None:
    """Re-create condition, excerpt on discovery_candidate_edge empty, with the model's definition before the drop."""
    op.add_column(TABLE, sa.Column("condition", sa.Text(), nullable=True))
    op.add_column(TABLE, sa.Column("excerpt", sa.Text(), nullable=False, server_default=""))
    op.alter_column(TABLE, "excerpt", server_default=None)
