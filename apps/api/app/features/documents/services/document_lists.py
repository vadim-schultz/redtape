"""The document list: one page of cards, scoped by jurisdiction and filtered by category."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID

from app.features.documents.domain.list_options import DocumentListOptions
from app.features.documents.domain.ranking import best_first
from app.features.documents.domain.search_port import DocumentSearchPort
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.documents.services.documents import DocumentFilters
from app.features.search.repositories.retrieval import DocumentRetrieval
from app.features.taxonomy.service import TaxonomyService
from app.schema.document.read import DocumentCardListResponse
from app.shared.locale import ResolvedLocale


class DocumentListService:
    """Serve the document list as cards: the scope and category filters, then the page of cards."""

    def __init__(
        self,
        repository: DocumentRepository,
        taxonomy: TaxonomyService,
        cards: DocumentCardAssembler,
        search: DocumentSearchPort,
    ) -> None:
        """Bind the service to its repository, the taxonomy lookups, the assembler of the cards and the search port."""
        self._repo = repository
        self._taxonomy = taxonomy
        self._cards = cards
        self._search = search

    def list_documents(
        self,
        *,
        locale: str,
        enabled_locales: set[str],
        filters: DocumentFilters,
        options: DocumentListOptions,
        offset: int,
        limit: int,
    ) -> DocumentCardListResponse:
        """Return one localized page of document cards matching ``filters``."""
        jurisdiction_id = self._effective_jurisdiction_id(filters)
        if filters.municipality_code is not None and jurisdiction_id is None:
            return DocumentCardListResponse(items=[], total=0, offset=offset, limit=limit)

        codes = self._expanded_codes(filters)
        category_ids = self._taxonomy.resolve_category_ids(codes)
        search = self._search_for(options.q, locale)
        ranked_ids = None
        if search is not None:
            options = replace(options, q=None)
            ranked_ids = best_first(self._repo.search_hits(search))
        total = self._repo.count(
            jurisdiction_id=jurisdiction_id,
            category_ids=category_ids,
            category_codes=codes,
            options=options,
            ranked_ids=ranked_ids,
        )
        rows = self._repo.list_page(
            offset=offset,
            limit=limit,
            jurisdiction_id=jurisdiction_id,
            category_ids=category_ids,
            category_codes=codes,
            options=options,
            ranked_ids=ranked_ids,
        )
        locales = ResolvedLocale(code=locale, enabled=enabled_locales)
        items = self._cards.cards(rows, locale=locales, category_codes=codes)
        return DocumentCardListResponse(items=items, total=total, offset=offset, limit=limit)

    def _search_for(self, text: str | None, locale: str) -> DocumentRetrieval | None:
        """Return the fused search of ``text``, or ``None`` when the legacy title match answers the query."""
        if text is None:
            return None
        return self._search.retrieval_for(text, locale)

    def _effective_jurisdiction_id(self, filters: DocumentFilters) -> UUID | None:
        if filters.municipality_code is None:
            return filters.jurisdiction_id
        return self._repo.get_municipality_jurisdiction_id(municipality_code=filters.municipality_code)

    def _expanded_codes(self, filters: DocumentFilters) -> tuple[str, ...]:
        """Expand the selected categories to their descendants; an unknown code is a validation error."""
        return self._taxonomy.expand_category_codes(filters.category_codes) if filters.category_codes else ()
