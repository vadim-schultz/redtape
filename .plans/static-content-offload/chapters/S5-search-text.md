---
name: Chapter S5 - Search text to R2
overview: "Search refresh stores each candidate's search text as an R2 blob and keeps the tsvector columns and content hash in Postgres. The embed claim reads the text through the pointer."
id: S5
depends_on: [S1, S5a]
touches:
  - apps/api/app/models/search.py
  - apps/api/app/features/search/services/search.py
  - apps/api/app/features/search/repositories/embedding.py
  - apps/api/app/features/search/repositories/search.py
  - apps/api/app/features/search/router.py
  - apps/api/app/features/search/services/queue.py
  - apps/api/app/features/search/services/complete.py
  - apps/api/alembic/versions/
  - apps/api/tests/conftest.py
  - apps/api/tests/search_support.py
  - apps/api/tests/test_static_search_text.py
  - apps/api/tests/test_embedding_queue.py
  - apps/api/tests/test_embedding_complete.py
  - apps/api/tests/test_embedding_machine_api.py
  - apps/api/tests/features/resolution/controllers/test_embedding_hook.py
execution: chapter-implementer
isProject: false
---

# S5 - Search text to R2

**Depends on:** S1, S5a · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S5, each write of a candidate's search text, through `POST /candidates/mentions` and the translation-stored subscriber, stores the text as an R2 blob. The `candidate_search_text` row keeps the pointer, `tsv_native`, `tsv_simple` and `content_hash`. The embed claim reads the text through the pointer. An unchanged `content_hash` makes no put. The `candidate_embedding` vectors stay in Postgres (D-2, outside this suite).

## Scope note (2026-12-17)

Callers of the search text service get the store from S5a, which integrates first. The write path is `POST /candidates/mentions` and the translation-stored subscriber. The earlier reference to `POST /search` was wrong, because no such route exists. The embed claim on `POST /embeddings/complete` reads the text and writes none.

Decided per the architecture: the pointer is three nullable columns, and the `text` column keeps being written during expand, so readers prefer the pointer and fall back to the column. The embed claim reads the text from R2 while it holds `FOR SHARE` on the row. The owner accepted that risk on 2026-12-17, with the trigger that claim p99 or pool saturation rises. Revisit it if the trigger fires.

## Read first

- `00-architecture.md`: Decided (search text moves, D-9), Invariants INV-1, INV-5.
- `01-rollout.md`: Parallel batches, Per-chapter gate.
- `apps/api/app/features/search/repositories/embedding.py`: two read paths return the same text.
- `apps/api/app/models/search.py`: the `candidate_search_text` and `candidate_embedding` models.

## Coordination scope

**Add:**

- One migration under `apps/api/alembic/versions/` that adds three nullable pointer columns to `candidate_search_text`, `text_storage_key`, `text_content_sha256` and `text_size_bytes`, as the architecture decides. The `text` column stays and keeps being written during expand. Name it with the date and `static_search_text`. Rebase its `down_revision` onto the loop branch head before the gate.
- `apps/api/tests/test_static_search_text.py`.

**Edit:**

- `apps/api/app/models/search.py`: add the pointer column. Do not touch `candidate_embedding` or the tsvector columns.
- `apps/api/app/features/search/services/search.py`: write the blob, then the row, when the content hash changes.
- `apps/api/app/features/search/repositories/embedding.py`: one read path for the text, through the pointer, falling back to the `text` column when the pointer is NULL.
- `apps/api/app/features/search/repositories/search.py`: the upsert writes the pointer columns. A stored-hash read skips the put when the hash is unchanged.
- `apps/api/app/features/search/router.py`: the embed claim and completion providers receive the store, for the pointer read. The 503 needs no edit, because the mapping is global in `app/main.py`.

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

**Single read path in `embedding.py`.** `texts_for` (bulk read, no lock) and `locked_text` (one row, share lock) keep their own queries. Both now resolve text through one function, `_built`, which reads the blob through the pointer and falls back to the `text` column when the pointer is NULL. The row mapping is `_StoredText` over `_STORED_COLUMNS`. The two queries cannot merge without a lock flag, so only the text resolution is shared.

**Branch count of `services/search.py`.** Decision nodes (`if` and conditional expressions) in the file: 4 before (loop head `00b3f04d`), 5 after (`b855f106`). The new `if` is the pre-put hash check in `_write`. No decision reaches more than 2 arms: `built is None` is in `refresh` and `refresh_locale`, and the written-or-unchanged status is in `refresh` and `refresh_locale`. Both sit at 2, so no factory is needed.

**Smells and outcome**

| Entity | Smell and evidence | Refactoring |
|---|---|---|
| `repositories/search.py` `_pointer_values` | Returned `dict[str, str \| int \| None]`, which loses the column-to-type pairing | Applied: `PointerColumns` TypedDict (`d9591466`) |
| `services/search.py` `refresh` vs `refresh_locale` | Same build, skip, write and queue shape. The unchanged path differs: `refresh` stops before the enqueue, `refresh_locale` enqueues | None. A shared body needs a boolean flag, which is two methods in disguise |
| `repositories/search.py` `upsert_search_text(pointer=None)` | Optional that selects a text-only write, used by two test helpers | None. Trigger: move those helpers to the store and drop the default |
| Pointer columns | Three fields checked and written together in `_pointer_values` and `_StoredText.pointer()` | None. `StaticContentPointer` belongs to S1, which this chapter may not edit. Trigger: a third reader |
| `EmbeddingCompletion.__init__` | Four arguments besides `self`, the new one a collaborator, not data | None. One caller. Trigger: a fifth collaborator |
| `repositories/embedding.py` import of `SearchTextBlob` | A repository imports a model from another repository module | None. The blob shape stays in one place. Trigger: a second blob kind |

Refactor steps applied: 1 (`d9591466`). Narrow suite after the step: 81 passed.

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s5`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
