---
name: Chapter S9 - Backfill and verify scripts
overview: "One resumable backfill script per moved column writes blobs and pointers for existing rows, and one verify command proves that every pointer resolves before cutover."
id: S9
depends_on: [S2, S3, S4, S5, S6, S7]
touches:
  - apps/api/scripts/backfill_common.py
  - apps/api/scripts/backfill_search.py
  - apps/api/scripts/backfill_search_locale.py
  - apps/api/scripts/backfill_static_catalogue.py
  - apps/api/scripts/backfill_static_claims.py
  - apps/api/scripts/backfill_static_resolution.py
  - apps/api/scripts/backfill_static_search.py
  - apps/api/scripts/backfill_static_excerpts.py
  - apps/api/scripts/backfill_static_documents.py
  - apps/api/scripts/verify_static_content.py
  - apps/api/tests/test_backfill_static_content.py
execution: chapter-implementer
isProject: false
---

# S9 - Backfill and verify scripts

**Depends on:** S2, S3, S4, S5, S6, S7 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S9, each moved column has a backfill script. A dry run counts the rows. A real run writes each blob and its pointer, and it resumes after a given id with `--after`. A re-run changes nothing. A run stops cleanly at the soft limit or at an R2 cap. The verify command counts pointers, and it fails when a pointer has no blob.

The scripts run in the production step S12, after R1 deploys (P-1). S9 proves them against test databases only.

## Read first

- `00-architecture.md`: Decided (expand, backfill, verify, contract), Invariants INV-1, INV-4.
- `01-rollout.md`: Live gates, S12, which runs these scripts.
- `apps/api/scripts/backfill_common.py`: the existing shared helpers.
- `apps/api/tests/test_backfill_search.py` and `test_backfill_translations.py`: the existing backfill tests, for the pattern.

## Coordination scope

**Add:**

- `apps/api/scripts/backfill_static_catalogue.py`, `backfill_static_claims.py`, `backfill_static_resolution.py`, `backfill_static_search.py`, `backfill_static_excerpts.py` and `backfill_static_documents.py`. One per moved column.
- `apps/api/scripts/verify_static_content.py`.
- `apps/api/tests/test_backfill_static_content.py`.

**Edit:**

- `apps/api/scripts/backfill_common.py`: the shared batch walker.
- `apps/api/scripts/backfill_search.py` and `backfill_search_locale.py`: these already exist. Point them at the store, so they write blobs as well.

**Do not edit:**

- Any route file. S2 to S7 own the routes.
- `apps/api/alembic/`. S14 owns the contract revisions, and this chapter adds none.

## Work items

1. **Red.** Write the tests in `test_backfill_static_content.py`:
   - Happy: `test_backfill_dry_run_counts_rows_and_writes_nothing`. A dry run reports the row count, and the fake store and the database hold no change.
   - Happy: `test_backfill_writes_blob_and_pointer_and_resumes_after`. A real run writes one blob and one pointer per row. A run with `--after` starts after the given id.
   - Negative: `test_backfill_rerun_changes_nothing`. A second run writes no blob and updates no pointer.
   - Negative: `test_backfill_stops_cleanly_at_soft_limit_or_r2_cap`. At the soft limit or an R2 cap, the run stops, reports the last id, and leaves no half-written row.
   - Verify, happy: `test_verify_passes_when_every_pointer_resolves`.
   - Verify, negative: `test_verify_fails_on_pointer_without_blob`.
   - Run the file and confirm all tests fail for the missing behaviour.
2. **Green.** Add the scripts. Each script calls the shared walker, and the walker handles the dry run, the batch, `--after` and the stop conditions. Make the tests pass.
3. **Refactor.** Six scripts now repeat one walk. Move the walk into `backfill_common.py` as one walker, and give each script only its row query and its writer. Count the branches of the walker: the dry-run, the stop condition and the cap check are three arms, so extract one helper per arm. Re-run the tests after each step.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Dry run and real run | `test_backfill_dry_run_counts_rows_and_writes_nothing`, `test_backfill_writes_blob_and_pointer_and_resumes_after` | `test_backfill_rerun_changes_nothing` |
| Stop conditions | Not applicable | `test_backfill_stops_cleanly_at_soft_limit_or_r2_cap` |
| Verify | `test_verify_passes_when_every_pointer_resolves` | `test_verify_fails_on_pointer_without_blob` |

## Review gate

- Every loop has a happy and a negative test, and each fails before the green change.
- No script writes a pointer before its blob.
- The existing `backfill_search` tests pass after the edit.
- `./ci.sh` passes.

## Out of scope

- Running the scripts against production. S12 owns the live runs.
- Dropping the columns. S14 owns it.
- The sweep of orphan blobs. S11 owns it.

## Verification

```bash
# Run from the repository root. DB-backed tests need Postgres: docker compose up -d --wait db
cd apps/api && PYTHONPATH=. uv run pytest tests/test_backfill_static_content.py tests/test_backfill_search.py tests/test_backfill_search_locale.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports the new tests passed, and the existing backfill tests pass. `./ci.sh` exits 0.

## Refactor report

_Filled in by the implementer: the walker and its helpers, and the number of scripts that now call it._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s9`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
