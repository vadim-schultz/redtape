"""Build the document cards of one page: resolved documents from their member cards, suggestions from their own text."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

from pydantic import TypeAdapter

from app.features.candidates.domain.card_builder import german_title
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.features.documents.domain.card import DocumentFacts, DocumentText, text_in
from app.features.documents.domain.card_builder import DocumentCardBuilder
from app.features.documents.domain.card_categories import document_only_card
from app.features.documents.domain.summary_text import FragmentCheck
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_language import language_of
from app.features.documents.services.document_page import DocumentPage
from app.features.documents.services.document_page_reader import DocumentPageReader
from app.features.taxonomy.service import TaxonomyService
from app.models.document import Document
from app.schema.document.read import DocumentCard
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.card.rating import RatingWeights
from app.shared.locale import DEFAULT_LOCALE, ResolvedLocale
from app.shared.object_store import ObjectStore, ObjectStoreUnavailableError
from app.shared.static_content import StaticContentStore

_STR_MAP: Final[TypeAdapter[dict[str, str]]] = TypeAdapter(dict[str, str])


class DocumentCardAssembler:
    """Build the cards of documents in a page; a document with members shows their cards, one without shows its own."""

    def __init__(
        self,
        repository: DocumentRepository,
        contexts: CardContextBuilder,
        taxonomy: TaxonomyService,
        weights: RatingWeights,
        is_fragment: FragmentCheck,
        *,
        object_store: ObjectStore | None,
    ) -> None:
        """Bind the assembler to the repository, the card context, the taxonomy, the weights, the fragment check and the store."""
        self._pages = DocumentPageReader(repository, contexts, ExcerptBundleReader(object_store))
        self._taxonomy = taxonomy
        self._weights = weights
        self._builder = DocumentCardBuilder(weights, is_fragment)
        self._object_store = object_store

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
        language = language_of(document, page, members)
        facts = self._facts(document, page, language)
        if members:
            return self._builder.build(facts, members, sources=page.sources)
        return self._memberless_card(document, page, facts, language)

    def _memberless_card(
        self, document: Document, page: DocumentPage, facts: DocumentFacts, language: str
    ) -> DocumentCard:
        """Return the card of a document without members: its own text in ``language`` and its category links."""
        categories = self._category_tags(document, page)
        return document_only_card(
            facts,
            text=_own_text(document, language, self._descriptions_of(document)),
            categories=categories,
            weights=self._weights,
        )

    def _descriptions_of(self, document: Document) -> Mapping[str, str]:
        """Return the description map of ``document``: its blob behind the pointer, or the column.

        The column is the fallback when the document has no pointer, and when the store is not configured or
        unavailable. Dual write keeps the column equal to the blob, so the fallback shows the same text.
        """
        pointer = document.description_pointer
        if pointer is None:
            return document.description_i18n or {}
        try:
            return _STR_MAP.validate_python(StaticContentStore(self._object_store).get_json(pointer))
        except ObjectStoreUnavailableError:
            return document.description_i18n or {}

    def _category_tags(self, document: Document, page: DocumentPage) -> list[CategoryTagRead]:
        """Return the category links of ``document`` from the page, each as a tag in the locale of the page."""
        return [
            self._taxonomy.to_category_tag(category, locale=page.locale, confidence=confidence)
            for category, confidence in page.links.get(document.id, ())
        ]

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


def _own_text(document: Document, language: str, descriptions: Mapping[str, str]) -> DocumentText:
    """Return the title and description a memberless document shows, in ``language``: its German pair, or its own pair."""
    titles = document.title_i18n or {}
    if language == DEFAULT_LOCALE:
        return DocumentText(german_title(titles), text_in(descriptions, DEFAULT_LOCALE) or None, DEFAULT_LOCALE)
    return DocumentText(text_in(titles, language) or "", text_in(descriptions, language), language)
