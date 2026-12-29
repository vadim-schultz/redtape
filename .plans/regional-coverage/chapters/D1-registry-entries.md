---
name: Chapter D1 - Registry and entries
overview: "Named items are derived from service keys, and each service's entries arrive with the catalogue upsert."
id: D1
depends_on: [R1]
touches: ["apps/api/", "apps/discovery-ingest/", "apps/web/src/test/contract/openapi.schemas.json", ".github/workflows/", "docs/", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# D1 - Registry and entries

**Depends on:** R1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The database holds items with their service keys, and the entries and life-situation paths of each crawled service.
The crawl carries the entries, so no harvest task and no candidate are created. The public site behaves as before.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I1, I2, I7 to I10, Data flow, Data model, Machine routes. If
  this chapter and the architecture disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): Scheduling matrix and Per-chapter gate.
- [probes/linking/names.py](../probes/linking/names.py): the measured naming prompt and batch size.
- `.plans/static-content-offload/00-architecture.md` (the table of moved columns) and
  `chapters/S14-contract-code.md`.
- `apps/discovery-ingest/discovery_ingest/`: `harvest/`, `pvog/mapping.py` (C2), `schemas.py`,
  `worker/{harvest,handler_table}.py`, `extract/llm/transport.py` and `extract/llm/cloudflare_reasoning.py`.
- `apps/api/app/features/`: `discovery/services/{catalogue_upsert,fanout,machine}.py`, `resolution/router.py`,
  `documents/repository.py`.

N1, N2, C2 and the offload chapter S14 change some of these files first. Read the loop branch, not this chapter, for
their current content.

## Coordination scope

**Add:**

- `apps/api/alembic/versions/20261229_item_registry.py`, `apps/api/app/models/items.py`,
  `apps/api/app/schema/items/machine.py`
- `apps/api/app/features/items/`: `router.py`, `dependencies.py`, `controller.py`,
  `services/{registry,entries}.py`, `repositories/{registry,entries}.py`, `domain/names.py` and the `__init__.py`
  files
- `apps/api/tests/`: `test_item_models.py`, `test_registry_hidden.py`, `test_item_names.py`,
  `test_items_registry_api.py`, `test_catalogue_entries.py`, `fixtures/item_name_cases.json`
- `apps/discovery-ingest/discovery_ingest/items/`: `rules.py`, `models.py`, `settings.py`, `chat.py`, `naming.py`,
  `__init__.py`
- `apps/discovery-ingest/discovery_ingest/client/items_api.py` and `cli/items/{__init__,commands}.py`
- `apps/discovery-ingest/tests/`: `test_item_rules.py`, `test_items_name.py`, `test_catalogue_entries.py`

**Edit:**

- `apps/api/app/`: `main.py`, `models/{__init__,document,resolution}.py`, `models/discovery/catalogue_service.py`,
  `schema/discovery/machine.py`, `features/documents/repository.py`, `features/discovery/dependencies.py`,
  `features/discovery/services/{catalogue_upsert,fanout,machine}.py`
- `apps/api/scripts/export_machine_contract.py`, the two machine fixtures, `tests/test_discovery_fanout.py`
- `apps/discovery-ingest/discovery_ingest/`: `harvest/{pvog,modules,text,noise}.py`, `pvog/mapping.py`,
  `schemas.py`, `worker/handler_table.py`, `operations/pipeline/{stages,reader}.py`, `cli/worker/commands.py`,
  `cli/main.py`, `extract/llm/cloudflare_reasoning.py`, `README.md` of the package
- `apps/discovery-ingest/tests/`: the harvest, mapper, contract, CLI-contract, machine-route, drain and pipeline tests
- `.github/workflows/discovery-drain.yml`
- `apps/web/src/test/contract/openapi.schemas.json` (regenerated), `.plans/features-layering/inventory.md`
- `docs/document-journey/README.md`, `docs/operations/discovery-layer.md`, `docs/operations/discovery-online.md`

**Delete:** in the ingest package, `worker/harvest.py`, `pvog/crosswalk_lookup.py`, the harvest handler tests,
`tests/test_harvest_crosswalk.py` and `tests/test_pvog_leaf_hints.py`, after steps 6 and 7 remove their last user.

**Do not edit:**

