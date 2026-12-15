"""Store the category codes each page of a procedure states, vetted against the vocabulary."""

from __future__ import annotations

from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.candidate_codes import CodeVocabulary
from app.features.discovery.services.lookups import require_catalogue
from app.features.taxonomy.service import TaxonomyService
from app.schema.discovery.candidates import (
    ProcedureCategoriesRequest,
    ProcedureCategoriesResponse,
    ProcedureCategoryItem,
)


class ProcedureCategoryService:
    """Replace the codes of each page under its procedure; an unknown procedure rejects the batch before any write."""

    def __init__(self, repository: DiscoveryRepository, taxonomy: TaxonomyService) -> None:
        """Bind to ``repository`` and to the ``taxonomy`` that vets the codes."""
        self._repo = repository
        self._taxonomy = taxonomy

    def record(self, body: ProcedureCategoriesRequest) -> ProcedureCategoriesResponse:
        """Store the codes of every page in ``body``; the batch is written all or nothing."""
        for item in body.items:
            require_catalogue(self._repo, item.catalogue_service_id)
        codes = (code for item in body.items for code in item.category_codes)
        vocabulary = CodeVocabulary.for_codes(codes, self._taxonomy)
        stored = [self._store(item, vocabulary) for item in body.items]
        return ProcedureCategoriesResponse(
            procedures_recorded=len(stored),
            codes_recorded=sum(kept for kept, _ in stored),
            unknown_codes=sum(dropped for _, dropped in stored),
        )

    def _store(self, item: ProcedureCategoryItem, vocabulary: CodeVocabulary) -> tuple[int, int]:
        """Replace the codes of one page; return how many codes were kept and how many the vocabulary dropped."""
        kept, dropped = vocabulary.keep(list(dict.fromkeys(item.category_codes)))
        self._repo.replace_page_codes(
            catalogue_service_id=item.catalogue_service_id,
            artifact_id=item.artifact_id,
            codes=kept,
            extractor_version=item.extractor_version,
        )
        return len(kept), dropped
