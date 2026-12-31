---
name: Chapter D4b - Item search
overview: "Registry items are found by search in all site locales, and one workflow keeps entries, items, translations and vectors current."
id: D4b
depends_on: [D4a]
touches: ["apps/api/", "apps/web/src/test/contract/", "apps/discovery-ingest/", ".github/workflows/", "docs/", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# D4b - Item search

**Depends on:** D4a · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

With `DOCUMENTS_SOURCE=registry`, a search for "birth" or "Umzug" in any site language returns a definitive list of
registry items with clear names, never text snippets. A workflow processes new services. With `resolved`, search behaves
as before.

## Read first

- [00-architecture.md](../00-architecture.md): Invariant I4, Data model, Machine routes, Cutover. If this chapter and
  the architecture disagree, the architecture wins.
- [D4a](D4a-item-translation.md): the refresh route and its steps. [D1](D1-registry-entries.md): the `items` CLI group
  and client. [D2](D2-linking-worker.md): "I4 in code". [D3a](D3a-page-api.md): `documents_source`, `items describe`.
  Use the names that the merged code has.
- [Static content offload](../../static-content-offload/00-architecture.md): INV-1, INV-3, INV-5, D-9, and
  [S5](../../static-content-offload/chapters/S5-search-text.md).
- `apps/api/app/features/search/`, `apps/api/scripts/static_content_sources.py`.

### Facts from the code (checked 2026-12-29, before S14 and D1)

- Search text and vectors are keyed by candidate. A registry item has no candidate, so hybrid search finds none.
- The bytes of a search text are in R2 (S5), and S14 drops the `candidate_search_text.text` column. Keyword search reads
  only the two `tsvector` columns. The embed path reads the blob.
- The orphan sweep covers the prefix `search/`. It deletes a blob that no source in `static_content_sources.py` names.

### Contracts

**Embedding model.** Item vectors and queries use `EMBEDDING_MODEL` (default `@cf/qwen/qwen3-embedding-0.6b`).
`bge-m3` is for linking retrieval only.

**New storage** (one Alembic revision):

- `document_search_text`: `document_id`, `locale`, `tsv_native`, `tsv_simple`, `content_hash`, `text_storage_key`,
  `text_content_sha256`, `text_size_bytes`; primary key `(document_id, locale)`. The pointer columns are not null. No
  column holds the text. It goes to R2 with the kind `search` and the entity `{document_id}/{locale}`.
- `document_embedding`: `document_id`, `model`, `locale`, `dim`, `text_hash`, `embedding` (1024); primary key
  `(document_id, model, locale)`.

**Machine routes**, under `/api/v1/discovery/machine/items`. All are idempotent. No route uses a lease. A store outage
answers the typed 503 and writes nothing.

| Route | Request and response |
| --- | --- |
| `POST /refresh` | as in D4a, plus a count of written search texts |
| `GET /embeddings/due?limit=&cursor=` | `items[]` of `document_id`, `locale`, `text` (from the blob), `text_hash` with no current vector |
| `PUT /embeddings` | `model` and `vectors[]`; each answers `stored`, `stale` or `rejected` (other model or width) |

## Coordination scope

**Add:**

- `.github/workflows/discovery-items.yml`, `apps/discovery-ingest/tests/test_items_workflow.py`
- One Alembic revision
- In `apps/api/app/features/search/`: the item search text writer, the item retrievals and their repositories
- `apps/discovery-ingest/discovery_ingest/items/embed.py` and its tests
- API tests under `apps/api/tests/`

**Edit:**

- `apps/api/app/models/search.py`, `features/search/`, `features/items/`, `app/schema/items/`
- `apps/api/scripts/static_content_sources.py`, `export_machine_contract.py`, the generated contract files (also
  `apps/web/src/test/contract/`, which holds the machine schemas)
- `apps/discovery-ingest/`: `client/items_api.py`, `cli/items/`, the CLI and API contract tests
- `docs/document-journey/README.md`, `docs/operations/scheduled-jobs.md`
- `.plans/features-layering/inventory.md`: one row for each new module under `app/features`

**Do not edit:**

- `discovery-drain.yml`, `discovery-embed.yml`, `discovery-translate.yml`. They keep draining their queues.
- The linking code and gate report model of D2, and the description step of D3a. L3 and X1 files.

## Work items

Work in order. For each step, write the tests, see them fail, make them pass, then refactor the whole containing
function or class.

### 1. Search the items

- **Red, happy:** `test_a_search_for_birth_or_umzug_in_any_language_returns_named_items_only`. Seed
  "Geburtsurkunde", the task "Geburt melden" and the task "Wohnsitz anmelden", with English names. A service title of
  the last one holds "Umzug", and its translation holds "moving". Cases: `(de, Geburt)`, `(en, birth)`,
  `(de, birth)`, `(de, Umzug)`, `(en, Umzug)`, `(en, moving)`. Assert the exact ids of each case, and that each title
  is the item name in the request locale. Also `test_sweep_keeps_the_search_text_of_an_item`.
- **Red, negative:** `test_a_search_never_returns_an_entry_text_or_a_resolved_document` (an entry, a candidate title
  and a resolved document all hold "Geburt"; none is returned; a nonsense query gives total 0);
  `test_a_failed_put_leaves_the_item_search_row_unchanged`; `test_an_unchanged_search_text_makes_no_put`.
- **Red, regression:** `test_resolved_source_search_is_unchanged`.
- **Green:**
  - A refresh step builds the search texts: name, description (read through the pointer) and distinct service titles,
    cut with `truncate`. German always. Another locale when the item has a name in it, with the stored translated
    titles. Put the blob, then write the row, only when the hash changes.
  - Add the `PointerSource` of `document_search_text` with the prefix `search/`. Without it the sweep deletes the blobs.
  - The keyword leg reads the rows of **all** locales, with `simple` and with the configuration of the row's locale.
    A name that contains the query in any locale gets the title bonus, so "Geburt" finds "Geburtsurkunde".
  - `provide_document_search` selects the planner by `documents_source`. The registry planner searches items also
    when `search_hybrid_enabled` is off.
- **Refactor:** share the pointer column helper with the candidate search text. Each retrieval builds its own hit
  statement, and `search_hits` runs it. No `if` on the source in a method.

### 2. Hybrid search, `items refresh` and `items embed`

- **Red, happy:** `test_hybrid_search_finds_a_registry_item_by_meaning` (fake query embedder, no word match);
  `test_embed_posts_a_vector_for_each_due_item`; `test_refresh_command_follows_the_cursor`.
- **Red, negative:** `test_hybrid_search_ignores_a_vector_of_another_model`;
  `test_put_embeddings_rejects_a_wrong_model_and_a_stale_hash`;
  `test_embed_without_credentials_stops_before_a_request`.
- **Green:** the two embedding routes; the item vector leg over all locales with the current `min_similarity`; the
  commands `items refresh` and `items embed`. Reuse `CloudflareEmbeddingClient` with `EMBEDDING_MODEL`. Documents are
  embedded without the query instruction.
- **Refactor:** fetch, embed and post are three units.

### 3. Workflow

- **Red, happy:** `test_the_items_workflow_runs_every_step_in_order`; `test_the_link_step_receives_the_linker_variables`;
  `test_the_link_step_writes_a_skipped_link_to_the_summary`; `test_the_dispatch_inputs_reach_the_translate_drain`.
- **Red, negative:** `test_the_schedule_is_off_when_the_items_variable_is_unset`;
  `test_an_unset_linker_variable_is_removed_before_the_link_command`; `test_the_items_workflow_passes_no_gate_report`.
- **Green:** `discovery-items.yml`:
  - `schedule` `10 8 * * *` and `workflow_dispatch`. A scheduled job runs only when
    `vars.DISCOVERY_ITEMS_SCHEDULE == 'enabled'`.
  - `workflow_dispatch` inputs, both optional strings: `max_batches` (default `60`) and `time_budget_seconds`
    (default `600`). A scheduled run uses the same defaults. The translate drain takes them as `--max-batches` and
    `--time-budget-seconds`. The `items` commands take neither.
  - Concurrency group `discovery-pipeline`, `cancel-in-progress: false`, permission `contents: read`. A job
    `timeout-minutes` must not end a step before its time budget.
  - Job `build`: `items name`, `items link`, `items describe`, `items refresh`. A failed step does not stop the next
    one, and the job still fails. The entries arrive with the weekly crawl, so no drain runs first.
  - Job `translate`: environment `discovery-translate`; `translate drain` with the engine variables and other flags of
    `discovery-translate.yml`.
  - Job `index`: `items refresh` (search texts of the new translations), then `items embed`.
  - The last two jobs run after a failed `build`, and not after a skipped one. Steps that call Workers AI get the two
    Cloudflare secrets, as in `discovery-embed.yml`.
  - Linker approval (I4, N-25): the link step always runs `items link`. The command skips when the API approves no
    version, and the step writes that line to the job summary. A version that differs from the approved one fails the
    step.
  - Linker settings: the link step sets `LINK_FINDER_MODEL`, `LINK_CONFIRM_MODEL`, `LINK_EMBEDDING_MODEL` and
    `LINK_CONCURRENCY` from the repository variables of the same names. An unset variable arrives as an empty string,
    so the step runs `unset` for each empty one before the command. The code default then applies.
- **Refactor:** check the three jobs for repeated setup. Keep them flat, as the other workflows do.

### 4. Documents

- **Red:** none; prose only.
- **Green:** in the journey README add translation and categories (D4a), search and the workflow to the diagrams and
  both worked examples. In `scheduled-jobs.md` add the workflow, `DISCOVERY_ITEMS_SCHEDULE`, the four `LINK_*`
  variables and the two inputs.
- **Refactor:** none.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Search | `test_a_search_for_birth_or_umzug_in_any_language_returns_named_items_only` | `test_a_search_never_returns_an_entry_text_or_a_resolved_document` |
| Search blobs | `test_sweep_keeps_the_search_text_of_an_item` | `test_a_failed_put_leaves_the_item_search_row_unchanged` |
| Hybrid | `test_hybrid_search_finds_a_registry_item_by_meaning` | `test_hybrid_search_ignores_a_vector_of_another_model` |
| Workflow | `test_the_items_workflow_runs_every_step_in_order` | `test_the_schedule_is_off_when_the_items_variable_is_unset` |
| Linker approval | `test_the_link_step_writes_a_skipped_link_to_the_summary` | `test_the_items_workflow_passes_no_gate_report` |
| Linker settings | `test_the_link_step_receives_the_linker_variables` | `test_an_unset_linker_variable_is_removed_before_the_link_command` |

## Review gate

- [ ] With `DOCUMENTS_SOURCE` unset, the existing search tests pass with no changed assertion.
- [ ] No search result or title comes from an entry text.
- [ ] No column holds the item search text, and the sweep names its pointer column.
- [ ] No new code uses `bge-m3`. No workflow reads a gate report. The diff holds no new PVOG quotation.
- [ ] `alembic heads` shows one head. No lock file changed.
- [ ] The refactor report is filled in.

## Out of scope

- Setting the repository variables, the first production run and the cutover (L3).
- Removing candidate search and vectors (X1).
- Filtering by state. Search in languages that the site does not have.

## Verification

```bash
# Run from the repository root. Follow the registry rule in CLAUDE.md first.
(cd apps/api && [ -x .venv/bin/pytest ] || { uv venv && uv pip install -e ".[dev]"; })
(cd apps/discovery-ingest && [ -x .venv/bin/pytest ] || { uv venv && uv pip install -e ".[dev]"; })
(cd apps/web && { [ -x node_modules/.bin/vitest ] || ../../scripts/npm.sh install --no-audit --no-fund; })
(cd apps/discovery-ingest && .venv/bin/pytest tests/test_items_workflow.py tests/test_api_contract.py)
(cd apps/api && PYTHONPATH=. REQUIRE_DB=0 .venv/bin/pytest tests/test_static_writer_guard.py tests/test_static_contract.py -q)
(cd apps/web && npm test -- src/test/contract && npm run typecheck)
git status --short
# Run the gate alone: it drops and recreates redtape_pytest and redtape_migrations.
./ci.sh
```

Expected: every command exits 0. `git status --short` shows no lock file. `./ci.sh` runs the API database tests and
ends with "All CI checks passed!".

## Refactor report

Each entry names the containing unit, the smell it had, and the refactoring that was applied, or `no change needed`.
Line counts are from the branch head of the Green step.

**Work item 1 (search).**

- `search/repositories/item_search.py`, class `ItemSearchRepository` (102 lines, 2 branch lines). Smell: the search-text
  column values repeat the candidate values. Applied: `text_columns.py` (`tsvector`, `TextRowValues`,
  `text_row_values`). The two upserts stay concrete, because a union of two ORM models broke the mypy typing of
  `pg_insert` and `where`. Kept at 102 lines, with an inventory keep row.
- Locale title match in `item_keyword.py` and `documents/repository.py`. Applied: `app/shared/i18n_match.py`
  (`title_in_any_locale`). Not applied: a third copy in `discovery/repositories/candidate_filter.py`. That file is
  outside this chapter.

**Work item 2 (hybrid search, `items refresh`, `items embed`).**

- `search/repositories/retrieval.py` (module, 145 lines). Smell: the item retrieval classes sat beside the document
  retrieval. Applied: the item classes moved to `item_retrieval.py` (69 lines). Left: the candidate retrieval, which
  predates this chapter.
- `search/repositories/vector.py`, `_best_rows`, duplicated by `item_vector.py`. Applied: renamed to `best_rows` and
  reused.
- `search/repositories/item_embeddings.py`, method `due_texts` (one method for the currency predicate, the item id
  subquery and the row mapping). Applied: `_has_current`, `_due_item_ids` and `_due_text`.
- `items/controller.py` (121 lines, one class). Smell: a second controller at the feature root breaks I1. Applied: the
  embedding routes moved into `ItemsMachineController`. Kept at 121 lines, with an inventory keep row.
- `search/services/item_embeddings.py` (80 lines). `_store` and `_rejection` have two arms each. No change needed.
- `search/services/item_search.py` (66 lines, one concern). No change needed.
- Green 2 correction, recorded here as well: two due-list assertions were over-specified. The identity card has an
  English name, so its `en` text is due too. The assertions now check both locales.

**Work item 3 (workflow).**

- `.github/workflows/discovery-items.yml`, three jobs. Each job repeats the setup steps (checkout, Python 3.12,
  install, health wait). No change needed: the other discovery workflows keep the same flat job shape, and a composite
  action would add a shared file outside this chapter.

**Work item 4 (documents).** No refactor, as the chapter says.

**After the data-design review.**

- `search/repositories/item_vector.py` (42 lines, one query). No change needed.
- `discovery_ingest/items/embed.py`, class `ItemEmbedder` (109 lines, one branch line, five methods). Kept at 109
  lines: one class with one concern (embed the due texts and post the vectors). Trigger for a split: a second
  embedding source.
- `documents/repository.py`, method `search_hits` (now calls `search.prepare` first). No change needed.
- Deferred, with reasons. Each is a file over 100 lines that D4b grew or touched. A split would change the imports of
  other modules, so each one is a separate change for the chief to schedule.
  - `discovery_ingest/items/models.py`: 281 lines and 25 models (221 lines before D4b). Trigger: the next model added to it.
  - `apps/api/app/models/search.py`: 182 lines, one enum and five ORM models (129 lines before D4b). Trigger: the next model change.
  - `apps/api/app/features/items/dependencies.py`: 231 lines and no branch lines (204 before D4b). Trigger: the next
    provider added to it.
  - `apps/api/app/features/documents/repository.py`: 836 lines and 34 branch lines in the file. Pre-existing. D4b
    changed one method only. The class-wide audit is out of this chapter.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d4b`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