- Every lock file (I7) and `.plans/regional-coverage/probes/` (D2 owns it).

## Work items

Each step commits its red tests first. Add the inventory row (owner `D1`) in the step that adds a feature module,
because `tests/test_feature_layout.py` fails without it.

### 0. Preconditions (N-20)

Stop and report when one of these is false.

- `.plans/static-content-offload/run-ledger.md` shows S12, S14, R2 and S15 as done.
- `main` is merged into the loop branch: `git merge-base --is-ancestor main feat/regional-coverage` exits 0.
- `grep -nE "^ +(raw_payload|description_i18n): Mapped" apps/api/app/models/discovery/catalogue_service.py` prints
  nothing.
- `uv run alembic heads` in `apps/api` prints one head.

S14 drops these columns: `raw_payload` and `description_i18n` of `catalogue_service`, `description_i18n` of
`document`, `notes_i18n` of `document_requirement`, the search text, the excerpts and conditions of mentions and
edges, the resolution evidence and verdict, and the claim summary texts. No step of D1 reads or writes one of them,
in code or in a test seed:

- A registry document gets `title_i18n` and no description.
- `GET /keys` reads `title_i18n` and `steckbrief_key`, which stay.
- The upsert takes the entries and paths from the batch item. It reads no stored source record.
- `tests/test_static_contract.py` of S14 stays green.

### Fixed rules

**Item kind from the action code.** The action code is characters 9 to 11 (1-based) of the 14-digit key, `key[8:11]`.

| Kind | Action codes |
| --- | --- |
| `document` | `001`, `005`, `006`, `007`, `012`, `016` |
| `task` | `014`, `104`, `070`, `071`, `169`, `261` |
| none (the key gets no item) | every other code |

The task codes cover register (`104`), deregister (`070`), re-register (`071`) and report or notify (`014`, `169`,
`261`). `99115005104000` is "Wohnsitz anmelden". `99027006261000` is "Geburt eines Kindes melden".

**Names.** Only the API applies the name rules (N-26). Normalise as `names.py` does: lower case, and each run outside
`a-zäöüß0-9` becomes one space. A name is general when its normal form equals a word of I2. A name without a letter is
invalid. Equal normal forms are one item. The slug is `item-<slugify(normal)[:150]>-<first 8 hex of sha1(normal)>`,
under the country jurisdiction `DE`. The first stored name and `item_kind` stay.

### 1. Schema

- Red, happy: `test_registry_rows_round_trip` stores a `registry` document, a key, a key with no item, an entry, a
  decision and a link.
- Red, negative: `test_duplicate_key_position_or_decision_is_refused` expects `IntegrityError` for a second
  `leika_key`, a second `(catalogue_service_id, position)` and a second decision for one `text_sha256`.
- Green: the models of the architecture's Data model. Add `DocumentOrigin.REGISTRY`, `Document.item_kind` and
  `CatalogueService.pvog_paths`. In the migration, add the enum value in `autocommit_block()`, as
  `20261211_document_summary.py` does. Set `down_revision` to the output of `alembic heads` (N2 and S14 add
  revisions). `entry_link` cascades from its decision and from its document. `entry_decision` has no foreign key to
  `service_requirement`, so a decision outlives the rows (I10). `text`, `condition` and `url` are `Text`.
- Refactor candidates: group the new models in `models/items.py`; `Document` gets only the column.

### 2. Public behaviour stays

The list already hides a registry row, because it has no member. Detail, related and members by id do not.

- Red, happy: `test_list_and_detail_still_serve_a_suggestion_document` (a pin; it passes before the change).
- Red, negative: `test_registry_item_is_not_served_publicly` expects 404 for detail, related and members, and no
  list entry.
- Green: in `DocumentRepository.get_by_id` and `is_live`, exclude `origin = 'registry'`. D3a relaxes this under
  `DOCUMENTS_SOURCE`.
- Refactor candidates: one predicate function for both queries.

### 3. Name rules in the API

- Red, happy: `test_equal_names_share_one_slug` runs the cases of `fixtures/item_name_cases.json`.
- Red, negative: `test_general_and_letterless_names_are_refused` covers all 14 words of I2 and `"123"`.
- Green: `features/items/domain/names.py` with `normalise_name`, `item_slug` and `is_item_name`.
- Refactor candidates: keep the word list one frozenset.

