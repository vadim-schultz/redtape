"""Document read use cases: the filters of the list and the localized detail of one document."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_read import DocumentReadMapper
from app.features.taxonomy.service import TaxonomyService
from app.schema.document.read import DocumentDetail
from app.shared.locale import ResolvedLocale


@dataclass(frozen=True)
class DocumentFilters:
    """Optional jurisdiction scope and canonical category narrowing for the document list."""

    jurisdiction_id: UUID | None = None
    municipality_code: str | None = None
    category_codes: Sequence[str] = ()


class DocumentService:
    """Read-only document logic for localized details."""

    def __init__(self, repository: DocumentRepository, taxonomy: TaxonomyService) -> None:
        """Bind the service to its repository and taxonomy lookups."""
        self._repo = repository
        self._reader = DocumentReadMapper(taxonomy)

    def get_document_detail(
        self,
        *,
        document_id: UUID,
        locale: str,
        enabled_locales: set[str],
    ) -> DocumentDetail | None:
        """Return the localized detail for one document, or ``None`` when it does not exist."""
        doc = self._repo.get_by_id(document_id)
        if doc is None:
            return None
        path = self._repo.get_jurisdiction_path(jurisdiction_id=doc.jurisdiction_id)
        confidence = self._repo.get_category_confidence(document_id)
        return self._reader.detail(doc, path, ResolvedLocale(code=locale, enabled=enabled_locales), confidence)
