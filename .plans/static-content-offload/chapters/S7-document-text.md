---
name: Chapter S7 - Document description and notes to R2
overview: "Promotion and suggestion handlers store document descriptions and requirement notes as R2 blobs, keep title and slug in Postgres, and a store outage rejects promotion without creating a document."
id: S7
depends_on: [S1]
touches:
  - apps/api/app/models/document.py
  - apps/api/app/features/documents/services/promotion.py
  - apps/api/app/features/documents/services/document_cards.py
  - apps/api/app/features/documents/services/document_links.py
  - apps/api/app/features/resolution/services/documents.py
  - apps/api/app/features/suggestions/services/new_requirement_handler.py
  - apps/api/app/features/documents/dependencies.py
  - apps/api/app/features/translation/repositories/document_translation.py
  - apps/api/app/features/resolution/services/queue.py
  - apps/api/app/features/resolution/router.py
  - apps/api/app/features/translation/services/document_completion.py
  - apps/api/app/features/translation/services/translation.py
  - apps/api/scripts/resolve_enqueue_all.py
  - apps/api/alembic/versions/
  - apps/api/tests/test_static_document_text.py
  - apps/api/tests/test_static_document_metered.py
  - apps/api/tests/features/resolution/controllers/support.py
  - apps/api/tests/test_discovery_candidate_emit.py
  - apps/api/tests/test_discovery_emit_service.py
  - apps/api/tests/test_document_conflict_query.py
  - apps/api/tests/test_document_promotion_port.py
  - apps/api/tests/test_document_service.py
  - apps/api/tests/test_promote_new_document.py
  - apps/api/tests/test_promote_requirement_edge.py
  - apps/api/tests/test_suggestion_duplicates.py
  - apps/api/tests/test_suggestion_list_filters.py
  - apps/api/tests/test_suggestion_service.py
  - apps/api/tests/test_suggestion_transitions.py
  - apps/api/tests/test_vote_service.py
  - apps/api/tests/features/documents/test_document_sentence.py
  - apps/api/tests/features/documents/test_document_summary_wiring.py
  - apps/api/tests/features/translation/test_card_localized_text.py
  - apps/api/tests/test_document_jurisdiction_path.py
execution: chapter-implementer
isProject: false
---

# S7 - Document description and notes to R2

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S7, promotion stores each document's `description_i18n` and each requirement's `notes_i18n` as R2 blobs, and keeps a pointer for each. Titles and slugs stay in Postgres (D-4). The card reads the description through its pointer. If the store is unavailable, promotion is rejected and no document row is created.

This chapter is gated on D-4. The default moves the description and the notes, and keeps the title and the slug.

## Decisions (chief of staff, 2026-12-17)

- **D-4.** The description and the notes move to R2. The title and the slug stay in Postgres.
- **Q1. Write mode: dual write.** Each write keeps `description_i18n` and `notes_i18n` in the column, next to the blob and the pointer. This follows S2 (`catalogue_upsert._copy_fields`). Reason: `document_read.py` reads the columns and is not edited in S7. The downgrade stays lossless.
- **Q2. Notes blob.** `DocumentPromotion.create_requirement` writes the notes blob before the requirement row. `suggestions/services/new_requirement_handler.py` does not change, and `suggestions/dependencies.py` stays out of scope.
- **Q3. Summary and translation writers.** `write_summary` and `DocumentTranslationRepository.write_description` also dual write. Each puts the blob first, then sets the pointer and the column in one transaction (INV-3). Last writer wins, as the column already does. **Accepted risk.** Trigger: a concurrent writer to the same description is observed.
- **Q4. Migration.** Revision `20261217_static_document_text`, with `down_revision` `20261217_static_claim`. Rebase onto S5's head if S5 merges first.
- **Read path.** The card reads the description through the pointer. With no pointer, it reads the column. It also reads the column when the store is not configured or unavailable (`ObjectStoreUnavailableError`). Dual write keeps the column equal to the blob. An invalid blob still fails. The chief accepted this fallback in round 2 (decision 2, below).
- **Store seam.** `DocumentPromotion(repository, *, object_store)` and `provide_document_cards` take the app-wide `object_store` dependency. The argument is required, so no caller skips the blob without notice.

### Round 2 decisions (chief of staff)

1. **Q3 authorized.** `write_summary` and the translation description writer dual write through the callers listed below. Each store is a required argument that comes from its provider. No caller gets a default store.
   - Happy path: the blob is put first. Then the pointer and the column change in one transaction, and the caller commits. The card reads the new text.
   - Negative path: the store raises `ObjectStoreUnavailableError`. The pointer and the column stay unchanged.
