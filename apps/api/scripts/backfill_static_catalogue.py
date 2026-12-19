"""Backfill the source record and the source description of each catalogue row into R2 (S2)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final

from app.features.discovery.services.catalogue_upsert import DESCRIPTION_KIND, PAYLOAD_KIND
from app.models.discovery import CatalogueService
from app.shared.static_content import StaticContentStore, canonical_json
from pydantic import JsonValue, TypeAdapter
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns, run_cli

DESCRIPTION: Final = "Backfill the catalogue source record and source description into R2 (S2)."
_JSON_VALUE: Final[TypeAdapter[JsonValue]] = TypeAdapter(JsonValue)


def _locked_row(session: Session, row_id: uuid.UUID) -> CatalogueService | None:
    """Return the row of ``row_id`` read under a row lock, so a live writer cannot change it until this batch commits."""
    return session.get(CatalogueService, row_id, with_for_update=True, populate_existing=True)


def _write_raw(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Put the source record of ``row_id`` as a blob, then point the row at it."""
    row = _locked_row(session, row_id)
    if row is None or row.raw_payload_storage_key is not None:
        return
    body = canonical_json(_JSON_VALUE.validate_python(row.raw_payload))
    pointer = blobs.put_bytes(PAYLOAD_KIND, str(row.id), body)
    row.raw_payload_storage_key = pointer.storage_key
    row.raw_payload_sha256 = pointer.content_sha256
    row.raw_payload_size_bytes = pointer.size_bytes


def _write_description(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Put the source description of ``row_id`` as a blob, then point the row at it."""
    row = _locked_row(session, row_id)
    if row is None or row.description_i18n is None or row.description_storage_key is not None:
        return
    body = canonical_json(_JSON_VALUE.validate_python(row.description_i18n))
    pointer = blobs.put_bytes(DESCRIPTION_KIND, str(row.id), body)
    row.description_storage_key = pointer.storage_key
    row.description_sha256 = pointer.content_sha256
    row.description_size_bytes = pointer.size_bytes


RAW_SOURCE = ColumnSource(
    name="catalogue_service.raw_payload",
    id_column=CatalogueService.id,
    pending=CatalogueService.raw_payload_storage_key.is_(None),
    pointer=PointerColumns(CatalogueService.raw_payload_storage_key, CatalogueService.raw_payload_sha256),
    writer=_write_raw,
)
DESCRIPTION_SOURCE = ColumnSource(
    name="catalogue_service.description",
    id_column=CatalogueService.id,
    pending=and_(
        func.jsonb_typeof(CatalogueService.description_i18n) == "object",
        CatalogueService.description_storage_key.is_(None),
    ),
    pointer=PointerColumns(CatalogueService.description_storage_key, CatalogueService.description_sha256),
    writer=_write_description,
)
SOURCES: Final[tuple[ColumnSource, ...]] = (RAW_SOURCE, DESCRIPTION_SOURCE)


def main(argv: Sequence[str] | None = None) -> int:
    """Backfill the catalogue columns and print one line per column."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
