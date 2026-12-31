"""Reads of the item page: the kind of an item, its services and entries, and the groups of its uses (D3a).

Each read is one statement. A use is an entry that links to the item from a service of another item, or of no item;
its group is the using item, or the title of the service when the service has no item.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from typing import Final, NamedTuple

from sqlalchemy import ColumnElement, Select, case, func, or_, select
from sqlalchemy.orm import Session, aliased
from sqlalchemy.sql.expression import Subquery

from app.features.items.domain.item_page import EntryFact, LinkTarget, Occurrence, ServiceFact, UseKey
from app.models.discovery import CatalogueService
from app.models.document import Document
from app.models.items import DocumentServiceKey, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from app.models.search import CANONICAL_LOCALE
from app.schema.items.level import STATE_CODE_PREFIX, source_level_of
from app.schema.items.page import EntryKind, ItemKind

_ITEM_KINDS: Final[dict[str, ItemKind]] = {"document": "document", "task": "task"}
_ENTRY_KINDS: Final[dict[str, EntryKind]] = {"requirement": "requirement", "form": "form"}


class _EntryRow(NamedTuple):
    """One entry of a service, with one link target of its text when it has one."""

    service_id: uuid.UUID
    position: int
    entry_kind: str
    text: str
    condition: str | None
    url: str | None
    target_id: uuid.UUID | None
    target_name: str | None


class _ServiceRow(NamedTuple):
    """One catalogue service with its jurisdiction, in the columns that the item page reads."""

    service_id: uuid.UUID
    external_id: str
    title: str | None
    portal_url: str | None
    kind: JurisdictionKind
    code: str | None


class _UseRow(NamedTuple):
    """One use: an entry of another item's service, in the columns of the uses subquery."""

    title: str
    item_id: uuid.UUID | None
    entry_kind: str
    service_title: str | None
    plain_title: str | None
    service_id: uuid.UUID
    external_id: str
    kind: JurisdictionKind
    code: str | None
    portal_url: str | None
    text: str
    condition: str | None
    url: str | None


