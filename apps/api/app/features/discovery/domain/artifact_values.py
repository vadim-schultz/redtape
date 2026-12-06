"""Artifact values: the row written for a new artifact and the per-kind totals read back."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.models.discovery import DiscoveryArtifactKind


@dataclass(frozen=True, slots=True)
class NewArtifact:
    """An artifact row to insert; the bytes are already in the object store."""

    catalogue_service_id: UUID
    discovery_task_id: UUID
    kind: DiscoveryArtifactKind
    storage_key: str
    sha256: str
    content_type: str
    byte_size: int
    source_url: str
    final_url: str | None
    fetched_at: datetime


@dataclass(frozen=True, slots=True)
class ArtifactTotals:
    """How many artifacts of one kind exist and the bytes they hold."""

    count: int
    bytes: int
