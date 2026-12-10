"""Read and map the members, sources, captures and neighbours of a document; every row is read beside the document."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Protocol, TypedDict
from uuid import UUID

from app.features.candidates.domain.card_builder import CardContext, card_for
from app.features.candidates.domain.detail import CAPTURE_PATH
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.discovery.repositories.candidate_listing import CandidateMentionRow
from app.features.documents.domain.neighbours import Neighbour
from app.features.documents.repository import DocumentRepository
from app.i18n_resolution import pick_i18n
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import DocumentMember
from app.schema.candidate import CandidateCard
from app.schema.candidate.read import CandidateScreenshot, CandidateSource
from app.schema.document.members import DocumentMemberCard, DocumentMemberRead
from app.schema.document.neighbours import DocumentNeighbour
from app.shared.locale import ResolvedLocale

MEMBER_CAP = 50
"""The most member cards one document detail carries; a longer list is flagged as truncated."""


class CardContexts(Protocol):
    """Build the candidate card context of a page of members; the candidate card context builder satisfies it."""

    def for_candidates(self, candidate_ids: Sequence[UUID], locale: ResolvedLocale) -> CardContext:
        """Return the card context of ``candidate_ids`` in ``locale``."""
        ...


SourcesOf = Callable[[Sequence[CandidateMentionRow], ResolvedLocale], list[CandidateSource]]
"""The candidate domain rule that reduces mentions to one source per procedure, injected by the provider."""


class DetailMembers(TypedDict):
    """The member fields of a document detail: its capped cards, its sources and its representative's captures."""

    members: list[DocumentMemberCard]
    members_truncated: bool
    sources: list[CandidateSource]
    screenshots: list[CandidateScreenshot]


class DocumentLinkMapper:
    """Build the neighbour and member read models of a document."""

    def member(
        self, member: DocumentMember, candidate: DiscoveryDocumentCandidate, locale: ResolvedLocale
    ) -> DocumentMemberRead:
        """Map one member and its candidate to the member read model, with the candidate's localized title."""
        return DocumentMemberRead(
            id=candidate.id,
            key=candidate.key,
            title=pick_i18n(candidate.title_i18n, locale),
            confidence=member.confidence,
            method=member.method,
        )

    def member_card(self, member: DocumentMember, card: CandidateCard) -> DocumentMemberCard:
        """Map one member and its candidate card to the member card, with the member's own method and confidence."""
        return DocumentMemberCard(
            id=card.id,
            key=card.key,
            title=card.title,
            description=card.description,
            categories=card.categories,
            flags=card.flags,
            rating=card.rating,
            method=member.method,
            confidence=member.confidence,
        )

    def neighbours(
        self, facts: Sequence[Neighbour], documents: Mapping[UUID, Document], locale: ResolvedLocale
    ) -> list[DocumentNeighbour]:
        """Map the neighbours whose document is in ``documents``, ordered by title then id; the others are dropped."""
        mapped = [
            self.neighbour(fact, documents[fact.document_id], locale) for fact in facts if fact.document_id in documents
        ]
        return sorted(mapped, key=lambda item: (item.title.casefold(), item.id))

    def neighbour(self, fact: Neighbour, document: Document, locale: ResolvedLocale) -> DocumentNeighbour:
        """Map one neighbour and the document it names to its read model."""
        return DocumentNeighbour(
            id=document.id,
            slug=document.slug,
            title=pick_i18n(document.title_i18n, locale),
            description=pick_i18n(document.description_i18n, locale),
            condition=fact.condition,
            is_optional=fact.is_optional,
            excerpt=fact.excerpt,
            basis=fact.basis,
        )


class DocumentMemberReader:
    """Read the member cards, the sources and the representative's captures of a document from its members."""

    def __init__(
        self,
        repository: DocumentRepository,
        candidates: PublicCandidateRepository,
        contexts: CardContexts,
        sources_of: SourcesOf,
        screenshot_limit: int,
    ) -> None:
        """Bind the reader to the document rows, the candidate reads, the card contexts and the source rule."""
        self._repo = repository
        self._candidates = candidates
        self._contexts = contexts
        self._sources_of = sources_of
        self._screenshot_limit = screenshot_limit
        self._links = DocumentLinkMapper()

    def fields(self, document: Document, locale: ResolvedLocale) -> DetailMembers:
        """Return the member fields of the detail of ``document``, with the cards capped at ``MEMBER_CAP``."""
        rows = self._repo.member_rows(document.id)
        return DetailMembers(
            members=self._member_cards(rows[:MEMBER_CAP], locale),
            members_truncated=len(rows) > MEMBER_CAP,
            sources=self._sources(rows, locale),
            screenshots=self._captures(document.representative_candidate_id),
        )

    def _member_cards(
        self, rows: Sequence[tuple[DocumentMember, DiscoveryDocumentCandidate]], locale: ResolvedLocale
    ) -> list[DocumentMemberCard]:
        if not rows:
            return []
        candidate_ids = [candidate.id for _, candidate in rows]
        context = self._contexts.for_candidates(candidate_ids, locale)
        cards = {row.candidate.id: card_for(row, context) for row in self._repo.member_card_rows(candidate_ids, ())}
        return [
            self._links.member_card(member, cards[candidate.id]) for member, candidate in rows if candidate.id in cards
        ]

    def _sources(
        self, rows: Sequence[tuple[DocumentMember, DiscoveryDocumentCandidate]], locale: ResolvedLocale
    ) -> list[CandidateSource]:
        mentions = [
            mention for _, candidate in rows for mention in self._candidates.list_candidate_mentions(candidate.id)
        ]
        return self._sources_of(mentions, locale)

    def _captures(self, representative_id: UUID | None) -> list[CandidateScreenshot]:
        if representative_id is None:
            return []
        artifacts = self._candidates.list_screenshots(representative_id, self._screenshot_limit)
        return [
            CandidateScreenshot(
                url=CAPTURE_PATH.format(candidate_id=representative_id, artifact_id=artifact.id),
                fetched_at=artifact.fetched_at,
            )
            for artifact in artifacts
        ]
