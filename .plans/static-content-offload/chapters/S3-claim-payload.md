---
name: Chapter S3 - Metadata claim payload to R2
overview: "Metadata claims store their payload as an R2 blob with a pointer row, and emit reads the blob back. Invalid payloads are rejected before any put."
id: S3
depends_on: [S1]
touches:
  - apps/api/app/models/discovery/discovery_claim.py
  - apps/api/app/features/discovery/services/claim_ingest.py
  - apps/api/app/features/discovery/services/emit.py
  - apps/api/app/schema/discovery/claim_payloads.py
  - apps/api/app/features/discovery/controllers/machine_ingest.py
  - apps/api/alembic/versions/
  - apps/api/tests/test_static_claim_payload.py
execution: chapter-implementer
isProject: false
---

# S3 - Metadata claim payload to R2

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S3, `POST /claims` stores the payload of a metadata claim (`kurztext`, `description_i18n`) as an R2 blob. The claim row keeps a pointer and the fields that filter or rank (kind, entity, confidence). Emit reads the blob through the pointer. An invalid payload answers 422 and makes no put. The old `payload` column stays in place for the expand step.

## Read first

- `00-architecture.md`: Static content still in Postgres (row 3), Decided (write order), Invariants INV-1, INV-3, INV-10.
- `01-rollout.md`: Parallel batches, Per-chapter gate.
- `apps/api/app/features/discovery/services/claim_ingest.py`: the three claim kinds, branched by kind.
- `apps/api/app/schema/discovery/claim_payloads.py`: the payload schemas.

## Coordination scope

**Add:**

- One migration under `apps/api/alembic/versions/` that adds the pointer column. It leaves `payload` in place. Name it with the date and `static_claim`. Rebase its `down_revision` onto the loop branch head before the gate.
- `apps/api/tests/test_static_claim_payload.py`.

**Edit:**

- `apps/api/app/models/discovery/discovery_claim.py`: add the pointer column.
- `apps/api/app/features/discovery/services/claim_ingest.py`: write the metadata blob and the pointer. Keep the other two kinds on their current path.
- `apps/api/app/features/discovery/services/emit.py`: read the metadata blob through the pointer, and fall back to the column.
- `apps/api/app/schema/discovery/claim_payloads.py`: validate before the put. Reject an invalid payload with 422.
- `apps/api/app/features/discovery/controllers/machine_ingest.py`: map the store unavailable error to a typed 503 for `POST /claims`.

**Do not edit:**

- `apps/api/app/features/discovery/services/catalogue_upsert.py`. S2 owns it.
- `apps/api/app/shared/static_content/`. S1 owns it.

## Work items

1. **Red.** Write both tests in `test_static_claim_payload.py`:
   - Happy: `test_metadata_claim_stores_blob_and_emit_reads_it_back`. A metadata claim stores its blob. Emit, run on that claim, returns the same `kurztext`.
   - Negative: `test_invalid_metadata_payload_answers_422_and_makes_no_put`. A payload that fails the schema answers 422. The fake store records zero puts, and no row is written.
   - Run the file and confirm both fail for the missing behaviour.
2. **Green.** Add the migration and the model column. In `claim_ingest.py`, validate, put the blob, then commit the row. Make both tests pass.
3. **Refactor.** `claim_ingest.py` branches by claim kind in one method, with three arms. The total is three, so extract one handler per kind behind a small factory. Keep the metadata handler as the only one that touches the store. Re-run the tests after the extraction.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Metadata claim round trip | `test_metadata_claim_stores_blob_and_emit_reads_it_back` | `test_invalid_metadata_payload_answers_422_and_makes_no_put` |
| Store unavailable | Not applicable | `test_metadata_claim_answers_503_when_store_unavailable` (add with the green change) |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- Validation runs before the put. A rejected payload makes no put.
- The other two claim kinds still pass their existing tests unchanged.
- `./ci.sh` passes, including the single-head migration check.

## Out of scope

- The backfill of existing claims. S9 owns it.
- Dropping `payload`. S14 owns it.
- The retention of claims. S11 owns the mechanism. D-10 sets the window.

## Verification

```bash
# Run from the repository root. DB-backed tests need Postgres: docker compose up -d --wait db
cd apps/api && PYTHONPATH=. uv run pytest tests/test_static_claim_payload.py tests/ -k "claim" -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports the new tests passed, and the existing claim tests pass. `./ci.sh` exits 0.

## Refactor report

_Filled in by the implementer: the handlers extracted from `claim_ingest.py`, and the arm count before and after._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s3`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
