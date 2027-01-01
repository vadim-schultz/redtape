"""Serve the item texts that are due for a vector, and store the vectors that match the current text (D4b)."""

from __future__ import annotations

from uuid import UUID

from app.features.search.repositories.item_embeddings import DueText, ItemEmbeddingRepository
from app.features.search.repositories.search import SearchTextBlob
from app.models.search import EMBEDDING_DIM
from app.schema.items.embeddings import (
    DueEmbedding,
    DueEmbeddingsResponse,
    EmbeddingsPutRequest,
    EmbeddingsPutResponse,
    EmbeddingVectorIn,
    ItemEmbeddingOutcome,
    ItemEmbeddingOutcomeKind,
)
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentInvalidError, StaticContentStore


class ItemEmbeddingService:
    """List the item texts that are due for a vector of one model, and store the vectors that the worker sends back."""

    def __init__(self, repository: ItemEmbeddingRepository, object_store: ObjectStore | None, model: str) -> None:
        """Bind the service to the vector rows, the blob store that holds the texts, and the configured model."""
        self._repo = repository
        self._blobs = StaticContentStore(object_store)
        self._model = model

    def due_page(self, *, cursor: UUID | None, limit: int) -> DueEmbeddingsResponse:
        """Return the due texts of up to ``limit`` items after ``cursor``; a corrupt text is skipped and counted."""
        rows = self._repo.due_texts(self._model, cursor, limit)
        texts = [self._text_or_none(row) for row in rows]
        items = [_due_embedding(row, text) for row, text in zip(rows, texts, strict=True) if text is not None]
        return DueEmbeddingsResponse(
            items=items, next_cursor=_next_cursor(rows, limit), skipped_corrupt=texts.count(None)
        )

    def put(self, body: EmbeddingsPutRequest) -> EmbeddingsPutResponse:
        """Store each vector of ``body`` that names the configured model and the right width and the current hash."""
        return EmbeddingsPutResponse(items=[self._store(body.model, vector) for vector in body.vectors])

    def _text_or_none(self, row: DueText) -> str | None:
        """Return the search text that the blob of ``row`` holds, or ``None`` when the blob is corrupt."""
        try:
            return SearchTextBlob.model_validate(self._blobs.get_json(row.pointer)).text
        except StaticContentInvalidError:
            return None

    def _store(self, model: str, vector: EmbeddingVectorIn) -> ItemEmbeddingOutcome:
        """Return the outcome of one vector: rejected for another model or width, stale for a changed text, else stored."""
        reason = self._rejection(model, vector)
        if reason is not None:
            return _answer(vector, "rejected", reason)
        stored = self._repo.put_vector(vector.document_id, model, vector.locale, vector.text_hash, vector.embedding)
        return _answer(vector, "stored" if stored else "stale")

    def _rejection(self, model: str, vector: EmbeddingVectorIn) -> str | None:
        """Return why ``vector`` can never be stored, or ``None`` when its model and width are right."""
        if model != self._model:
            return "model"
        if len(vector.embedding) != EMBEDDING_DIM:
            return "width"
        return None


def _due_embedding(row: DueText, text: str) -> DueEmbedding:
    """Return the due item of ``row`` with the search ``text`` read from its blob."""
    return DueEmbedding(document_id=row.document_id, locale=row.locale, text=text, text_hash=row.text_hash)


def _next_cursor(rows: list[DueText], limit: int) -> str | None:
    """Return the last item id of a full page, where the next page starts; ``None`` when the page is not full."""
    items = {row.document_id for row in rows}
    if not rows or len(items) < limit:
        return None
    return str(rows[-1].document_id)


def _answer(
    vector: EmbeddingVectorIn, outcome: ItemEmbeddingOutcomeKind, reason: str | None = None
) -> ItemEmbeddingOutcome:
    """Return the outcome of ``vector`` under the given ``outcome`` and ``reason``."""
    return ItemEmbeddingOutcome(document_id=vector.document_id, locale=vector.locale, outcome=outcome, reason=reason)
