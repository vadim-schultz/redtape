---
name: Chapter F9 - Before and after report
overview: "Measures the same values as F4 after the live steps, and records the before and after report and the neuron table in the ledger."
id: F9
depends_on: ["F4", "F5", "F6", "F7", "F8"]
touches: []
execution: chief-of-staff
isProject: false
---

# F9 - Before and after report

**Depends on:** F4, F5, F6, F7, F8 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F9, the run ledger holds the before and after report for every measure in P1 step 7, and the neuron table for each live run. The report states what was not reconciled.

## Read first

- [00-architecture.md](../00-architecture.md): Purpose, and FD-2 and FD-3.
- [chapters/F4-baseline-measurement.md](F4-baseline-measurement.md): the before values and their commands. F9 uses the same commands.
- [../../document-view/chapters/P1-post-release-live.md](../../document-view/chapters/P1-post-release-live.md): step 7, which names the measures and their targets.
- The F5, F6, F7 and F8 rows in the ledger.

## Coordination scope

**Add:** none.

**Edit:** the run ledger only.

**Do not edit:** any code. Do not reconcile the translation neuron gap (FD-2).

## Work items

1. **Measure.** Run the F4 commands again, with the same definitions. Record the after value next to the before value. The rating is again read from the public API. No recompute runs (FD-3).
2. **Report table.** Fill in a table with these rows, each with its before value, after value and the date.
   - Category coverage: count and share of candidates, in the K0 sense. P1 sets no target for this row.
   - Documents at a rating of 0.5 or higher: count and share. The P1 baseline was 6.4%.
   - Translation coverage per locale, for `en`, `pl`, `ro`, `ru`, `tr` and `uk`. Target for `en`, `pl`, `ro` and `ru`: at least 98%, as P1 states.
   - Summaries: the rung-2 count from the F6 dry run, the synthesized count after the run, and the blocked count with its reasons.
   - Database size, in bytes, against `DB_SOFT_LIMIT_BYTES` of 475,000,000 bytes.
3. **Neuron table.** One row for each chunk of F5, F6, F7 and F8, and one for each per-call cost measurement. Each row records the step, the chunk, its completed and failed counts, and its neurons. Give the totals for each step, and the total for the package.
4. **Unreconciled.** State that the translation neuron gap is not reconciled, as FD-2 directs. The totals are the sums of the recorded chunks. Give the readable total and no more.
5. **Status.** List each open item in `gaps-and-decisions.md` with its status: answered, open, or not needed. List each stopped step with its partial count.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Report complete | Every row of the table has a before and an after value | A row cannot be measured. It is recorded as unavailable, with the reason. |
| Neuron table complete | Every live chunk has its neuron figure, and each total is the sum of its rows | A chunk has no figure. The total is marked partial, and the row says why. |
| No probe value | The ledger holds counts only | A value that looks like a credential is removed before the commit. The chapter stops and reports it. |

## Review gate

- Every row in the report table has a before value, an after value and a date.
- The neuron table covers every live chunk that ran.
- The unreconciled gap is stated once, as FD-2 directs, and it is not explained away.
- Each stopped step and each open item is listed.
- No probe value appears in the ledger, a commit or a report.

## Out of scope

- Reconciling the translation neuron gap (FD-2).
- Releasing this package's code to `main`. The owner asks for that separately.
- Any further live step. A new chapter in a new package handles it.

## Verification

```bash
# Run from the repository root. Each measure uses the same command as F4, run again.
# The probe environment is sourced inside each command, and no value is printed.
```

Expected: the report table is complete, the neuron table is complete, and the open items and stopped steps are listed.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Record the results in `.plans/document-view-followup/run-ledger.md`.
- The chief of staff commits the ledger change as `docs(plans): record document view follow-up report`, and pushes it when the owner asks.
- Create no chapter branch and open no pull request.
