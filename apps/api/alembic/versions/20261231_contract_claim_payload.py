"""Drop the inline payload of each discovery claim.

Revision ID: 20261231_contract_claim_payload
Revises: 20261230_contract_translation
Create Date: 2026-12-31

Contract step of the static content offload (S17, D-41). Every claim payload lives in its blob now, behind
``payload_pointer``, so the inline column is dropped. The downgrade re-creates the column empty, with the definition
the model had before the drop, so a downgrade past this revision restores the schema and no payload.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "20261231_contract_claim_payload"
down_revision: str | None = "20261230_contract_translation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "discovery_claim"


def upgrade() -> None:
    """Drop payload from discovery_claim."""
    op.drop_column(TABLE, "payload")


def downgrade() -> None:
    """Re-create payload on discovery_claim empty, with the model's definition before the drop."""
    op.add_column(
        TABLE,
        sa.Column("payload", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
