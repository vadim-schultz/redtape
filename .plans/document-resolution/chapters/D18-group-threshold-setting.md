---
name: Chapter D18 - group threshold setting
overview: "Makes the group threshold a setting with a calibrated default of 0.80, used by the group pass and its operator script, so that a re-run keeps the calibrated groups."
id: D18
depends_on: [D12, D17]
touches:
  - apps/api/app/config.py
  - apps/api/app/features/resolution/dependencies.py
  - apps/api/app/features/resolution/services/groups.py
  - apps/api/scripts/resolve_groups.py
  - apps/api/tests/features/resolution/services/
  - apps/api/tests/test_config_resolution.py
execution: chapter-implementer
isProject: false
---

# D18 - group threshold setting

**Depends on:** D12, D17 · **Decision:** owner, 2026-12-08 ("set the threshold so that about 80% of documents are in a group; a working mechanism to improve upon")

## Goal

After D18, the group threshold is the setting `resolution_group_threshold`, default 0.80. The group pass and `resolve_groups` read it, so a re-run keeps the calibrated groups. The default 0.80 gives 82% of production documents in a group (measured 2026-12-08 on 3,894 documents; the table is in the run ledger).

## Work items

1. **Loop 1: the setting.** Red, happy: `test_group_threshold_defaults_to_eighty_hundredths`. Red, negative: `test_group_threshold_at_or_above_the_accept_is_rejected` (the pass already refuses it; the setting must refuse it at config parse too). Green: add `resolution_group_threshold: float = 0.80` (bounded to the open interval from 0 to 1) and the validator that it lies below `resolution_accept`.
2. **Loop 2: the pass uses the setting.** Red, happy: `test_group_pass_uses_the_configured_threshold` (a pair at 0.85 links, a pair at 0.78 does not, with the default setting). Red, negative: `test_group_pass_with_no_threshold_does_not_fall_back_to_the_merge_floor`. Green: `build_policy` passes the setting to `GroupPass`; the operator script builds the pass from the same setting.
3. Refactor: one helper for the threshold read, shared by the service and the script.

## Review gate

- No other behaviour changes. Existing group tests pass unchanged, apart from fixtures that set the threshold explicitly.
- The config test covers the new field's bounds.
- The full gate exits 0 on the chapter branch after the loop-head merge.

## Refactor report

_To be written by the implementer._

## Git workflow

- Base the chapter branch on `origin/main` (the release is merged).
- Commit the red tests first, then the green change, then the refactor.
- Run the full gate under the shared lock, and report the exit line.
- Do not push, and do not open a pull request.