class ItemPageRepository:
    """Read the item page of a registry item, one statement for each read, on the request session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def item_kind(self, document_id: uuid.UUID) -> ItemKind | None:
        """Return the kind of the registry item ``document_id``, or ``None`` for any other row."""
        stmt = select(Document.item_kind).where(Document.id == document_id, Document.origin == DocumentOrigin.REGISTRY)
        kind = self._session.scalar(stmt)
        return None if kind is None else _ITEM_KINDS[kind]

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
            .where(DocumentServiceKey.document_id == document_id, _has_level())
        )
        return [_fact(_ServiceRow(*row)) for row in self._session.execute(stmt).tuples()]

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
        return _entry_facts(by_id, [_EntryRow(*row) for row in self._session.execute(stmt).tuples()])

    def use_keys(self, document_id: uuid.UUID, *, offset: int, limit: int) -> list[UseKey]:
        """Return one window of the used-for groups of the item, ordered by title, then by item and kind."""
        uses = self._uses(document_id)
        stmt = (
            _key_query(uses)
            .order_by(uses.c.title, uses.c.item_id.nulls_last(), uses.c.entry_kind, uses.c.plain_title)
            .offset(offset)
            .limit(limit)
        )
        return [
            UseKey(title=title, item_id=item_id, entry_kind=_ENTRY_KINDS[kind], service_title=plain)
            for title, item_id, kind, plain in self._session.execute(stmt).tuples()
        ]

    def use_total(self, document_id: uuid.UUID) -> int:
        """Return the number of used-for groups of the item, without the window."""
        grouped = _key_query(self._uses(document_id)).subquery()
        return int(self._session.scalar(select(func.count()).select_from(grouped)) or 0)

    def use_occurrences(self, document_id: uuid.UUID, keys: Sequence[UseKey]) -> list[tuple[UseKey, Occurrence]]:
        """Return the uses that fall into the groups of ``keys``, each with its group, in one statement."""
        if not keys:
            return []
        uses = self._uses(document_id)
        ids = [key.item_id for key in keys if key.item_id is not None]
        plain = [key.service_title for key in keys if key.service_title is not None]
        stmt = select(*uses.c).where(or_(uses.c.item_id.in_(ids), uses.c.plain_title.in_(plain)))
        return [_use_pair(_UseRow(*row)) for row in self._session.execute(stmt).tuples()]

    def _uses(self, document_id: uuid.UUID) -> Subquery:
        """Return one row for each use of the item, from a service of another item or of no item."""
        owner = aliased(Document)
        service_title = CatalogueService.title_i18n[CANONICAL_LOCALE].astext
        owner_title = owner.title_i18n[CANONICAL_LOCALE].astext
        stmt = (
            select(
                func.coalesce(owner_title, service_title, "").label("title"),
                DocumentServiceKey.document_id.label("item_id"),
                ServiceRequirement.entry_kind.label("entry_kind"),
                service_title.label("service_title"),
                case((DocumentServiceKey.document_id.is_(None), service_title)).label("plain_title"),
                CatalogueService.id.label("service_id"),
                CatalogueService.external_id.label("external_id"),
                Jurisdiction.kind.label("kind"),
                Jurisdiction.code.label("code"),
                CatalogueService.portal_url.label("portal_url"),
                ServiceRequirement.text.label("text"),
                ServiceRequirement.condition.label("condition"),
                ServiceRequirement.url.label("url"),
            )
            .select_from(EntryLink)
            .join(ServiceRequirement, ServiceRequirement.text_sha256 == EntryLink.text_sha256)
            .join(CatalogueService, CatalogueService.id == ServiceRequirement.catalogue_service_id)
            .join(Jurisdiction, Jurisdiction.id == CatalogueService.jurisdiction_id)
            .join(DocumentServiceKey, DocumentServiceKey.leika_key == CatalogueService.steckbrief_key, isouter=True)
            .join(owner, owner.id == DocumentServiceKey.document_id, isouter=True)
            .where(
                EntryLink.document_id == document_id,
                _has_level(),
                or_(DocumentServiceKey.document_id.is_(None), DocumentServiceKey.document_id != document_id),
            )
        )
        return stmt.subquery()


def _has_level() -> ColumnElement[bool]:
    """Return the condition that a jurisdiction has a level: a country, or a row whose code names a state."""
    return or_(Jurisdiction.kind == JurisdictionKind.COUNTRY, Jurisdiction.code.regexp_match(STATE_CODE_PREFIX))


def _key_query(uses: Subquery) -> Select[tuple[str, uuid.UUID | None, str, str | None]]:
    """Return the groups of the uses: the title, the using item, the entry kind and, without an item, the service title."""
    columns = (uses.c.title, uses.c.item_id, uses.c.entry_kind, uses.c.plain_title)
    return select(*columns).group_by(*columns)


def _fact(row: _ServiceRow) -> ServiceFact:
    """Return the fact of a service row; the level rule is applied by the filter of the statement."""
    return ServiceFact(
        service_id=row.service_id,
        external_id=row.external_id,
        title=row.title or "",
        portal_url=row.portal_url,
        level=source_level_of(row.kind, row.code),
    )


def _entry_facts(services: Mapping[uuid.UUID, ServiceFact], rows: Sequence[_EntryRow]) -> list[EntryFact]:
    """Return one fact for each entry, with the targets of all of its rows, in the order of the rows."""
    occurrences: dict[tuple[uuid.UUID, int], Occurrence] = {}
    targets: dict[tuple[uuid.UUID, int], list[LinkTarget]] = {}
    for row in rows:
        key = (row.service_id, row.position)
        occurrences.setdefault(key, _entry_occurrence(services[row.service_id], row))
        targets.setdefault(key, []).extend(_link_targets(row))
    return [EntryFact(occurrence=occurrences[key], targets=tuple(targets[key])) for key in occurrences]


def _entry_occurrence(service: ServiceFact, row: _EntryRow) -> Occurrence:
    """Return the occurrence of an entry row."""
    return Occurrence(
        service=service,
        entry_kind=_ENTRY_KINDS[row.entry_kind],
        text=row.text,
        condition=row.condition,
        url=row.url,
    )


def _link_targets(row: _EntryRow) -> list[LinkTarget]:
    """Return the link target of an entry row, or none when the row has no linked item."""
    if row.target_id is None or row.target_name is None:
        return []
    return [LinkTarget(item_id=row.target_id, name=row.target_name)]


def _use_pair(row: _UseRow) -> tuple[UseKey, Occurrence]:
    """Return the group of a use row with the occurrence that it contributes."""
    key = UseKey(
        title=row.title,
        item_id=row.item_id,
        entry_kind=_ENTRY_KINDS[row.entry_kind],
        service_title=row.plain_title,
    )
    service = _fact(
        _ServiceRow(
            service_id=row.service_id,
            external_id=row.external_id,
            title=row.service_title,
            portal_url=row.portal_url,
            kind=row.kind,
            code=row.code,
        )
    )
    occurrence = Occurrence(
        service=service, entry_kind=key.entry_kind, text=row.text, condition=row.condition, url=row.url
    )
    return key, occurrence
