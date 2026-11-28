"""Map discovery ORM rows to their read models; plain functions, no queries."""

from __future__ import annotations

from app.models.discovery import (
    DiscoveryArtifact,
    DiscoveryDocumentCandidate,
)
from app.schema.discovery.artifacts import ArtifactRead, ArtifactSummaryRead
from app.schema.discovery.read import (
    CandidateRead,
)


def candidate_read(row: DiscoveryDocumentCandidate, *, mention_count: int) -> CandidateRead:
    """Return the view of a candidate with the number of procedures mentioning it."""
    return CandidateRead(
        id=row.id,
        jurisdiction_id=row.jurisdiction_id,
        key=row.key,
        title_i18n=row.title_i18n,
        official_url=row.official_url,
        status=row.status,
        suggestion_id=row.suggestion_id,
        mention_count=mention_count,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def artifact_read(row: DiscoveryArtifact) -> ArtifactRead:
    """Return the metadata view of ``row``; the bytes stay in the object store."""
    return ArtifactRead(
        id=row.id,
        catalogue_service_id=row.catalogue_service_id,
        discovery_task_id=row.discovery_task_id,
        kind=row.kind,
        storage_key=row.storage_key,
        sha256=row.sha256,
        content_type=row.content_type,
        byte_size=row.byte_size,
        source_url=row.source_url,
        final_url=row.final_url,
        fetched_at=row.fetched_at,
        created_at=row.created_at,
    )


def artifact_summary_read(row: DiscoveryArtifact) -> ArtifactSummaryRead:
    """Return the few artifact fields a mention shows."""
    return ArtifactSummaryRead(id=row.id, kind=row.kind, fetched_at=row.fetched_at)


