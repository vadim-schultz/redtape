"""The refresh of registry items: the tally that each step reports, and the contract that a step keeps (D4a)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class RefreshTally:
    """What a refresh changed: the category links it wrote, the translation tasks it queued, and the search texts it wrote."""

    categories: int = 0
    translation_tasks: int = 0
    search_texts: int = 0

    def __add__(self, other: RefreshTally) -> RefreshTally:
        """Return the sum of this tally and ``other``."""
        return RefreshTally(
            self.categories + other.categories,
            self.translation_tasks + other.translation_tasks,
            self.search_texts + other.search_texts,
        )


class RefreshStep(Protocol):
    """One step of a refresh: it applies to a page of registry items and reports what it changed.

    A step is idempotent: a repeat over unchanged items reports a zero tally and writes nothing.
    """

    def run(self, item_ids: Sequence[UUID]) -> RefreshTally:
        """Apply the step to each item of ``item_ids`` and return what changed."""
        ...


class NameQueue(Protocol):
    """Queue the translation tasks of the German name of a registry item, one per target locale."""

    def enqueue_document(self, document_id: UUID) -> int:
        """Queue the name of ``document_id`` and return how many tasks changed."""


class TextQueue(Protocol):
    """Queue the translation tasks of German texts that stand alone, one per target locale."""

    def enqueue_evidence(self, texts: Sequence[str]) -> int:
        """Queue each of ``texts`` and return how many tasks changed."""


class SearchTexts(Protocol):
    """Write the search texts of registry items: the rows whose text changed, and nothing for the others."""

    def refresh_items(self, document_ids: Sequence[UUID]) -> int:
        """Write the search texts of ``document_ids`` whose text changed and return how many rows changed."""
