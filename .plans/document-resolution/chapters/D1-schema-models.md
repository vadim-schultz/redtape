---
name: Chapter D1 - schema and models
overview: "Adds the migration and the models for every resolution table, with the new document columns nullable or defaulted so that current code runs unchanged."
id: D1
depends_on: []
touches:
  - apps/api/alembic/versions/20261207_document_resolution.py
  - apps/api/app/models/document.py
  - apps/api/app/models/resolution.py
  - apps/api/app/models/__init__.py
  - apps/api/tests/test_document_resolution_models.py
execution: chapter-implementer
isProject: false
---

# D1 - schema and models

**Depends on:** none · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D1, the migration and the models exist for every resolution table. The new `document` columns are nullable or defaulted. Existing code runs unchanged.

## Read first

- 00-architecture.md: Decided, Data model. Read invariants I1, I3, I7 and I9.
- 01-rollout.md: Loop settings and the per-chapter gate.

## Coordination scope

**Add:**

- `apps/api/alembic/versions/20261207_document_resolution.py`
- `apps/api/app/models/resolution.py`
- `apps/api/tests/test_document_resolution_models.py`

**Edit:**

- `apps/api/app/models/document.py`: the new `document` columns only.
- `apps/api/app/models/__init__.py`: the exports of the new models.

**Do not edit:**

- `apps/api/app/features/resolution/`. D2 and D3 own it.
- Any existing Alembic revision.

## Work items

0. **Preflight.** Confirm that `tests/test_architecture.py` passes on the loop branch. Stop and report when it fails.
1. **Loop 1: round trip and candidate uniqueness.**
   - Red, happy: `test_resolution_rows_round_trip` writes one row to every new table and reads each row back unchanged.
   - Red, negative: `test_candidate_cannot_join_two_documents` expects an `IntegrityError` when a second `document_member` row uses an existing `candidate_id`.
   - Green: add the migration and the models in `models/resolution.py`. Add the new `document` columns as nullable or defaulted.
   - Refactor: keep the new models out of `models/document.py`, which holds 115 lines. Add one `enum_values` helper for all new enums.
2. **Loop 2: value bounds and self-merge.**
   - Red, happy: `test_confidence_at_bounds_is_stored` stores 0 and 1 without error. (Partner added at conversion, C-10.)
   - Red, negative: `test_confidence_outside_unit_interval_is_rejected` expects a rejected write and no row change.
   - Red, happy: `test_document_can_merge_into_another_live_document` sets `merged_into_id` to a different live document. (Partner added at conversion, C-10.)
   - Red, negative: `test_document_cannot_merge_into_itself` expects a rejected write and no row change.
   - Green: add the check constraints for `resolution_confidence` in [0, 1] and for `merged_into_id` not equal to `id`.
   - Refactor: define all constraints in one helper. Keep each model's constraint list in one place.
3. **Migration check.** The migration has one head. It upgrades, then downgrades and upgrades again. It shows no drift. `./ci.sh` runs this check in its migration step.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Round trip | `test_resolution_rows_round_trip` | Not applicable. The round trip has no invalid input. |
| Candidate uniqueness | Test that a candidate joins one document (see loop 1) | `test_candidate_cannot_join_two_documents` |
| Confidence bounds | `test_confidence_at_bounds_is_stored` | `test_confidence_outside_unit_interval_is_rejected` |
| Self-merge | `test_document_can_merge_into_another_live_document` | `test_document_cannot_merge_into_itself` |
| Migration | `./ci.sh` migration step passes | The step fails on a second head, a failed downgrade or drift. |

## Review gate

- The migration has one head. No existing revision changed.
- `./ci.sh` exits 0. Its migration step passes.
- The new `document` columns are nullable or defaulted.
- No file in `apps/api/app/features/` changed.

## Out of scope

- Resolver logic, repositories and services. D2, D3 and D4 own them.
- The API and the cards. D8 and D9 own them.
- Seed data. D4 owns it.

## Verification

```bash
# Run from the repository root.
(cd apps/api && uv run pytest tests/test_document_resolution_models.py -q)
./ci.sh
```

Expected: the new model tests pass. `./ci.sh` exits 0, and its migration step reports a single head with no drift.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d1`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
