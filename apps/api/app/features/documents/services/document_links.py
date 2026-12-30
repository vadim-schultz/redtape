"""Read and map the members, sources, captures and neighbours of a document; every row is read beside the document."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, TypedDict
from uuid import UUID

from app.features.candidates.domain.card_builder import CardContext, card_for, german_title, is_complete
from app.features.candidates.domain.detail import CAPTURE_PATH
from app.features.candidates.domain.links import evidence_keys
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.discovery.domain.excerpt_bundle import BundleText, bundle_pointer
from app.features.discovery.repositories.candidate_listing import CandidateMentionRow
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.features.documents.domain.card import MemberTranslation
from app.features.documents.domain.neighbours import Neighbour
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.static_text import StaticTextReader
from app.i18n_resolution import pick_i18n
from app.models.discovery import DiscoveryArtifact, DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import DocumentMember
from app.schema.candidate import CandidateCard
from app.schema.candidate.read import CandidateScreenshot, CandidateSource
from app.schema.document.members import DocumentMemberCard, DocumentMemberRead
from app.schema.document.neighbours import DocumentNeighbour
from app.shared.locale import DEFAULT_LOCALE, ResolvedLocale

MEMBER_CAP = 50
"""The most member cards one document detail carries; a longer list is flagged as truncated."""


class CardContexts(Protocol):
    """Build the candidate card context of a page of members; the candidate card context builder satisfies it."""

    def for_candidates(self, candidate_ids: Sequence[UUID], locale: ResolvedLocale) -> CardContext:
        """Return the card context of ``candidate_ids`` in ``locale``."""
        ...


SourcesOf = Callable[
    [Sequence[CandidateMentionRow], ResolvedLocale, Mapping[str, str], Mapping[str, BundleText]],
    list[CandidateSource],
]
"""The candidate domain rule that reduces mentions to one source per procedure, given the translations and the bundle texts."""
MemberRow = tuple[DocumentMember, DiscoveryDocumentCandidate]
"""One member of a document: its assignment and its candidate."""


@dataclass(frozen=True, slots=True)
class MemberReads:
    """The candidate-side collaborators of a member reader, injected by the provider as one value."""

    candidates: PublicCandidateRepository
    contexts: CardContexts
    sources_of: SourcesOf
    screenshot_limit: int
    excerpts: ExcerptBundleReader


class DetailMembers(TypedDict):
    """The member fields of a document detail: its capped cards, its sources and its representative's captures."""

    members: list[DocumentMemberCard]
    members_truncated: bool
    sources: list[CandidateSource]
    screenshots: list[CandidateScreenshot]


@dataclass(frozen=True, slots=True)
class NeighbourText:
    """The title, description and procedure title a neighbour serves, and the locale all three are written in."""

    title: str
    description: str
    procedure_title: str
    locale: str


def _stored(values: Mapping[str, str] | None, code: str) -> str:
    """Return the text stored under ``code``, or ``""`` when there is none."""
    return (values or {}).get(code, "")


def _in_locale(document: Document, fact: Neighbour, code: str, descriptions: Mapping[str, str]) -> NeighbourText | None:
    """Return the three texts in ``code`` when all three are complete there, else ``None``."""
    title = _stored(document.title_i18n, code)
    description = _stored(descriptions, code)
    procedure_title = _stored(fact.procedure_title_i18n, code)
    if not is_complete(title, description, procedure_title):
        return None
    return NeighbourText(title, description, procedure_title, code)


def _in_german(document: Document, fact: Neighbour, descriptions: Mapping[str, str]) -> NeighbourText:
    """Return the three texts in German, the fallback language of a response."""
    german = ResolvedLocale(code=DEFAULT_LOCALE, enabled=set())
    return NeighbourText(
        title=pick_i18n(document.title_i18n, german),
        description=pick_i18n(descriptions, german),
        procedure_title=pick_i18n(fact.procedure_title_i18n, german),
        locale=DEFAULT_LOCALE,
    )


def served_neighbour(
    document: Document, fact: Neighbour, locale: ResolvedLocale, descriptions: Mapping[str, str]
) -> NeighbourText:
    """Return the neighbour's three texts in one language: the request locale when all three are complete, else German.

    ``descriptions`` is the description map of ``document``, read through its pointer (S14, D-40).
    """
    in_locale = _in_locale(document, fact, locale.code, descriptions)
    if in_locale is None:
        return _in_german(document, fact, descriptions)
    return in_locale


@dataclass(frozen=True, slots=True)
class ListedTitle:
    """The title of a listed member and the locale it is written in (I3)."""

    text: str
    locale: str


def listed_title(
    candidate: DiscoveryDocumentCandidate, translation: MemberTranslation | None, language: str
) -> ListedTitle:
    """Return the title of a listed member in ``language``: its translated title in that language, else its German title."""
    if language == DEFAULT_LOCALE or translation is None or translation.title is None:
        return ListedTitle(german_title(candidate.title_i18n), DEFAULT_LOCALE)
    return ListedTitle(translation.title, language)


