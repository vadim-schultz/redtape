---
name: Chapter K2 - PVOG crosswalk backfill script
overview: "Adds a script that applies the crosswalk's mapped leaves to PVOG mentions, dry run by default."
id: K2
depends_on: ["K0"]
touches: ["apps/api/scripts/", "apps/discovery-ingest/discovery_ingest/pvog/", "apps/api/tests/scripts/test_pvog_crosswalk_backfill.py"]
execution: chapter-implementer
isProject: false
---

# K2 - PVOG crosswalk backfill script

**Depends on:** K0 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After K2, a script applies the `mapped` leaves of the PVOG crosswalk to PVOG mentions. It sets `category_codes` and `direct_category_confidence`. It is a dry run by default and writes only with an explicit apply flag. Leaves in state `review` are never applied. A rerun changes nothing. Production runs belong to P1.

## Read first

- [00-architecture.md](../00-architecture.md): I5 does not bind this chapter. D-10 does.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- K0's measured share of leaves that are `mapped` and `review` sets the expected update count.
- `apps/discovery-ingest/discovery_ingest/pvog/` holds the crosswalk the script reads.

## Coordination scope

**Add:**

- The backfill script in `apps/api/scripts/` (new, for example `backfill_pvog_category_codes.py`)
- `apps/api/tests/scripts/test_pvog_crosswalk_backfill.py` (new)

**Edit:**

- `apps/discovery-ingest/discovery_ingest/pvog/` (only to read the crosswalk, or to expose one read function)

**Do not edit:**

- `apps/api/app/features/discovery/` (K1 and K4 own it).
- The crosswalk data file's `review` rows. Only the reviewed state changes, and that is a human step.

## Work items

1. **Loop 1: map the mapped leaves.**
   - Red, happy: `test_backfill_maps_a_leaf_to_category_codes` asserts that a `mapped` leaf sets `category_codes` and the confidence.
   - Red, negative: `test_review_state_leaf_is_not_applied` asserts that a `review` leaf leaves the mention unchanged.
   - Green: a pure planner that turns leaves and mentions into update rows. The script executes the rows.
   - Refactor: extract `_plan_updates(rows)` as a pure function. The script's main is a short sequence: load, plan, report, and apply only when asked.
2. **Loop 2: dry run and rerun.**
   - Red, happy partner (added at conversion): `test_apply_mode_writes_the_mapped_codes` asserts that the apply flag writes the planned rows. This partner is not in the plan.
   - Red, negative: `test_dry_run_writes_nothing` asserts that the default run writes no row.
   - Red, negative: `test_rerun_is_idempotent` asserts that a second apply run changes no row.
   - Green: the default is dry run. Apply writes in one transaction. Skip rows whose values already match.
   - Refactor: the write step takes the planned rows and nothing else. Walk the audit over the script module.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Mapping | `test_backfill_maps_a_leaf_to_category_codes` | `test_review_state_leaf_is_not_applied` |
| Dry run and rerun | `test_apply_mode_writes_the_mapped_codes` (partner, added at conversion) | `test_dry_run_writes_nothing`, `test_rerun_is_idempotent` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The default invocation writes nothing. This is checked by the dry-run test.
- The script prints counts only, never mention text.

## Out of scope

- Running the apply against production: P1, after the dry-run counts are recorded.
- Calibrated confidence: K4.

## Verification

```bash
cd apps/api && uv run pytest tests/scripts/test_pvog_crosswalk_backfill.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-k2` on branch `feat/document-view-k2` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
