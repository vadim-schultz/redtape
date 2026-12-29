---
name: Chapter D1 - Registry and entries
overview: "Named items are derived from service keys, and the harvest stores each service's entries instead of candidates."
id: D1
depends_on: [R1]
touches: ["apps/api/", "apps/discovery-ingest/", "apps/web/src/test/contract/openapi.schemas.json", "docs/", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# D1 - Registry and entries

**Depends on:** R1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The database holds items with their service keys, and the entries of each harvested service. The harvest creates no
candidate. The public site behaves as before.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I1, I2, I7, I8, Data model, Machine routes. If this chapter
  and the architecture disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): Scheduling matrix and Per-chapter gate.
- [probes/linking/names.py](../probes/linking/names.py): the measured naming prompt and batch size.
- `.plans/static-content-offload/00-architecture.md` (the table of moved columns) and
  `chapters/S14-contract-code.md`.
- `apps/discovery-ingest/discovery_ingest/`: `harvest/`, `worker/harvest.py`, `worker/handler_table.py`,
  `extract/llm/transport.py` and `extract/llm/cloudflare_reasoning.py`.
- `apps/api/app/features/`: `resolution/router.py`, `documents/repository.py`, `discovery/services/fanout.py`.

N1, N2 and the offload chapter S14 change some of these files first. Read the loop branch, not this chapter, for
their current content.

## Coordination scope

**Add:**

- `apps/api/alembic/versions/20261229_item_registry.py`, `apps/api/app/models/items.py`,
  `apps/api/app/schema/items/machine.py`
- `apps/api/app/features/items/`: `router.py`, `dependencies.py`, `controller.py`,
  `services/{registry,requirements}.py`, `repositories/{registry,requirements}.py`, `domain/names.py` and the
  `__init__.py` files
- `apps/api/tests/`: `test_item_models.py`, `test_registry_hidden.py`, `test_item_names.py`,
  `test_items_registry_api.py`, `test_items_requirements_api.py`, `fixtures/item_name_cases.json`
- `apps/discovery-ingest/discovery_ingest/items/`: `rules.py`, `models.py`, `settings.py`, `chat.py`, `naming.py`,
  `__init__.py`
- `apps/discovery-ingest/discovery_ingest/client/items_api.py` and `cli/items/{__init__,commands}.py`
- `apps/discovery-ingest/tests/`: `test_item_rules.py`, `test_items_name.py`

**Edit:**

- `apps/api/app/`: `main.py`, `models/{__init__,document,resolution}.py`, `features/documents/repository.py`,
  `features/discovery/services/{fanout,machine}.py`
- `apps/api/scripts/export_machine_contract.py`, the two machine fixtures, `tests/test_discovery_fanout.py`
- `apps/discovery-ingest/discovery_ingest/`: `harvest/{pvog,modules,text,noise}.py`, `worker/{harvest,handler_table}.py`,
  `client/ingest_client.py`, `cli/main.py`, `extract/llm/cloudflare_reasoning.py`, `README.md` of the package
- `apps/discovery-ingest/tests/`: the harvest, contract, CLI-contract, machine-route and drain tests
- `apps/web/src/test/contract/openapi.schemas.json` (regenerated), `.plans/features-layering/inventory.md`
- `docs/document-journey/README.md`, `docs/operations/discovery-layer.md`, `docs/operations/discovery-online.md`

**Delete:** `pvog/crosswalk_lookup.py` in the ingest package, `tests/test_harvest_crosswalk.py` and
`tests/test_pvog_leaf_hints.py`, after step 7 removes their last user.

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
- The harvest reads the payload from `GET /machine/catalogue/{id}`. The API builds it from the blob.
- Fanout takes the payload from the batch item (step 8).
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

**Names.** Normalise as `names.py` does: lower case, and each run outside `a-zäöüß0-9` becomes one space. A name is
general when its normal form equals a word of I2. A name without a letter is invalid. Equal normal forms are one item.
The slug is `item-<slugify(normal)[:150]>-<first 8 hex of sha1(normal)>`, under the country jurisdiction `DE`. The
first stored name and `item_kind` stay. Keys are added, never removed.

