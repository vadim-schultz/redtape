"""Read every page of the entry list, so that a run sees each distinct entry text once (D2, steps 8 and 9)."""

from __future__ import annotations

from discovery_ingest.items.models import EntriesPage, EntryRead
from discovery_ingest.linking.ports import EntriesSource

ENTRY_PAGE = 1000
"""The entries asked for per page; the largest page the API serves."""


def read_entry_pages(source: EntriesSource) -> list[EntriesPage]:
    """Return every page of ``source``, following the cursor until the last page; the first page holds the approval."""
    pages: list[EntriesPage] = []
    cursor: str | None = None
    while True:
        page = source.entries_page(cursor=cursor, limit=ENTRY_PAGE)
        pages.append(page)
        if page.next_cursor is None:
            return pages
        cursor = page.next_cursor


def entries_of(pages: list[EntriesPage]) -> list[EntryRead]:
    """Return the entries of ``pages`` in page order."""
    return [entry for page in pages for entry in page.entries]
