"""Build the document cards of one page: resolved documents from their member cards, suggestions from their own text."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import JsonValue

from app.features.candidates.domain.card_builder import german_title
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.documents.domain.card import (
    DocumentFacts,
    DocumentText,
    members_complete,
    response_locale,
    text_in,
)
from app.features.documents.domain.card_builder import DocumentCardBuilder
from app.features.documents.domain.card_categories import document_only_card
from app.features.documents.domain.summary_text import FragmentCheck
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_page import DocumentPage
from app.features.documents.services.document_page_reader import DocumentPageReader
from app.features.taxonomy.service import TaxonomyService
from app.models.document import Document
from app.schema.candidate import CandidateCard
from app.schema.document.read import DocumentCard
from app.shared.card.rating import RatingWeights
from app.shared.locale import DEFAULT_LOCALE, ResolvedLocale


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
        self._pages = DocumentPageReader(repository, contexts)
        self._taxonomy = taxonomy
        self._weights = weights
        self._builder = DocumentCardBuilder(weights, is_fragment)

    def cards(
        self, documents: Sequence[Document], *, locale: ResolvedLocale, category_codes: Sequence[str]
    ) -> list[DocumentCard]:
        """Return one card per document, in the order given; ``category_codes`` select the member confidence."""
        if not documents:
            return []
        page = self._pages.read(documents, locale, category_codes)
        return [self._card(document, page) for document in documents]

    def detail_card(self, document: Document, *, locale: ResolvedLocale) -> DocumentCard:
        """Return the card of ``document`` for its detail, in the language that the document's response decides (L2f)."""
        page = self._pages.read([document], locale, ())
        return self._card(document, page)

    def _card(self, document: Document, page: DocumentPage) -> DocumentCard:
        members = page.member_cards_of(document)
        language = _language_of(document, page, members)
        facts = self._facts(document, page, language)
        if members:
            return self._builder.build(facts, members, sources=page.sources)
        return self._memberless_card(document, page, facts, language)

    def _memberless_card(
        self, document: Document, page: DocumentPage, facts: DocumentFacts, language: str
    ) -> DocumentCard:
        """Return the card of a document without members: its own text in ``language`` and its category links."""
        categories = [
            self._taxonomy.to_category_tag(category, locale=page.locale, confidence=confidence)
            for category, confidence in page.links.get(document.id, ())
        ]
        return document_only_card(
            facts, text=_own_text(document, language), categories=categories, weights=self._weights
        )

    def _facts(self, document: Document, page: DocumentPage, language: str) -> DocumentFacts:
        """Return the stored facts of ``document``: its group row, its response language and its excerpts."""
        return DocumentFacts(
            id=document.id,
            slug=document.slug,
            resolution_confidence=document.resolution_confidence,
            representative_candidate_id=document.representative_candidate_id,
            group=page.group_of(document),
            excerpts=tuple(page.excerpts.get(document.id, ())),
            response_locale=language,
        )


def _language_of(document: Document, page: DocumentPage, members: Sequence[CandidateCard]) -> str:
    """Return the language of the response of ``document``, decided once from its own texts, its companions and its members.

    A memberless document decides on its own description too, because its card shows that text. A document with members
    shows its representative's text, so only its own title counts. The list and the detail call this one decision (L2f).
    """
    code = page.locale.code
    own: list[str | None] = [text_in(document.title_i18n, code)]
    if not members:
        own.append(text_in(document.description_i18n, code))
    return response_locale(
        code,
        texts=[*own, *_companions_of(document, page, code)],
        members_are_complete=members_complete([card.id for card in members], page.translations.get(document.id, ())),
    )


def _companions_of(document: Document, page: DocumentPage, code: str) -> list[str | None]:
    """Return the texts in ``code`` that the response of ``document`` shows beside its own text: the group label and each note."""
    group = page.group_of(document)
    labels: list[Mapping[str, JsonValue]] = [] if group is None else [group.label_i18n]
    labels.extend(page.notes.get(document.id, ()))
    return [text_in(values, code) for values in labels]


def _own_text(document: Document, language: str) -> DocumentText:
    """Return the title and description a memberless document shows, in ``language``: its German pair, or its own pair."""
    titles, descriptions = document.title_i18n or {}, document.description_i18n or {}
    if language == DEFAULT_LOCALE:
        return DocumentText(german_title(titles), text_in(descriptions, DEFAULT_LOCALE) or None, DEFAULT_LOCALE)
    return DocumentText(text_in(titles, language) or "", text_in(descriptions, language), language)
