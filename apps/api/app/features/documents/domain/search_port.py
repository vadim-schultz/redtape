"""The search port of the document list: the retrieval a query runs, chosen by the search feature's planner."""

from __future__ import annotations

from typing import Protocol

from app.features.search.repositories.retrieval import DocumentRetrieval


class DocumentSearchPort(Protocol):
    """Choose the retrieval that a document query runs; ``None`` keeps the legacy title match."""

    def retrieval_for(self, text: str, locale: str) -> DocumentRetrieval | None:
        """Return the retrieval of the query ``text`` in ``locale``, or ``None`` when no fused search applies."""
        ...
