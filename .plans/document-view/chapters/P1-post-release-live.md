---
name: Chapter P1 - Post-release live steps
overview: "Runs the live steps after the release, in order: the backfill, the translation drain, the summary sample and synthesis, the evidence and document drains, and the category re-extraction and apply. Each run records its neuron cost."
id: P1
depends_on: ["R1"]
touches: []
execution: chief-of-staff
isProject: false
---

# P1 - Post-release live steps

**Depends on:** R1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After P1, the live data holds the new fields. The card text is in the columns, and the translation coverage for en, pl, ro and ru is at least 98% (D-9). The summaries are reviewed and the synthesis has run. The category re-extraction has run and its codes are applied. The ledger holds a before and after report.

## Read first

- [00-architecture.md](../00-architecture.md): D-9 and I6.
- [01-rollout.md](../01-rollout.md): the per-chapter gate and the probe rules.
- `docs/operations/translation-engines.md`, as updated by D1. Check which translation engine is live and its allowance before the drain. The engine allowance changes over time, so read the live value.
- C-9: K6 is a step in this chapter, not a chapter of its own.

## Coordination scope

The chief of staff runs every step. No implementer runs this chapter. The ledger is the only file it writes.

## Work items

The steps run in this order. Each step has its own command. The probe environment is sourced inside each command only, and no value is printed.

1. **L1 backfill.** Copy the card text from object storage into the columns, once. Record the row count.
2. **Translation enqueue and drain.** Enqueue all candidates for en, pl, ro and ru, then the gaps for tr and uk. Drain in batches. Record the neurons per run.
3. **Summary sample and synthesis.** Review 100 document summaries for faithfulness. The gate is 90% faithful (O-7). Below the gate, do not run S2 at scale. Then run S2 on the documents that need rung 2. Record the neurons.
4. **L3 and L4 drains.** Drain the document units and the evidence units. Record the neurons.
5. **K6 re-extraction and K2 apply.** Re-extract the pages with no document (51 pages by the database count, owner decision 2026-12-10; about 50 neurons each). Then run K2's apply, after its dry-run count is recorded. Record the neurons.
6. **Recompute.** Recompute the document ratings and category coverage.
7. **Report.** Record the before and after values for: category coverage (today 266 of 4,918 candidates), documents at a rating of 0.5 or higher (today 6.4%), translation coverage per locale (target at least 98%), and the database size against the soft limit.

Each step stops when it reaches the neuron cap read live from the configuration. The cap is never reused from an earlier run. A stopped step records its partial count and does not resume on its own. The owner decides when to continue.

No TDD loop applies. These are live steps (C-13).

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Coverage | Each locale reaches at least 98% | A locale below 98% is recorded with its count, and the owner decides whether to continue. |
| Summary sample | At least 90 of 100 summaries are faithful | Below 90, S2 does not run at scale. |
| Neuron cap | Each run stays under the cap read live | A run that reaches the cap stops, records its partial count, and does not resume alone. |

## Review gate

- Each step has a neuron count in the ledger.
- The before and after report is complete.
- No probe value appears in the ledger.

## Out of scope

- Changes to code. Any fix is a new chapter in a new package.
- The follow-up items listed in the architecture: group labels, the suggestion prompt, the checklist, list latency and the description trim (D-5).

## Verification

```bash
# Run from the repository root. One command per step. The probe environment is sourced inside each command.
set -a; . ~/.config/redtape/probe.env; set +a; <step command with its neuron cap read live>
```

Expected: each step records its count and its neuron cost in the ledger. The report at step 7 is complete.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Record the results in `run-ledger.md`. After the release, ledger changes go through a docs branch from `origin/main`, as the package itself did (O-1). The chief of staff commits them with `docs(plans): record document view post-release run`.
- Create no chapter branch and open no pull request.
- Do not push except the ledger commit, which the chief of staff makes only when the owner asks for it.
