"""Paged artifact listings for the machine API."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import ColumnElement, Select, exists, func, select
from sqlalchemy.orm import aliased

from app.features.discovery.domain.artifact_filter import ArtifactFilter
from app.features.discovery.repositories.base import SessionRepository
from app.features.discovery.repositories.task_listing import Page
from app.models.discovery import (
    DiscoveryArtifact,
    DiscoveryArtifactKind,
    DiscoveryCandidateMention,
    DiscoveryTask,
    DiscoveryTaskKind,
)


def _artifact_stmt(artifact_filter: ArtifactFilter) -> Select:
    return select(DiscoveryArtifact).where(*artifact_filter.conditions())


def _cited_by(candidate_id: UUID) -> ColumnElement[bool]:
    """Artifacts a mention of the candidate cites."""
    cited = select(DiscoveryCandidateMention.artifact_id).where(
        DiscoveryCandidateMention.candidate_id == candidate_id,
        DiscoveryCandidateMention.artifact_id.is_not(None),
    )
    return DiscoveryArtifact.id.in_(cited)


def _latest_screenshot_of_each_procedure(candidate_id: UUID) -> ColumnElement[bool]:
    """Match the newest screenshot of every procedure that mentions the candidate."""
    procedures = select(DiscoveryCandidateMention.catalogue_service_id).where(
        DiscoveryCandidateMention.candidate_id == candidate_id
    )
    latest = (
        select(DiscoveryArtifact.id)
        .where(
            DiscoveryArtifact.kind == DiscoveryArtifactKind.SCREENSHOT,
            DiscoveryArtifact.catalogue_service_id.in_(procedures),
        )
        .distinct(DiscoveryArtifact.catalogue_service_id)
        .order_by(DiscoveryArtifact.catalogue_service_id, DiscoveryArtifact.fetched_at.desc(), DiscoveryArtifact.id)
    )
    return DiscoveryArtifact.id.in_(latest)


def _has_screenshot() -> ColumnElement[bool]:
    """Match a catalogue row that has at least one screenshot."""
    shot = aliased(DiscoveryArtifact)
    return exists().where(
        shot.catalogue_service_id == DiscoveryArtifact.catalogue_service_id,
        shot.kind == DiscoveryArtifactKind.SCREENSHOT,
    )


def _has_capture_task() -> ColumnElement[bool]:
    """Match a catalogue row that already has a capture_screenshot task, whatever its state."""
    return exists().where(
        DiscoveryTask.catalogue_service_id == DiscoveryArtifact.catalogue_service_id,
        DiscoveryTask.kind == DiscoveryTaskKind.CAPTURE_SCREENSHOT,
    )


def _newest_html_snapshot_ids(catalogue_id: UUID | None) -> Select:
    """Select the id of the newest HTML snapshot of each catalogue row, narrowed to ``catalogue_id`` when it is set."""
    return (
        select(DiscoveryArtifact.id)
        .where(
            *ArtifactFilter(catalogue_service_id=catalogue_id, kind=DiscoveryArtifactKind.HTML_SNAPSHOT).conditions()
        )
        .distinct(DiscoveryArtifact.catalogue_service_id)
        .order_by(
            DiscoveryArtifact.catalogue_service_id,
            DiscoveryArtifact.fetched_at.desc(),
            DiscoveryArtifact.created_at.desc(),
            DiscoveryArtifact.id,
        )
    )


class ArtifactListingRepository(SessionRepository):
    """List and count artifacts, newest fetch first."""

    def count_artifacts(self, artifact_filter: ArtifactFilter) -> int:
        """Count the artifacts that match ``artifact_filter``."""
        stmt = select(func.count()).select_from(_artifact_stmt(artifact_filter).subquery())
        return int(self._session.scalar(stmt) or 0)

    def list_artifacts_page(self, artifact_filter: ArtifactFilter, page: Page) -> list[DiscoveryArtifact]:
        """Return one page of artifacts matching ``artifact_filter``."""
        stmt = _artifact_stmt(artifact_filter).order_by(DiscoveryArtifact.fetched_at.desc(), DiscoveryArtifact.id)
        return list(self._session.scalars(stmt.offset(page.offset).limit(page.limit)).all())

    def html_snapshots_without_screenshot(
        self, catalogue_id: UUID | None, limit: int, offset: int = 0
    ) -> list[DiscoveryArtifact]:
        """Return the newest HTML snapshot of each rendered catalogue row with no screenshot and no capture task yet.

        Newest first, at most ``limit``. A row whose capture already ran is left out, so a page that never gets a
        screenshot does not hold every sweep slot.
        """
        stmt = (
            select(DiscoveryArtifact)
            .where(
                DiscoveryArtifact.id.in_(_newest_html_snapshot_ids(catalogue_id)),
                ~_has_screenshot(),
                ~_has_capture_task(),
            )
            .order_by(DiscoveryArtifact.fetched_at.desc(), DiscoveryArtifact.id)
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())
