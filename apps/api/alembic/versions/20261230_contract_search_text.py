"""Drop the inline text of each candidate search row.

Revision ID: 20261230_contract_search_text
Revises: 20261230_contract_decision
Create Date: 2026-12-30

Contract step of the static content offload (S14). The upgrade drops the moved column; the pointer columns and
the ids stay. The bytes stay in R2. The downgrade re-creates the column empty, with the definition the model had
before the drop, so a downgrade past R2 restores the schema and no text: the text is read from the blob again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261230_contract_search_text"
down_revision: str | None = "20261230_contract_decision"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "candidate_search_text"


def upgrade() -> None:
    """Drop text from candidate_search_text."""
    op.drop_column(TABLE, "text")


def downgrade() -> None:
    """Re-create text on candidate_search_text empty, with the model's definition before the drop."""
    op.add_column(TABLE, sa.Column("text", sa.Text(), nullable=False, server_default=""))
    op.alter_column(TABLE, "text", server_default=None)
