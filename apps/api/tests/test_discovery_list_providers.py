"""Unit tests for the machine candidate list query: the provider carries the request, the service builds filter and page."""

from __future__ import annotations

from app.features.discovery.dependencies import provide_machine_candidate_query
from app.features.discovery.repositories import CandidateFilter, Page
from app.features.discovery.services.machine_lists import MachineCandidateQuery, list_machine_candidates
from app.models.discovery import DiscoveryCandidateStatus
from app.schema.discovery.read import CandidateListResponse
from app.shared.paging import PageParams

PAGE = PageParams(offset=10, limit=5)


class _CandidateListSpy:
    """Record the filter and page that the service passes to the candidate listing."""

    def __init__(self) -> None:
        self.calls: list[tuple[CandidateFilter, Page]] = []

    def list_candidates(self, candidate_filter: CandidateFilter, page: Page) -> CandidateListResponse:
        """Record the call and answer an empty page."""
        self.calls.append((candidate_filter, page))
        return CandidateListResponse(items=[], total=0, offset=page.offset, limit=page.limit)


def test_provide_machine_candidate_query_carries_the_request_fields_and_page() -> None:
    built = provide_machine_candidate_query(PAGE, status=DiscoveryCandidateStatus.STAGED, min_mentions=2)

    assert built == MachineCandidateQuery(
        status=DiscoveryCandidateStatus.STAGED, min_mentions=2, offset=10, limit=5
    )


def test_list_machine_candidates_passes_filter_and_page_to_the_service() -> None:
    spy = _CandidateListSpy()
    query = MachineCandidateQuery(status=DiscoveryCandidateStatus.STAGED, min_mentions=2, offset=10, limit=5)

    list_machine_candidates(spy, query)

    assert spy.calls == [(CandidateFilter(status=DiscoveryCandidateStatus.STAGED, min_mentions=2), Page(10, 5))]
