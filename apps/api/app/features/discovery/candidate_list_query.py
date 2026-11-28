"""Canonical list-query allowlist of the admin candidate listing and its mapping to a ``CandidateFilter``."""

from __future__ import annotations

from litestar.params import Parameter

from app.features.discovery.list_query import DiscoveryListQuery
from app.features.discovery.repository import (
    CandidateFilter,
    Page,
)
from app.models.discovery import DiscoveryCandidateStatus
from app.shared.paging import PageParams


def provide_machine_candidate_query(
    page: PageParams,
    status: DiscoveryCandidateStatus | None = Parameter(query="status", default=None),
    min_mentions: int | None = Parameter(query="min_mentions", default=None, ge=0),
) -> DiscoveryListQuery[CandidateFilter]:
    """Collect the machine candidate list parameters into one filter and page."""
    candidate_filter = CandidateFilter(status=status, min_mentions=min_mentions)
    return DiscoveryListQuery(filters=candidate_filter, page=Page(offset=page.offset, limit=page.limit))


