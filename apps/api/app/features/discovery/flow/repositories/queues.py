"""The queue figures of each flow stage: discovery tasks from the repository, table queues from figure sources."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from app.features.discovery.flow.domain.queue_figures import FigureSource, QueueFigures
from app.features.discovery.flow.domain.stage import FlowQueue, Stage
from app.features.discovery.repositories import DiscoveryRepository


class QueueFigureReader:
    """Read the ready and recently finished counts of each stage without leasing or writing anything."""

    def __init__(self, repository: DiscoveryRepository, figures: Mapping[FlowQueue, FigureSource]) -> None:
        """Bind the reader to ``repository`` for discovery tasks and to ``figures`` for each table-backed queue."""
        self._repo = repository
        self._by_queue = figures

    def figures(self, stage: Stage, now: datetime) -> QueueFigures:
        """Return the figures of ``stage`` at ``now``: a discovery task stage reads its kinds, a table stage its queue."""
        if stage.queue is None:
            return self._task_figures(stage, now)
        return self._by_queue[stage.queue](now)

    def _task_figures(self, stage: Stage, now: datetime) -> QueueFigures:
        summary = self._repo.task_summary(kinds=stage.task_kinds, now=now)
        return QueueFigures(summary.pending_ready, summary.completed_24h, summary.failed_24h)
