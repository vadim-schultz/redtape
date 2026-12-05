"""Unit tests for the discovery list query providers: legacy-to-canonical overlay without HTTP (chapter B5)."""

from __future__ import annotations

from app.features.discovery.candidate_list_query import provide_machine_candidate_query
from app.features.discovery.repositories import CandidateSort, Page
from app.models.discovery import DiscoveryCandidateStatus
from app.shared.paging import PageParams

PAGE = PageParams(offset=10, limit=5)


def _legacy(**overrides: object) -> dict[str, object]:
    """Every legacy candidate parameter at its default, with ``overrides`` applied."""
    defaults: dict[str, object] = {
        "status": None,
        "min_mentions": None,
        "role": None,
        "source": None,
        "sort": CandidateSort.MENTIONS_DESC,
    }
    return defaults | overrides


def test_provide_machine_candidate_query_has_no_list_query_and_keeps_legacy_filters() -> None:
    built = provide_machine_candidate_query(PAGE, status=DiscoveryCandidateStatus.STAGED, min_mentions=2)

    assert built.filters.status is DiscoveryCandidateStatus.STAGED
    assert built.filters.min_mentions == 2
    assert built.page == Page(offset=10, limit=5)
