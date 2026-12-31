---
name: Chapter S16 - Translated description to R2
overview: "The translated card description is read from its R2 blob, and its Postgres copy is dropped. The title stays inline, because list reads and the backlog query need it without a per-card R2 read."
id: S16
depends_on: [S14]
touches:
  - apps/api/alembic/versions/
  - apps/api/app/models/translation.py
  - apps/api/app/features/translation/
  - apps/api/app/features/candidates/
  - apps/api/app/features/documents/
  - apps/api/app/schema/candidate/
  - apps/api/app/schema/document/
  - apps/api/scripts/verify_translation_description.py
  - apps/api/tests/
  - docs/operations/static-content-runbook.md
execution: chapter-implementer
isProject: false
---

# S16 - Translated description to R2

**Depends on:** S14 · **Architecture:** `00-architecture.md` · **Decisions:** D-37, D-46, D-47

## Goal

After S16, `candidate_translation.description` is no longer a Postgres column. Every reader of the translated description reads it from the translation blob that `storage_key` points to. `candidate_translation.title` stays in Postgres: it is at most 300 characters, the list reads need it on every card, and the backlog query filters on it (`title IS NULL`).

## Decisions applied

- **D-37 (owner, 2026-12-30).** Move the description to blobs where possible. Keep the title inline. The reason for the split is that a list page must not cost one R2 read per card for the title.
- **D-46 (chief of staff default).** Each reader of the description reads the blob through the existing read path (`translation/services/read.py`). A list page costs at most one blob read per card, as D-15 allows. Record the count per page in the report. If a list response exceeds the bounded read budget in the S6b test, stop and report it. That is an owner decision.
- **D-47 (chief of staff default).** Verify before the drop. Live, read-only, with the probe env (the chief of staff runs it, not the implementer): for every `candidate_translation` row, the blob description equals the inline description. A NULL inline description needs a blob with a NULL or empty description. Count mismatches and missing blobs. The drop revision goes out only when both counts are zero.

## Read first

- `apps/api/app/models/translation.py`: the `CandidateTranslation` model. `title` and `description` are columns on the row. `storage_key`, `content_sha256` and `size_bytes` are the pointer.
- `apps/api/app/features/translation/repositories/translation.py`: the write at about line 28 (`row.title, row.description = ...`) and the backlog query at about line 72 (`row.title.is_(None)`).
- `apps/api/app/features/translation/services/read.py`: the blob read, which already builds `title` and `description` from the payload.
- The readers named by `grep -rn CandidateTranslation apps/api/app`: candidates (card builder, translation summary, repository, controller), documents (repository, card standing), and schema modules.

## Coordination scope

**Add:**

- One contract revision under `apps/api/alembic/versions/` that drops `candidate_translation.description`. Its downgrade re-creates the column empty. Chain it onto the current single head. Confirm the head first with a grep of `down_revision`.
- `apps/api/scripts/verify_translation_description.py`: a read-only verifier for D-47. It reads each row and its blob and prints counts only. It never prints a connection string or a blob body.
- Tests under `apps/api/tests/`.

**Edit:**

- The model, the writers and the readers that name the description. Keep the title and the pointer columns.
- `docs/operations/static-content-runbook.md`: the contract step for this revision, and the downgrade note (the column comes back empty, and the bytes stay in R2).

**Do not edit:**

- `title`, `storage_key`, `content_sha256`, `size_bytes`.
- Any other chapter, the release branch, or the run ledger.

## Work items

1. **Red.** For each slice, write a happy-path test and a negative-path test first, and run them to see both fail for the right reason.
   - Writer. Happy: a translation write stores the blob with the title and description, and the row keeps the title and the pointer. Negative: a write with a description that fails validation stores nothing and changes no row.
   - Reader. Happy: a list response gives each card its title, and its description from the blob. Negative: a missing blob with a set pointer answers 503 (D-43), with no empty string in place of the description.
   - Backlog. Happy: the `title IS NULL` query still finds untitled rows. Negative: a row with a title is not returned.
   - Contract. Happy: after the upgrade, `candidate_translation` has no `description` column, and `title` and the pointer columns are present. Negative: a reader that names `candidate_translation.description` fails the static contract walk (the walk from S14).
   - Verifier. Happy: a row whose blob matches prints no mismatch. Negative: a mismatch and a missing blob are each counted, and the script exits non-zero.
2. **Green.** Change the writers, readers and model. Add the contract revision. Make each test pass with the smallest change.
3. **Refactor.** Audit the containing entity of each changed unit (~/.claude/rules/refactor-step.md). Count every arm in each decision. Extract helpers where the total for one decision is more than 2.

## Live steps (chief of staff, after the gate)

1. Run `verify_translation_description.py` read-only against production with the probe env. Both counts must be zero (D-47). Record both counts in `run-ledger.md`.
2. If the counts are zero, release the contract revision through the release flow (a pull request into main, then the deploy). Confirm after the deploy that the head is the new revision and that the column is absent (read-only).
3. Record the page-level blob read count from the S16 list tests in the ledger (D-46).

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Writer | The blob holds the title and the description. | A failed validation stores nothing. |
| Reader | Each card gets its description from the blob. | A missing blob gives 503, not an empty string. |
| Backlog | The untitled rows are found. | A titled row is not found. |
| Contract | The column is absent after the upgrade. | A reader that names the column fails the walk. |
| Verifier | A matching blob gives zero mismatches. | A mismatch or a missing blob exits non-zero. |

## Review gate

- No reader and no writer names `candidate_translation.description`.
- `./ci.sh` passes, including the single-head check and the round trip.
- The verifier is tested, and it never prints a secret.
- The runbook says that the downgrade re-creates the column empty and that the bytes stay in R2.

## Out of scope

- The title. It stays inline (D-37).
- The `candidate_embedding` table and the vector store (D-2).
- The release and the live verify. The chief of staff runs them.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. REQUIRE_DB=0 .venv/bin/python -m pytest tests/test_translation_description_contract.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow run passes. `./ci.sh` exits 0.

## Refactor report

_Filled in by the implementer: the readers changed, and the branch count of each before and after._

## Git workflow

- Chapter branch `feat/static-content-s16`, from the loop branch `feat/static-content-offload`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. Do not push, and do not open a pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
