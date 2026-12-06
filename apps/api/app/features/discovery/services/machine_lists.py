"""Machine list queries: the request fields, carried as one value, become a filter and a page in the service."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.features.discovery.repositories import ArtifactFilter, CandidateFilter, CandidateSourceFilter, Page
from app.features.discovery.services.artifact_read import ArtifactReadService
from app.features.discovery.services.candidate_admin import CandidateAdminService
from app.models.discovery import DiscoveryArtifactKind, DiscoveryCandidateStatus
from app.schema.discovery.artifacts import ArtifactListResponse
from app.schema.discovery.candidate_sources import CandidateSourceListResponse
from app.schema.discovery.read import CandidateListResponse


@dataclass(frozen=True, slots=True)
class MachineCandidateQuery:
    """Request fields of the machine candidate list, with its page."""

    status: DiscoveryCandidateStatus | None
    min_mentions: int | None
    offset: int
    limit: int


@dataclass(frozen=True, slots=True)
class MachineCandidateSourceQuery:
    """Request fields of the machine candidate sources listing, with its page."""

    missing: Literal["screenshot"] | None
    host: str | None
    candidate_id: UUID | None
    service_ids: list[UUID] | None
    offset: int
    limit: int


@dataclass(frozen=True, slots=True)
class MachineArtifactQuery:
    """Request fields of the machine artifact listing, with its page."""

    kind: DiscoveryArtifactKind | None
    host: str | None
    offset: int
    limit: int


def list_machine_candidates(admin: CandidateAdminService, query: MachineCandidateQuery) -> CandidateListResponse:
    """Return one page of candidates narrowed by status and minimum mentions."""
    candidate_filter = CandidateFilter(status=query.status, min_mentions=query.min_mentions)
    return admin.list_candidates(candidate_filter, Page(offset=query.offset, limit=query.limit))


def list_machine_candidate_sources(
    admin: CandidateAdminService, query: MachineCandidateSourceQuery
) -> CandidateSourceListResponse:
    """Return one page of procedures with candidate mentions, narrowed by the request fields."""
    candidate_filter = CandidateSourceFilter(
        missing_screenshot=query.missing == "screenshot",
        host=query.host,
        candidate_id=query.candidate_id,
        service_ids=query.service_ids or (),
    )
    return admin.list_candidate_sources(candidate_filter, Page(offset=query.offset, limit=query.limit))


def list_machine_artifacts(read: ArtifactReadService, query: MachineArtifactQuery) -> ArtifactListResponse:
    """Return one page of artifact metadata narrowed by kind and source host."""
    artifact_filter = ArtifactFilter(kind=query.kind, host=query.host)
    return read.list_artifacts(artifact_filter, Page(offset=query.offset, limit=query.limit))