### 1. Schema

- Red, happy: `test_registry_rows_round_trip` stores a `registry` document, a key, a requirement and a link.
- Red, negative: `test_duplicate_key_or_position_is_refused` expects `IntegrityError` for a second `leika_key` and for
  a second `(catalogue_service_id, position)`.
- Green: the models of the architecture's Data model. Add `DocumentOrigin.REGISTRY` and `Document.item_kind`. In the
  migration, add the enum value in `autocommit_block()`, as `20261211_document_summary.py` does. Set `down_revision`
  to the output of `alembic heads` (N2 and S14 add revisions). Foreign keys cascade on delete. `text`, `condition` and `url`
  are `Text`.
- Refactor candidates: group the new models in `models/items.py`; `Document` gets only the column.

### 2. Public behaviour stays

The list already hides a registry row, because it has no member. Detail, related and members by id do not.

- Red, happy: `test_list_and_detail_still_serve_a_suggestion_document` (a pin; it passes before the change).
- Red, negative: `test_registry_item_is_not_served_publicly` expects 404 for detail, related and members, and no
  list entry.
- Green: in `DocumentRepository.get_by_id` and `is_live`, exclude `origin = 'registry'`. D3 relaxes this under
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
| `PUT /` | `items` (1 to 500): `name` (1 to 200), `item_kind`, `keys[]` (14 digits, may be empty) | `created`, `existing`, `keys_assigned` |
| `GET /registry` | none | `items[]`: `id`, `name`, `item_kind` |
| `GET /keys` | `cursor`, `limit` (default 200, maximum 1000) | `items[]`: `key`, `title`; `next_cursor` |

`GET /keys` returns each distinct `catalogue_service.steckbrief_key` that has no row in `document_service_key`, in key
order. The title is the German title of the federal row, else of the row with the lowest `external_id`. Skip a key
with no German title. The API does not filter by action code.

- Red, happy: `test_put_items_groups_equal_names_and_is_idempotent` sends two spellings and repeats the request.
  `test_keys_lists_only_unassigned_keys_by_cursor` seeds a federal and a state row with one key.
  `test_put_items_accepts_an_item_without_keys` stores a second-list item (N-9) and lists it in `GET /registry`.
  D2's `items apply-private` calls this route.
- Red, negative: `test_put_items_refuses_the_whole_batch` (general word or bad key: 422, no row);
  `test_put_items_refuses_a_general_name_without_keys` (422, no row);
  `test_item_routes_need_a_machine_key` (401); `test_put_items_without_the_country_jurisdiction_writes_nothing`
  (404).
- Green: controller, `RegistryService`, `RegistryRepository`, schemas. Add the models to `export_machine_contract.py`.
  From `apps/api`, run `uv run python -m scripts.export_machine_contract` and
  `uv run python scripts/export_openapi.py`.
- Refactor candidates: separate the name check, the item upsert and the key assignment; keep the controller thin.

### 5. Route `PUT /requirements/{catalogue_service_id}`

Body: `entries[]` (0 to 1000): `entry_kind`, `text` (1 to 10000), `condition` and `url` (optional). The list index is
`position`. Response: `stored`, `changed`.

- Red, happy: `test_put_requirements_replaces_the_entries`; `test_identical_put_keeps_ids_and_links`
  (`changed` is false).
- Red, negative: `test_put_requirements_refuses_unknown_service_and_bad_entry` (404 and 422; old rows stay).
- Green: `RequirementService` compares kind, text, condition and URL by position. It writes nothing when all are
  equal. Otherwise it deletes and inserts, which drops the links and `linker_version`.
- Refactor candidates: the comparison is a pure function over one DTO.

### 6. Harvest entries

Change `harvest_pvog_payload(raw_payload)` to return `list[RequirementEntry]`, in module and list order. Module `08`
gives `requirement`. Module `14` gives `form` with the link URI as `url`.

