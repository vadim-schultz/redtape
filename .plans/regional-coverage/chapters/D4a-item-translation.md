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
  The category source is the Lebenslage paths of the record. From D1 on, `catalogue_service.pvog_paths` holds every
  path of each crawled row. L2 crawls all scopes after R2, so this chapter reads no path from a stored record. The
  category contract maps leaf codes to categories (`pvog_leaf_mappings`).
- After D1, no step posts a mention for a required entry. So a new service has no category evidence except its paths,
  and no step queues a translation for its page or its entries.

### Contracts

**Pointer only.** Read each description and source record through its pointer. No column fallback exists.

- To add a locale to a description map, read the blob first, then write with `store_description_texts`. If the store is
  unavailable, answer the typed 503 and change nothing. Never merge into an empty map after a failed read, because the
  German text would be lost.
- `test_static_writer_guard.py` flags an assignment to any attribute named `text` or `condition`. Build new page models
  instead. `test_static_contract.py` of S14 stays green.

**Machine route** `POST /api/v1/discovery/machine/items/refresh`: `cursor`, `limit` (1 to 50). For each item:
categories and translation tasks. It returns both counts and `next_cursor`. It is idempotent and uses no lease. D4b adds
the search texts and their count.

**Page fields.** `ItemEvidence.translation` (`text`, `condition`, `service_title`) or null. `ItemService.title_translated`
or null. `ItemEvidence.text` stays German. `ItemLine.title` is in the request locale: the linked item's name, or the
translated entry text. It falls back to German.

## Coordination scope

**Add:**

- `apps/api/app/shared/taxonomy/pvog_path.py`
- In `apps/api/app/features/items/`: the refresh service with one unit for each step
- API tests under `apps/api/tests/`

**Edit:**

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

### 1. Refresh route and life-situation browsing

- **Red, happy:** `test_a_category_filter_lists_the_registry_items_of_that_life_situation`. Store a service with two
  paths through the catalogue upsert, with no mention and no candidate. Refresh. Both category filters list the item.
- **Red, negative:** `test_a_category_filter_leaves_out_other_items_and_unmapped_leaves`;
  `test_a_service_without_stored_paths_adds_no_category`.
- **Red, regression:** `test_a_second_refresh_writes_nothing`.
- **Green:** the route. Move `mapped_leaf_for_path` to `app/shared/taxonomy/pvog_path.py`, and the script imports it.
  Map **every** path in `pvog_paths` of every service of the item with it, which also checks the parent. Keep the
  highest confidence of each category. Replace the `document_category` rows with `source="registry"`. An item with no
  service key takes the categories of the services whose entries link to it, joined by `text_sha256`.
- **Refactor:** the route runs a tuple of refresh steps behind one protocol. Step 3 and D4b add one step each. Reading
  paths and mapping them are two units.

### 2. Translate names and descriptions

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
  writer locks the document row, as `write_description` does, so two locales cannot overwrite each other's map. It
  sets `title_i18n[locale]` and a non-empty description. `language_of` decides on the title alone for a registry
  item with no German description. The enqueuer skips a subject with a failed task at the same hash. Keep the current
  priority, because another value leaves the tail lane (`lanes.py`). Claim and enqueue now need the object store.
- **Refactor:** two maps by origin (unit, writer). No `if` on the origin in a method.

### 3. Queue and store the page texts

- **Red, happy:** `test_refresh_queues_names_and_page_texts_for_each_target_locale`. The service has entries and no
  mention. Assert tasks for the name, the entry text, the condition, the evidence sentence and the service title.
- **Red, negative:** `test_refresh_skips_stored_and_failed_page_texts`.
- **Green:** a pure `page_texts(page)` returns the German strings of an item page, with all `used_for` lines. The refresh step queues them with
  `enqueue_evidence`, and the name with `DocumentEnqueuer`. The failed-task rule applies to evidence too. A
  translation over 4,000 characters fails once and stays German.
- **Refactor:** enqueue and page read use the same `page_texts`, so their hashes cannot differ.

### 4. Show the translation beside the German

- **Red, happy:** `test_an_item_page_in_english_holds_translation_and_german_evidence`; web
  `shows the translation beside the German source`.
- **Red, negative:** `test_an_item_page_without_stored_translations_stays_german`; web
  `shows only German for a line without a translation`.
- **Green:** the item page port and the used-for route take the locale. `items` reads translations through a provider over
  `evidence_translations_for`. Add the page fields, regenerate the contract files, and extend the three components.
  German text keeps `lang="de"`.
- **Refactor:** one function applies translations to a built page. The page builder does not know locales.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Paths | `test_a_category_filter_lists_the_registry_items_of_that_life_situation` | `test_a_service_without_stored_paths_adds_no_category` |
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

The audit ran after the green step of each item, over the containing unit. Each row lists the smells, the refactoring
applied, and the result. Branch arms count the `if`, `elif`, `else` and guard `raise` of one decision in the unit.

| Unit | Smells found | Refactoring applied |
| --- | --- | --- |
| `CategoryRepository`, `items/repositories/categories.py` | Path reads and link writes in one class. One method reads, compares, deletes and inserts. | Path reads moved to `CategoryPathRepository`. `replace_registry_links` locks the item row, then calls `_registry_links`, `_delete_registry_links` and `_insert_links`. Unknown codes raise in `_category_ids`. Two arms in total. |
| `DocumentCompletion`, `translation/services/document_completion.py` (103 lines) | Origin decision as a dispatch. One map write repeated in three writers. | Writers held in a map by origin, with the summary writer as default. `_write_description_of` holds the map write. The class stays at 103 lines. Trigger for a split: a third origin writer. |
| `DocumentSourceRepository`, `translation/repositories/document_source.py` | Unit choice by origin. | `_UNIT_BY_ORIGIN` map, with `_summary_unit` as default. No `if` on origin. |
| `document_language.py` | One new `if` for registry items with no German description. | `_card_shows_description` extracted. |
| `page_texts.py`, `page_translation.py`, `ItemPageService` | Linked and plain line names mixed in one method. Translation mapping written in two reads. | `line_texts` holds the one `if`, for a plain line. `lines_texts` maps the lines. `translated_page` and `translated_lines` hold the translation mapping. `_evidence` and `_service` set one field each. |
| `RefreshService`, `CategoryStep`, `NameStep`, `PageTextStep` | None. Each `run` is one sum or one enqueue. | `no change needed`. `RefreshSteps.in_order()` lists the steps for the route. |
| `EvidenceLine.tsx`, `ItemServiceList.tsx` | One ternary each for the translation. | `no change needed`. |
| `items/dependencies.py` (202 lines) | File over 100 lines. It pre-dates D4a. D4a grows it from 134 to 202 lines and from 13 to 20 providers, all for one concern: feature wiring. | Not split. Trigger for a split: a second provider group, or a chief request. Its row in `inventory.md` is stale by design, since each new module has its own row. |

Smells found: nine. Refactorings applied: eight. Not applied: the file size of `items/dependencies.py`, with the trigger
named in its row.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d4a`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
