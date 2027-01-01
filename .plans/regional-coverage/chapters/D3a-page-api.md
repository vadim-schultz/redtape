---
name: Chapter D3a - Page API
overview: "A written German description for each registry item, the DOCUMENTS_SOURCE setting, and the item page in the documents API."
id: D3a
depends_on: [D2]
touches: [apps/api/, apps/discovery-ingest/, apps/web/src/test/contract/openapi.schemas.json, docs/, .plans/features-layering/inventory.md]
execution: chapter-implementer
isProject: false
---

# D3a - Page API

**Depends on:** D2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Each registry item has a German description and, in `GET /api/v1/documents/{id}`, a page: what you need, what it is
used for, and the services behind it. Each line has its German source text, its source link and its level. The API
setting `DOCUMENTS_SOURCE` decides whether the public documents routes serve registry items.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I3 and I4, Data model, Machine routes and Cutover. If this
  chapter and the architecture disagree, the architecture wins. These additions are accepted: the routes
  `GET /descriptions/due` and `GET /documents/{id}/used-for`, the column `document.summary_model`, the field
  `DocumentDetail.item` and the setting `ITEM_DESCRIBE_MODEL`.
- [01-rollout.md](../01-rollout.md): the scheduling matrix and the per-chapter gate.
- The code that D1 and D2 added: `apps/api/app/features/items/`, their ORM models and wire models, and the `items`
  commands in `apps/discovery-ingest/`. Use their names. This chapter was written before that code existed.
- `apps/api/app/features/resolution/services/packet.py` (`build_summary_packet`) and `services/documents.py`
  (`write_summary`); `apps/discovery-ingest/discovery_ingest/resolution/` (`summary.py`, `summary_prompt.py`,
  `summary_guard.py`, `adapter.py`).

### Contracts

**Level.** `"DE"` or a state code `"01"` to `"16"`. It comes from the jurisdiction of the service. A `COUNTRY` row
gives `"DE"`. Every other row gives the first two characters of its code. A row with no usable code raises
`ValueError`. A list of levels is distinct, with `"DE"` first and then codes in ascending order.

**Page.** `DocumentDetail.item` is new and optional. It is `null` for a document whose origin is not `registry`.

| Type | Fields |
| --- | --- |
| `ItemPage` | `kind` (`document` or `task`), `needs[]`, `used_for[]` (at most 50), `used_for_total`, `services[]` |
| `ItemLine` | `title`, `item_id` or null, `entry_kind` (`requirement` or `form`), `levels[]` (at least one), `evidence[]` (at least one), `service_count` |
| `ItemEvidence` | `text`, `condition` or null, `level`, `service_title`, `source_url` or null, `form_url` or null |
| `ItemService` | `title`, `level`, `source_url` or null |

- `services` are the catalogue services whose `steckbrief_key` is in `document_service_key` for the item.
- `needs` come from the entries of those services. A linked entry groups by (`entry_kind`, linked item). A plain
  entry groups by (`entry_kind`, text with case and spaces normalised).
- `used_for` comes from the `entry_link` rows that name this item, joined to `service_requirement` by `text_sha256`.
  A row groups by the item of the service that holds the entry. A service with no item groups by its title, with
  `item_id` null.
- The page holds the first 50 `used_for` lines and `used_for_total`. `GET /api/v1/documents/{id}/used-for?offset=&limit=`
  (`limit` at most 100) returns `lines[]` and `total`. It answers 404 when the detail answers 404, and also
  when the detail would hold `item: null`. Lines are ordered by German
  title and then by item id, so the pages are stable in every locale.
- A link from an item to itself stays a plain line in `needs`. It does not appear in `used_for`.
- A line holds one evidence for each level: that of the service with the lowest `external_id`. This bounds a line to
  17 sentences. It is not a data cap, because `service_count` counts every service.
