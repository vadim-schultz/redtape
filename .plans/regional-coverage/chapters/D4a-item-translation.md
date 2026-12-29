---
name: Chapter D4a - Item translation
overview: "Registry items get life-situation categories, and their pages show a translation beside the German evidence in all site locales."
id: D4a
depends_on: [D3b]
touches: ["apps/api/", "apps/web/", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# D4a - Item translation

**Depends on:** D3b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

With `DOCUMENTS_SOURCE=registry`, a category filter finds registry items, and each item page shows its translation
beside the German evidence (N-7). A refresh route assigns categories and queues the translation tasks. D4b builds the
search on top of this. With `resolved`, the public routes behave as before.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I1 and I3, Data model, Machine routes, Cutover. If this
  chapter and the architecture disagree, the architecture wins.
- [D1](D1-registry-entries.md): the `items` feature. [D3a](D3a-page-api.md): the Page contract, `documents_source`, the
  item page port. [D3b](D3b-web-pages.md): the web components. Use the names that the merged code has.
- [C2](C2-all-states.md): the payload key `_pvog_source_paths`.
- [Static content offload](../../static-content-offload/00-architecture.md) and its
  [S14](../../static-content-offload/chapters/S14-contract-code.md): INV-1, INV-3 and the dropped columns.
- `apps/api/app/features/translation/`.

### Facts from the code (checked 2026-12-29, before S14 and D1)

- S14 is merged before D1 starts (N-20). It drops `document.description_i18n`, and `raw_payload` and
  `description_i18n` of `catalogue_service`. Each value is then only in the R2 blob behind its pointer. `title_i18n`
  stays on both tables.
- `document_translation` is keyed `(document_id, locale)` and holds hash, engine and model. The translated text is in
  the description map of the document. `DocumentCompletion` writes no title.
- `evidence_translation` is keyed `(SHA-256 of the German text, locale)`. No production code calls
  `TranslationEnqueuer.enqueue_evidence`, so nothing fills the table.
- A document is a translation unit only when `summary_origin` is set.
- A registry item has no candidate, member or category link, so category filters find none.
- A stored PVOG record has no `leistungstyp` and no category code. `typing` is the legal competence, not a category.
  The category source is the Lebenslage paths in the source record. From C2 on, `_pvog_source_paths` lists every path
  of the record in its scope, and `_pvog_source_path` stays as the first one. Rows crawled earlier hold only the single
  path. The category contract maps leaf codes to categories (`pvog_leaf_mappings`).
- After D1, the harvest posts no mention. So a new service has no category evidence except its source record, and no
  step queues a translation for its page or its entries.

### Contracts

**Pointer only.** Read each description and source record through its pointer. No column fallback exists.

- To add a locale to a description map, read the blob first, then write with `store_description_texts`. If the store is
  unavailable, answer the typed 503 and change nothing. Never merge into an empty map after a failed read, because the
  German text would be lost.
- `test_static_writer_guard.py` flags an assignment to any attribute named `text` or `condition`. Build new page models
  instead. `test_static_contract.py` of S14 stays green.

**New storage** (one Alembic revision): `catalogue_service.pvog_paths`, JSONB, nullable: a list of `parent_code` and
`leaf_code`. NULL means that the source record was not read yet. An empty list means that it holds no complete path.
No SQL backfill is possible, because the database no longer holds the records.

**Machine route** `POST /api/v1/discovery/machine/items/refresh`: `cursor`, `limit` (1 to 50). For each item:
categories and translation tasks. It returns both counts and `next_cursor`. It is idempotent and uses no lease. D4b adds
the search texts and their count.

**Page fields.** `ItemEvidence.translation` (`text`, `condition`, `service_title`) or null. `ItemService.title_translated`
or null. `ItemEvidence.text` stays German. `ItemLine.title` is in the request locale: the linked item's name, or the
translated entry text. It falls back to German.

## Coordination scope

**Add:**

- `apps/api/app/shared/taxonomy/pvog_path.py`, one Alembic revision
- In `apps/api/app/features/items/`: the refresh service with one unit for each step
- API tests under `apps/api/tests/`

**Edit:**

- `apps/api/app/models/` (the catalogue service model), `features/discovery/services/catalogue_upsert.py`
- `apps/api/scripts/pvog_source_path.py` and its importers
- `apps/api/app/features/translation/`, `features/documents/`, `features/items/`, `app/schema/items/`
- The export scripts where needed, the generated contract files, `apps/web/src/test/contract/contract.test.ts`
- `apps/web/src/features/documents/`: `types/index.ts`, `EvidenceLine.tsx`, `ItemLineCards.tsx`, `ItemServiceList.tsx`
- `.plans/features-layering/inventory.md`: one row for each new module under `app/features`

**Do not edit:**

- `apps/api/app/features/search/`, `apps/discovery-ingest/`, `.github/workflows/`, `docs/`. D4b owns them.
- The linking code of D2 and the description step of D3a.

## Work items

Work in order. For each step, write the tests, see them fail, make them pass, then refactor the whole containing
function or class. `items` gets translation and taxonomy objects through Litestar providers.

### 1. Keep the Lebenslage paths

- **Red, happy:** `test_catalogue_upsert_stores_every_pvog_path`;
  `test_a_payload_with_only_the_single_path_stores_that_path`.
- **Red, negative:** `test_a_payload_without_a_complete_source_path_stores_an_empty_list`.
- **Green:** the column and the upsert, which reads `raw_payload` of the batch item. Move `path_from_payload` and
  `mapped_leaf_for_path` to `app/shared/taxonomy/pvog_path.py`. The script imports them. Add `paths_from_payload`
  there: the complete paths of `_pvog_source_paths`, or `_pvog_source_path` when the list is absent.
- **Refactor:** `_copy_fields`: one function for each group of related columns.

### 2. Refresh route and life-situation browsing

- **Red, happy:**
  - `test_a_category_filter_lists_the_registry_items_of_that_life_situation`. Store a service with two paths through
    the catalogue upsert, with no mention and no candidate. Refresh. Both category filters list the item.
  - `test_refresh_reads_the_single_path_of_a_row_crawled_earlier`. Upsert, then set `pvog_paths` to NULL. The item
    gets its category from the blob, and the column is filled.
- **Red, negative:** `test_a_category_filter_leaves_out_other_items_and_unmapped_leaves`;
  `test_refresh_with_the_store_down_changes_no_category` (503, `pvog_paths` stays NULL).
- **Red, regression:** `test_a_second_refresh_writes_nothing` and reads no blob for paths.
- **Green:** the route. For each service of the item with `pvog_paths` NULL, read the source record with
  `source_record` of `catalogue_upsert.py`, which reads the blob, and save `paths_from_payload`. Then map **every** path
  of every service with `mapped_leaf_for_path`, which also checks the parent. Keep the highest confidence of each
  category. Replace the `document_category` rows with `source="registry"`. An item with no service key takes the
  categories of the services whose entries link to it.
- **Refactor:** the route runs a tuple of refresh steps behind one protocol. Step 4 and D4b add one step each. Reading
  earlier rows and mapping paths are two units.

### 3. Translate names and descriptions

- **Red, happy:**
  - `test_a_registry_item_is_claimed_with_its_name_and_description` (the German description exists only as a blob)
  - `test_completing_an_item_task_stores_the_translated_name_and_description` (the German text is still in the blob)
  - `test_an_item_without_a_description_shows_its_translated_name`
- **Red, negative:**
  - `test_completing_a_resolved_document_task_leaves_its_title_unchanged`
  - `test_completing_an_item_task_with_the_store_down_changes_nothing`
  - `test_a_failed_item_task_is_not_queued_again_until_its_text_changes`
- **Green:** `DocumentSourceRepository` returns a unit for each registry item with a German name. It reads the
  description from the blob. The description may be empty. The completion selects its writer by origin. The registry
  writer sets `title_i18n[locale]` and a non-empty description. `language_of` decides on the title alone for a registry
  item with no German description. The enqueuer skips a subject with a failed task at the same hash. Keep the current
  priority, because another value leaves the tail lane (`lanes.py`). Claim and enqueue now need the object store.
- **Refactor:** two maps by origin (unit, writer). No `if` on the origin in a method.

### 4. Queue and store the page texts

- **Red, happy:** `test_refresh_queues_names_and_page_texts_for_each_target_locale`. The service has entries and no
  mention. Assert tasks for the name, the entry text, the condition, the evidence sentence and the service title.
- **Red, negative:** `test_refresh_skips_stored_and_failed_page_texts`.
- **Green:** a pure `page_texts(page)` returns the German strings of an item page. The refresh step queues them with
  `enqueue_evidence`, and the name with `DocumentEnqueuer`. The failed-task rule applies to evidence too. A
  translation over 4,000 characters fails once and stays German.
- **Refactor:** enqueue and page read use the same `page_texts`, so their hashes cannot differ.

### 5. Show the translation beside the German

- **Red, happy:** `test_an_item_page_in_english_holds_translation_and_german_evidence`; web
  `shows the translation beside the German source`.
- **Red, negative:** `test_an_item_page_without_stored_translations_stays_german`; web
  `shows only German for a line without a translation`.
- **Green:** the item page port takes the locale. `items` reads translations through a provider over
  `evidence_translations_for`. Add the page fields, regenerate the contract files, and extend the three components.
  German text keeps `lang="de"`.
- **Refactor:** one function applies translations to a built page. The page builder does not know locales.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Paths | `test_catalogue_upsert_stores_every_pvog_path` | `test_a_payload_without_a_complete_source_path_stores_an_empty_list` |
| Earlier rows | `test_refresh_reads_the_single_path_of_a_row_crawled_earlier` | `test_refresh_with_the_store_down_changes_no_category` |
| Categories | `test_a_category_filter_lists_the_registry_items_of_that_life_situation` | `test_a_category_filter_leaves_out_other_items_and_unmapped_leaves` |
| Names | `test_completing_an_item_task_stores_the_translated_name_and_description` | `test_completing_an_item_task_with_the_store_down_changes_nothing` |
| Page texts | `test_refresh_queues_names_and_page_texts_for_each_target_locale` | `test_refresh_skips_stored_and_failed_page_texts` |
| Page | `test_an_item_page_in_english_holds_translation_and_german_evidence` | `test_an_item_page_without_stored_translations_stays_german` |

## Review gate

- [ ] With `DOCUMENTS_SOURCE` unset, the existing document tests pass with no changed assertion.
- [ ] No code reads a column that S14 dropped, or writes a description without reading the stored map first.
- [ ] Each translated line keeps its German text and source link.
- [ ] The diff holds no new PVOG quotation. `alembic heads` shows one head. No lock file changed.
- [ ] The refactor report is filled in.

## Out of scope

- Search, embeddings, the workflow, the ingest client and the documents (D4b).
- Collecting the paths in the crawler (C2). Production runs and the cutover (L3).
- Removing candidate translation tasks (X1). Old candidate tasks are claimed before item tasks.
- Filtering by state.

## Verification

```bash
# Run from the repository root. Follow the registry rule in CLAUDE.md first.
(cd apps/api && [ -x .venv/bin/pytest ] || { uv venv && uv pip install -e ".[dev]"; })
(cd apps/web && { [ -x node_modules/.bin/vitest ] || ../../scripts/npm.sh install --no-audit --no-fund; })
(cd apps/api && PYTHONPATH=. REQUIRE_DB=0 .venv/bin/pytest tests/test_static_writer_guard.py tests/test_static_contract.py -q)
(cd apps/web && npm test -- src/features/documents src/test/contract src/architecture.test.ts \
  && npm run typecheck && npm run lint && npm run format:check)
git status --short
# Run the gate alone: it drops and recreates redtape_pytest and redtape_migrations.
./ci.sh
```

Expected: every command exits 0. `git status --short` shows no lock file. `./ci.sh` runs the API database tests and
ends with "All CI checks passed!".

## Refactor report

_To be filled in by the implementer._

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d4a`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
