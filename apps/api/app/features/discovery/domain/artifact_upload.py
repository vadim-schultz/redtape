"""Value types of an artifact upload: the worker's payload, its outcome, the stored-snapshot listener and the policy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.models.discovery import DiscoveryArtifact, DiscoveryArtifactKind


@dataclass(frozen=True, slots=True)
class ArtifactUpload:
    """What a worker sent: the bytes, their declared media type and where they came from."""

    kind: DiscoveryArtifactKind
    content_type: str
    data: bytes
    source_url: str
    final_url: str | None
    fetched_at: datetime


@dataclass(frozen=True, slots=True)
class UploadOutcome:
    """The artifact behind an upload and whether this call created it."""

    artifact: DiscoveryArtifact
    created: bool


class SnapshotStoredListener(Protocol):
    """Told when a new HTML snapshot of a procedure page is stored, so the translations of that page can follow it."""

    def snapshot_stored(self, catalogue_service_id: UUID, artifact_sha256: str) -> None:
        """React to the stored snapshot ``artifact_sha256`` of ``catalogue_service_id``."""


@dataclass(frozen=True, slots=True)
class UploadPolicy:
    """What the upload service enforces: the byte cap, who hears of a new snapshot, and the captures kept per page."""

    max_bytes: int
    listener: SnapshotStoredListener
    keep_screenshots: int