- Keep every fragment, also sentences and long texts. Drop only empty text and the `STOP_LIST` placeholders. Add
  `is_placeholder` to `noise.py`. `is_noise` stays, because `ground_names.py` uses it.
- `condition` is the own text of the enclosing list item of a nested item. For a top-level list, it is the
  paragraph just before the list when that ends with ":". Strip the ":". Otherwise it is `None`.
- Keep the split rule (leaf list items, else paragraph lines) and the removal of repeats within one module.

- Red, happy: `test_harvest_returns_entries_with_kind_condition_and_url` uses the `eid`, `erlaubnis`, `vorschlag` and
  `formulare` fixtures, and a fragment that ends with "." and one over 200 characters.
- Red, negative: `test_harvest_returns_nothing_for_placeholders_and_unfilled_modules`.
- Green: add `list_entries` to `text.py`; remove `LeafHints` and `PvogDrafter` and their category tests.
- Refactor candidates: `text.py` over 100 lines: one function for the nested label, one for the intro paragraph.

### 7. Harvest handler

- Red, happy: `test_harvest_puts_all_entries_and_creates_no_candidate` asserts one `PUT`, no mention post, no
  taxonomy call and a completed task.
- Red, negative: `test_harvest_fails_the_task_when_the_put_fails` (422 permanent, 500 retryable; no completion).
  `test_harvest_of_a_payload_without_entries_clears_them` asserts a `PUT` with an empty list.
- Green: `ItemsAPI.put_requirements`, `client.items`, `HarvestPayloadHandler` without a crosswalk. Add the contract
  pairs and route bodies in `tests/test_api_contract.py`.
- Refactor candidates: `__call__` orders read, put and settle only.

### 8. Harvest version and task identity

Today a completed task with the same `input_key` blocks a new one (`task_enqueue.py`, `task_target.py`). With the
key `pvog-payload@2`, a re-crawl with new text would queue nothing. The key becomes `pvog-payload@2:<hash>`:

- `<hash>` is the first 16 hex characters of `content_sha256(canonical_json(details))`, from
  `app.shared.static_content`.
- Hash `details` only, not the whole payload and not `raw_payload_sha256`. `timestamp` and `lastUpdate` change in
  every crawl. In the sample crawls, 1,284 shared services had equal `details` and different `timestamp` values.
- Fanout takes the payload from the batch item: `apply_fanout_for_service(repo, service, item.raw_payload)`. It does
  not read the row. When S14 already passes the payload in another way, keep that way.

- Red, happy: `test_a_changed_payload_queues_a_new_harvest_task` completes the first task, changes `details` and
  expects one pending task with the new key. `test_a_row_harvested_at_version_1_gets_a_version_2_task`.
- Red, negative: `test_an_unchanged_payload_queues_no_task` changes only `timestamp`, expects no new task, and
  asserts that the completed key is `pvog-payload@2:<hash>`.
- Green: `EXTRACTOR_VERSION = "2"`, `PVOG_HARVESTER_VERSION = "2"`, the key and the fanout argument. Update the
  existing fanout tests. A row is harvested again at its next crawl, because fanout runs on the catalogue upsert.
- Known limit: when `details` return to an earlier text, the completed task of that hash blocks the harvest. Report
  it; do not change `task_enqueue.py`.
- Refactor candidates: one function builds the harvest key; the FIM rule takes the same payload argument.

### 9. `items name`

`python -m discovery_ingest items name [--max-keys N]` (no default). It reads all pages of `GET /keys`, drops keys
with no kind, sends batches of 40 titles per kind, drops null and general names, and `PUT`s the items of each batch.

- `ITEM_NAME_MODEL` (default `@cf/openai/gpt-oss-120b`) and `ITEM_NAME_TIMEOUT_SECONDS` (default 240).
- Call as the probe did: chat endpoint, temperature 0, `max_tokens` 8000, no response format, over
  `CloudflareTransport`. Make `_message_content` in `cloudflare_reasoning.py` public and reuse it.
