"""Build the document cards of one page: resolved documents from their member cards, suggestions from their own text."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.candidates.domain.card_builder import (
    CardContext,
    card_for,
    german_title,
    is_complete,
    served_pair,
)
from app.features.candidates.repositories import CardRow
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.documents.domain.card import (
    DocumentCardBuilder,
    DocumentFacts,
    DocumentText,
    GermanText,
    document_only_card,
    text_in,
)
from app.features.documents.domain.summary import FragmentCheck, MemberExcerpt
from app.features.documents.repository import DocumentRepository
from app.features.taxonomy.service import TaxonomyService
from app.models.document import Document
from app.models.resolution import DocumentGroup
from app.models.taxonomy import Category
from app.schema.candidate import CandidateCard
from app.schema.document.read import DocumentCard, DocumentGroupRead
from app.shared.card.rating import RatingWeights
from app.shared.locale import DEFAULT_LOCALE, ResolvedLocale


@dataclass(frozen=True, slots=True)
class _Page:
    """What one page of cards reads, each kind read once for the whole page."""

    members: Mapping[UUID, Sequence[UUID]]
    cards: Mapping[UUID, CandidateCard]
    sources: Mapping[UUID, GermanText]
    excerpts: Mapping[UUID, Sequence[MemberExcerpt]]
    links: Mapping[UUID, Sequence[tuple[Category, float]]]
    groups: Mapping[UUID, DocumentGroup]
    locale: ResolvedLocale


class DocumentCardAssembler:
    """Build the cards of documents in a page; a document with members shows their cards, one without shows its own."""

    def __init__(
        self,
        repository: DocumentRepository,
        contexts: CardContextBuilder,
        taxonomy: TaxonomyService,
        weights: RatingWeights,
        is_fragment: FragmentCheck,
    ) -> None:
        """Bind the assembler to the repository, the candidate card context, the taxonomy, the weights and the fragment check."""
        self._repo = repository
        self._contexts = contexts
        self._taxonomy = taxonomy
        self._weights = weights
        self._builder = DocumentCardBuilder(weights, is_fragment)

    def cards(
        self, documents: Sequence[Document], *, locale: ResolvedLocale, category_codes: Sequence[str]
    ) -> list[DocumentCard]:
        """Return one card per document, in the order given; ``category_codes`` select the member confidence."""
        if not documents:
            return []
        page = self._read_page(documents, locale, category_codes)
        return [self._card(document, page, ()) for document in documents]

    def detail_card(
        self, document: Document, *, locale: ResolvedLocale, companions: Sequence[str | None]
    ) -> DocumentCard:
        """Return the card of ``document`` for its detail, decided with ``companions``: the texts its detail shows beside it.

        ``companions`` are the group label and the requirement notes, in the request locale. The card serves the request
        locale only when the own title and every companion have a value in it (L2e).
        """
        page = self._read_page([document], locale, ())
        return self._card(document, page, companions)

    def _read_page(self, documents: Sequence[Document], locale: ResolvedLocale, category_codes: Sequence[str]) -> _Page:
        document_ids = [document.id for document in documents]
        members = self._repo.member_candidate_ids(document_ids)
        cards, sources = self._member_cards(_distinct(members), locale, category_codes)
        return _Page(
            members=members,
            cards=cards,
            sources=sources,
            excerpts=self._repo.member_excerpts(document_ids),
            links=self._repo.category_links(_memberless_ids(documents, members)),
            groups=self._repo.groups_of(_group_ids(documents)),
            locale=locale,
        )

    def _member_cards(
        self, candidate_ids: Sequence[UUID], locale: ResolvedLocale, category_codes: Sequence[str]
    ) -> tuple[dict[UUID, CandidateCard], dict[UUID, GermanText]]:
        """Return the cards of the members and their German texts, read in one batch for the page."""
        if not candidate_ids:
            return {}, {}
        context = self._contexts.for_candidates(candidate_ids, locale)
        rows = self._repo.member_card_rows(candidate_ids, category_codes)
        cards = {row.candidate.id: card_for(row, context) for row in rows}
        sources = {row.candidate.id: _member_german_text(row, context) for row in rows}
        return cards, sources

    def _card(self, document: Document, page: _Page, companions: Sequence[str | None]) -> DocumentCard:
        facts = self._facts(document, page, companions)
        members = _member_cards_of(document, page)
        if members:
            return self._builder.build(facts, members, sources=page.sources)
        return document_only_card(
            facts,
            text=_own_text(document, page.locale, companions),
            categories=[
                self._taxonomy.to_category_tag(category, locale=page.locale, confidence=confidence)
                for category, confidence in page.links.get(document.id, ())
            ],
            weights=self._weights,
        )

    def _facts(self, document: Document, page: _Page, companions: Sequence[str | None]) -> DocumentFacts:
        """Return the stored facts of ``document``, its group, its response locale and its members' excerpts."""
        return DocumentFacts(
            id=document.id,
            slug=document.slug,
            resolution_confidence=document.resolution_confidence,
            representative_candidate_id=document.representative_candidate_id,
            group=self._group_read(document, page),
            excerpts=tuple(page.excerpts.get(document.id, ())),
            response_locale=_response_locale(document, page.locale, companions),
        )

    @staticmethod
    def _group_read(document: Document, page: _Page) -> DocumentGroupRead | None:
        group = None if document.group_id is None else page.groups.get(document.group_id)
        if group is None:
            return None
        return DocumentGroupRead.from_group(group, page.locale)


def _memberless_ids(documents: Sequence[Document], members: Mapping[UUID, Sequence[UUID]]) -> list[UUID]:
    """Return the ids of the documents of the page that have no member."""
    return [document.id for document in documents if not members.get(document.id)]


def _group_ids(documents: Sequence[Document]) -> set[UUID]:
    """Return the ids of the groups that the documents of the page belong to."""
    return {document.group_id for document in documents if document.group_id is not None}


def _distinct(members: Mapping[UUID, Sequence[UUID]]) -> list[UUID]:
    """Return every member candidate id of the page once, in the order first seen."""
    return list(dict.fromkeys(candidate_id for ids in members.values() for candidate_id in ids))


def _member_german_text(row: CardRow, context: CardContext) -> GermanText:
    """Return the German title and excerpt of the member of ``row``, the text its summary is composed from."""
    return GermanText(german_title(row.candidate.title_i18n), context.describe(row.candidate.id)[0])


def _member_cards_of(document: Document, page: _Page) -> list[CandidateCard]:
    """Return the cards of the document's members that the page loaded, in member id order."""
    return [
        page.cards[candidate_id] for candidate_id in page.members.get(document.id, ()) if candidate_id in page.cards
    ]


def _response_locale(document: Document, locale: ResolvedLocale, companions: Sequence[str | None]) -> str:
    """Return the request locale when the own title and every companion have a value in it, else German (L2e)."""
    code = locale.code
    return code if is_complete(text_in(document.title_i18n, code), *companions) else DEFAULT_LOCALE


def _own_text(document: Document, locale: ResolvedLocale, companions: Sequence[str | None]) -> DocumentText:
    """Return the title and description a memberless document shows: its own pair when every companion is complete too."""
    code = locale.code
    titles, descriptions = document.title_i18n or {}, document.description_i18n or {}
    served = served_pair(text_in(titles, code), text_in(descriptions, code), code, *companions)
    if served is None:
        return DocumentText(german_title(titles), descriptions.get(DEFAULT_LOCALE) or None, DEFAULT_LOCALE)
    return DocumentText(served.title, served.description, served.locale)
