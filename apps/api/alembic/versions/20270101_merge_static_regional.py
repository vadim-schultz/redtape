"""Merge the two heads: the static claim-payload drop and the regional item search.

Revision ID: 20270101_merge_static_regional
Revises: 20261231_contract_claim_payload, 20261231_item_search
Create Date: 2027-01-01

Main holds ``20261231_contract_claim_payload`` (static S17). The regional loop holds ``20261231_item_search`` (D4b).
Both descend from ``20261230_contract_requirement``. This revision joins them so that ``alembic upgrade head`` has one
target. It changes no schema.
"""

from collections.abc import Sequence

revision: str = "20270101_merge_static_regional"
down_revision: str | Sequence[str] | None = ("20261231_contract_claim_payload", "20261231_item_search")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Join the two heads. No schema change."""


def downgrade() -> None:
    """Split the heads again. No schema change."""
