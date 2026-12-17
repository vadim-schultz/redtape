---
name: Chapter S4 - Resolution evidence and verdict to R2
overview: "Each resolution decision stores its evidence and LLM verdict as one R2 blob, keeps its scores and ids in Postgres, and apply refuses to run on a decision whose blob is missing."
id: S4
depends_on: [S1, S4a]
touches:
  - apps/api/app/models/resolution.py
  - apps/api/app/features/resolution/services/decisions.py
  - apps/api/app/features/resolution/services/apply.py
  - apps/api/app/features/resolution/services/queue.py
  - apps/api/app/features/resolution/services/resolver.py
  - apps/api/app/features/resolution/controllers/machine.py
  - apps/api/alembic/versions/
  - apps/api/tests/test_static_resolution_evidence.py
execution: chapter-implementer
isProject: false
---

# S4 - Resolution evidence and verdict to R2

**Depends on:** S1, S4a · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S4, `POST /resolution/complete` stores each decision's `evidence` and `adjudication` as one R2 blob. The decision row keeps a pointer, its scores and its ids. `apply` reads the blob through the pointer. A decision with a missing blob raises a typed error, and apply changes nothing for it.

## Scope note (2026-12-17)

The object store reaches the resolution pass through S4a, which integrates first. The verdict threading in `queue.py` belongs to this chapter, so `queue.py` and `resolver.py` are in the touches. Item 4 is decided by the owner on 2026-12-17: the write path puts the blob, reads it back, and checks it before any document row is written. A failed read-back raises `ResolutionBlobMissingError`. The extra R2 read per decision is accepted, and the data-design gate's flag on the read-after-write is accepted with it. The pointer is three columns (`storage_key`, `content_sha256`, `size_bytes`), as `CandidateTranslation` has them, per the architecture's Decided section.

## Read first

- `00-architecture.md`: Static content still in Postgres (row 6), Decided (write order), Invariants INV-1, INV-3, INV-10.
- `01-rollout.md`: Parallel batches, Per-chapter gate.
- `apps/api/app/features/resolution/services/decisions.py` and `apply.py`: the evidence and the adjudication travel together through both.
- `apps/api/app/models/resolution.py`: the decision row.

## Coordination scope

**Add:**

- One migration under `apps/api/alembic/versions/` that adds the three pointer columns for the decision blob, `storage_key`, `content_sha256` and `size_bytes`, as `CandidateTranslation` does. Name it with the date and `static_resolution`. Rebase its `down_revision` onto the loop branch head before the gate.
- `apps/api/tests/test_static_resolution_evidence.py`.

**Edit:**

- `apps/api/app/models/resolution.py`: add the pointer column.
- `apps/api/app/features/resolution/services/decisions.py`: write the blob and the pointer, in the order validate, put, commit.
- `apps/api/app/features/resolution/services/apply.py`: read the blob through the pointer. Raise the typed missing-blob error when it is absent.
- `apps/api/app/features/resolution/controllers/machine.py`: map the store unavailable error to a typed 503 for `POST /resolution/complete`.

**Do not edit:**

- `apps/api/app/features/resolution/services/documents.py`. S7 owns it.
- `apps/api/app/shared/static_content/`. S1 owns it.

## Work items

1. **Red.** Write both tests in `test_static_resolution_evidence.py`:
   - Happy: `test_decision_stores_blob_and_apply_reads_it_back`. A decision stores its blob, and apply reads back the same evidence and adjudication.
   - Negative: `test_apply_raises_missing_blob_error_and_applies_nothing`. A decision whose pointer has no blob raises `ResolutionBlobMissingError`, and the document rows are unchanged.
   - Run the file and confirm both fail for the missing behaviour.
2. **Green.** Add the migration and the model column. Make the write path put the blob, read it back, and check it before any document row is written, raising `ResolutionBlobMissingError` if the read-back fails. Make `apply.py` read the blob through the pointer and raise on absence. Make both tests pass.
3. **Refactor.** `decisions.py` and `apply.py` each thread `evidence` and `adjudication` together, which is a data clump. Replace the two loose arguments with one typed value object, built once in `decisions.py` and passed to `apply.py`. Re-run the tests after each change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Decision blob round trip | `test_decision_stores_blob_and_apply_reads_it_back` | `test_apply_raises_missing_blob_error_and_applies_nothing` |
| Store unavailable | Not applicable | `test_decision_answers_503_and_writes_no_pointer_when_store_unavailable` (add with the green change) |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- No pointer row exists without its blob.
- The write path reads each blob back before any document row is written.
- `apply` changes no document row for a decision whose blob is missing.
- `./ci.sh` passes, including the single-head migration check.

## Out of scope

- The backfill of existing decisions. S9 owns it.
- Dropping `evidence` and `adjudication`. S14 owns it.
- Document descriptions and notes. S7 owns them.

## Verification

```bash
# Run from the repository root. DB-backed tests need Postgres: docker compose up -d --wait db
cd apps/api && PYTHONPATH=. uv run pytest tests/test_static_resolution_evidence.py tests/ -k "resolution" -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports the new tests passed, and the existing resolution tests pass. `./ci.sh` exits 0.

## Refactor report

_Filled in by the implementer: the value object introduced for evidence and adjudication, and the call sites it replaced._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s4`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
