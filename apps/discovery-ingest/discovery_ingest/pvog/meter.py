"""The page meter of one PVOG crawl: the optional page cap of the run, the pages fetched and whether the cap cut the walk."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class CrawlMeter:
    """Count the pages one crawl fetched; ``max_pages`` of ``None`` means no cap, as N-15 keeps it.

    A page the walk wants and the cap refuses marks the crawl truncated. A walk that ends on its last allowed page is
    complete, because no further page is wanted. A retry is not a fetched page, so the walk records a page only once.
    """

    max_pages: int | None = None
    pages_fetched: int = 0
    truncated: bool = False

    def may_fetch(self) -> bool:
        """Return whether the walk may fetch one more page; a refused page marks the crawl truncated."""
        if self.max_pages is None or self.pages_fetched < self.max_pages:
            return True
        self.truncated = True
        return False

    def record_page(self) -> None:
        """Count one page the walk fetched successfully."""
        self.pages_fetched += 1
