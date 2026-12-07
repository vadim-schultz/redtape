"""Build the document cards of one page: resolved documents from their member cards, suggestions from their own text."""

from __future__ import annotations

from collections.abc import Sequence

from app.features.candidates.domain.card_builder import card_for
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.documents.domain.card import DocumentCardBuilder, DocumentFacts, document_only_card
from app.features.documents.repository import DocumentRepository
from app.features.taxonomy.service import TaxonomyService
from app.i18n_resolution import pick_i18n
from app.models.document import Document
from app.schema.candidate import CandidateCard
from app.schema.document.read import DocumentCard, DocumentGroupRead
from app.shared.card.rating import RatingWeights
from app.shared.locale import ResolvedLocale


class DocumentCardAssembler:
    """Build the cards of documents in a page; a document with members shows their cards, one without shows its own."""

    def __init__(
        self,
        repository: DocumentRepository,
        contexts: CardContextBuilder,
        taxonomy: TaxonomyService,
        weights: RatingWeights,
    ) -> None:
        """Bind the assembler to the document repository, the candidate card context, the taxonomy and the weights."""
        self._repo = repository
        self._contexts = contexts
        self._taxonomy = taxonomy
        self._weights = weights
        self._builder = DocumentCardBuilder(weights)

    def cards(
        self, documents: Sequence[Document], *, locale: ResolvedLocale, category_codes: Sequence[str]
    ) -> list[DocumentCard]:
        """Return one card per document, in the order given; ``category_codes`` select the member confidence."""
        return [self._card(document, locale, category_codes) for document in documents]

    def _card(self, document: Document, locale: ResolvedLocale, category_codes: Sequence[str]) -> DocumentCard:
        facts = DocumentFacts(
            id=document.id,
            slug=document.slug,
            resolution_confidence=document.resolution_confidence,
            representative_candidate_id=document.representative_candidate_id,
            group=self._group(document, locale),
        )
        members = self._member_cards(document, locale, category_codes)
        if members:
            return self._builder.build(facts, members)
        return document_only_card(
            facts,
            title=pick_i18n(document.title_i18n, locale),
            description=pick_i18n(document.description_i18n, locale) or None,
            categories=[
                self._taxonomy.to_category_tag(category, locale=locale, confidence=confidence)
                for category, confidence in self._repo.category_links(document.id)
            ],
            weights=self._weights,
        )

    def _member_cards(
        self, document: Document, locale: ResolvedLocale, category_codes: Sequence[str]
    ) -> list[CandidateCard]:
        candidate_ids = self._repo.member_candidate_ids(document.id)
        if not candidate_ids:
            return []
        context = self._contexts.for_candidates(candidate_ids, locale)
        rows = self._repo.member_card_rows(candidate_ids, category_codes)
        return [card_for(row, context) for row in rows]

    def _group(self, document: Document, locale: ResolvedLocale) -> DocumentGroupRead | None:
        if document.group_id is None:
            return None
        group = self._repo.group_of(document.group_id)
        if group is None:
            return None
        return DocumentGroupRead(code=group.code, label=pick_i18n(group.label_i18n, locale))
