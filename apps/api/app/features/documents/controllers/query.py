"""Query-string DTO for the document list endpoint, with the candidate list's sort, search and filter contract."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from litestar import Request
from litestar.exceptions import HTTPException
from litestar.params import Parameter

from app.features.candidates.domain.list_query import CompleteChoice, codes_filter
from app.features.candidates.repositories import PublicSortKey
from app.features.documents.domain.list_options import DocumentListOptions
from app.features.documents.services.documents import DocumentFilters
from app.shared.list_query import ListQuery, ListQuerySpec, SortOrder, enum_filter, parse_list_query
from app.shared.paging import PageParams
from app.shared.retired_taxonomy import RETIRED_TAXONOMY_AXES, retired_axis_keys, retired_taxonomy_message

DOCUMENT_LIST_SPEC = ListQuerySpec(
    sort_keys=frozenset(key.value for key in PublicSortKey),
    filters={"complete": enum_filter(CompleteChoice), "category": codes_filter},
    retired_filters=RETIRED_TAXONOMY_AXES,
)
"""The sort keys and filters of the document list: the candidate list's, so one client contract serves both."""


@dataclass(frozen=True, slots=True)
class DocumentListQuery:
    """Filters, paging and list options of `GET /documents`."""

    filters: DocumentFilters
    page: PageParams
    options: DocumentListOptions


def _codes(values: list[str] | None) -> tuple[str, ...]:
    """Normalize repeated or comma-separated taxonomy query values."""
    return tuple(dict.fromkeys(code.strip() for value in values or () for code in value.split(",") if code.strip()))


def _combine(*values: list[str] | None) -> list[str]:
    """Combine repeated query aliases before taxonomy code normalization."""
    return [value for group in values if group for value in group]


def _options(query: ListQuery) -> DocumentListOptions:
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


def provide_document_list_query(
    request: Request,
    page: PageParams,
    jurisdiction_id: UUID | None = Parameter(query="jurisdiction_id", default=None),
    municipality_code: str | None = Parameter(query="municipality_code", default=None),
    category: list[str] | None = Parameter(query="category", default=None),
    category_filter: list[str] | None = Parameter(query="filter[category]", default=None),
) -> DocumentListQuery:
    """Collect the document list query parameters; retired legacy axes fail with 422, other contract errors with 400."""
    retired = retired_axis_keys(request.query_params.keys())
    if retired:
        raise HTTPException(status_code=422, detail=retired_taxonomy_message(retired))
    filters = DocumentFilters(
        jurisdiction_id=jurisdiction_id,
        municipality_code=municipality_code,
        category_codes=_codes(_combine(category, category_filter)),
    )
    query = parse_list_query(request.query_params, DOCUMENT_LIST_SPEC)
    return DocumentListQuery(filters=filters, page=page, options=_options(query))
