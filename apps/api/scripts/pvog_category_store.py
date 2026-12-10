"""Read the PVOG mentions the backfill plans over, and write the planned category fields to them."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypedDict
from uuid import UUID

import sqlalchemy as sa
from app.models.discovery import CatalogueService, DiscoveryCandidateMention, DiscoverySource
from sqlalchemy import select
from sqlalchemy.orm import Session

from scripts.pvog_category_plan import MentionLeaf, MentionUpdate


class _MentionValues(TypedDict):
    """The primary key and the category fields one update writes."""

    id: UUID
    category_codes: list[str]
    direct_category_confidence: float


def load_mention_leaves(session: Session) -> list[MentionLeaf]:
    """Return every PVOG mention with its stored leaf and its current category fields."""
    mention = DiscoveryCandidateMention
    stmt = (
        select(mention.id, mention.pvog_leaf_code, mention.category_codes, mention.direct_category_confidence)
        .join(CatalogueService, CatalogueService.id == mention.catalogue_service_id)
        .where(CatalogueService.source == DiscoverySource.PVOG)
    )
    return [_leaf_row(row) for row in session.execute(stmt)]


def write_updates(session: Session, updates: Sequence[MentionUpdate]) -> int:
    """Write each planned update in the session's transaction, and return how many rows it wrote."""
    if not updates:
        return 0
    session.execute(sa.update(DiscoveryCandidateMention), [_values(update) for update in updates])
    return len(updates)


def _leaf_row(row: sa.Row) -> MentionLeaf:
    """Map one selected row onto a :class:`MentionLeaf`."""
    codes = None if row.category_codes is None else tuple(row.category_codes)
    return MentionLeaf(row.id, row.pvog_leaf_code, codes, row.direct_category_confidence)


def _values(update: MentionUpdate) -> _MentionValues:
    """Return the row values of one planned update."""
    return {
        "id": update.mention_id,
        "category_codes": list(update.category_codes),
        "direct_category_confidence": update.direct_category_confidence,
    }
