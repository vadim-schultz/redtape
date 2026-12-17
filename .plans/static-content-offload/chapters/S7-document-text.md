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
  - apps/api/alembic/versions/
  - apps/api/tests/test_static_document_text.py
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
- **Read path.** The card reads the description through the pointer. With no pointer, it reads the column. It also reads the column when the store is not configured or unavailable (`ObjectStoreUnavailableError`). Dual write keeps the column equal to the blob. An invalid blob still fails. This fallback goes beyond the chief's decisions, and the chief should confirm it.
- **Store seam.** `DocumentPromotion(repository, *, object_store)` and `provide_document_cards` take the app-wide `object_store` dependency. The argument is required, so no caller skips the blob without notice.

### Touches added in this decision

| File | Reason |
| --- | --- |
| `apps/api/app/features/documents/dependencies.py` | Providers pass the store into `DocumentPromotion` and `DocumentCardAssembler`. |
| `apps/api/app/features/translation/repositories/document_translation.py` | Q3 writer `write_description` dual writes. Blocked, see below. |
| 12 files under `apps/api/tests/` that build `DocumentPromotion` | Each passes `object_store=`. Required argument, no default. |
| 4 files under `apps/api/tests/` that build the card assembler | Each passes `object_store=`. |

### Blocked: Q3 callers outside the touches list

Q3 cannot be wired inside the list. These four files need authorization first:

- `apps/api/app/features/resolution/services/queue.py`. `ResolutionQueue._store_summary` calls `write_summary`, and the store must reach it.
- `apps/api/app/features/resolution/router.py`. `provide_resolution_queue` builds the queue.
- `apps/api/app/features/translation/services/document_completion.py`. `DocumentCompletion` builds the repository that writes the description.
- `apps/api/app/features/translation/services/translation.py`. `TranslationCompletion` builds `DocumentCompletion` and already holds the store.

Until Q3 lands, a promoted document whose summary or translation changes after promotion shows stale text on its card. Do not integrate this chapter before the blocked files are authorized.

### Not edited, with reason

- `apps/api/app/features/documents/services/document_links.py`. The neighbour reader uses the column. Every writer keeps the column current, so the column is correct. A pointer read needs the store to pass through `documents/services/documents.py`, which is outside the list.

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
