"""The options of one document list request: the title search, the completeness and the sort, beyond scope and categories."""

from __future__ import annotations

from dataclasses import dataclass

from app.features.candidates.domain.list_query import CompleteChoice, codes_filter
from app.features.candidates.repositories import PublicSortKey
from app.shared.list_query import ListQuery, ListQuerySpec, SortOrder, enum_filter
from app.shared.retired_taxonomy import RETIRED_TAXONOMY_AXES


@dataclass(frozen=True, slots=True)
class DocumentListOptions:
    """What a document list reads besides its scope and category filter.

    ``q`` matches the title in any locale, as on the candidate list. ``complete`` is true for a document when any of
    its members is complete; false keeps the documents where no member is complete. ``sort_by`` is a candidate sort key;
    without it the list keeps its default order.
    """

    q: str | None = None
    complete: bool | None = None
    sort_by: PublicSortKey | None = None
    sort_order: SortOrder = SortOrder.DESC


DOCUMENT_LIST_SPEC = ListQuerySpec(
    sort_keys=frozenset(key.value for key in PublicSortKey),
    filters={"complete": enum_filter(CompleteChoice), "category": codes_filter},
    retired_filters=RETIRED_TAXONOMY_AXES,
)
"""The sort keys and filters of the document list: the candidate list's, so one client contract serves both."""


def document_list_options(query: ListQuery) -> DocumentListOptions:
    """Map the validated list query to the options of the document list.

    As on the candidate list, a sort order is ascending unless the request asks for descending, and only applies
    when a sort key is given.
    """
    complete = query.filter_value("complete", CompleteChoice)
    sort_by = None if query.sort_by is None else PublicSortKey(query.sort_by)
    return DocumentListOptions(
        q=query.q,
        complete=None if complete is None else complete is CompleteChoice.YES,
        sort_by=sort_by,
        sort_order=(query.sort_order or SortOrder.ASC) if sort_by is not None else SortOrder.DESC,
    )
