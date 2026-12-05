"""The snapshot index row as values: what a read needs of it, the columns a settle step writes, and its page key."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, NamedTuple
from uuid import UUID

from app.models.snapshot_translation import SnapshotTranslationTask

PageKey = tuple[UUID, str]
"""``(catalogue row id, locale)``: the key of one page translation and of its open task."""
SKIPPED_ENGINE: Final = "none"
"""The engine column of a skip marker: no engine ran, because the page was not translated."""


def page_key(task: SnapshotTranslationTask) -> PageKey:
    """Return the key of the page translation that ``task`` is for."""
    return task.catalogue_service_id, task.locale


class SnapshotIndexRow(NamedTuple):
    """What a read needs from an index row: the artifact it was checked against, its object, and why it was skipped."""

    artifact_sha256: str
    storage_key: str | None
    content_sha256: str | None
    skipped_reason: str | None


@dataclass(frozen=True, slots=True)
class SnapshotRowValues:
    """Every column of one index row that a settle step writes; ``None`` clears a column."""

    artifact_sha256: str
    source_hash: str
    engine: str
    model: str | None
    storage_key: str | None
    content_sha256: str | None
    size_bytes: int | None
    truncated: bool
    skipped_reason: str | None

    @classmethod
    def skip_marker(cls, artifact_sha256: str, source_hash: str, reason: str) -> SnapshotRowValues:
        """Return the values of a marker that records a page skipped for ``reason``; a marker has no object."""
        return cls(artifact_sha256, source_hash, SKIPPED_ENGINE, None, None, None, None, False, reason)