- Linked lines come first, then plain lines, each sorted by title.
- `source_url` comes from `catalogue_service.portal_url`. It is served only when it is a public http(s) address:
  the scheme is `http` or `https`, the host has a dot, and a host that is an IP address is global. Otherwise it is
  null and the line has no link. The same rule applies to `form_url` and `ItemService.source_url`. Sample crawls hold
  placeholders such as `http://portal/deeplink?...` and `http://Nein`. `public_url` checks the scheme only, so add a
  pure function in `items/domain/` that uses it and then checks the host.

**Description routes** (machine key, under `/api/v1/discovery/machine/items`):

| Route | Request and response |
| --- | --- |
| `GET /descriptions/due?limit=&cursor=` | `items[]` of `document_id`, `name`, `input_hash`, `excerpts[]` (1 to 8, at most 300 characters each), and `next_cursor` |
| `PUT /{id}/description` | `description` (at most 280 characters), `input_hash`, `model`; answers `stored`, `unchanged` or `stale`; 404 for a non-registry document |

- The inputs of an item are the descriptions of its services. An item of the second list (decision N-9) has no
  service key and so no service text. Its inputs are the texts of the entries that link to it. An item with no input
  is not due.
- `input_hash` is the SHA-256 of `item-description-v1`, the name and the sorted input digests. A digest is
  `catalogue_service.description_sha256`, or the entry text. An item is due when the hash differs from
  `document.summary_input_hash`. No blob is read for an item that is not due.
- Read service texts through the description pointer, not through `catalogue_service.description_i18n`. The
  `static-content-offload` package drops that column later.
- Order the excerpts: `DE` first, then by state code and `external_id`.

## Coordination scope

**Add:**

- `apps/api/app/schema/items/`: `level.py`, `page.py`, `description.py` (put them beside the wire models of D1)
- `apps/api/app/features/items/`: description inputs and line grouping in `domain/`, the reads in the repository
  layer, a description service and a page service
- `apps/api/app/features/documents/domain/item_page_port.py`
- `apps/api/app/shared/documents_source.py`
- One Alembic revision: `document.summary_model`, `String(200)`, nullable
- `apps/discovery-ingest/discovery_ingest/items/describe.py` and `describe_prompt.py`
- `apps/api/tests/features/items/test_item_descriptions.py`, `test_item_page.py`
- `apps/api/tests/features/documents/test_documents_source.py`
- `apps/discovery-ingest/tests/test_items_describe.py`

**Edit:**

- `apps/api/app/config.py`, `apps/api/.env.example`, `apps/api/app/models/document.py`
- `apps/api/app/features/items/` controller and `dependencies.py` (from D1)
- `apps/api/app/features/documents/`: `repository.py`, `services/documents.py`, `dependencies.py`, and the router and
  controller for the used-for route
- `apps/api/app/schema/document/read.py`
- `apps/api/tests/fixtures/discovery_machine_contract.json` (generated)
- `apps/web/src/test/contract/openapi.schemas.json` (generated)
- `apps/discovery-ingest/`: the machine client and the `items` command group of D1, and the CLI contract tests
- `.plans/features-layering/inventory.md`: one row for each new module under `app/features`

**Do not edit:**

- Other files under `apps/web/`, the translation seed files and the documents under `docs/`, owned by D3b.
- `apps/api/app/features/search/` and `features/translation/`, owned by D4a and D4b.
- `.github/workflows/`, owned by D4b.
- The linking worker and the decision routes of D2.

## Work items

Work in order. For each step, write the tests, see them fail, make them pass, then refactor.

### 1. Level rule

- **Red, happy:** `test_source_level_of_a_district_is_its_state` (`"09162"` gives `"09"`, `COUNTRY` gives `"DE"`,
  ordering gives `["DE", "05", "09"]`).
- **Red, negative:** `test_source_level_of_a_region_without_code_is_rejected` (`ValueError`).
- **Green:** `schema/items/level.py` with `SourceLevel` (constrained `str`), `source_level_of` and `ordered_levels`.
  It imports only the `JurisdictionKind` enum, because of `test_architecture.py`.
- **Refactor:** two short functions. No new dependency.

### 2. Due descriptions

- **Red, happy:**
  - `test_due_descriptions_group_the_service_texts_of_an_item` (federal text first, hash present).
  - `test_a_second_list_item_is_described_from_the_entry_texts_that_link_to_it` (the item has no service key; the
    excerpts are the texts of its linked entries).
