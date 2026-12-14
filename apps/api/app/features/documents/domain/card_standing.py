"""The standing of a document card: its representative, and the text and translation the card shows (D-4, L2e)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.documents.domain.card import DocumentText, GermanText
from app.schema.candidate import CandidateCard, CandidateTranslationSummary


@dataclass(frozen=True, slots=True)
class Shown:
    """The text a card shows, the procedure its description names and the translation that stands behind the text."""

    text: DocumentText
    description_source: str | None
    translation: CandidateTranslationSummary | None


@dataclass(frozen=True, slots=True)
class Standing:
    """The representative of a document, the discounted confidence and rating, and what the card shows."""

    representative: CandidateCard
    confidence: float
    rating: float
    shown: Shown


def representative_of(stored: UUID | None, members: Sequence[CandidateCard]) -> CandidateCard:
    """Return the stored representative when it is a member, else the best-rated member: rating, then mentions, then id."""
    stored_member = next((member for member in members if member.id == stored), None)
    if stored_member is not None:
        return stored_member
    return min(members, key=lambda member: (-member.rating, -member.mention_count, str(member.id)))


def german_of(representative: CandidateCard, sources: Mapping[UUID, GermanText] | None) -> GermanText:
    """Return the German text of ``representative``; its served text stands in when the page did not read it."""
    if sources is None or representative.id not in sources:
        return GermanText(representative.title, representative.description)
    return sources[representative.id]


def representative_text(representative: CandidateCard, german: DocumentText, response_locale: str) -> DocumentText:
    """Return the representative's text, or its German text when the response is not in its language."""
    if response_locale != representative.text_locale:
        return german
    return DocumentText(representative.title, representative.description, representative.text_locale)