2. **Read fallback accepted (expand phase).** The card falls back to the column when the store raises `ObjectStoreUnavailableError`. That error includes `ObjectStoreQuotaError`. Trigger to remove the fallback: S14, when column writes stop.
3. **Metered store on the documents routes.** `documents/dependencies.py` `router_dependencies` adds `discovery_repository`, `discovery_budget_service` and the metered `object_store`, the same entries that candidates uses. The suggestions, taxonomy and discovery routers spread these dependencies too, so the promotion path in the suggestions router is metered. The resolution machine router takes the same entries, because its queue now writes summaries. A promotion put counts as Class A. A card read counts as Class B.
4. **Per-card R2 GET, no batching.** Each card reads its description with one R2 GET. Trigger to revisit: Class B operations above the budget.

### Touches added in this decision

| File | Reason |
| --- | --- |
| `apps/api/app/features/documents/dependencies.py` | Providers pass the store into `DocumentPromotion` and `DocumentCardAssembler`. Round 2: adds the metered entries (decision 3). |
| `apps/api/app/features/translation/repositories/document_translation.py` | Q3 writer. Round 2: reads the locked description map, then writes the map and the pointer. The blob put happens in the service. |
| 12 files under `apps/api/tests/` that build `DocumentPromotion` | Each passes `object_store=`. Required argument, no default. |
| 4 files under `apps/api/tests/` that build the card assembler | Each passes `object_store=`. |
| `apps/api/app/features/resolution/services/queue.py` | Round 2. `ResolutionQueue` takes a required `object_store` and passes it to `write_summary`. |
| `apps/api/app/features/resolution/router.py` | Round 2. `provide_resolution_queue` takes the store from its provider. The machine router takes the metered entries. |
| `apps/api/app/features/translation/services/document_completion.py` | Round 2. `DocumentCompletion` takes a required store and puts the blob before the row write. |
| `apps/api/app/features/translation/services/translation.py` | Round 2. `TranslationCompletion` passes its `self._store` to `DocumentCompletion`. |
| `apps/api/tests/features/resolution/controllers/support.py` | Round 2. `make_queue` builds the queue with a store. It is the only test builder of `ResolutionQueue`. |
| `apps/api/scripts/resolve_enqueue_all.py` | Round 2. The script builds `ResolutionQueue`, so it passes the app store from `get_object_store()`. The enqueue path never writes a summary. This file is not a test, so the chief should confirm the edit. |
| `apps/api/tests/test_static_document_metered.py` | Round 2. New file. Red pair for decision 3, through the vote route that promotes. |

### Q3 callers, authorized in round 2

These four callers are now in the touches list. Before round 2, Q3 could not be wired without them:

- `apps/api/app/features/resolution/services/queue.py`. `ResolutionQueue._store_summary` calls `write_summary`, and the store must reach it.
- `apps/api/app/features/resolution/router.py`. `provide_resolution_queue` builds the queue.
- `apps/api/app/features/translation/services/document_completion.py`. `DocumentCompletion` builds the repository that writes the description.
- `apps/api/app/features/translation/services/translation.py`. `TranslationCompletion` builds `DocumentCompletion` and already holds the store.

With Q3 in this chapter, a promoted document whose summary or translation changes after promotion keeps its blob and its column equal, so the card shows the new text.

### Not edited, with reason

- `apps/api/app/features/documents/services/document_links.py`. The neighbour reader uses the column. Every writer keeps the column current, so the column is correct. A pointer read needs the store to pass through `documents/services/documents.py`, which is outside the list.
- `apps/api/app/features/translation/router.py`. Open gap, not edited. The translation machine router spreads no document dependencies, so the Q3 translation writes use the app-level store, which is unmetered. Those puts are not counted as Class A. Trigger: the chief adds this router to the touches list, or the budget shows translation Class A traffic.

## Read first

- `00-architecture.md`: Static content still in Postgres (row 7), Decided (write order, cap behaviour), Invariants INV-1, INV-3.
- `01-rollout.md`: Parallel batches, Per-chapter gate.
- `apps/api/app/features/documents/services/promotion.py` and `apps/api/app/features/resolution/services/documents.py`: both build documents, which is the duplication to remove.

## Coordination scope

**Add:**

- One migration under `apps/api/alembic/versions/` that adds the pointer columns for the description and the notes. Name it with the date and `static_document_text`. Rebase its `down_revision` onto the loop branch head before the gate.
- `apps/api/tests/test_static_document_text.py`.

**Edit:**

