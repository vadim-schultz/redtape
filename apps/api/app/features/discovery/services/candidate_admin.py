"""Read-only candidate queries of the machine candidate routes."""

from __future__ import annotations

from dataclasses import asdict
from urllib.parse import urlparse

from app.features.discovery.repositories import (
    CandidateFilter,
    CandidateSourceFilter,
    CandidateSourceRow,
    DiscoveryRepository,
    Page,
)
from app.features.discovery.services.candidate_list_items import list_item, reject_unknown_codes
from app.features.taxonomy.service import TaxonomyService
from app.schema.discovery.candidate_sources import CandidateSourceListResponse, CandidateSourceRead
from app.schema.discovery.read import CandidateListResponse


def _source_read(row: CandidateSourceRow) -> CandidateSourceRead:
    host = (urlparse(row.source_url).hostname or "").lower()
    return CandidateSourceRead(**asdict(row), host=host)


class CandidateAdminService:
    """Read-only document candidates and procedure sources for the machine routes."""

    def __init__(self, repository: DiscoveryRepository, taxonomy: TaxonomyService) -> None:
        """Bind the service to ``repository`` and the taxonomy lookups."""
        self._repo = repository
        self._taxonomy = taxonomy

    def list_candidates(self, candidate_filter: CandidateFilter, page: Page) -> CandidateListResponse:
        """Return one page of matching candidates with counts, completeness and the total.

        An unknown taxonomy code in the filter is a validation error.
        """
        reject_unknown_codes(candidate_filter.completeness, self._taxonomy)
        total = self._repo.count_candidates(candidate_filter)
        rows = self._repo.list_candidates_page(page, candidate_filter)
        done = self._repo.completeness_for([row.candidate.id for row in rows])
        items = [list_item(row, done[row.candidate.id]) for row in rows]
        return CandidateListResponse(items=items, total=total, offset=page.offset, limit=page.limit)

    def list_candidate_sources(
        self, candidate_filter: CandidateSourceFilter, page: Page
    ) -> CandidateSourceListResponse:
        """Return one page of procedures with candidate mentions and the snapshot page to capture."""
        found = self._repo.list_candidate_sources(candidate_filter, page)
        items = [_source_read(row) for row in found.items]
        return CandidateSourceListResponse(items=items, total=found.total, offset=page.offset, limit=page.limit)
