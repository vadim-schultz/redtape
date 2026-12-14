"""The rows that one page of document cards reads, with the lookups the card builder makes on them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from pydantic import JsonValue

from app.features.documents.domain.card import GermanText, MemberTranslation
from app.features.documents.domain.summary import MemberExcerpt
from app.models.document import Document
from app.models.resolution import DocumentGroup
from app.models.taxonomy import Category
from app.schema.candidate import CandidateCard
from app.shared.locale import ResolvedLocale


@dataclass(frozen=True, slots=True)
class DocumentPage:
    """What one page of cards reads, each kind read once for the whole page."""

    members: Mapping[UUID, Sequence[UUID]]
    cards: Mapping[UUID, CandidateCard]
    sources: Mapping[UUID, GermanText]
    excerpts: Mapping[UUID, Sequence[MemberExcerpt]]
    links: Mapping[UUID, Sequence[tuple[Category, float]]]
    groups: Mapping[UUID, DocumentGroup]
    notes: Mapping[UUID, Sequence[Mapping[str, JsonValue]]]
    translations: Mapping[UUID, Sequence[MemberTranslation]]
    locale: ResolvedLocale

    def group_of(self, document: Document) -> DocumentGroup | None:
        """Return the group row of ``document``, or ``None`` when it has no group or the page did not read it."""
        return None if document.group_id is None else self.groups.get(document.group_id)

    def member_cards_of(self, document: Document) -> list[CandidateCard]:
        """Return the cards of the document's members that the page loaded, in member id order."""
        return [
            self.cards[candidate_id] for candidate_id in self.members.get(document.id, ()) if candidate_id in self.cards
        ]