- `apps/api/app/models/document.py`: add the pointer columns on `document` and `document_requirement`.
- `apps/api/app/features/documents/services/promotion.py`: validate, put the blobs, then commit the document. Reject with a typed error when the store is unavailable.
- `apps/api/app/features/documents/services/document_cards.py` and `document_links.py`: read the description and the notes through the pointers, with the column as fallback.
- `apps/api/app/features/resolution/services/documents.py`: build documents through the same builder that promotion uses.
- `apps/api/app/features/suggestions/services/new_requirement_handler.py`: write the notes blob before the requirement row.

**Do not edit:**

- `apps/api/app/features/documents/services/document_read.py`. The reads it does do not change in S7.
- `apps/api/app/shared/static_content/`. S1 owns it.

## Work items

1. **Red.** Write both tests in `test_static_document_text.py`:
   - Happy: `test_promotion_stores_description_blob_and_card_reads_it`. A promotion stores the description blob. The card returns the same description.
   - Negative: `test_store_unavailable_rejects_promotion_and_creates_no_document`. The store raises `ObjectStoreUnavailableError`. Promotion answers with the typed error, and no `document` row exists afterwards.
   - Run the file and confirm both fail for the missing behaviour.
2. **Green.** Add the migration and the pointer columns. Make promotion write the blobs before the row. Make the card read through the pointer. Make the two tests pass.
3. **Refactor.** `promotion.py` and `resolution/services/documents.py` each build a document from the same fields. Extract one builder that both call. Check the branch count of `promotion.py` after the change. Re-run the tests after each step.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Promotion stores description | `test_promotion_stores_description_blob_and_card_reads_it` | `test_store_unavailable_rejects_promotion_and_creates_no_document` |
| Requirement notes | `test_requirement_notes_round_trip_through_pointer` (add with the green change) | `test_suggestion_notes_write_is_skipped_when_store_unavailable` (add with the green change) |
| Summary write (Q3) | `test_write_summary_puts_blob_and_card_reads_it` | `test_write_summary_with_store_unavailable_changes_neither_pointer_nor_column` |
| Description write (Q3) | `test_write_description_puts_blob_and_card_reads_it` | `test_write_description_with_store_unavailable_changes_neither_pointer_nor_column` |
| Metered promotion (decision 3) | `test_promotion_put_through_the_vote_route_is_counted_in_the_budget` | `test_promotion_without_a_store_creates_no_document_and_counts_nothing` |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- No document or requirement row holds a pointer without its blob.
- Titles and slugs are unchanged by this chapter.
- `./ci.sh` passes, including the single-head migration check.

## Out of scope

- The backfill of existing descriptions and notes. S9 owns it.
- Dropping `description_i18n` and `notes_i18n`. S14 owns it.
- Excerpt bundles for candidates. S6 owns them.

## Verification

```bash
# Run from the repository root. DB-backed tests need Postgres: docker compose up -d --wait db
cd apps/api && PYTHONPATH=. uv run pytest tests/test_static_document_text.py tests/ -k "promotion or document" -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports the new tests passed, and the existing document tests pass. `./ci.sh` exits 0.

## Refactor report

- **`DocumentPromotion` in `promotion.py`.** Smell: `create_document` and `create_requirement` repeat one blob put (canonical JSON under a kind and the row id). Refactoring: extract `_put_text_map`. Commit `418e01aa`. The narrow suite stays green. Branch arms in `promotion.py`: 2 before, 3 after. The new arm is the notes guard `if notes_i18n is not None`.
- **`DocumentCardAssembler` in `document_cards.py`.** The new `_descriptions_of` method has one `if` and one `except`, with one level of nesting. Module size: 98 lines before, 125 after. Observed: the module is over the size guide. Split candidate, not done in this chapter.
- **Parameter count.** `DocumentCardAssembler.__init__` takes six arguments, five before and one keyword-only store now. Rule of three parameters: use a DTO. Not applied, because the constructor is called by four test files and by a test that asserts the `is_fragment` error. Trigger: the next dependency added to this constructor.
- **`models/document.py`.** Size: 164 lines before, 203 after. Observed, pre-existing over the size guide.
- **Duplication across features.** `_stored_pointer` in `models/document.py` repeats `_pointer` in `discovery/services/catalogue_upsert.py` (S2). The shared home is `app/shared/static_content`, which S1 owns and is outside the touches list. Observed.
- **Shared builder (original work item 3).** Not done. `resolution/services/documents.py` `_document_row` sets no description or notes. Its summary is written later by `write_summary`, which needs the Q3 callers. A shared builder would create pointer-less documents. Revisit with Q3.

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s7`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
