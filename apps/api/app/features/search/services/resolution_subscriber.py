"""The resolution side of the embedding-stored event: a stored canonical-locale vector queues its candidate."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.features.search.services.complete import EmbeddingStored, EmbeddingStoredSubscriber
from app.models.search import CANONICAL_LOCALE


class ResolutionEnqueuePort(Protocol):
    """The enqueue service that the hook calls: queue ``candidate_id`` for resolution at ``text_hash``."""

    def enqueue(self, candidate_id: UUID, model: str, text_hash: str) -> bool:
        """Queue the candidate and return whether an open task now carries ``text_hash``."""


def enqueue_resolution_on_embedded(port: ResolutionEnqueuePort) -> EmbeddingStoredSubscriber:
    """Return the subscriber that queues the candidate of each stored vector in the canonical locale, through ``port``."""

    def on_embedding_stored(stored: EmbeddingStored) -> None:
        if stored.locale != CANONICAL_LOCALE:
            return
        port.enqueue(stored.candidate_id, stored.model, stored.text_hash)

    return on_embedding_stored
