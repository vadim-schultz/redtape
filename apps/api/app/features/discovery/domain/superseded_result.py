"""Result of a superseded requeue: how many tasks matched and how many were re-pended."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SupersededResult:
    """What a superseded requeue matched, and how many it re-pended; a dry run re-pends none."""

    matched: int
    requeued: int
