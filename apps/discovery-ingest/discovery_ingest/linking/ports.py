"""The ports of the key commands: where the candidates and the entry texts come from, so that tests can replace them."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from discovery_ingest.items.models import EntriesPage
from discovery_ingest.linking.retrieval import Candidate


class CandidateSource(Protocol):
    """Offer the registry candidates of each entry text, in the order given."""

    def candidates_for(self, entries: Sequence[str]) -> list[list[Candidate]]:
        """Return one candidate list per entry text."""
        ...


class EntriesSource(Protocol):
    """Serve the distinct entry texts page by page."""

    def entries_page(self, *, cursor: str | None, limit: int) -> EntriesPage:
        """Return one page of entries after ``cursor``, or the first page when it is ``None``."""
        ...