### 4. Routes `PUT /`, `GET /registry`, `GET /keys`

Router `items_machine_router` at `/api/v1/discovery/machine/items`, registered in `main.py`. It uses
`require_discovery_machine`, `DISCOVERY_ERROR_HANDLERS` and the auth dependencies, as the resolution router does.
Raise `DiscoveryNotFoundError` (404) and `InvalidDiscoveryInputError` (422) from the discovery domain errors.

| Route | Request | Response |
| --- | --- | --- |
| `PUT /` | `items` (0 to 500): `name` (1 to 200), `item_kind`, `keys[]` (14 digits, may be empty); `unnamed_keys[]` (0 to 1000) | `created`, `existing`, `keys_assigned`, `keys_unnamed`, `refused[]` (names), `conflicts[]` (keys) |
| `GET /registry` | none | `items[]`: `id`, `name`, `item_kind` |
| `GET /keys` | `cursor`, `limit` (default 200, maximum 1000) | `items[]`: `key`, `title`; `next_cursor` |

- A general or letterless name creates no item. The API lists it in `refused` and records its keys with no item. The
  other items of the request are stored.
- A key in `unnamed_keys` is recorded with no item: `document_id` NULL (N-24). Only a null answer of the model and a
  refused name record a key.
- A key keeps its first row. A key that already has another item is listed in `conflicts`. Insert with
  `ON CONFLICT DO NOTHING`, for keys and for items.
- A key that is not 14 digits refuses the whole request (422).

`GET /keys` returns each distinct `catalogue_service.steckbrief_key` that has no row in `document_service_key`, in key
order. The title is the German title of the federal row, else of the row with the lowest `external_id`. Skip a key
with no German title. The API does not filter by action code.

- Red, happy: `test_put_items_groups_equal_names_and_is_idempotent` sends two spellings and repeats the request.
  `test_keys_lists_only_undecided_keys_by_cursor` seeds a federal and a state row with one key, and a key with no item.
  `test_put_items_accepts_an_item_without_keys` stores a second-list item (N-9) and lists it in `GET /registry`.
- Red, negative: `test_put_items_refuses_a_general_name_and_records_its_keys_with_no_item`;
  `test_put_items_refuses_a_request_with_a_bad_key` (422, no row);
  `test_put_items_keeps_the_first_assignment_of_a_key`; `test_item_routes_need_a_machine_key` (401);
  `test_put_items_without_the_country_jurisdiction_writes_nothing` (404).
- Green: controller, `RegistryService`, `RegistryRepository`, schemas. Add the models to `export_machine_contract.py`.
  From `apps/api`, run `uv run python -m scripts.export_machine_contract` and
  `uv run python scripts/export_openapi.py`.
- Refactor candidates: separate the name check, the item upsert and the key assignment; keep the controller thin.

### 5. Entries and paths on the catalogue batch upsert

`CatalogueBatchItem` gets two optional fields, in the API and in ingest (N-21):

| Field | Content |
| --- | --- |
| `entries` | at most 1000 of `entry_kind`, `text` (1 to 10000), `condition` and `url` (optional); the list index is `position` |
| `source_paths` | the complete life-situation paths: `parent_code`, `leaf_code` |

Null means that the source cannot supply the field, and the stored values stay. Only GovData sends null. The PVOG
mapper always sends both lists, and an empty list clears the stored values.

- Red, happy: `test_batch_upsert_stores_the_entries_and_paths_with_the_row`;
  `test_replacing_the_entries_keeps_the_link_decisions` (I10).
- Red, negative: `test_a_second_identical_upsert_writes_no_entry_row`;
  `test_an_upsert_without_entries_keeps_the_stored_ones`;
  `test_an_upsert_with_a_bad_entry_answers_422_and_stores_nothing`.
- Green: `EntryService` compares kind, text, condition and URL by position. It writes nothing when all are equal.
  Otherwise it deletes and inserts, and sets `text_sha256`. `items` owns this writer. `discovery` receives it from a
  Litestar provider, behind a protocol of its own, and calls it in the transaction of the row (I9). `source_paths` is
  written to `pvog_paths`.
- Refactor candidates: the comparison is a pure function over one DTO.

### 6. Entries at crawl time

