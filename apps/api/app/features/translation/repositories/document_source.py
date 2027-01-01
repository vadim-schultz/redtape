"""Reads of the German source of a document translation: the unit of each resolved summary and each registry item."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Final, Protocol
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.features.discovery.repositories.base import SessionRepository
from app.features.translation.domain.unit import TranslationUnit
from app.models.document import Document
from app.models.resolution import DocumentOrigin
from app.shared.locale import DEFAULT_LOCALE


class DescriptionReader(Protocol):
    """Read the description map of a document through its pointer; the service that owns the blobs supplies it."""

    def description_of(self, document: Document) -> dict[str, str]:
        """Return the description map that ``document`` serves."""


UnitOf = Callable[[Mapping[str, str] | None, Mapping[str, str]], TranslationUnit | None]
"""The unit of a document from its title map and its description map; ``None`` when the document has no unit."""


def _item_unit(title_i18n: Mapping[str, str] | None, texts: Mapping[str, str]) -> TranslationUnit | None:
    """Return the unit of a registry item: its name, and its German description when it has one."""
    return TranslationUnit.of_card(title_i18n, texts.get(DEFAULT_LOCALE))


def _summary_unit(title_i18n: Mapping[str, str] | None, texts: Mapping[str, str]) -> TranslationUnit | None:
    """Return the unit of a resolved document: its German summary, or ``None`` when it has none."""
    return TranslationUnit.of_summary(title_i18n, texts)


_UNIT_BY_ORIGIN: Final[Mapping[DocumentOrigin, UnitOf]] = {DocumentOrigin.REGISTRY: _item_unit}
"""The unit of a document by its origin; every other origin reads its stored summary."""


class DocumentSourceRepository(SessionRepository):
    """Read the German unit of the documents that translation serves."""

    def __init__(self, session: Session, texts: DescriptionReader) -> None:
        """Bind the repository to ``session`` and to the reader of the description blobs."""
        super().__init__(session)
        self._texts = texts

    def document_units(self, document_ids: Sequence[UUID]) -> dict[UUID, TranslationUnit]:
        """Return the unit of every document in ``document_ids`` that has one; the others are absent.

        A registry item always has a unit, so that its name can be translated. A resolved document has one only when
        it holds a stored summary (rung 2); a document with rung 0 or 1 has none.
        """
        if not document_ids:
            return {}
        stmt = select(Document).where(
            Document.id.in_(document_ids),
            or_(Document.summary_origin.is_not(None), Document.origin == DocumentOrigin.REGISTRY),
        )
        units = {document.id: self._unit_of(document) for document in self._session.scalars(stmt)}
        return {document_id: unit for document_id, unit in units.items() if unit is not None}

    def _unit_of(self, document: Document) -> TranslationUnit | None:
        """Return the unit of ``document``, read through the unit map of its origin."""
        unit_of = _UNIT_BY_ORIGIN.get(document.origin, _summary_unit)
        return unit_of(document.title_i18n, self._texts.description_of(document))
