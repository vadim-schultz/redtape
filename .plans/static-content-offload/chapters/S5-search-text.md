---
name: Chapter S5 - Search text to R2
overview: "Search refresh stores each candidate's search text as an R2 blob and keeps the tsvector columns and content hash in Postgres. The embed claim reads the text through the pointer."
id: S5
depends_on: [S1]
touches:
  - apps/api/app/models/search.py
  - apps/api/app/features/search/services/search.py
  - apps/api/app/features/search/repositories/embedding.py
  - apps/api/app/features/search/controllers/machine.py
  - apps/api/alembic/versions/
  - apps/api/tests/test_static_search_text.py
execution: chapter-implementer
isProject: false
---

# S5 - Search text to R2

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S5, `complete` on `POST /search` stores each candidate's search text as an R2 blob. The `candidate_search_text` row keeps the pointer, `tsv_native`, `tsv_simple` and `content_hash`. The embed claim reads the text through the pointer. An unchanged `content_hash` makes no put. The `candidate_embedding` vectors stay in Postgres (D-2, outside this suite).

## Read first

- `00-architecture.md`: Decided (search text moves, D-9), Invariants INV-1, INV-5.
- `01-rollout.md`: Parallel batches, Per-chapter gate.
- `apps/api/app/features/search/repositories/embedding.py`: two read paths return the same text.
- `apps/api/app/models/search.py`: the `candidate_search_text` and `candidate_embedding` models.

## Coordination scope

**Add:**

- One migration under `apps/api/alembic/versions/` that adds the pointer column to `candidate_search_text`. Name it with the date and `static_search_text`. Rebase its `down_revision` onto the loop branch head before the gate.
- `apps/api/tests/test_static_search_text.py`.

**Edit:**

- `apps/api/app/models/search.py`: add the pointer column. Do not touch `candidate_embedding` or the tsvector columns.
- `apps/api/app/features/search/services/search.py`: write the blob, then the row, when the content hash changes.
- `apps/api/app/features/search/repositories/embedding.py`: one read path for the text, through the pointer.
- `apps/api/app/features/search/controllers/machine.py`: map the store unavailable error to a typed 503 for `POST /search/complete`.

**Do not edit:**

- `apps/api/scripts/backfill_search.py` and `backfill_search_locale.py`. S9 owns the backfill of these scripts.
- `apps/api/app/shared/static_content/`. S1 owns it.

## Work items

1. **Red.** Write both tests in `test_static_search_text.py`:
   - Happy: `test_search_refresh_writes_blob_and_tsv_and_embed_reads_text`. A refresh writes the blob and the tsvector values. The embed read path returns the same text.
   - Negative: `test_unchanged_content_hash_makes_no_put`. Refreshing the same text makes no put (happy path of idempotency, listed in the negative column because it guards cost).
   - Negative: `test_failed_put_leaves_search_row_unchanged`. A put that raises leaves the row's previous pointer and tsvector values in place.
   - Run the file and confirm all tests fail for the missing behaviour.
2. **Green.** Add the migration and the model column. Make `search.py` hash the text, compare the hash, put the blob when it changed, then commit the row. Make `embedding.py` read through the pointer. Make the tests pass.
3. **Refactor.** `embedding.py` has two read paths for the same text. Keep one path that returns the text, and have both callers use it. Re-run the tests after the change. Check the branch count of `search.py`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Refresh writes blob and tsvector | `test_search_refresh_writes_blob_and_tsv_and_embed_reads_text` | `test_failed_put_leaves_search_row_unchanged` |
| Unchanged content hash | `test_unchanged_content_hash_makes_no_put` | Not applicable (covered as the guard for cost) |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- `candidate_embedding` and the tsvector columns are not changed.
- The embed claim returns the same text as before the change, for every candidate in the test fixture.
- `./ci.sh` passes, including the single-head migration check.

## Out of scope

- The vector store (D-2). Outside this suite.
- The backfill of existing search rows. S9 owns it.
- Dropping `candidate_search_text.text`. S14 owns it.

## Verification

```bash
# Run from the repository root. DB-backed tests need Postgres: docker compose up -d --wait db
cd apps/api && PYTHONPATH=. uv run pytest tests/test_static_search_text.py tests/ -k "search" -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports the new tests passed, and the existing search tests pass. `./ci.sh` exits 0.

## Refactor report

_Filled in by the implementer: the single read path that replaced the two in `embedding.py`, and the branch count of `search.py` before and after._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s5`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
