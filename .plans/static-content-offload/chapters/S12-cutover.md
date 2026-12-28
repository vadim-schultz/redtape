---
name: Chapter S12 - Cutover, production backfill and count check
overview: "After R1 deploys, the chief of staff runs the backfills against production, checks that every pointer resolves and every moved row is covered, and confirms that readers return the same text, before any column is dropped."
id: S12
depends_on: [R1, S9]
touches: []
execution: chief-of-staff
isProject: false
---

# S12 - Cutover, production backfill and count check

**Depends on:** R1, S9 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S12, every moved row in production has a blob and a pointer. The verify command reports no pointer without a blob, and no row with a value in a moved column and no pointer. Readers return the same text as before for a sample of candidates and documents. The run ledger records the gate as passed. Only then may S14 start. No column is dropped in S12.

## Read first

- `00-architecture.md`: Decided (expand, backfill, verify, contract), Invariants INV-1, INV-4, INV-6.
- `01-rollout.md`: Live gates, S12.
- `docs/operations/static-content-runbook.md` (from S13): the commands and the stop conditions.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the result in `run-ledger.md`.

**Do not edit:**

- Every chapter file and every chapter branch. Each chapter is integrated before this chapter runs.

## Work items

The chief of staff runs every step from the repository root, on `main` after R1 merges, so the scripts match the deployed code.

1. Confirm that R1 is merged and deployed. Confirm that the Alembic head is the R1 head on production (`alembic current`). Stop when it is not. Run the R2 storage probe, `.github/workflows/discovery-storage-probe.yml`, against R2, and record its result. Stop on failure.
2. Ask the owner for the production database credentials for the backfill. The probe env is for the named probe only (INV-9). The chief of staff does not reuse it for writes.
3. Run the verify command in read-only mode. Record the count of moved rows that have no pointer, which is the starting point.
4. Run each backfill script with `--dry-run`. Record the row count for each moved column. Stop when a count is zero for a column that holds data at S0.
5. Run one small real batch with `--after` set to the first id and `--limit 100` (D-26). A run that reaches the limit exits 2 and prints `stopped=limit`; resume with `--after <last_id>`. Run the verify command. Stop on any failure.
6. Run the full backfill for each column, one column at a time, with `--after` to resume after any stop. Stop at the soft limit or at an R2 cap. Any stop exits 2. Record the last id.
7. Run the verify command again. It must report zero pointers without a blob and zero moved rows without a pointer.
8. Compare the text of a sample of candidate cards and document pages, read before and after this chapter. Record the sample size and the result.
9. Record the gate result in `run-ledger.md`, with the date, the counts and the verify output.

If step 7 fails, stop. Do not start S14. Fix the failing rows with the same scripts, then repeat steps 7 to 9.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Counts match | The verify command reports zero moved rows without a pointer, and zero pointers without a blob. | A pointer without a blob stops the cutover before any drop: the verify command exits non-zero, and S14 does not start. |
| Readers use pointers | The sample of cards and documents returns the same text as before. | A text difference stops the cutover. The chief of staff records the candidate id and does not start S14. |

## Review gate

- The verify command exits 0 on production, after the full backfill.
- The sample comparison matches on every item in the sample.
- The ledger records the counts, the last ids and the verify output.
- No column is dropped in this chapter.

## Out of scope

- Dropping columns. S14 owns the code and R2 ships it.
- Reclaiming disk. S15 owns it.
- The R2 cap raise. The owner decides it, with the cost figures in `scheduled-jobs.md`.

## Verification

```bash
# Run from the repository root, on main after R1 merges. The owner supplies the production DATABASE_URL in the environment.
cd apps/api && uv run python -m scripts.verify_static_content
cd apps/api && uv run python -m scripts.backfill_static_catalogue --dry-run
cd apps/api && uv run python -m scripts.verify_static_content
```

Expected: the verify command exits 0 after the full backfill. The dry runs report counts. The verify command has no report option (D-27); its counts are the output to record. The commands are the ones S9 defines. Check the exact flags against the S9 files before the first run.

## Refactor report

_Not applicable. This chapter runs live steps and changes no code._

## Git workflow

- No chapter branch. The chief of staff runs the steps on `main` after R1 merges.
- Commit nothing in this chapter. The ledger update is the only record, and the owner decides whether it goes to `main` with the plan docs.
