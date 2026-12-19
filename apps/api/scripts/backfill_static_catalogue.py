"""Backfill the source record and the source description of each catalogue row into R2 (S2)."""

from __future__ import annotations

import uuid

from app.models.discovery import CatalogueService
from app.shared.static_content import StaticContentStore
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns


def _write_raw(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Stub until the green change: writes the source record blob and its pointer."""


def _write_description(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Stub until the green change: writes the source description blob and its pointer."""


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
    pending=CatalogueService.description_i18n.is_not(None) & CatalogueService.description_storage_key.is_(None),
    pointer=PointerColumns(CatalogueService.description_storage_key, CatalogueService.description_sha256),
    writer=_write_description,
)
SOURCES = (RAW_SOURCE, DESCRIPTION_SOURCE)
