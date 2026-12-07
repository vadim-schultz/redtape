---
name: Chapter D0 - baseline, gold set and measurements
overview: "Measures the candidate pool, builds the gold sample and measures recall at k=10 before any schema or code change."
id: D0
depends_on: []
touches:
  - .plans/document-resolution/probes/
  - .plans/document-resolution/run-ledger.md
execution: chief-of-staff
isProject: false
---

# D0 - baseline, gold set and measurements

**Depends on:** none · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D0, the run ledger holds the baseline numbers. It also holds a gold set of about 400 titles with hard negatives, and the recall at k=10 on same-document pairs. Each number names its query and its date. D0 changes no repository code.

## Read first

- 00-architecture.md: Purpose, and invariants I8 and I11. The probes must respect the neuron budget and the production-access rule.
- 01-rollout.md: Loop settings and the per-chapter gate.

## Coordination scope

**Add:**

- Probe scripts and their outputs under `.plans/document-resolution/probes/`.

**Edit:**

- `.plans/document-resolution/run-ledger.md`: the D0 status and the baseline numbers.

**Do not edit:**

- Any path under `apps/`, `docs/` or `.github/`. D0 writes no repository code.

## Work items

1. **Measure the baseline.** Count the candidates. Count the distinct normalized titles, and the share that the top N titles cover. Count the jurisdictions. Measure the mention and edge-degree distributions. Measure the embedding coverage for each locale. Measure the database size against `DB_SOFT_LIMIT_BYTES`. Measure the neuron headroom against the ledger cap. Save each query in the probes folder, with its run date.
2. **Build the gold sample.** Draw about 400 titles. Stratify them by jurisdiction and category. Include hard negatives: sibling documents, and "Antrag auf ..." pairs. Pre-label the clusters offline. Mark every label "unverified" (O-1).
3. **Measure recall at k=10.** For each same-document pair, check whether the other title appears in the top 10 neighbors. Use the current `candidate_embedding` vectors for locale `de`. Record the recall against the O-2 threshold of 0.90.
4. **Estimate the ambiguous band.** Count the candidate pairs in cosine bands of width 0.05 across the full range. D7 uses these counts to choose the floor and accept levels.
5. **Record the results.** Write one ledger line for each metric. Each line names its query file and its run date.

Run each production read in a single command. Source `~/.config/redtape/probe.env` inside that command only. Never print its values. Never source it before `./ci.sh` or pytest.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Each metric names its query and date | Every baseline line in the ledger names a probe file and a run date. | A metric with no query or date fails the review gate. |
| Unreachable production source | The production read succeeds, and the probe records the counts. | An unreachable source records "unreached". The probe never records a guessed value. |

## Review gate

- Every metric in the ledger names its query file and its run date.
- The gold sample file lists each title with its jurisdiction, category and label status.
- No value from `probe.env` appears in any file, log or ledger line.
- The diff touches only `.plans/document-resolution/`.

## Out of scope

- Schema, code and thresholds. D1, D4 and D7 own them.
- The choice of adjudicator model. D7 owns it.

## Verification

```bash
# Run from the repository root. The probe name is set by work item 1.
git diff --stat main -- ':!.plans/document-resolution'
set -a; . ~/.config/redtape/probe.env; set +a; python3 .plans/document-resolution/probes/baseline_probe.py
```

Expected: the first command prints nothing, because no code path changed. The second command writes its metrics to the probes folder and prints no credential value.

## Refactor report

_Not applicable. D0 writes no code, so the refactor gate does not apply._

## Git workflow

- The chief of staff runs this chapter on the loop branch. Create no chapter branch.
- Commit the probe outputs and the ledger update on the loop branch, with the Conventional Commit `docs(plans): record document resolution baseline`.
- Do not push, and do not open a pull request.
