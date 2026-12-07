"""The card of a document: its discounted confidence, the union of its member categories and its representative's text."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.resolution.domain.confidence import discount_confidence
from app.schema.candidate import CandidateCard
from app.schema.document.read import DocumentCard, DocumentGroupRead
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.card.rating import RatingWeights, rating_inputs, rating_of


@dataclass(frozen=True, slots=True)
class DocumentFacts:
    """The stored facts of one document that its card reads."""

    id: UUID
    slug: str
    resolution_confidence: float
    representative_candidate_id: UUID | None
    group: DocumentGroupRead | None


@dataclass(frozen=True, slots=True)
class _Standing:
    """The representative of a document and the discounted confidence and rating its card shows."""

    representative: CandidateCard
    confidence: float
    rating: float


def _check_resolution(resolution: float) -> None:
    """Reject a resolution confidence outside 0 to 1; the table's check constraint says the same."""
    if not 0 <= resolution <= 1:
        raise ValueError("resolution_confidence must be between 0 and 1")


def union_categories(members: Sequence[CandidateCard]) -> list[CategoryTagRead]:
    """Return the categories of ``members``, each once at its highest member score, best first, then by code."""
    tags = [tag for member in members for tag in member.categories]
    best: dict[str, CategoryTagRead] = {}
    for tag in sorted(tags, key=lambda item: -item.confidence):
        best.setdefault(tag.code, tag)
    return sorted(best.values(), key=lambda tag: (-tag.confidence, tag.code))


def _representative(stored: UUID | None, members: Sequence[CandidateCard]) -> CandidateCard:
    """Return the stored representative when it is a member, else the best-rated member: rating, then mentions, then id."""
    stored_member = next((member for member in members if member.id == stored), None)
    if stored_member is not None:
        return stored_member
    return min(members, key=lambda member: (-member.rating, -member.mention_count, str(member.id)))


def _document_card(facts: DocumentFacts, members: Sequence[CandidateCard], standing: _Standing) -> DocumentCard:
    """Return the card that shows the representative's text, the union of the members' categories and their mentions."""
    representative = standing.representative
    return DocumentCard(
        id=facts.id,
        slug=facts.slug,
        title=representative.title,
        description=representative.description,
        description_source=representative.description_source,
        categories=union_categories(members),
        mention_count=sum(member.mention_count for member in members),
        confidence=standing.confidence,
        flags=representative.flags,
        rating=standing.rating,
        translation=representative.translation,
        group=facts.group,
    )


class DocumentCardBuilder:
    """Build the card of a document from the candidate cards of its members."""

    def __init__(self, weights: RatingWeights) -> None:
        """Bind the builder to the rating weights the cards use."""
        self._weights = weights

    def build(self, facts: DocumentFacts, members: Sequence[CandidateCard]) -> DocumentCard:
        """Return the card of the document with ``facts`` and ``members``, discounted by its resolution confidence."""
        _check_resolution(facts.resolution_confidence)
        if not members:
            raise ValueError("a document with no members has no card")
        confidence = discount_confidence(max(member.confidence for member in members), facts.resolution_confidence)
        representative = _representative(facts.representative_candidate_id, members)
        rating = rating_of(rating_inputs(representative.flags, confidence), self._weights)
        return _document_card(facts, members, _Standing(representative, confidence, rating))
