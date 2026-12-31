"""Reads of the item page: the kind of an item, its services and entries, and the groups of its uses (D3a).

Each read is one statement. A use is an entry that links to the item from a service of another item, or of no item;
its group is the using item, or the title of the service when the service has no item.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session, aliased

from app.features.items.domain.item_facts import EntryFact, ServiceFact
from app.features.items.repositories.item_page_mapping import entry_facts_of, service_fact_of
from app.features.items.repositories.item_page_rows import ITEM_KINDS, EntryRow, ServiceRow
from app.models.discovery import CatalogueService
from app.models.document import Document
from app.models.items import DocumentServiceKey, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from app.models.search import CANONICAL_LOCALE
from app.schema.items.level import STATE_CODE_PREFIX
from app.schema.items.page import ItemKind


class ItemPageRepository:
    """Read the item page of a registry item, one statement for each read, on the request session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def item_kind(self, document_id: uuid.UUID) -> ItemKind | None:
        """Return the kind of the registry item ``document_id``, or ``None`` for any other row."""
        stmt = select(Document.item_kind).where(Document.id == document_id, Document.origin == DocumentOrigin.REGISTRY)
        kind = self._session.scalar(stmt)
        return None if kind is None else ITEM_KINDS[kind]

    def services_of(self, document_id: uuid.UUID) -> list[ServiceFact]:
        """Return each catalogue service that a key of the item names, with its level, in one statement."""
        stmt = (
            select(
                CatalogueService.id,
                CatalogueService.external_id,
                CatalogueService.title_i18n[CANONICAL_LOCALE].astext,
                CatalogueService.portal_url,
                Jurisdiction.kind,
                Jurisdiction.code,
            )
            .select_from(DocumentServiceKey)
            .join(CatalogueService, CatalogueService.steckbrief_key == DocumentServiceKey.leika_key)
            .join(Jurisdiction, Jurisdiction.id == CatalogueService.jurisdiction_id)
            .where(DocumentServiceKey.document_id == document_id, has_level())
        )
        return [service_fact_of(ServiceRow(*row)) for row in self._session.execute(stmt).tuples()]

    def entry_facts(self, services: Sequence[ServiceFact]) -> list[EntryFact]:
        """Return each entry of ``services`` with the items that its text links to, in one statement."""
        by_id = {service.service_id: service for service in services}
        if not by_id:
            return []
        target = aliased(Document)
        stmt = (
            select(
                ServiceRequirement.catalogue_service_id,
                ServiceRequirement.position,
                ServiceRequirement.entry_kind,
                ServiceRequirement.text,
                ServiceRequirement.condition,
                ServiceRequirement.url,
                EntryLink.document_id,
                target.title_i18n[CANONICAL_LOCALE].astext,
            )
            .select_from(ServiceRequirement)
            .join(EntryLink, EntryLink.text_sha256 == ServiceRequirement.text_sha256, isouter=True)
            .join(target, target.id == EntryLink.document_id, isouter=True)
            .where(ServiceRequirement.catalogue_service_id.in_(list(by_id)))
            .order_by(ServiceRequirement.catalogue_service_id, ServiceRequirement.position)
        )
        return entry_facts_of(by_id, [EntryRow(*row) for row in self._session.execute(stmt).tuples()])


def has_level() -> ColumnElement[bool]:
    """Return the condition that a jurisdiction has a level: a country, or a row whose code names a state."""
    return or_(Jurisdiction.kind == JurisdictionKind.COUNTRY, Jurisdiction.code.regexp_match(STATE_CODE_PREFIX))
