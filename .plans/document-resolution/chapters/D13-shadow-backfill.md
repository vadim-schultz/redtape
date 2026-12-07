---
name: Chapter D13 - shadow backfill and metrics
overview: "Enqueues every candidate, drains the queue in capped workflow runs, runs the group pass, and reports precision, recall, orphans, parity, spend and list latency against the gold set."
id: D13
depends_on: [D7, D12]
touches:
  - .plans/document-resolution/probes/
  - .plans/document-resolution/run-ledger.md
execution: chief-of-staff
isProject: false
---

# D13 - shadow backfill and metrics

**Depends on:** D7, D12 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D13, every candidate belongs to a live document (I1). The shadow list is measured against the gold set. The report holds every metric in the plan, and each metric names its query and its date.

## Read first

- 00-architecture.md: Decided, Pipeline. Read invariants I1, I2 and I8, and decision D-9.
- Open question O-5 in [gaps-and-decisions.md](../gaps-and-decisions.md): the thresholds that D14 uses.
- 01-rollout.md: Loop settings and the per-chapter gate.

## Coordination scope

**Add:**

- Probe scripts and their outputs in `.plans/document-resolution/probes/`

**Edit:**

- `.plans/document-resolution/run-ledger.md`

**Do not edit:**

- Any repository code. `./ci.sh` stays as it is.

## Work items

1. **Enqueue every candidate.** Call the D5 enqueue-all service through the discovery-ingest CLI from D6.
2. **Drain the queue in capped runs.** Start the resolve workflow in runs with a fixed cap. Stop when the neuron ledger cap or `DB_SOFT_LIMIT_BYTES` is reached.
3. **Run the group pass.** Run it after the drain completes (D12).
4. **Write the report.** Include these metrics:
   - pairwise precision and recall against the gold set.
   - the B-cubed score against the gold set.
   - the singleton share.
   - orphans, which must be 0 (I1).
   - the parity sample of 200 cards (I2).
   - group coverage.
   - neurons spent.
   - database growth.
   - list latency before and after the run.

Source `~/.config/redtape/probe.env` inside the single probe command only. Never print its values.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Orphans | Zero candidates lack a `document_member` row. | Any orphan fails the gate, and the chapter stops. |
| Parity | All 200 sampled singletons match their candidates. | A mismatch is reported with its candidate id. It is never hidden. |
| Spend | Spend stays under the cap. | A run that reaches the cap stops, and the report says so. |
| Storage | Database growth stays under `DB_SOFT_LIMIT_BYTES` with a margin. | A run that reaches the soft limit stops. |

## Review gate

- The report holds every metric, and each metric names its query and its date.
- Orphans are 0.
- Spend and database growth are within their limits.
- `./ci.sh` is unchanged, and it exits 0 on the loop branch.

## Out of scope

- The public switch. D14 owns it.
- Threshold changes. D7 owns them.

## Verification

```bash
# Run from the repository root. The probe env is sourced inside this one command.
set -a; . ~/.config/redtape/probe.env; set +a; python3 .plans/document-resolution/probes/shadow_report.py
./ci.sh
```

Expected: the report writes every metric to the probes folder and prints no credential value. `./ci.sh` exits 0.

## Refactor report

_Not applicable. The chief of staff runs this chapter. It runs the pipeline and writes a report, and it changes no code._

## Git workflow

- The chief of staff runs this chapter on the loop branch. Create no chapter branch.
- Commit the report and the ledger update on the loop branch, with the Conventional Commit `docs(plans): record shadow backfill metrics`.
- Do not push, and do not open a pull request.
