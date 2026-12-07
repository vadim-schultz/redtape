"""The card of a document: its discounted confidence, the union of its member categories and its representative's text."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.features.candidates.domain.rating import RatingWeights

if TYPE_CHECKING:
    from uuid import UUID

    from app.schema.candidate import CandidateCard
    from app.schema.document.read import DocumentCard, DocumentGroupRead


@dataclass(frozen=True, slots=True)
class DocumentFacts:
    """The stored facts of one document that its card reads."""

    id: UUID
    slug: str
    resolution_confidence: float
    representative_candidate_id: UUID | None
    group: DocumentGroupRead | None


class DocumentCardBuilder:
    """Build the card of a document from the candidate cards of its members."""

    def __init__(self, weights: RatingWeights) -> None:
        """Bind the builder to the rating weights the cards use."""
        self._weights = weights

    def build(self, facts: DocumentFacts, members: Sequence[CandidateCard]) -> DocumentCard:
        """Return the card of the document with ``facts`` and ``members``."""
        raise NotImplementedError
