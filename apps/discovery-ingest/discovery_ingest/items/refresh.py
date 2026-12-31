"""The item refresh run: each page of registry items is refreshed, and the next cursor is followed to the last page (D4b)."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from pydantic import BaseModel

from discovery_ingest.items.models import RefreshPageResponse

REFRESH_PAGE = 50
"""Registry items per refresh request; the API accepts at most 50."""


class RefreshRunReport(BaseModel):
    """The totals of one refresh run: its pages, and the counts that those pages changed."""

    pages: int = 0
    categories: int = 0
    translation_tasks: int = 0
    search_texts: int = 0


class RefreshPages(Protocol):
    """The one call that the refresh run needs from the items client."""

    def refresh(self, *, cursor: UUID | None, limit: int) -> RefreshPageResponse:
        """Refresh one page of registry items after ``cursor``, or the first page when it is ``None``."""
        ...


def run_refresh(api: RefreshPages, *, page_size: int = REFRESH_PAGE) -> RefreshRunReport:
    """Refresh every page from the first registry item to the last, and return the totals."""
    report = RefreshRunReport()
    cursor: UUID | None = None
    while True:
        page = api.refresh(cursor=cursor, limit=page_size)
        report = _added(report, page)
        if page.next_cursor is None:
            return report
        cursor = page.next_cursor


def _added(report: RefreshRunReport, page: RefreshPageResponse) -> RefreshRunReport:
    """Return ``report`` with one more page, and the counts of ``page`` added to its totals."""
    return RefreshRunReport(
        pages=report.pages + 1,
        categories=report.categories + page.categories,
        translation_tasks=report.translation_tasks + page.translation_tasks,
        search_texts=report.search_texts + page.search_texts,
    )