class DocumentLinkMapper:
    """Build the neighbour and member read models of a document; a neighbour's description is read through its pointer."""

    def __init__(self, texts: StaticTextReader) -> None:
        """Bind the mapper to the reader of the description blobs (D-40)."""
        self._texts = texts

    def member(
        self, member: DocumentMember, candidate: DiscoveryDocumentCandidate, title: ListedTitle
    ) -> DocumentMemberRead:
        """Map one member and its candidate to the member read model, with the title and the locale it is written in (I3)."""
        return DocumentMemberRead(
            id=candidate.id,
            key=candidate.key,
            title=title.text,
            text_locale=title.locale,
            confidence=member.confidence,
            method=member.method,
        )

    def capture(self, candidate_id: UUID, artifact: DiscoveryArtifact) -> CandidateScreenshot:
        """Map one screenshot of a procedure that mentions ``candidate_id`` to its capture on the candidate route."""
        return CandidateScreenshot(
            url=CAPTURE_PATH.format(candidate_id=candidate_id, artifact_id=artifact.id),
            fetched_at=artifact.fetched_at,
        )

    def member_card(self, member: DocumentMember, card: CandidateCard) -> DocumentMemberCard:
        """Map one member and its candidate card to the member card, with the member's own method and confidence."""
        return DocumentMemberCard(
            id=card.id,
            key=card.key,
            title=card.title,
            description=card.description,
            text_locale=card.text_locale,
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
        """Map one neighbour and the document it names to its read model, its three texts in one language."""
        text = served_neighbour(document, fact, locale, self._texts.description_of(document))
        return DocumentNeighbour(
            id=document.id,
            slug=document.slug,
            title=text.title,
            description=text.description,
            text_locale=text.locale,
            condition=fact.condition,
            is_optional=fact.is_optional,
            excerpt=fact.excerpt,
            basis=fact.basis,
            procedure_title=text.procedure_title,
        )


class DocumentMemberReader:
    """Read the member cards, the sources and the representative's captures of a document from its members."""

    def __init__(self, repository: DocumentRepository, reads: MemberReads, texts: StaticTextReader) -> None:
        """Bind the reader to the document rows, the candidate-side collaborators in ``reads`` and the description blobs."""
        self._repo = repository
        self._reads = reads
        self._links = DocumentLinkMapper(texts)

    def fields(self, document: Document, locale: ResolvedLocale) -> DetailMembers:
        """Return the member fields of the detail of ``document``, with the cards capped at ``MEMBER_CAP``."""
        rows = self._repo.member_rows(document.id)
        return DetailMembers(
            members=self._member_cards(rows[:MEMBER_CAP], locale),
            members_truncated=len(rows) > MEMBER_CAP,
            sources=self._sources(rows, locale),
            screenshots=self._captures(document.representative_candidate_id),
        )

    def _member_cards(self, rows: Sequence[MemberRow], locale: ResolvedLocale) -> list[DocumentMemberCard]:
        if not rows:
            return []
        cards = self._candidate_cards([candidate.id for _, candidate in rows], locale)
        return [
            self._links.member_card(member, cards[candidate.id]) for member, candidate in rows if candidate.id in cards
        ]

    def _candidate_cards(self, candidate_ids: Sequence[UUID], locale: ResolvedLocale) -> dict[UUID, CandidateCard]:
        context = self._reads.contexts.for_candidates(candidate_ids, locale)
        return {row.candidate.id: card_for(row, context) for row in self._repo.member_card_rows(candidate_ids, ())}

    def _sources(self, rows: Sequence[MemberRow], locale: ResolvedLocale) -> list[CandidateSource]:
        mentions = [
            mention for _, candidate in rows for mention in self._reads.candidates.list_candidate_mentions(candidate.id)
        ]
        texts = self._member_texts(rows)
        translations = self._reads.candidates.evidence_translations_for(evidence_keys(texts, mentions), locale.code)
        return self._reads.sources_of(mentions, locale, translations, texts)

    def _member_texts(self, rows: Sequence[MemberRow]) -> dict[str, BundleText]:
        """Return the excerpts of every member's bundle, merged; a member without a readable bundle adds none."""
        texts: dict[str, BundleText] = {}
        for _, candidate in rows:
            pointer = bundle_pointer(
                candidate.excerpt_bundle_storage_key,
                candidate.excerpt_bundle_sha256,
                candidate.excerpt_bundle_size_bytes,
            )
            texts.update(self._reads.excerpts.texts(pointer))
        return texts

    def _captures(self, representative_id: UUID | None) -> list[CandidateScreenshot]:
        if representative_id is None:
            return []
        artifacts = self._reads.candidates.list_screenshots(representative_id, self._reads.screenshot_limit)
        return [self._links.capture(representative_id, artifact) for artifact in artifacts]
