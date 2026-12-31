"""Reads and writes of the item vectors: the texts that have no current vector, and the upsert of one vector (D4b)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import ColumnElement, Select, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.features.discovery.repositories.base import SessionRepository
from app.models.document import Document
from app.models.resolution import DocumentOrigin
from app.models.search import EMBEDDING_DIM, DocumentEmbedding, DocumentSearchText
from app.shared.static_content import StaticContentPointer


@dataclass(frozen=True, slots=True)
class DueText:
    """One search text of a registry item that has no vector of the model for its current hash."""

    document_id: UUID
    locale: str
    text_hash: str
    pointer: StaticContentPointer


class ItemEmbeddingRepository(SessionRepository):
    """Read the search texts that are due for a vector, and write the vectors that are current."""

    def due_texts(self, model: str, after: UUID | None, limit: int) -> list[DueText]:
        """Return every due text of up to ``limit`` registry items after ``after``, in item and locale order."""
        stmt = (
            select(DocumentSearchText)
            .where(DocumentSearchText.document_id.in_(_due_item_ids(model, after, limit)), ~_has_current(model))
            .order_by(DocumentSearchText.document_id, DocumentSearchText.locale)
        )
        return [_due_text(row) for row in self._session.scalars(stmt)]

    def put_vector(self, document_id: UUID, model: str, locale: str, text_hash: str, embedding: list[float]) -> bool:
        """Store ``embedding`` for the text of ``document_id`` in ``locale``; return ``False`` when ``text_hash`` is stale."""
        current = self._session.scalar(
            select(DocumentSearchText.content_hash).where(
                DocumentSearchText.document_id == document_id, DocumentSearchText.locale == locale
            )
        )
        if current != text_hash:
            return False
        values = {"dim": EMBEDDING_DIM, "text_hash": text_hash, "embedding": embedding}
        insert = pg_insert(DocumentEmbedding).values(document_id=document_id, model=model, locale=locale, **values)
        self._session.execute(
            insert.on_conflict_do_update(
                index_elements=[DocumentEmbedding.document_id, DocumentEmbedding.model, DocumentEmbedding.locale],
                set_=values,
            )
        )
        return True


def _has_current(model: str) -> ColumnElement[bool]:
    """Return the predicate that a vector of ``model`` is stored for the current hash of the text it names."""
    return (
        select(DocumentEmbedding.document_id)
        .where(
            DocumentEmbedding.document_id == DocumentSearchText.document_id,
            DocumentEmbedding.locale == DocumentSearchText.locale,
            DocumentEmbedding.model == model,
            DocumentEmbedding.text_hash == DocumentSearchText.content_hash,
        )
        .exists()
    )


def _due_item_ids(model: str, after: UUID | None, limit: int) -> Select:
    """Return the ids of up to ``limit`` live registry items after ``after`` that have a text with no current vector."""
    due = (
        select(DocumentSearchText.document_id)
        .join(Document, Document.id == DocumentSearchText.document_id)
        .where(Document.origin == DocumentOrigin.REGISTRY, Document.merged_into_id.is_(None), ~_has_current(model))
    )
    if after is not None:
        due = due.where(DocumentSearchText.document_id > after)
    return due.distinct().order_by(DocumentSearchText.document_id).limit(limit)


def _due_text(row: DocumentSearchText) -> DueText:
    """Return the due text of a search-text row, with the pointer of its blob."""
    pointer = StaticContentPointer(row.text_storage_key, row.text_content_sha256, row.text_size_bytes)
    return DueText(row.document_id, row.locale, row.content_hash, pointer)
