"""Reads of the description inputs: the registry items of a page, their service texts and their linked entry texts (D3a)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.items.domain.description import EntryRow, ItemRow, ServiceRow
from app.models.discovery import CatalogueService
from app.models.document import Document
from app.models.items import DocumentServiceKey, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from app.models.search import CANONICAL_LOCALE
from app.schema.items.level import source_level_of
from app.shared.static_content import StaticContentPointer


class DescriptionRepository:
    """Read the registry items of a page and the inputs of their descriptions, one statement for each kind of input."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def lock_registry_item(self, document_id: uuid.UUID) -> Document | None:
        """Return the registry item with ``document_id``, locked until the transaction ends, or ``None`` for another row."""
        self._session.flush()
        stmt = (
            select(Document)
            .where(Document.id == document_id, Document.origin == DocumentOrigin.REGISTRY)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self._session.scalar(stmt)

    def registry_page(self, *, after: uuid.UUID | None, limit: int) -> list[ItemRow]:
        """Return up to ``limit`` registry items with an id after ``after``, in id order."""
        stmt = (
            select(Document.id, Document.title_i18n, Document.summary_input_hash)
            .where(Document.origin == DocumentOrigin.REGISTRY)
            .order_by(Document.id)
            .limit(limit)
        )
        if after is not None:
            stmt = stmt.where(Document.id > after)
        return [
            ItemRow(document_id=item_id, name=title.get(CANONICAL_LOCALE, ""), summary_input_hash=stored)
            for item_id, title, stored in self._session.execute(stmt).tuples()
        ]

    def service_rows(self, document_ids: Sequence[uuid.UUID]) -> list[ServiceRow]:
        """Return one row for each catalogue service that a key of the items names, with its description when it has one."""
        stmt = (
            select(
                DocumentServiceKey.document_id,
                CatalogueService.external_id,
                CatalogueService.description_sha256,
                CatalogueService.description_storage_key,
                CatalogueService.description_size_bytes,
                Jurisdiction.kind,
                Jurisdiction.code,
            )
            .select_from(DocumentServiceKey)
            .join(CatalogueService, CatalogueService.steckbrief_key == DocumentServiceKey.leika_key, isouter=True)
            .join(Jurisdiction, Jurisdiction.id == CatalogueService.jurisdiction_id, isouter=True)
            .where(DocumentServiceKey.document_id.in_(list(document_ids)))
        )
        columns = (_ServiceColumns(*row) for row in self._session.execute(stmt).tuples())
        return [row for row in map(_service_row, columns) if row is not None]

    def entry_rows(self, document_ids: Sequence[uuid.UUID]) -> list[EntryRow]:
        """Return each distinct entry text that links to one of the items."""
        stmt = (
            select(EntryLink.document_id, ServiceRequirement.text_sha256, ServiceRequirement.text)
            .join(ServiceRequirement, ServiceRequirement.text_sha256 == EntryLink.text_sha256)
            .where(EntryLink.document_id.in_(list(document_ids)))
            .distinct()
        )
        return [
            EntryRow(document_id=item_id, text_sha256=text_hash, text=text)
            for item_id, text_hash, text in self._session.execute(stmt).tuples()
        ]


class _ServiceColumns(NamedTuple):
    """The columns of one service row of a keyed item, in the order of :meth:`DescriptionRepository.service_rows`."""

    document_id: uuid.UUID | None
    external_id: str | None
    digest: str | None
    storage_key: str | None
    size: int | None
    kind: JurisdictionKind | None
    code: str | None


def _service_row(columns: _ServiceColumns) -> ServiceRow | None:
    """Return one service row of a keyed item; the level and the pointer are read only when the service has a text."""
    if columns.document_id is None:
        return None
    if columns.external_id is None or columns.kind is None or columns.digest is None:
        return ServiceRow(
            document_id=columns.document_id, external_id=columns.external_id, digest=None, pointer=None, level=None
        )
    if columns.storage_key is None or columns.size is None:
        return ServiceRow(
            document_id=columns.document_id, external_id=columns.external_id, digest=None, pointer=None, level=None
        )
    pointer = StaticContentPointer(
        storage_key=columns.storage_key, content_sha256=columns.digest, size_bytes=columns.size
    )
    return ServiceRow(
        document_id=columns.document_id,
        external_id=columns.external_id,
        digest=columns.digest,
        pointer=pointer,
        level=source_level_of(columns.kind, columns.code),
    )
