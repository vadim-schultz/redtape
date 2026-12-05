"""Values of the translation index: an index state, an indexed object and the queue counts of one locale."""

from __future__ import annotations

from typing import NamedTuple
from uuid import UUID

from app.models.translation import TranslationSource


class IndexState(NamedTuple):
    """What the enqueue decision needs from an index row."""

    source_hash: str
    source: TranslationSource


class IndexedObject(NamedTuple):
    """Which object holds the stored translation of a candidate."""

    candidate_id: UUID
    storage_key: str


class QueueCounts(NamedTuple):
    """The tasks of one locale that are ready, claimed and failed, with the age of the oldest ready one and the 24 h counts."""

    pending_ready: int = 0
    claimed: int = 0
    failed: int = 0
    oldest_pending_age_seconds: float | None = None
    completed_24h: int = 0
    failed_24h: int = 0
