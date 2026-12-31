"""Reads and writes of the item vectors: the texts that have no current vector, and the upsert of one vector (D4b)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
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
        current = (
            select(DocumentEmbedding.document_id)
            .where(
                DocumentEmbedding.document_id == DocumentSearchText.document_id,
                DocumentEmbedding.locale == DocumentSearchText.locale,
                DocumentEmbedding.model == model,
                DocumentEmbedding.text_hash == DocumentSearchText.content_hash,
            )
            .exists()
        )
        due = (
            select(DocumentSearchText.document_id)
            .join(Document, Document.id == DocumentSearchText.document_id)
            .where(Document.origin == DocumentOrigin.REGISTRY, Document.merged_into_id.is_(None), ~current)
        )
        if after is not None:
            due = due.where(DocumentSearchText.document_id > after)
        ids = due.distinct().order_by(DocumentSearchText.document_id).limit(limit)
        stmt = (
            select(DocumentSearchText)
            .where(DocumentSearchText.document_id.in_(ids), ~current)
            .order_by(DocumentSearchText.document_id, DocumentSearchText.locale)
        )
        return [
            DueText(
                row.document_id,
                row.locale,
                row.content_hash,
                StaticContentPointer(row.text_storage_key, row.text_content_sha256, row.text_size_bytes),
            )
            for row in self._session.scalars(stmt)
        ]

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
