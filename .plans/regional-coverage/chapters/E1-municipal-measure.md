---
name: Chapter E1 - Municipal measurement
overview: "Measure what district-level crawls add before anyone decides on all municipalities."
id: E1
depends_on: [L2]
touches: []
execution: chief-of-staff
isProject: false
---

# E1 - Municipal measurement

**Depends on:** L2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

**Provisional.** The scope depends on results that do not exist yet. Before this chapter starts, the chief of staff
revises it with those results and shows the user the change.

## Goal

The owner has figures for what municipal services add: new records, new service keys, new item names and new required
entries, and the number of requests that a full crawl needs.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I5 and I6. If this chapter and the architecture disagree, the
  architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): O-5 and O-7.
- The report of L2.

## Coordination scope

**Add:**

- None in the repository. The script and its output stay in `~/redtape-probes/regional-coverage/E1/`.

**Edit:**

- None.

**Do not edit:**

- Every file of the repository. Production data stays unchanged.

## Work items

1. Ask the owner for a go-ahead for the requests to PVOG. State the number: about 400 district-level crawls, each with
   one or more pages. Use the request spacing of the crawler and no identifying contact data.
2. Crawl to local files only. Start with 10 districts from at least 3 states, then extrapolate the requests.
3. Compare record ids, service keys, item names and required entries with the L2 load.
4. Report the figures and a recommendation: all districts, all 10,800 municipalities, or neither. Ask the owner.
5. Suggest that the owner asks PVOG support about bulk access before a full municipal crawl.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Measurement | A table of new records, keys, names and entries for the sample | The API refuses or slows: stop and report. Do not work around it. |

## Review gate

- No production write happened.
- The report states the sample and the extrapolation.

## Out of scope

- Loading municipal services. L4 owns it.

## Verification

```bash
# Run from the repository root.
ls ~/redtape-probes/regional-coverage/E1/
git status --short
```

Expected: the probe output exists, and the repository has no change.

## Refactor report

_no refactor needed: this chapter changes no code._

## Git workflow

- Create no chapter branch. The chief of staff works from a clean checkout of `main`.
- Commit no code. Record the result in the run ledger only.
- Do not push, and do not open a pull request.
