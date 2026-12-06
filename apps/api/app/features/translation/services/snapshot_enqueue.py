"""Snapshot translation tasks for procedure pages: queued when a mention cites a page, refreshed when a new snapshot arrives.

A page is one translation per target locale (decision D1), queued against the raw artifact sha it is made from. Each
entry point names the locales it covers, and one rule queues them: a locale whose stored translation already matches the
artifact is skipped, and a locale that is stored or queued but stale is re-queued at the retranslation rank.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.features.translation.domain.page_state import LocalesOf, PageState, classify, is_skipped, priority_of
from app.features.translation.domain.plan import Classification, EnqueueTotals
from app.features.translation.repositories.snapshot_enqueue import PageCandidateReads, PageStateRepository
from app.features.translation.repositories.task import TaskRepository


class PageSnapshot(Protocol):
    """The newest snapshot of a procedure page, read for the sha it is translated from."""

    @property
    def sha256(self) -> str:
        """Return the sha-256 of the snapshot bytes."""


@runtime_checkable
class SnapshotPageReads(PageCandidateReads, Protocol):
    """Read the newest snapshot of procedure pages, and the candidates that mention them.

    Runtime-checkable so that Litestar can type-check the injected reads as a dependency.
    """

    def latest_snapshots(self, catalogue_ids: Sequence[UUID]) -> Mapping[UUID, PageSnapshot]:
        """Return the newest snapshot of each page in ``catalogue_ids`` that has one; pages without are absent."""

    def latest_snapshots_after(self, after: UUID | None, limit: int) -> Mapping[UUID, PageSnapshot]:
        """Return the newest snapshot of the first ``limit`` pages after ``after`` that have one, in id order."""


class SnapshotEnqueuer:
    """Queue the snapshot translation of procedure pages into the target locales, one open task per page and locale."""

    def __init__(self, session: Session, locales: Sequence[str] | None = None, *, pages: SnapshotPageReads) -> None:
        """Bind the enqueuer to ``session``, the target ``locales`` and the ``pages`` it reads snapshots through."""
        self._locales = tuple(settings.translation_target_locale_codes if locales is None else locales)
        self._page_reads = pages
        self._reads = PageStateRepository(session, pages)
        self._tasks = TaskRepository(session)

    def enqueue_pages(self, catalogue_ids: Sequence[UUID]) -> EnqueueTotals:
        """Mention hook: queue every target locale of each page with a snapshot that is not yet current."""
        if not catalogue_ids:
            return EnqueueTotals()
        snapshots = self._page_reads.latest_snapshots(catalogue_ids)
        return self.queue(self.load({page: snapshot.sha256 for page, snapshot in snapshots.items()}), self.every_locale)

    def snapshot_stored(self, catalogue_service_id: UUID, artifact_sha256: str) -> None:
        """Upload listener: refresh the locales this page is already translated into or has queued, and no other."""
        self.queue(self.load({catalogue_service_id: artifact_sha256}), self.known_locales)

    def pages_after(self, after: UUID | None, limit: int) -> dict[UUID, str]:
        """Backfill: the latest snapshot sha of the next ``limit`` pages that have one, after ``after``, in id order."""
        return {
            page: snapshot.sha256 for page, snapshot in self._page_reads.latest_snapshots_after(after, limit).items()
        }

    def every_locale(self, _page: PageState) -> tuple[str, ...]:
        """Return every target locale, the rule a mention applies."""
        return self._locales

    def known_locales(self, page: PageState) -> tuple[str, ...]:
        """Return the target locales the page is translated into or has queued, the rule a new snapshot applies."""
        return tuple(locale for locale in self._locales if locale in page.known_locales)

    def wanted_locales(self, page: PageState) -> tuple[str, ...]:
        """Return every target locale of a page with candidates and the known ones of any other page, for a backfill."""
        return self._locales if page.has_candidates else self.known_locales(page)

    def load(self, shas: Mapping[UUID, str]) -> list[PageState]:
        """Read each page in ``shas``, which maps a catalogue row to the artifact sha it is translated from."""
        if not shas or not self._locales:
            return []
        return self._reads.load(shas)

    def count(self, pages: Sequence[PageState], locales_of: LocalesOf) -> EnqueueTotals:
        """Classify every page and locale the rule names, without writing anything."""
        return EnqueueTotals(counts=Counter(kind for _, _, kind in self._slots(pages, locales_of)))

    def queue(self, pages: Sequence[PageState], locales_of: LocalesOf) -> EnqueueTotals:
        """Queue every page and locale the rule names that is not skipped; a repeat changes nothing."""
        slots = self._slots(pages, locales_of)
        queued = sum(self._upsert(page, locale) for page, locale, kind in slots if not is_skipped(kind))
        return EnqueueTotals(counts=Counter(kind for _, _, kind in slots), enqueued=queued)

    def _slots(self, pages: Sequence[PageState], locales_of: LocalesOf) -> list[tuple[PageState, str, Classification]]:
        return [(page, locale, classify(page, locale)) for page in pages for locale in locales_of(page)]

    def _upsert(self, page: PageState, locale: str) -> bool:
        return self._tasks.upsert_snapshot_pending(
            (page.catalogue_service_id, locale), page.artifact_sha256, priority_of(page, locale)
        )
