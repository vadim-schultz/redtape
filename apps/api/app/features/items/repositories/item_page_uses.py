"""Reads of the uses of a registry item: the entries that link to it, grouped by the using item (D3a).

A use is an entry that links to the item from a service of another item, or of no item. Its group is the using
item, or the title of the service when the service has no item. Each read is one statement.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session, aliased
from sqlalchemy.sql.expression import Subquery

from app.features.items.domain.item_facts import Occurrence, UseKey
from app.features.items.repositories.item_page import has_level
from app.features.items.repositories.item_page_mapping import use_pair_of
from app.features.items.repositories.item_page_rows import ENTRY_KINDS, UseRow
from app.models.discovery import CatalogueService
from app.models.document import Document
from app.models.items import DocumentServiceKey, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction
from app.models.search import CANONICAL_LOCALE


class ItemUseRepository:
    """Read the used-for groups of a registry item, one statement for each read, on the request session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def use_keys(self, document_id: uuid.UUID, *, offset: int, limit: int) -> list[UseKey]:
        """Return one window of the used-for groups of the item, ordered by title, then by item and kind."""
        uses = _uses(document_id)
        stmt = (
            _key_query(uses)
            .order_by(uses.c.title, uses.c.item_id.nulls_last(), uses.c.entry_kind, uses.c.plain_title)
            .offset(offset)
            .limit(limit)
        )
        return [
            UseKey(title=title, item_id=item_id, entry_kind=ENTRY_KINDS[kind], service_title=plain)
            for title, item_id, kind, plain in self._session.execute(stmt).tuples()
        ]

    def use_total(self, document_id: uuid.UUID) -> int:
        """Return the number of used-for groups of the item, without the window."""
        grouped = _key_query(_uses(document_id)).subquery()
        return int(self._session.scalar(select(func.count()).select_from(grouped)) or 0)

    def use_occurrences(self, document_id: uuid.UUID, keys: Sequence[UseKey]) -> list[tuple[UseKey, Occurrence]]:
        """Return the uses that fall into the groups of ``keys``, each with its group, in one statement."""
        if not keys:
            return []
        uses = _uses(document_id)
        ids = [key.item_id for key in keys if key.item_id is not None]
        plain = [key.service_title for key in keys if key.service_title is not None]
        stmt = select(*uses.c).where(or_(uses.c.item_id.in_(ids), uses.c.plain_title.in_(plain)))
        return [use_pair_of(UseRow(*row)) for row in self._session.execute(stmt).tuples()]


def _uses(document_id: uuid.UUID) -> Subquery:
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
            has_level(),
            or_(DocumentServiceKey.document_id.is_(None), DocumentServiceKey.document_id != document_id),
        )
    )
    return stmt.subquery()


def _key_query(uses: Subquery) -> Select[tuple[str, uuid.UUID | None, str, str | None]]:
    """Return the groups of the uses: the title, the using item, the entry kind and, without an item, the service title."""
    columns = (uses.c.title, uses.c.item_id, uses.c.entry_kind, uses.c.plain_title)
    return select(*columns).group_by(*columns)
