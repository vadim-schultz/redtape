---
name: Chapter L4 - Extend
overview: "Load the municipalities and sources that the owner accepted after E1 and E3."
id: L4
depends_on: [R3, E1]
touches: []
execution: chief-of-staff
isProject: false
---

# L4 - Extend

**Depends on:** R3, E1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

**Provisional.** The scope depends on results that do not exist yet. Before this chapter starts, the chief of staff
revises it with those results and shows the user the change.

## Goal

The accepted municipal services are loaded and linked, and the run ledger records the new sizes and coverage.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants. If this chapter and the architecture disagree, the
  architecture wins.
- The reports of E1 and E3, and O-7.

## Coordination scope

**Add:**

- None.

**Edit:**

- None.

**Do not edit:**

- Code. A new source gets its own chapter first.

## Work items

1. Confirm the owner's choice after E1. When the choice is "neither", record it and close this chapter.
2. Ask for a go-ahead that states the request count, the expected rows and the expected model spend.
3. Crawl, harvest, name, link, describe and translate with the commands of L2 and L3.
4. Report coverage, sizes and spend.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Load | The new counts match the E1 extrapolation in order of magnitude | A large difference or an API refusal: stop and report. |

## Review gate

- The ledger holds the go-ahead before the first write.

## Out of scope

- New source crawlers.

## Verification

```bash
# Run from the repository root. Read-only. Define pick and ro_sql of L1 first.
ro_sql "SELECT source, count(*) FROM catalogue_service GROUP BY source"
```

Expected: the counts of the report.

## Refactor report

_no refactor needed: this chapter changes no code._

## Git workflow

- Create no chapter branch. The chief of staff works from a clean checkout of `main`.
- Commit no code. Record the result in the run ledger only.
- Do not push, and do not open a pull request.