Change `harvest_pvog_payload(raw_payload)` to return the entries, in module and list order. Module `08` gives
`requirement`. Module `14` gives `form` with the link URI as `url`. The mapper in `pvog/mapping.py` puts them in the
batch item, together with `source_paths` from `PvogRecord.source_paths` (C2).

- Keep every fragment, also sentences and long texts. Drop only empty text and the `STOP_LIST` placeholders. Add
  `is_placeholder` to `noise.py`. `is_noise` stays, because `ground_names.py` uses it.
- `condition` is the own text of the enclosing list item of a nested item. For a top-level list, it is the
  paragraph just before the list when that ends with ":". Strip the ":". Otherwise it is `None`.
- Keep the split rule (leaf list items, else paragraph lines) and the removal of repeats within one module.
- The mapper cuts a text at 10,000 characters and the list at 1,000 entries. So one record cannot refuse a batch of
  50 rows.
- Red, happy: `test_harvest_returns_entries_with_kind_condition_and_url` uses the `eid`, `erlaubnis`, `vorschlag` and
  `formulare` fixtures, and a fragment that ends with "." and one over 200 characters.
  `test_map_pvog_record_sends_entries_and_complete_paths`.
- Red, negative: `test_harvest_returns_nothing_for_placeholders_and_unfilled_modules`;
  `test_map_pvog_record_cuts_an_oversized_entry_and_list`;
  `test_map_pvog_record_without_entries_or_paths_sends_empty_lists`.
- Green: add `list_entries` to `text.py`; remove `LeafHints`, `PvogDrafter`, `EXTRACTOR_VERSION` and their category
  tests.
- Refactor candidates: `text.py` over 100 lines: one function for the nested label, one for the intro paragraph.

### 7. Remove the harvest task

- Red, happy: `test_batch_upsert_of_a_pvog_row_still_queues_its_page_fetch`.
- Red, negative: `test_batch_upsert_of_a_pvog_row_queues_no_harvest_task`;
  `test_the_default_drain_kinds_hold_no_harvest_payload`; `test_worker_drain_refuses_the_retired_harvest_kind`.
- Green: remove `_harvest_spec` and `PVOG_HARVESTER_VERSION` from `fanout.py`, the handler and its table row, and
  `harvest_payload` from `WORKER_DEFAULT_TASK_KINDS`, the pipeline stages and `discovery-drain.yml`. Add it to
  `RETIRED_TASK_KINDS` in `schemas.py`, so `--kinds` refuses it and no drain claims a leftover task and fails it.
  Update `test_worker_drain.py`, which passes the kind. Keep the enum value, because stored tasks hold it. R2 merges
  only with no open harvest task.
- Refactor candidates: with one fanout rule less, check whether the rule tuple still pays for itself.

### 8. `items name`

`python -m discovery_ingest items name [--max-keys N]` (no default). It reads all pages of `GET /keys`. It skips keys
with no kind: no model call, and nothing is stored, so a code that is added later (O-10) still reaches them. It sends
the other titles in batches of 40 per kind. Keys with a null
name go to `unnamed_keys`. It `PUT`s the items and unnamed keys of each batch. It holds no word list.

- `ITEM_NAME_MODEL` (default `@cf/openai/gpt-oss-120b`) and `ITEM_NAME_TIMEOUT_SECONDS` (default 240).
- Call as the probe did: chat endpoint, temperature 0, `max_tokens` 8000, no response format, over
  `CloudflareTransport`. Make `_message_content` in `cloudflare_reasoning.py` public and reuse it.
- Document prompt: `SYSTEM` of `names.py`, unchanged. Task prompt (not measured): same input and answer format; ask
  for "a short German task name, object then infinitive, such as 'Wohnsitz anmelden' or 'Geburt melden'", or null.
- An unreadable answer is retried once. Then the batch is counted and skipped, and its keys stay undecided. Quota and
  auth errors stop the run.
- Print one JSON report: `keys_seen`, `keys_without_kind`, `keys_unnamed`, `names_refused`, `conflicts`,
  `items_sent`, `batches_failed`. Exit 1 when a batch failed or the run stopped. Exit 2 when a credential is missing.
- Red, happy: `test_item_kind_follows_the_action_code`; `test_items_name_sends_items_and_unnamed_keys` (fake API and
  model).
