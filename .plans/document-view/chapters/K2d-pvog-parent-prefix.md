---
name: Chapter K2d - Match the PVOG parent by its contract prefix
overview: "Stored PVOG parent codes have seven digits, and the contract lists three-digit source parents. The harvest gate compares the first three digits of the stored parent, so the path-aware backfill can match mentions."
id: K2d
depends_on: ["K2b"]
touches: ["apps/api/scripts/pvog_source_path.py", "apps/api/tests/scripts/test_pvog_source_path.py", "apps/discovery-ingest/discovery_ingest/pvog/category_mapping.py", "apps/discovery-ingest/tests/test_machine_crosswalk.py"]
execution: chapter-implementer
isProject: false
---

# K2d - Match the PVOG parent by its contract prefix

**Depends on:** K2b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After K2d, a PVOG path whose stored parent code has the contract's source-parent prefix maps to its leaf's categories, under the harvest rule. The current rule compares the full seven-digit parent with three-digit contract codes, so it matches nothing.

The owner decision (2026-12-11): compare the first three digits. The check does not identify a category by itself. Categories come from the leaf, and the parent only gates the match. The contract shares each three-digit parent across two to four categories, which is why the leaf stays the source of category assignment.

Offline figures from the production stored parents, read on 2026-12-11, with the gate at three digits: 1,893 of 6,027 mentions match, 25 fail the parent check, 142 have a leaf that is not mapped, and 3,967 have no path. The exact seven-digit gate matches 0. The dry run after the merge must reproduce these numbers.

## Read first

- [K2b](K2b-pvog-path-aware-backfill.md): the harvest rule and the path-aware backfill.
- `apps/api/scripts/pvog_source_path.py`: `mapped_leaf_for_path` and `_parent_is_source`.
- The contract, `apps/api/app/shared/taxonomy/category_contract_v1.json`: each category's `source_parent_codes` are three digits.

## Coordination scope

**Edit:**

- `apps/api/scripts/pvog_source_path.py` (the parent gate compares the first three digits of the stored parent with the contract's source parents; no other change)

**Add:**

- `apps/api/tests/scripts/test_pvog_source_path.py` (new: the two Loop 1 tests)

**Do not edit:**

- `apps/api/scripts/backfill_pvog_category_codes.py`, `apps/api/scripts/backfill_pvog_category_rollback.py` and the K2c backup files. K2c owns them.
- The contract JSON. The contract stays as it is.
- Any migration. K2d changes no schema.

## Work items

1. **Loop 1: the parent gate by prefix.**
   - Red, happy: `test_seven_digit_parent_maps_by_its_contract_prefix` builds a path with parent `1070000`, and a leaf whose category has source parent `107`. It asserts that `mapped_leaf_for_path` returns that leaf. It fails on the current code, which returns `None`.
   - Red, negative: `test_prefix_of_another_category_does_not_map_the_leaf` first asserts the happy case maps, so the test cannot pass on an empty result. Then it builds a path with parent `1060000` (prefix `106`, a source parent of `taxes-and-finance` only) and the same leaf. It asserts that the result is `None`. The positive anchor is what makes it red on the current code.
   - Green: compare `parent_code[:3]` with the contract's source parents. Keep the three-digit width in one named constant, derived from the contract, not written inline.
   - Refactor: name the prefix helper. Walk the audit over `pvog_source_path.py`: one concern per function, no boolean parameters, and no duplicate of the K2b gate.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Parent gate | `test_seven_digit_parent_maps_by_its_contract_prefix` | `test_prefix_of_another_category_does_not_map_the_leaf` |

## Review gate

- Both Red tests fail for the stated reason before the Green change.
- The Green change touches only `pvog_source_path.py`. The contract JSON is unchanged.
- The offline check on the production figures stays as stated above. The chief runs the read-only dry run after the merge.

## Out of scope

- Applying the backfill. The apply is a P1 step, and it needs the owner's go.
- Categories for the 3,967 mentions with no path, and for the 142 whose leaf is not mapped.
- The contract's shared parents. They are a data question for the owner, not for this chapter.

## Verification

```bash
cd apps/api && uv run pytest tests/scripts/test_pvog_source_path.py tests/scripts -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow run passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

- Loop 1 (API parent gate in `pvog_source_path.py`): refactor `c3a1a34e` named the source-parent prefix helper. The module is 63 lines, with no branch chains and no boolean parameters.
- Loop 2 (harvest gate in `category_mapping.py`): refactor `2c855db9` extracted `_evidence` and `_source_parent_of`.
- Left open, for the chief: `_evidence` takes `leaf_code` separately from `path.leaf_code`, which is redundant, and it is kept for type narrowing. `SOURCE_PARENT_DIGITS = 3` is a literal, not derived from the contract. Deriving it needs the contract loader in a pure module, so it stays a literal.

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-k2d` on branch `feat/document-view-k2d` from the loop head.
- Commit the red tests first, then the green change, then the refactor.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.

## Chief decisions (2026-12-12)

- The harvest gate in discovery-ingest, `MachineCrosswalk._parent_is_source` in `pvog/category_mapping.py`, has the same bug. It compares the full seven-digit parent with the three-digit source parents. The owner's rule applies to both sides, so the harvest gate gets the same three-digit comparison. Backfill and harvest then agree.
- The discovery-ingest change is a second loop, Loop 2, with its own red and green tests in `apps/discovery-ingest/tests/test_machine_crosswalk.py`. Use seven-digit parents in the tests. Keep the existing oracle parity test.
- The two added touches are the discovery-ingest gate and its test. Nothing else is in scope.
