---
name: Chapter S2 - Catalogue payload and description to R2
overview: "Catalogue batch upserts store the source record and description as R2 blobs, keep a pointer row and the steckbrief key, and skip the put when the payload is unchanged."
id: S2
depends_on: [S1]
touches:
  - apps/api/app/models/discovery/catalogue_service.py
  - apps/api/app/features/discovery/services/catalogue_upsert.py
  - apps/api/app/features/discovery/services/machine.py
  - apps/api/app/features/discovery/services/fanout.py
  - apps/api/app/features/discovery/controllers/machine_ingest.py
  - apps/api/alembic/versions/
  - apps/api/tests/test_static_catalogue_payload.py
execution: chapter-implementer
isProject: false
---

# S2 - Catalogue payload and description to R2

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S2, `POST /catalogue/batch` writes the source record (`raw_payload`) and the source description (`description_i18n`) as R2 blobs. Each catalogue row keeps a pointer for each blob and keeps `steckbrief_key`. Its `title_i18n` stays in Postgres. An unchanged payload makes no put. The old columns stay in place, for the expand step.

## Read first

- `00-architecture.md`: Static content still in Postgres (row 1 and row 2), Decided (write order), Invariants INV-1, INV-3, INV-5, INV-10.
- `01-rollout.md`: Parallel batches (migration chain), Per-chapter gate.
- `apps/api/app/features/discovery/services/catalogue_upsert.py`: the field assignment that repeats in create and update.
- `apps/api/app/features/discovery/services/machine.py`, around line 101: the reader of the source record.

## Coordination scope

**Add:**

- One migration under `apps/api/alembic/versions/`. It adds the pointer columns, one pointer per blob, and leaves `raw_payload` and `description_i18n` in place. Name it with the date and `static_catalogue`. Rebase its `down_revision` onto the loop branch head before the gate.
- `apps/api/tests/test_static_catalogue_payload.py`.

**Edit:**

- `apps/api/app/models/discovery/catalogue_service.py`: add the pointer columns.
- `apps/api/app/features/discovery/services/catalogue_upsert.py`: write the blobs and pointers.
- `apps/api/app/features/discovery/services/machine.py`: read the blob through the pointer, and fall back to the column.
- `apps/api/app/features/discovery/services/fanout.py`: read `steckbrief_key` from the pointer row.
- `apps/api/app/features/discovery/controllers/machine_ingest.py`: map the store unavailable error to a typed 503 for `POST /catalogue/batch`.

**Do not edit:**

- `apps/api/app/shared/static_content/`. S1 owns it. Use it through its public names only.
- Any file under `apps/api/app/features/discovery/services/claim_ingest.py`. S3 owns it.

## Work items

0. Confirm which payload `harvest_payload` writes, a catalogue payload or a claim. Record the answer in the first commit message of the chapter branch. If it writes a claim, S3 owns that change, and this chapter leaves it alone.
1. **Red.** Write both tests in `test_static_catalogue_payload.py`:
   - Happy: `test_batch_upsert_writes_blob_pointer_and_steckbrief_key`. A batch with one new row stores both blobs, sets both pointers, and sets `steckbrief_key`. A second batch with the same payload makes no put (`test_unchanged_payload_skips_put`).
   - Negative: `test_batch_upsert_answers_503_and_keeps_row_when_store_unavailable`. The store raises `ObjectStoreUnavailableError`. The route answers 503, and the row keeps its previous values.
   - Run the file and confirm that all tests fail for the missing behaviour, not for a typo.
2. **Green.** Add the migration and the model columns. In `catalogue_upsert.py`, validate, put the blobs, then commit the pointers in the same request. Map the store error in the controller. Make the tests pass.
3. **Refactor.** `catalogue_upsert.py` repeats the field assignments in the create path and the update path. Extract one assignment helper that both paths call. Re-run the tests after the extraction. Check the containing module's branch count and the total arms of each decision.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Batch upsert writes blobs and pointers | `test_batch_upsert_writes_blob_pointer_and_steckbrief_key` | `test_batch_upsert_answers_503_and_keeps_row_when_store_unavailable` |
| Unchanged payload | `test_unchanged_payload_skips_put` | Not applicable (idempotency has no failure mode of its own) |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- The put happens before the pointer commit in every code path.
- A changed payload writes a new blob under a new key, and the old blob stays until the sweep (S11) removes it.
- `./ci.sh` passes, including `scripts/check_migrations.sh` (one head).

## Out of scope

- The backfill of existing rows. S9 owns it.
- Dropping `raw_payload` and `description_i18n`. S14 owns it.
- Claim payloads. S3 owns them.

## Verification

```bash
# Run from the repository root. DB-backed tests need Postgres: docker compose up -d --wait db
cd apps/api && PYTHONPATH=. uv run pytest tests/test_static_catalogue_payload.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow file reports 3 tests passed. `./ci.sh` exits 0.

## Refactor report

_Filled in by the implementer: the helper extracted from `catalogue_upsert.py`, and the branch count of the containing module before and after._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s2`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
