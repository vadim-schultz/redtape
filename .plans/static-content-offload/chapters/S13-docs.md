---
name: Chapter S13 - Documentation
overview: "The deployment checklist, the scheduled-jobs page and a new runbook describe the storage limits, the expand and contract steps, the backfill and the sweep, so an operator can run the cutover from the docs."
id: S13
depends_on: [S0, S9, S10, S11]
touches:
  - docs/operations/deployment-checklist.md
  - docs/operations/scheduled-jobs.md
  - docs/operations/static-content-runbook.md
  - apps/api/tests/test_deployment_checklist.py
execution: chapter-implementer
isProject: false
---

# S13 - Documentation

**Depends on:** S0, S9, S10, S11 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S13, an operator can read the runbook and run the cutover. The runbook states the storage limit, the expand and contract order, the backfill and verify commands, the stop conditions, the sweep, the retention windows and the bucket backup. The checklist and the scheduled-jobs page point to the runbook. The checklist keeps its `DB_SOFT_LIMIT_BYTES` rule.

This chapter ships before R1 (P-2), so the runbook is in the release. The runbook describes the steps before they run.

## Read first

- `00-architecture.md`: the whole file, and Decided (the cutover order).
- `01-rollout.md`: Live gates.
- `docs/operations/deployment-checklist.md`, around line 98: the soft limit rule.
- `docs/operations/scheduled-jobs.md`: the caps of Class A and Class B operations.

## Coordination scope

**Add:**

- `docs/operations/static-content-runbook.md`.

**Edit:**

- `docs/operations/deployment-checklist.md`: link the runbook. Add the R2 cap check and the verify command to the checklist. Keep the soft limit rule.
- `docs/operations/scheduled-jobs.md`: list the static content maintenance workflow and its caps.
- `apps/api/tests/test_deployment_checklist.py`: update only if the checklist test pins a line that this chapter changes.

**Do not edit:**

- Any code under `apps/api/app/` or `apps/api/scripts/`.

## Work items

1. **Write the runbook.** Use the sections: purpose, limits, the expand step (R1), the live backfill and verify (S12), the contract step (R2), the reclaim (S15), the sweep, the retention windows, the backup and the stop conditions. Each step names its command and its expected output.
2. **Update the checklist.** Add the link to the runbook and the new checks. Do not remove the soft limit rule.
3. **Update the scheduled-jobs page.** Add the maintenance workflow and its caps.
4. **Check the docs test.** Run `test_deployment_checklist.py`. Update it only when it pins a line that the edit changed.

This chapter has no TDD loop. It is documentation, so it has no failure mode to test. The existing checklist test must keep passing.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Deployment checklist test | `test_deployment_checklist.py` passes after the edit | Not applicable. Documentation only, so the TDD rule for docs applies. |

## Review gate

- The runbook names each command and each stop condition listed in `01-rollout.md`.
- The checklist keeps `DB_SOFT_LIMIT_BYTES` and its 475 MB value.
- The links resolve in the repository.
- `./ci.sh` passes.

## Out of scope

- The numbers from S0. The S15 re-measure updates them after the reclaim.
- Code changes. S9, S10 and S11 own them.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. REQUIRE_DB=0 uv run pytest tests/test_deployment_checklist.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow run passes. `./ci.sh` exits 0.

## Refactor report

_No refactor needed. Documentation only._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s13`.
- Commit the change in one commit, after the docs check passes.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
