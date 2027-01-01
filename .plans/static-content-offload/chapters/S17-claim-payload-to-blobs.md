---
name: Chapter S17 - Claim payloads to R2, then drop discovery_claim.payload
overview: "Every claim payload is read from its R2 blob. The inline payload column is backfilled, verified and dropped, so the claim kinds that S3 kept inline move to R2 as well."
id: S17
depends_on: [S14, S3]
touches:
  - apps/api/alembic/versions/
  - apps/api/app/models/discovery/discovery_claim.py
  - apps/api/app/features/discovery/services/claim_drafts.py
  - apps/api/app/features/discovery/services/claim_ingest.py
  - apps/api/app/features/discovery/services/emit.py
  - apps/api/app/features/discovery/services/stage_sync.py
  - apps/api/app/features/discovery/repositories/claims.py
  - apps/api/app/features/discovery/domain/pipeline.py
  - apps/api/app/schema/discovery/claim_payloads.py
  - apps/api/scripts/backfill_static_claims.py
  - apps/api/scripts/verify_claim_payloads.py
  - apps/api/tests/
  - docs/operations/static-content-runbook.md
execution: chapter-implementer
isProject: false
---

# S17 - Claim payloads to R2, then drop discovery_claim.payload

**Depends on:** S14, S3 · **Decisions:** D-18, D-39, D-41, D-42, D-50 to D-53

## Goal

After S17, `discovery_claim.payload` is no longer a Postgres column. Every claim has a `payload_pointer`, including the `new_document` and `new_requirement` claims that S3 kept inline. The emit path, the stage derivation and the pipeline read the payload only through the pointer. The S3 dual write and its strict expected failure in the writer guard are gone.

## Why this chapter exists

S3 moved only the metadata claims to R2, and it kept `new_document` and `new_requirement` inline (D-41). Their payloads are live data: stage derivation and emit read them. D-41 kept the column until the owner chose option A, which moves those two kinds to blobs. The owner chose option A on 2026-12-30 ("move contents to blobs where possible").

## Decisions applied

- **D-41 (owner, 2026-12-30, option A).** Move `new_document` and `new_requirement` payloads to blobs, then drop the column.
- **D-50 (chief of staff default).** The claim writer for `new_document` and `new_requirement` writes the blob with the same pointer format that S3 uses for metadata claims, and writes the pointer. The inline write stops in the same change.
- **D-51 (chief of staff default).** Backfill the existing inline claims before the drop. The backfill is a script in the S9 style: it counts first, it has a dry run, it resumes from a stored position, and it exits non-zero on a stop. It writes the blob, then the pointer, never the pointer first. The backfill counts go into the ledger.
- **D-52 (chief of staff default).** After the backfill, a claim with a NULL pointer is invalid. Its read raises a typed error that names the claim id. It never returns an empty payload (this is the D-39 rule for a source that always has content).
- **D-53 (chief of staff default).** The stage derivation and the pipeline read the payload of each claim through the pointer, with the static store injected through a Litestar DI provider (the same pattern as D-40). The repository's `catalogue_claim_kinds_and_payloads` gets the store this way, and the number of blob reads per run is recorded in the report. Batch the reads per catalogue row.

## Read first

- `apps/api/app/features/discovery/services/claim_drafts.py`: `InlineClaimHandler` writes the inline payload for `new_document` and `new_requirement`.
- `apps/api/app/features/discovery/services/emit.py`: `claim_payload_for_emit` returns the blob when a pointer exists, and falls back to the column when it does not.
- `apps/api/app/features/discovery/repositories/claims.py`: `catalogue_claim_kinds_and_payloads` selects `DiscoveryClaim.payload` for every kind.
- `apps/api/app/features/discovery/services/stage_sync.py`: `derive_stage_for` calls that repository method.
- `apps/api/app/features/discovery/domain/pipeline.py`: `claim_emit_resolvable` reads the payload fields to derive the pipeline stage.
- `apps/api/app/schema/discovery/claim_payloads.py`: the payload schemas and `pointer_from_column`.
- `apps/api/tests/test_static_claim_payload.py` and the strict xfail for the claim writer in `apps/api/tests/test_static_writer_guard.py`.

## Coordination scope

**Add:**

- A contract revision that drops `discovery_claim.payload`. Its downgrade re-creates the column empty. Chain it onto the current single head.
- `apps/api/scripts/backfill_static_claims.py`: extend the existing S3 backfill to the two inline kinds. Keep its dry run, its resume and its exit codes.
- `apps/api/scripts/verify_claim_payloads.py`: a read-only verifier for D-51 and D-52. It prints counts only.
- Tests under `apps/api/tests/`.

**Edit:**

- The writers, readers and schema modules listed in the frontmatter. Remove the inline payload write and the fallback to the column.
- `apps/api/tests/test_static_writer_guard.py`: remove the strict expected failure for the claim writer, because the dual write is gone (D-18, D-41).

**Do not edit:**

