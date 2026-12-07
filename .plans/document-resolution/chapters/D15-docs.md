---
name: Chapter D15 - docs
overview: "Writes the document resolution runbook, updates the two operations pages that describe candidates and discovery, and adds the suite to the plans index."
id: D15
depends_on: [D11, D12]
touches:
  - docs/operations/document-resolution.md
  - docs/operations/candidate-view.md
  - docs/operations/discovery-layer.md
  - .plans/README.md
execution: chapter-implementer
isProject: false
---

# D15 - docs

**Depends on:** D11, D12 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D15, the runbook `docs/operations/document-resolution.md` covers the queue, the workflow, every variable the code reads, the thresholds and the rollback. The two existing operations pages describe the new model. The plans index lists this suite.

## Read first

- 00-architecture.md: all sections. Read decision D-13 for the rollback.
- 01-rollout.md: Loop settings.
- The calibration values in `apps/api/app/features/resolution/data/calibration_v1.json` and the D14 thresholds.

## Coordination scope

**Add:**

- `docs/operations/document-resolution.md` (new runbook)

**Edit:**

- `docs/operations/candidate-view.md`: describe that the list reads documents when the flag is set.
- `docs/operations/discovery-layer.md`: replace the dormant-table statement with the resolution pipeline.
- `.plans/README.md`: add one entry for this suite, with the same shape as the other entries.

**Do not edit:**

- Code, workflows and `ci.sh`.

## Work items

This chapter writes documents. It follows no TDD loop, because the docs-only rule in the TDD rule applies (see the chapter's tests below).

1. **Write the runbook.** Use these sections:
   - the queue: `resolution_task`, its leases and its states.
   - the workflow: `discovery-resolve.yml`, its schedule and its inputs.
   - variables: every variable that the code reads.
   - thresholds: the values in `calibration_v1.json` and the D14 thresholds.
   - rollback: set `VITE_DOCUMENTS_SOURCE` to `candidates` (D-13).
2. **Update the operations pages.** Change the two pages as listed in the coordination scope.
3. **Add the index entry.** Give the suite a folder link, a short description and its status.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Variables | The list of variables in the runbook matches the names that the code reads. Check with `grep` over `apps/api` and `apps/discovery-ingest`. | A variable that the code reads but the runbook omits fails the check. |
| Links | Every relative link in the four files resolves to a file in the repository. | A dead link fails the check. |

## Review gate

- Every variable that the code reads appears in the runbook.
- No link is dead.
- No value of a secret appears in the runbook.
- `./ci.sh` exits 0.

## Out of scope

- Code and workflows. D4 to D6 and D11 own them.
- The cutover itself. D14 owns it.

## Verification

```bash
# Run from the repository root.
grep -rhoE "os\.environ(\.get)?\(\"[A-Z_]+\"|getenv\(\"[A-Z_]+\"" apps/api/app apps/discovery-ingest/discovery_ingest | sort -u
./ci.sh
```

Expected: the grep lists each variable the code reads. Every one of them appears in the runbook. `./ci.sh` exits 0.

## Refactor report

_Not applicable. This chapter writes documents only._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d15`.
- Commit the documents in one commit with the Conventional Commit `docs(operations): add document resolution runbook`.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
