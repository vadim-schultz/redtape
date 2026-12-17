"""Retention: prune fetch logs, events and the windowed claim, mention and edge rows, in bounded batches."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.repositories.retention import PruneBatch
from app.models.discovery import DiscoveryCandidateEdge, DiscoveryCandidateMention, DiscoveryClaim

MAX_BATCHES = 100
"""The most batches one prune call runs; a larger backlog is cleared by the next call."""


@dataclass(frozen=True, slots=True)
class RetentionWindows:
    """Age limits of the claim, mention and edge tables; ``None`` leaves a table unpruned (D-10)."""

    claims: timedelta | None = None
    mentions: timedelta | None = None
    edges: timedelta | None = None


class DiscoveryRetentionService:
    """Prune fetch logs and events past the retention window, and each windowed table past its own window."""

    def __init__(
        self,
        repository: DiscoveryRepository,
        *,
        retention: timedelta,
        batch_size: int = 1000,
        max_batches: int = MAX_BATCHES,
        windows: RetentionWindows | None = None,
    ) -> None:
        """Bind the service to ``repository`` with the window, the rows per batch, the batch cap and the windows."""
        self._repo = repository
        self._retention = retention
        self._batch_size = batch_size
        self._max_batches = max_batches
        self._windows = windows if windows is not None else RetentionWindows()

    def prune(self, *, now: datetime) -> PruneBatch:
        """Delete what has aged out before ``now`` in every table that has a window; stop each walk at the cap."""
        cutoff = now - self._retention
        totals = self._walk(lambda limit: self._repo.prune_batch(cutoff, limit=limit))
        totals = totals.plus(self._prune_claims(now))
        totals = totals.plus(self._prune_mentions(now))
        return totals.plus(self._prune_edges(now))

    def _prune_claims(self, now: datetime) -> PruneBatch:
        """Prune claims older than their window, or nothing when the window is unset."""
        if self._windows.claims is None:
            return PruneBatch()
        cutoff = now - self._windows.claims
        return self._walk(
            lambda limit: PruneBatch(claims=self._repo.prune_expired(DiscoveryClaim, cutoff, limit=limit))
        )

    def _prune_mentions(self, now: datetime) -> PruneBatch:
        """Prune mentions older than their window, or nothing when the window is unset."""
        if self._windows.mentions is None:
            return PruneBatch()
        cutoff = now - self._windows.mentions
        return self._walk(
            lambda limit: PruneBatch(mentions=self._repo.prune_expired(DiscoveryCandidateMention, cutoff, limit=limit))
        )

    def _prune_edges(self, now: datetime) -> PruneBatch:
        """Prune edges older than their window, or nothing when the window is unset."""
        if self._windows.edges is None:
            return PruneBatch()
        cutoff = now - self._windows.edges
        return self._walk(
            lambda limit: PruneBatch(edges=self._repo.prune_expired(DiscoveryCandidateEdge, cutoff, limit=limit))
        )

    def _walk(self, step: Callable[[int], PruneBatch]) -> PruneBatch:
        """Run ``step`` batch by batch; stop at the first batch that is not full, or at the batch cap."""
        totals = PruneBatch()
        for _ in range(self._max_batches):
            batch = step(self._batch_size)
            totals = totals.plus(batch)
            if not batch.is_full(self._batch_size):
                break
        return totals