- Document prompt: `SYSTEM` of `names.py`, unchanged. Task prompt (not measured): same input and answer format; ask
  for "a short German task name, object then infinitive, such as 'Wohnsitz anmelden' or 'Geburt melden'", or null.
- An unreadable answer is retried once. Then the batch is counted and skipped. Quota and auth errors stop the run.
- Print one JSON report: `keys_seen`, `keys_without_kind`, `keys_unnamed`, `names_refused`, `items_sent`,
  `batches_failed`. Exit 1 when a batch failed or the run stopped. Exit 2 when a credential is missing.

- Red, happy: `test_item_kind_follows_the_action_code`; `test_items_name_groups_and_sends_items` (fake API and model).
- Red, negative: `test_general_names_are_refused` reads the API fixture, so both packages agree;
  `test_items_name_skips_an_unreadable_batch_and_stops_on_quota`.
- Green: `rules.py`, `chat.py`, `naming.py`, `ItemsAPI.keys` and `put_items`, the CLI group, the rows in
  `tests/cli_contract.py` and its counts.
- Refactor candidates: one table from kind to codes and prompt; split reading, naming and posting.

### 10. Documents

- `docs/document-journey/README.md`: the four tables, the two action-code lists, the command, the routes.
- `discovery-layer.md`, `discovery-online.md` and the package README: the harvest stores entries, posts no mention
  and reads no taxonomy. Add `items name` and its variables.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Schema | `test_registry_rows_round_trip` | `test_duplicate_key_or_position_is_refused` |
| Public view | `test_list_and_detail_still_serve_a_suggestion_document` | `test_registry_item_is_not_served_publicly` |
| API names (I2) | `test_equal_names_share_one_slug` | `test_general_and_letterless_names_are_refused` |
| Registry routes | `test_put_items_groups_equal_names_and_is_idempotent` | `test_put_items_refuses_the_whole_batch` |
| Entries route | `test_put_requirements_replaces_the_entries` | `test_put_requirements_refuses_unknown_service_and_bad_entry` |
| Harvest split | `test_harvest_returns_entries_with_kind_condition_and_url` | `test_harvest_returns_nothing_for_placeholders_and_unfilled_modules` |
| Harvest handler | `test_harvest_puts_all_entries_and_creates_no_candidate` | `test_harvest_fails_the_task_when_the_put_fails` |
| Task identity | `test_a_changed_payload_queues_a_new_harvest_task` | `test_an_unchanged_payload_queues_no_task` |
| Naming | `test_items_name_groups_and_sends_items` | `test_items_name_skips_an_unreadable_batch_and_stops_on_quota` |
| Items without keys | `test_put_items_accepts_an_item_without_keys` | `test_put_items_refuses_a_general_name_without_keys` |
| Journey README | Names the tables, codes, command and routes | No text says that a required entry becomes a candidate |

## Review gate

- No test calls Cloudflare, PVOG or production.
- Existing routes keep their paths and fields (I8). The machine fixture diff only adds `items` entries.
- A repeat of each `PUT` changes nothing.
- No new public route exists, and no public response changed.
- `git diff --name-only feat/regional-coverage...HEAD` lists only paths in `touches`, and no lock file.

## Out of scope

- Linking, the unlinked and links routes, and the second list and its commands: D2.
- Descriptions, pages and `DOCUMENTS_SOURCE`: D3. Translation, search and categories of items: D4.
- Production harvest and naming runs: L2 and L3.
- Deletion of old candidates, mentions and the LLM mention path: X1.

## Verification

```bash
# Run from the repository root. A fresh worktree needs the two virtual environments.
(cd apps/api && uv venv && uv pip install -e ".[dev]")
(cd apps/discovery-ingest && uv venv && uv pip install -e ".[dev]")
./ci.sh
(cd apps/discovery-ingest && uv run python -m discovery_ingest items name --help)
git diff --name-only feat/regional-coverage...HEAD
```

Expected: `./ci.sh` exits 0, with one Alembic head, no model drift and all named tests. The help shows `--max-keys`.
The diff lists only paths in `touches`. Run one gate at a time.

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
