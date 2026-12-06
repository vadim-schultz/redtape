"""The queue figures of one flow stage and the sum of a queue's locales into those figures."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, TypeAlias


@dataclass(frozen=True, slots=True)
class QueueFigures:
    """The ready tasks of a stage, and the tasks it finished or failed in the last day."""

    ready: int
    completed_24h: int
    failed_24h: int


FigureSource: TypeAlias = Callable[[datetime], QueueFigures]
"""Return the figures of one table-backed queue at the instant given."""


class LocaleCounts(Protocol):
    """The ready and 24 h counts of one locale in a translation or snapshot queue summary."""

    @property
    def pending_ready(self) -> int:
        """Return the ready tasks of the locale."""
        ...

    @property
    def completed_24h(self) -> int:
        """Return the tasks of the locale completed in the last day."""
        ...

    @property
    def failed_24h(self) -> int:
        """Return the tasks of the locale failed in the last day."""
        ...


def sum_locales(rows: Sequence[LocaleCounts]) -> QueueFigures:
    """Return the figures of a queue summed over its locales."""
    return QueueFigures(
        ready=sum(row.pending_ready for row in rows),
        completed_24h=sum(row.completed_24h for row in rows),
        failed_24h=sum(row.failed_24h for row in rows),
    )
