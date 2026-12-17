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
  - apps/api/alembic/versions/
  - apps/api/tests/test_static_document_text.py
execution: chapter-implementer
isProject: false
---

# S7 - Document description and notes to R2

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S7, promotion stores each document's `description_i18n` and each requirement's `notes_i18n` as R2 blobs, and keeps a pointer for each. Titles and slugs stay in Postgres (D-4). The card reads the description through its pointer. If the store is unavailable, promotion is rejected and no document row is created.

This chapter is gated on D-4. The default moves the description and the notes, and keeps the title and the slug.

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

_Filled in by the implementer: the document builder that both paths now call, and the branch count of `promotion.py` before and after._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s7`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