- **Red, negative:**
  - `test_an_item_with_an_unchanged_input_hash_is_not_due` (no item returned and no blob read).
  - `test_a_second_list_item_with_no_linked_entry_is_not_due`.
- **Green:** the route, a pure input and hash builder, one statement for the services of a page of items, and blob
  reads with `StaticContentStore` for due items only. Use `require_store`, so a missing store answers 503.
- **Refactor:** service items and second-list items are two input sources. Keep one function for each.

### 3. Store a description

- **Red, happy:** `test_put_description_stores_the_german_text_hash_and_model`.
- **Red, negative:** `test_put_description_with_an_old_hash_is_stale_and_writes_nothing`. Also assert 404 for a
  suggestion document.
- **Green:** the migration and the route. Lock the row. Recompute the hash. Write through `write_summary` with origin
  `item-description-v1`, then set `summary_model`. `items` receives that writer from a Litestar provider, behind a
  protocol of its own. A second write of the same hash answers `unchanged`.
- **Refactor:** one function decides `stale`; the writer decides `unchanged`.

### 4. `items describe` worker

- **Red, happy:** `test_describe_posts_a_guarded_description_for_each_due_item` (follows `next_cursor`, reports
  counts).
- **Red, negative:** `test_describe_posts_nothing_when_the_guard_rejects_the_reply` (counted as rejected; the next
  item still runs).
- **Green:** add `describe` next to `name` and `link`. Reuse the model client of D1, or `ResolveModelClient` if D1
  has none. Reuse `guard_summary` with the name and the excerpts as its sources. The prompt is
  `item-description-v1`. The setting is `ITEM_DESCRIBE_MODEL`, default `@cf/openai/gpt-oss-120b`. Allow at least
  2000 output tokens, because a reasoning model can answer empty with less. A model error fails one item only. A
  quota error stops the run, as in the other drains. Missing credentials stop the command before the first request.
- **Refactor:** fetch, ask and post are three units.

### 5. `DOCUMENTS_SOURCE`

- **Red, happy:** `test_registry_source_lists_and_serves_registry_items_only` (list and count).
- **Red, negative:** `test_registry_source_answers_404_for_a_resolved_document` (detail, `/members`, `/related`, and
  a tombstone whose survivor is not a registry item).
- **Red, regression:** `test_resolved_source_keeps_the_list_unchanged` (a suggestion document is listed, a registry
  item is not) and `test_an_unknown_documents_source_is_rejected` (`ValidationError`).
- **Green:** `DocumentsSource` (`resolved`, `registry`) and the setting `documents_source`, default `resolved`.
  `DocumentRepository` takes it, with a default. Two maps in `repository.py` select the list conditions and the
  single-row conditions for each value. A registry item has no members, so `_visible()` hides it today.
  `provide_document_repository` passes the setting. `get_by_id`, `is_live` and `live_survivor_id` apply it. The write
  path (`find_conflicting_document_ids`) does not.
- **Refactor:** no `if` on the source in any method. `repository.py` stays one module.

### 6. Page read

- **Red, happy:**
  - `test_item_page_lists_linked_entries_plain_entries_and_forms_as_needs`
  - `test_item_page_lists_the_items_that_use_it`
  - `test_item_page_merges_one_need_of_two_states_and_lists_de_first`
  - `test_item_page_holds_the_first_50_uses_and_the_total`, and the route returns the rest
- **Red, negative:**
  - `test_the_used_for_route_answers_404_for_a_resolved_document`
  - `test_a_resolved_document_has_no_item_page` (`item` is `null`)
  - `test_an_item_page_line_without_a_level_is_rejected` (`ValidationError`)
  - `test_a_service_without_a_portal_url_gives_a_line_without_a_link`
  - `test_a_placeholder_portal_url_is_not_shown_as_a_source_link` (`http://portal/deeplink`, `http://Nein` and
    `http://127.0.0.1/x` give null; the line stays)
