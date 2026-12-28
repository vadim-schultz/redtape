"""Retention: prune fetch logs, events and the windowed claim, mention and edge rows, in bounded batches."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.repositories.retention import PruneBatch, WindowedRow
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
        """Delete what has aged out before ``now``: fetch logs and events, then each table that has a window."""
        cutoff = now - self._retention
        totals = self._walk(lambda limit: self._repo.prune_batch(cutoff, limit=limit))
        for model, table_cutoff in self._window_cutoffs(now):
            totals = totals.plus(self._prune_table(model, table_cutoff))
        return totals

    def _window_cutoffs(self, now: datetime) -> list[tuple[type[WindowedRow], datetime]]:
        """Return each windowed table with its cutoff; a table whose window is unset is left out."""
        windows: tuple[tuple[type[WindowedRow], timedelta | None], ...] = (
            (DiscoveryClaim, self._windows.claims),
            (DiscoveryCandidateMention, self._windows.mentions),
            (DiscoveryCandidateEdge, self._windows.edges),
        )
        return [(model, now - window) for model, window in windows if window is not None]

    def _prune_table(self, model: type[WindowedRow], cutoff: datetime) -> PruneBatch:
        """Delete the rows of ``model`` created before ``cutoff``, batch by batch."""
        return self._walk(lambda limit: PruneBatch(windowed=self._repo.prune_expired(model, cutoff, limit=limit)))

    def _walk(self, step: Callable[[int], PruneBatch]) -> PruneBatch:
        """Run ``step`` batch by batch; stop at the first batch that is not full, or at the batch cap."""
        totals = PruneBatch()
        for _ in range(self._max_batches):
            batch = step(self._batch_size)
            totals = totals.plus(batch)
            if not batch.is_full(self._batch_size):
                break
        return totals
