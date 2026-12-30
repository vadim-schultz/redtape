"""Reads of the German source of a document translation: the unit of each document that holds a stored summary."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.discovery.repositories.base import SessionRepository
from app.features.translation.domain.unit import TranslationUnit
from app.models.document import Document


class DescriptionReader(Protocol):
    """Read the description map of a document through its pointer; the service that owns the blobs supplies it."""

    def description_of(self, document: Document) -> dict[str, str]:
        """Return the description map that ``document`` serves."""


class DocumentSourceRepository(SessionRepository):
    """Read the German unit of documents whose summary was stored by synthesis (rung 2)."""

    def __init__(self, session: Session, texts: DescriptionReader) -> None:
        """Bind the repository to ``session`` and to the reader of the description blobs."""
        super().__init__(session)
        self._texts = texts

    def summary_units(self, document_ids: Sequence[UUID]) -> dict[UUID, TranslationUnit]:
        """Return the unit of every document in ``document_ids`` with a stored summary; the others are absent.

        A document with no stored summary (rung 0 or 1) has no ``summary_origin``, so it has no unit.
        """
        if not document_ids:
            return {}
        stmt = select(Document).where(Document.id.in_(document_ids), Document.summary_origin.is_not(None))
        units = {
            document.id: TranslationUnit.of_summary(document.title_i18n, self._texts.description_of(document))
            for document in self._session.scalars(stmt)
        }
        return {document_id: unit for document_id, unit in units.items() if unit is not None}