- Red, negative: `test_items_name_sends_nothing_for_a_key_without_a_kind`;
  `test_items_name_skips_an_unreadable_batch_and_stops_on_quota`.
- Green: `rules.py`, `chat.py`, `naming.py`, `ItemsAPI.keys` and `put_items`, the CLI group, the rows in
  `tests/cli_contract.py` and its counts.
- Refactor candidates: one table from kind to codes and prompt; split reading, naming and posting.

### 9. Documents

- `docs/document-journey/README.md`: the tables, the two action-code lists, the command, the routes.
- `discovery-layer.md`, `discovery-online.md` and the package README: the crawl sends entries, no harvest task exists,
  and nothing posts a mention from a required entry. Add `items name` and its variables. `discovery-layer.md` keeps a
  `harvest_payload` row that calls the kind retired, because `test_crawlers_docs.py` requires every task kind.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Schema | `test_registry_rows_round_trip` | `test_duplicate_key_position_or_decision_is_refused` |
| Public view | `test_list_and_detail_still_serve_a_suggestion_document` | `test_registry_item_is_not_served_publicly` |
| API names (I2) | `test_equal_names_share_one_slug` | `test_general_and_letterless_names_are_refused` |
| Registry routes | `test_put_items_groups_equal_names_and_is_idempotent` | `test_put_items_refuses_a_general_name_and_records_its_keys_with_no_item` |
| Upsert (I9) | `test_batch_upsert_stores_the_entries_and_paths_with_the_row` | `test_an_upsert_with_a_bad_entry_answers_422_and_stores_nothing` |
| Decisions stay (I10) | `test_replacing_the_entries_keeps_the_link_decisions` | `test_a_second_identical_upsert_writes_no_entry_row` |
| Harvest split | `test_harvest_returns_entries_with_kind_condition_and_url` | `test_harvest_returns_nothing_for_placeholders_and_unfilled_modules` |
| Batch limits | `test_map_pvog_record_sends_entries_and_complete_paths` | `test_map_pvog_record_cuts_an_oversized_entry_and_list` |
| Harvest task | `test_batch_upsert_of_a_pvog_row_still_queues_its_page_fetch` | `test_batch_upsert_of_a_pvog_row_queues_no_harvest_task` |
| Naming | `test_items_name_sends_items_and_unnamed_keys` | `test_items_name_skips_an_unreadable_batch_and_stops_on_quota` |
| Items without keys | `test_put_items_accepts_an_item_without_keys` | `test_put_items_keeps_the_first_assignment_of_a_key` |
| Journey README | Names the tables, codes, command and routes | No text says that a required entry becomes a candidate |

## Review gate

- No test calls Cloudflare, PVOG or production.
- Existing routes keep their paths and fields (I8). The batch item only gains optional fields.
- A repeat of each `PUT` and of the batch upsert changes nothing.
- No code queues or handles a `harvest_payload` task. The enum value stays.
- The general-word list exists in the API only.
- No new public route exists, and no public response changed.
- `git diff --name-only feat/regional-coverage...HEAD` lists only paths in `touches`, and no lock file.

## Out of scope

- Linking, the entry and decision routes, and the second list and its commands: D2.
- Descriptions, pages and `DOCUMENTS_SOURCE`: D3. Translation, search and categories of items: D4.
- Production crawl and naming runs: L2 and L3.
- Deletion of old candidates, mentions and the LLM mention path: X1.

## Verification

```bash
# Run from the repository root. A fresh worktree needs the two virtual environments.
(cd apps/api && uv venv && uv pip install -e ".[dev]")
(cd apps/discovery-ingest && uv venv && uv pip install -e ".[dev]")
./ci.sh
(cd apps/discovery-ingest && uv run python -m discovery_ingest items name --help)
git grep -nE '_harvest_spec|PVOG_HARVESTER_VERSION|HarvestPayloadHandler' -- apps
git diff --name-only feat/regional-coverage...HEAD
```

Expected: `./ci.sh` exits 0, with one Alembic head, no model drift and all named tests. The help shows `--max-keys`.
`git grep` prints nothing. The diff lists only paths in `touches`. Run one gate at a time.

## Refactor report

_Pending: the implementer records each extraction, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Confirm the preconditions of step 0.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d1`.
- Commit the red tests first, then the green change.
- Run the local gate `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
