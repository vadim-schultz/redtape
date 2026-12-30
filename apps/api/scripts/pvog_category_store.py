"""Read the PVOG mentions the backfill plans over, and write the planned category fields to them."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from app.features.discovery.services.catalogue_upsert import stored_raw_payload_pointer
from app.models.discovery import CatalogueService, DiscoveryCandidateMention, DiscoverySource
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentStore
from sqlalchemy import Connection, select
from sqlalchemy.orm import Session

from scripts.pvog_category_rows import MentionLeaf, MentionUpdate
from scripts.pvog_source_path import path_from_payload

MENTION = sa.table(
    "discovery_candidate_mention",
    sa.column("id", sa.Uuid(as_uuid=True)),
    sa.column("pvog_leaf_code", sa.String(length=64)),
    sa.column("category_codes", sa.ARRAY(sa.String(length=64))),
    sa.column("direct_category_confidence", sa.Float()),
)


def load_mention_leaves(session: Session, store: ObjectStore | None) -> list[MentionLeaf]:
    """Return every PVOG mention with its stored leaf, its catalogue row's source path and its category fields.

    The source path sits in the source record that S2 moved into the row's blob, so each row is read through its pointer.
    """
    mention = DiscoveryCandidateMention
    stmt = (
        select(
            mention.id,
            mention.pvog_leaf_code,
            mention.category_codes,
            mention.direct_category_confidence,
            CatalogueService,
        )
        .join(CatalogueService, CatalogueService.id == mention.catalogue_service_id)
        .where(CatalogueService.source == DiscoverySource.PVOG)
    )
    blobs = StaticContentStore(store)
    return [_leaf_row(row, blobs) for row in session.execute(stmt)]


def _source_path(catalogue: CatalogueService, blobs: StaticContentStore) -> object:
    """Return the ``_pvog_source_path`` of the row's source record, or ``None`` when the row has no record pointer yet."""
    pointer = stored_raw_payload_pointer(catalogue)
    if pointer is None:
        return None
    record = blobs.get_json(pointer)
    return record.get("_pvog_source_path") if isinstance(record, dict) else None


def write_updates(session: Session, updates: Sequence[MentionUpdate]) -> int:
    """Write each planned update in the session's transaction; return the rows changed, not the rows planned."""
    connection = session.connection()
    return sum(_write_one(connection, update) for update in updates)


def _write_one(connection: Connection, update: MentionUpdate) -> int:
    """Write one update only while its mention still matches the row it was planned against; return 0 or 1."""
    result = connection.execute(
        MENTION.update()
        .where(still_planned(update.read))
        .values(
            category_codes=list(update.category_codes), direct_category_confidence=update.direct_category_confidence
        )
    )
    return result.rowcount


def still_planned(read: MentionLeaf) -> sa.ColumnElement[bool]:
    """Return the condition that the mention stores the leaf and category fields the update was planned against."""
    return sa.and_(
        MENTION.c.id == read.mention_id,
        MENTION.c.pvog_leaf_code.is_not_distinct_from(read.pvog_leaf_code),
        MENTION.c.category_codes.is_not_distinct_from(_codes_or_none(read.category_codes)),
        MENTION.c.direct_category_confidence.is_not_distinct_from(read.direct_category_confidence),
    )


def _codes_or_none(codes: tuple[str, ...] | None) -> list[str] | None:
    """Return the codes as a list for a bind parameter, or ``None`` when the mention stores none."""
    return None if codes is None else list(codes)


def _leaf_row(row: sa.Row, blobs: StaticContentStore) -> MentionLeaf:
    """Map one selected row onto a :class:`MentionLeaf`, reading its source path from the catalogue row's record."""
    codes = None if row.category_codes is None else tuple(row.category_codes)
    return MentionLeaf(
        row.id,
        row.pvog_leaf_code,
        codes,
        row.direct_category_confidence,
        path_from_payload(_source_path(row.CatalogueService, blobs)),
    )
