"""Wire shapes of the item embeddings: the texts that are due for a vector, and the vectors a worker writes (D4b)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

MAX_EMBEDDING_PUT = 100
"""The vectors one put request carries at most."""

ItemEmbeddingOutcomeKind = Literal["stored", "stale", "rejected"]
"""What the API did with one vector."""


class DueEmbedding(BaseModel):
    """One search text that needs a vector: the item, its locale, the text and the hash it was built from."""

    document_id: UUID
    locale: str
    text: str
    text_hash: str


class DueEmbeddingsResponse(BaseModel):
    """One page of due texts; ``next_cursor`` is the last item id of the page, or ``None`` on the last page.

    ``skipped_corrupt`` counts the texts of the page whose blob is corrupt. They stay due, so the next run counts
    them again.
    """

    items: list[DueEmbedding] = Field(default_factory=list)
    next_cursor: str | None = None
    skipped_corrupt: int = 0


class EmbeddingVectorIn(BaseModel):
    """One vector of a put: the text it was computed from, by item, locale and hash."""

    document_id: UUID
    locale: str = Field(min_length=1, max_length=16)
    text_hash: str = Field(min_length=1, max_length=64)
    embedding: list[float] = Field(min_length=1)


class EmbeddingsPutRequest(BaseModel):
    """The model that computed the vectors, and the vectors of one batch."""

    model: str = Field(min_length=1, max_length=100)
    vectors: list[EmbeddingVectorIn] = Field(min_length=1, max_length=MAX_EMBEDDING_PUT)


class ItemEmbeddingOutcome(BaseModel):
    """What the API did with one vector: stored, stale (the text changed) or rejected (model or width)."""

    document_id: UUID
    locale: str
    outcome: ItemEmbeddingOutcomeKind
    reason: str | None = None


class EmbeddingsPutResponse(BaseModel):
    """One outcome per vector of the request, in request order."""

    items: list[ItemEmbeddingOutcome]
