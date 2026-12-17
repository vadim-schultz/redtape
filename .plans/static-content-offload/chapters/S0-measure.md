---
name: Chapter S0 - Measure
overview: "A read-only probe records per-table, TOAST and disk figures and the Supabase plan, so the vector store and compute decisions rest on measured numbers."
id: S0
depends_on: []
touches:
  - .plans/static-content-offload/probes/
execution: chief-of-staff
isProject: false
---

# S0 - Measure

**Depends on:** none · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S0, the suite holds measured per-table sizes, TOAST sizes and disk figures from production. The Supabase plan and compute size (D-8) is recorded. The vector store decision (D-2) has the numbers it needs. S0 writes no product code.

## Read first

- `00-architecture.md`: Purpose, and Invariants INV-9.
- `01-rollout.md`: Live gates, S0.
- `docs/operations/deployment-checklist.md`, around line 98: the `DB_SOFT_LIMIT_BYTES` rule.

## Coordination scope

**Add:**

- `.plans/static-content-offload/probes/measure.py`: the read-only probe.
- `.plans/static-content-offload/probes/out/`: the probe output (JSON).

**Edit:**

- None.

**Do not edit:**

- Any file under `apps/`. S0 changes no product code.
- `.plans/document-resolution/`. Its files have another owner.

## Work items

The chief of staff runs every step. No implementer runs this chapter.

1. Write `probes/measure.py`. It reads `pg_class`, `pg_total_relation_size`, TOAST relation sizes, `pg_database_size` and the disk figures. It writes only to `probes/out/`.
2. Make the probe refuse to run when the probe env is missing. The probe prints no connection string and no secret.
3. Run the probe against production, read-only. Record the per-table figures for every table in the inventory of `00-architecture.md`. Include `candidate_embedding` and its HNSW index.
4. Record the Supabase plan and compute size (D-8). Record the IOPS figure from the plan documentation. Record the connection use and the IO use of the transaction pooler, because the social layer writes often and depends on both. Use `docs-lookup` to cite the current documentation with its date.
5. Write a short result note in `probes/out/` that lists the figures that change a decision: D-2, D-8, and the 10x estimate.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Probe output | The probe writes per-table, TOAST and disk figures to `probes/out/`. Check: each inventory table has a row. | The probe refuses to run without the probe env, exits non-zero, and prints no secret. |

This chapter has no TDD loop. It is a probe.

## Review gate

- The probe is read-only. The chief of staff confirms that it runs no `INSERT`, `UPDATE`, `DELETE` or DDL.
- The output contains no connection string and no secret value.
- D-2 and D-8 each have a recorded answer, or the owner's answer is still open.

## Out of scope

- Vector store changes. D-2 decides them, outside this suite.
- Plan changes. D-8 is a decision for the owner.

## Verification

```bash
# Run from the repository root. The chief of staff runs this, with the probe env.
python .plans/static-content-offload/probes/measure.py --out .plans/static-content-offload/probes/out/
```

Expected: the command exits 0. `probes/out/` holds a JSON file with a row for each inventory table. The output prints no value from the probe env.

## Refactor report

_No refactor needed. The probe is one script with no branching beyond its error exits._

## Git workflow

- No chapter branch. The probe output stays in the plan folder.
- The chief of staff commits nothing in this chapter. The owner decides whether the output goes to `main` with the plan docs.
