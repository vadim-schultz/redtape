"""The document list: one page of cards, scoped by jurisdiction and filtered by category."""

from __future__ import annotations

from uuid import UUID

from app.features.documents.domain.list_options import DocumentListOptions
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.documents.services.documents import DocumentFilters
from app.features.taxonomy.service import TaxonomyService
from app.schema.document.read import DocumentCardListResponse
from app.shared.locale import ResolvedLocale


class DocumentListService:
    """Serve the document list as cards: the scope and category filters, then the page of cards."""

    def __init__(self, repository: DocumentRepository, taxonomy: TaxonomyService, cards: DocumentCardAssembler) -> None:
        """Bind the service to its repository, the taxonomy lookups and the assembler of the cards."""
        self._repo = repository
        self._taxonomy = taxonomy
        self._cards = cards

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
        total = self._repo.count(
            jurisdiction_id=jurisdiction_id, category_ids=category_ids, category_codes=codes, options=options
        )
        rows = self._repo.list_page(
            offset=offset,
            limit=limit,
            jurisdiction_id=jurisdiction_id,
            category_ids=category_ids,
            category_codes=codes,
            options=options,
        )
        locales = ResolvedLocale(code=locale, enabled=enabled_locales)
        items = self._cards.cards(rows, locale=locales, category_codes=codes)
        return DocumentCardListResponse(items=items, total=total, offset=offset, limit=limit)

    def _effective_jurisdiction_id(self, filters: DocumentFilters) -> UUID | None:
        if filters.municipality_code is None:
            return filters.jurisdiction_id
        return self._repo.get_municipality_jurisdiction_id(municipality_code=filters.municipality_code)

    def _expanded_codes(self, filters: DocumentFilters) -> tuple[str, ...]:
        """Expand the selected categories to their descendants; an unknown code is a validation error."""
        return self._taxonomy.expand_category_codes(filters.category_codes) if filters.category_codes else ()
