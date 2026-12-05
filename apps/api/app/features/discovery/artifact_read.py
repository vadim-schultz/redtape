"""Read artifacts: stream bytes to workers and list their metadata."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.features.discovery.errors import ArtifactNotFoundError
from app.features.discovery.lookups import require_artifact
from app.features.discovery.read_mappers import artifact_read
from app.features.discovery.repositories import ArtifactFilter, DiscoveryRepository, Page
from app.models.discovery import DiscoveryArtifact
from app.schema.discovery.artifacts import (
    ArtifactListResponse,
    ArtifactStatusResponse,
    MissingScreenshotResponse,
)
from app.shared.object_store import ObjectNotFoundError, ObjectStore
from app.shared.object_store.provider import require_store


@dataclass(frozen=True, slots=True)
class ArtifactContent:
    """Stored bytes with the content type they were uploaded with."""

    content_type: str
    data: bytes


@dataclass(frozen=True, slots=True)
class LatestSnapshot:
    """The newest HTML snapshot of a catalogue row: the artifact a page translation is made from."""

    artifact_id: UUID
    sha256: str
    source_url: str


class ArtifactReadService:
    """Serve artifact bytes and metadata."""

    def __init__(self, repository: DiscoveryRepository, store: ObjectStore | None, *, max_bytes: int) -> None:
        """Bind the service to ``repository``, an optional ``store`` and the byte cap."""
        self._repo = repository
        self._store = store
        self._max_bytes = max_bytes

    def content(self, artifact_id: UUID) -> ArtifactContent:
        """Return the bytes of one artifact; raise a 404 when the row or its object is missing, 503 without a store."""
        artifact = require_artifact(self._repo, artifact_id)
        store = require_store(self._store)
        try:
            return ArtifactContent(artifact.content_type, store.get(artifact.storage_key))
        except ObjectNotFoundError as err:
            raise ArtifactNotFoundError() from err

    def latest_snapshot(self, catalogue_id: UUID) -> LatestSnapshot | None:
        """Return the newest HTML snapshot of ``catalogue_id`` as a reference, or ``None`` when it has none."""
        row = self._repo.latest_html_snapshot(catalogue_id)
        return None if row is None else LatestSnapshot(row.id, row.sha256, row.source_url)

    def list_artifacts(self, artifact_filter: ArtifactFilter, page: Page) -> ArtifactListResponse:
        """Return one page of artifact metadata matching ``artifact_filter``."""
        rows, total = self._page_of(artifact_filter, page)
        items = [artifact_read(row) for row in rows]
        return ArtifactListResponse(items=items, total=total, offset=page.offset, limit=page.limit)

    def missing_screenshots(self, catalogue_id: UUID | None, limit: int, offset: int = 0) -> MissingScreenshotResponse:
        """Return the rendered pages that have no screenshot, newest first, ``limit`` of them after ``offset``."""
        rows = self._repo.html_snapshots_without_screenshot(catalogue_id, limit, offset)
        return MissingScreenshotResponse(items=[artifact_read(row) for row in rows])

    def status(self) -> ArtifactStatusResponse:
        """Report whether uploads would be accepted: a store is set and the byte cap is not reached."""
        used = self._repo.total_artifact_bytes()
        enabled = self._store is not None and used < self._max_bytes
        return ArtifactStatusResponse(storage_enabled=enabled, bytes_used=used, bytes_cap=self._max_bytes)

    def _page_of(self, artifact_filter: ArtifactFilter, page: Page) -> tuple[list[DiscoveryArtifact], int]:
        rows = self._repo.list_artifacts_page(artifact_filter, page)
        return rows, self._repo.count_artifacts(artifact_filter)