- The metadata claim pointer format (S3). Reuse it.
- Any other chapter, the release branch, or the run ledger.

## Work items

1. **Red.** For each slice, a happy-path test and a negative-path test first. Run them and confirm both fail for the right reason.
   - Writer. Happy: a `new_document` claim writes a blob and a pointer, and no inline payload. Negative: an invalid payload is rejected with 422 and makes no put and no row.
   - Emit. Happy: a `new_document` claim emits from its blob. Negative: a claim with a NULL pointer raises the typed error (D-52), and does not emit an empty payload.
   - Stage. Happy: `derive_stage_for` gives the same stage from the blob as from the old payload. Negative: a missing blob fails closed (D-43, 503 on the read path).
   - Backfill. Happy: a dry run counts the inline rows and writes nothing. Negative: a stored store error stops the run with a non-zero exit, and the resume position is kept.
   - Contract. Happy: after the upgrade, `discovery_claim` has no `payload` column, and `payload_pointer` is present. Negative: a reader that names `discovery_claim.payload` fails the static contract walk.
   - Verifier. Happy: a row whose blob matches counts as verified. Negative: a row with a NULL pointer, and a mismatch, are each counted, and the script exits non-zero.
2. **Green.** Change the writer, the readers and the repository. Add the contract revision. Make each test pass with the smallest change.
3. **Refactor.** Audit the containing entity of each changed unit (~/.claude/rules/refactor-step.md). Count every arm. Extract helpers where the total for one decision is more than 2.

## Live steps (chief of staff, after the gate)

1. Count the inline `new_document` and `new_requirement` rows on production, read-only, with the probe env. Record the count.
2. Run the backfill on production. It writes blobs and pointers. Record the counts and the exit code.
3. Run `verify_claim_payloads.py` read-only. The NULL-pointer count and the mismatch count must both be zero before the drop (D-51, D-52).
4. Release the contract revision through the release flow. Confirm after the deploy that the head is the new revision and that the column is absent, read-only.
5. Record the blob reads per run for stage derivation (D-53) in the ledger.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Writer | A blob and a pointer, no inline payload. | An invalid payload gives 422 and writes nothing. |
| Emit | The emit reads the blob. | A NULL pointer raises the typed error. |
| Stage | The same stage as before. | A missing blob fails closed. |
| Backfill | The dry run writes nothing and counts the rows. | A store error stops the run with a non-zero exit. |
| Contract | The column is absent after the upgrade. | A reader that names the column fails the walk. |
| Verifier | A matching blob counts as verified. | A NULL pointer or a mismatch exits non-zero. |

## Review gate

- No reader and no writer names `discovery_claim.payload`.
- The claim writer's strict xfail is removed, and the writer guard passes.
- `./ci.sh` passes, including the single-head check and the round trip.
- The stage derivation gives the same result on the backfilled data (checked by the verifier's sample).

## Out of scope

- The pipeline stages and the emit rules. Only the storage of the payload changes.
- The vector store (D-2).

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. REQUIRE_DB=0 .venv/bin/python -m pytest tests/test_static_claim_payload.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow run passes. `./ci.sh` exits 0.

## Refactor report

Decision arms per function (`if`, `match` case, `except`), base `4400af7c` -> head:

| Unit | Function | Before | After | Note |
|---|---|---|---|---|
| `services/claim_drafts.py` | `claim_handler_for` | 2 | removed | Writer: one `ClaimDrafter.draft` writes every kind, no kind branch |
| `services/emit.py` | `claim_payload_for_emit` | 2 | removed | One-line wrapper, removed |
| `services/emit.py` | `_payload_for` (reader) | - | 1 | Emit kinds only (`EMIT_CLAIM_KINDS`) |
| `services/emit.py` | `_emit_one_claim` | 3 | 3 | Three separate guards, left as is |
| `services/stage_sync.py` | `advance_stage` (reader path) | 2 | 2 | Unchanged |
| `schema/discovery/claim_payloads.py` | `pointer_column` | 1 | removed | No callers left |
| `scripts/backfill_static_claims.py` | `main` | - | 1 | Column probe refusal (exit 3) |
| `scripts/backfill_static_claims.py` | `_write_claim` (writer) | 1 | 1 | Pointer already set: return |
| `scripts/verify_static_content.py` | `live_sources` | - | 1 | Claim source dropped after S17 |

Smells found -> refactorings applied:

- Verify module held the row checks and the entry point (172 lines) -> split into `scripts/claim_payload_checks.py` (row checks, 101 lines) and `scripts/verify_claim_payloads.py` (paging, output, main, 83 lines).
- One-line wrapper `claim_payload_for_emit` -> removed; `_payload_for` is the single reader.
- Unused optional helper `pointer_column` -> removed.
- Inline import in a test helper -> moved to module top.

Over-size, not split here: `services/emit.py` is 137 lines (was 131 at the loop base). Recorded as observed.

## Git workflow

- Chapter branch `feat/static-content-s17`, from the loop branch `feat/static-content-offload`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. Do not push, and do not open a pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
