---
name: Chapter S15 - Reclaim disk and re-measure (live)
overview: "After R2 deploys, the chief of staff rewrites each table to return the freed disk, checks the disk figure and the soft limit headroom, and runs the S0 probe again."
id: S15
depends_on: [R2, S0]
touches: []
execution: chief-of-staff
isProject: false
---

# S15 - Reclaim disk and re-measure (live)

**Depends on:** R2, S0 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S15, the disk figure in production falls by the size of the dropped columns, and the soft limit headroom is recorded. The S0 probe reports the new per-table figures. `candidate_embedding` is not rewritten in this chapter.

## Read first

- `00-architecture.md`: Purpose (deleting rows does not shrink the disk), Invariants INV-6.
- `01-rollout.md`: Live gates, S15.
- The S0 result note in `.plans/static-content-offload/probes/out/`.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the result in `run-ledger.md`.

**Do not edit:**

- Every chapter file and every chapter branch.

## Work items

The chief of staff runs every step. No implementer runs this chapter.

1. Confirm that R2 is deployed and that the Alembic head is the R2 head on production.
2. Check whether `pg_repack` is available on the Supabase plan recorded in S0. Use it if it is. Otherwise use `VACUUM FULL` in a maintenance window, and record the reason (D-8).
3. For each table that held a moved column, check the free disk. Free disk must be about the size of the table. Stop when it is not.
4. Rewrite one table at a time. Record the disk figure before and after each table.
5. Run the S0 probe again, read-only, with the probe env. Record the per-table figures.
6. Record the soft limit headroom against `DB_SOFT_LIMIT_BYTES` in `run-ledger.md`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Disk figure falls | The disk figure after the rewrite is lower than before, for each table. | A table without enough free disk stops before its rewrite. Nothing is rewritten. |
| Re-measure | The S0 probe reports the new figures, and the listed columns are absent. | A probe error stops the chapter. The chief of staff records it and does not start another rewrite. |

## Review gate

- Every table rewrite has a before and an after figure in the ledger.
- The S0 probe re-run is recorded.
- The soft limit headroom is recorded.
- `candidate_embedding` is not rewritten.
- R2 Class A and Class B operations stay within the monthly caps in `docs/operations/scheduled-jobs.md`.

## Out of scope

- The vector store decision. D-2 owns it, outside this suite.
- Any code change. R2 shipped the code.

## Verification

```bash
# Run from the repository root. The chief of staff runs this, with the probe env.
python .plans/static-content-offload/probes/measure.py --out .plans/static-content-offload/probes/out/
```

Expected: the probe exits 0 and writes new figures to `probes/out/`. The disk figure in the new output is lower than the S0 figure, for the rewritten tables.

## Refactor report

_Not applicable. This chapter runs live steps and changes no code._

## Git workflow

- No chapter branch. The chief of staff runs the steps from `main` after R2 merges.
- Commit nothing in this chapter.
