"""The options of one document list request: the title search, the completeness and the sort, beyond scope and categories."""

from __future__ import annotations

from dataclasses import dataclass

from app.features.candidates.repositories import PublicSortKey
from app.shared.list_query import SortOrder


@dataclass(frozen=True, slots=True)
class DocumentListOptions:
    """What a document list reads besides its scope and category filter.

    ``q`` matches the title in any locale, as on the candidate list. ``complete`` keeps the documents with a complete
    member (or the ones without, when false). ``sort_by`` is a candidate sort key; without it the list keeps its
    default order.
    """

    q: str | None = None
    complete: bool | None = None
    sort_by: PublicSortKey | None = None
    sort_order: SortOrder = SortOrder.DESC