- **Green:** the page models, `items` reads (one statement for services with jurisdiction, one for entries with their
  links, one for the line keys of the uses with `LIMIT` and `OFFSET`, one for their evidence, one count), pure grouping
  in `domain/`, and the port in `documents`. The uses read takes an optional window, because D4a needs all lines.
  `documents/dependencies.py` provides the reader. `DocumentService` sets `item` for a registry document.
- **Refactor:** `DocumentService.__init__` already has four parameters. Put the optional readers in one dataclass.
  `needs` and `used_for` share one line builder with a key function.

### 7. Contract files

- **Red:** `test_openapi_snapshot.py` and `test_machine_contract_fixture.py` fail after steps 2 to 6. Their negative
  tests exist already.
- **Green:** regenerate both files. Add the two client calls to the ingest contract tests.
- **Refactor:** none. The files are generated.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Level rule | `test_source_level_of_a_district_is_its_state` | `test_source_level_of_a_region_without_code_is_rejected` |
| Due descriptions | `test_due_descriptions_group_the_service_texts_of_an_item` | `test_an_item_with_an_unchanged_input_hash_is_not_due` |
| Second list | `test_a_second_list_item_is_described_from_the_entry_texts_that_link_to_it` | `test_a_second_list_item_with_no_linked_entry_is_not_due` |
| Store | `test_put_description_stores_the_german_text_hash_and_model` | `test_put_description_with_an_old_hash_is_stale_and_writes_nothing` |
| Worker | `test_describe_posts_a_guarded_description_for_each_due_item` | `test_describe_posts_nothing_when_the_guard_rejects_the_reply` |
| Registry source | `test_registry_source_lists_and_serves_registry_items_only` | `test_registry_source_answers_404_for_a_resolved_document` |
| Resolved source | `test_resolved_source_keeps_the_list_unchanged` | `test_an_unknown_documents_source_is_rejected` |
| Needs | `test_item_page_lists_linked_entries_plain_entries_and_forms_as_needs` | `test_a_resolved_document_has_no_item_page` |
| Uses and levels | `test_item_page_lists_the_items_that_use_it`, `..._merges_one_need_of_two_states_and_lists_de_first` | `test_an_item_page_line_without_a_level_is_rejected` |
| Long list | `test_item_page_holds_the_first_50_uses_and_the_total` | `test_the_used_for_route_answers_404_for_a_resolved_document` |
| Source link | `test_item_page_lists_linked_entries_plain_entries_and_forms_as_needs` | `test_a_service_without_a_portal_url_gives_a_line_without_a_link`, `test_a_placeholder_portal_url_is_not_shown_as_a_source_link` |

## Review gate

- [ ] With `DOCUMENTS_SOURCE` unset, the existing document tests pass with no changed assertion.
- [ ] Every `ItemLine` has a level and German text. No path builds one without them.
- [ ] No new code reads `catalogue_service.description_i18n` or imports another feature's service outside a provider.
- [ ] Generated files were generated, not edited by hand.
- [ ] No lock file changed. `alembic heads` shows one head.
- [ ] The refactor report is filled in.

## Out of scope

- The web page, the web strings and the documents (D3b).
- Translation of pages, embeddings, search and life-situation browsing under `registry` (D4a, D4b). Until D4b, do not set
  `registry` on a public deploy: search and category filters do not find registry items.
- Running `items describe` on production and setting `DOCUMENTS_SOURCE` there (L3).
- Removing the candidate neighbours, members and the resolution summary queue (X1). X1 must keep `write_summary` and
  `guard_summary`, or move them.
- Filtering a page by state. Municipal levels (E1).

## Verification

```bash
# Run from the repository root. Follow the registry rule in CLAUDE.md first.
(cd apps/api && [ -x .venv/bin/pytest ] || { uv venv && uv pip install -e ".[dev]"; })
(cd apps/discovery-ingest && [ -x .venv/bin/pytest ] || { uv venv && uv pip install -e ".[dev]"; })
(cd apps/api && PYTHONPATH=. DATABASE_URL="sqlite:///test.db" .venv/bin/python scripts/export_openapi.py \
  && PYTHONPATH=. DATABASE_URL="sqlite:///test.db" .venv/bin/python -m scripts.export_machine_contract)
(cd apps/discovery-ingest && .venv/bin/pytest tests/test_items_describe.py tests/test_api_contract.py)
git status --short
# Run the gate alone: it drops and recreates redtape_pytest and redtape_migrations.
./ci.sh
```

