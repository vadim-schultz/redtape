"""Reads of the German source of a document translation: the unit of each document that holds a stored summary."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select

from app.features.discovery.repositories.base import SessionRepository
from app.features.translation.domain.unit import TranslationUnit
from app.models.document import Document


class DocumentSourceRepository(SessionRepository):
    """Read the German unit of documents whose summary was stored by synthesis (rung 2)."""

    def summary_units(self, document_ids: Sequence[UUID]) -> dict[UUID, TranslationUnit]:
        """Return the unit of every document in ``document_ids`` with a stored summary; the others are absent.

        A document with no stored summary (rung 0 or 1) has no ``summary_origin``, so it has no unit.
        """
        if not document_ids:
            return {}
        stmt = select(Document.id, Document.title_i18n, Document.description_i18n).where(
            Document.id.in_(document_ids), Document.summary_origin.is_not(None)
        )
        units = {
            row.id: TranslationUnit.of_summary(row.title_i18n, row.description_i18n)
            for row in self._session.execute(stmt)
        }
        return {document_id: unit for document_id, unit in units.items() if unit is not None}
