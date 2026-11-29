# List query contract

Plan and decisions: [`.plans/web-gui-harmonization/`](../../.plans/web-gui-harmonization/00-architecture.md). Route surface: [discovery-layer.md](discovery-layer.md#web-admin-route-surface).

## List query contract

Server-paged lists accept the same query shape. Source of truth: `ListQuerySpec` per resource
in `apps/api/app/shared/list_query/` and the typed specs in `apps/web/src/services/listQuery/`.

| Parameter | Meaning |
| --- | --- |
| `offset`, `limit` | Page window. `offset >= 0`, `limit` 1 to 100, default 20. |
| `sort_by`, `sort_order` | Allowlisted sort field and `asc` or `desc`. `sort_order` needs `sort_by`. Ties always break on stable keys. |
| `q` | Free-text search, 1 to 200 characters, on the fields the resource declares. |
| `filter[field]` | Allowlisted exact or bounded filter. |

- Responses are `{items, total, offset, limit}`. `total` describes the complete filtered result.
- An unknown sort field, unknown `filter[...]` key, or invalid value is rejected with `422` and
  `{status_code, detail: "Invalid list query", extra: [{key, message, source: "query"}]}`.
  Validation runs before the repository, so a rejected query never reads or writes partial data.
- Changing search, filter, or sort resets the offset to the first page.
- The URL is the canonical state of a paged list, so a link restores the same view.
- The toolbar sits in the table header, not above the table: search and "clear filters" are a header
  slot of `DiscoveryDataTable`, and active filters appear as removable chips.
- A cell that holds a long title is bounded: `DataTableColumn.maxWidth` clips it with an ellipsis,
  and a tooltip shows the whole text on hover and on keyboard focus.
- Public pages are not part of this contract. `/suggestions` shows at most 20 rows, the first page,
  by design (decision D11 in the plan). `/documents` is paged, searchable and sortable since the
  [document-browse-confidence](../../.plans/document-browse-confidence/00-architecture.md) suite: see
  [candidate-view.md](candidate-view.md).
