"""The options of one document list request: the title search, the completeness and the sort, beyond scope and categories."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from app.features.candidates.domain.list_query import CompleteChoice, codes_filter
from app.features.candidates.repositories import PublicSortKey
from app.shared.list_query import FilterValue, ListQuery, ListQuerySpec, SortOrder, enum_filter
from app.shared.retired_taxonomy import RETIRED_TAXONOMY_AXES

GROUP_CODE_MAX_LENGTH: Final = 100
"""The longest group code, the width of the code column of ``document_group``."""
_GROUP_CODE: Final = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


@dataclass(frozen=True, slots=True)
class DocumentListOptions:
    """What a document list reads besides its scope and category filter.

    ``q`` matches the title in any locale, as on the candidate list. ``complete`` is true for a document when any of
    its members is complete; false keeps the documents where no member is complete. ``group`` keeps the documents of
    the group with that code. ``sort_by`` is a candidate sort key; without it the list keeps its default order.
    """

    q: str | None = None
    complete: bool | None = None
    group: str | None = None
    sort_by: PublicSortKey | None = None
    sort_order: SortOrder = SortOrder.DESC


def group_filter(raw: str) -> FilterValue:
    """Accept one group code in kebab case; any other value is a contract error."""
    if len(raw) > GROUP_CODE_MAX_LENGTH or _GROUP_CODE.fullmatch(raw) is None:
        raise ValueError("Expected one group code in kebab case")
    return raw


DOCUMENT_LIST_SPEC = ListQuerySpec(
    sort_keys=frozenset(key.value for key in PublicSortKey),
    filters={"complete": enum_filter(CompleteChoice), "category": codes_filter, "document_group": group_filter},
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
        group=query.filter_value("document_group", str),
        sort_by=sort_by,
        sort_order=(query.sort_order or SortOrder.ASC) if sort_by is not None else SortOrder.DESC,
    )