Expected: every command exits 0. A second run of the export commands changes no file. `git status --short` shows no
lock file. `./ci.sh` runs the API database tests, including the three new files, and the web contract test, and ends
with "All CI checks passed!".

## Refactor report

Written by the implementer (head 1df99d20), recorded by the chief of staff on integration.

- Level rule: no change needed (two short functions).
- Item page: `domain/item_page.py` held five fact types and the grouping (176 lines). Split into `item_facts.py` (types),
  `item_lines.py` (`build_line`, `LineGroup`) and `item_page.py` (grouping, 70 lines). Removed the `_DE_FIRST` alias for
  `COUNTRY_LEVEL`.
- Item page repository: `repositories/item_page.py` held row types, mapping and use reads (266 lines). Split into
  `item_page_rows.py` (56), `item_page_mapping.py` (74), `item_page.py` (87, page reads) and `item_page_uses.py` (103,
  use reads). `item_page_uses.py` is over 100 lines. It holds one SQL builder and its three reads, so it stays whole.
- Item page service: `_needs` and `_used_lines` helpers. `use_lines` was called twice; now once per path.
- Arm counts: no decision chain above two arms.
- Documents service: `DocumentService` took six parameters. Now takes `repository`, `cards` and a `DocumentReaders`
  dataclass (`members`, `excerpts`, `texts`, `items`). The provider builds the readers once.
- Cursor stall fix: no refactor needed (two guard clauses, one loop).
- Generated files: no refactor.

Data-design gate (applies: migration, describe worker with retries, description write path). Numbers: none stated in the
chapter. Decisions by the chief of staff, using the defaults:

| # | Rule | Finding | Class | Action |
| --- | --- | --- | --- | --- |
| 1 | DD26, DD14 | `describe.py` followed `next_cursor` with no progress check; a server that answers the same cursor loops forever. | timeliness | Fixed in e2eeb973: the run stops with `DescribeStopped` when the cursor stalls. Tests 2d2b374e (negative) and the cursor-following test (happy). |
| 2 | DD27 | The blob put runs inside the request while `lock_registry_item` holds `FOR UPDATE` (`services/description.py` → `dependencies.py` → `resolution/services/documents.py:write_summary` → `promotion.store_description_texts`). | timeliness | Accepted risk. The chapter design reuses `write_summary`, which resolution shares. Trigger: lock waits or R2 put latency visible in request logs. Cost of the fix: a split of `write_summary`, and an orphan blob when the hash is stale. |
| 3 | DD2 | Blob put, then pointer and row write, in one request. A failed commit leaves the row unchanged and the blob orphaned. Keys are content-addressed. | integrity (no wrong fact) | Accepted risk. Trigger: orphan blob count needs cleanup. Cost: a reconcile job. |
| 4 | DD6, DD7 | Migration `20261231_item_summary_model` adds a nullable `summary_model`. Expand only; no backfill. Downgrade drops the column. | operability | Accepted risk. Trigger: a rollback of this migration (loses model provenance). |
| 5 | DD8 (observed) | Two writers set `summary_origin` and `summary_input_hash`: resolution `write_summary` and the description writer. A registry item written by both would be described again on each resolver write. | integrity | Observed, not changed. Trigger: resolution summary queue enabled for registry items (X1 scope). Cost: separate hash columns or an origin check. |

Checked and clean: DD12, DD13 (row lock, hash checked under the lock); DD16 (keyset pagination on id, no wall-clock
ordering); DD20 (PUT is idempotent by input hash); DD22, DD25 (no own-write read dependency); DD30 (the due query is
recomputed from the sources); DD26 (model timeout `ITEM_DESCRIBE_TIMEOUT_SECONDS`, default 240).

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d3a`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
