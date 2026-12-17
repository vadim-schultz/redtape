---
name: Chapter S11 - Orphan sweep, read cache, retention and bucket backup
overview: "A sweep removes unreferenced blobs past a grace period, reads of R2 are cached, retention windows for claims, mentions and edges become configurable with no default deletion, and a second-bucket backup copies kinds that cannot be re-fetched."
id: S11
depends_on: [S1]
touches:
  - apps/api/app/shared/static_content/sweep.py
  - apps/api/app/shared/static_content/read_cache.py
  - apps/api/app/shared/static_content/store.py
  - apps/api/app/features/discovery/services/retention.py
  - apps/api/app/features/discovery/repositories/retention.py
  - apps/api/scripts/sweep_static_content.py
  - apps/api/scripts/static_content_backup.py
  - .github/workflows/static-content-maintenance.yml
  - apps/api/tests/test_static_content_sweep.py
execution: chapter-implementer
isProject: false
---

# S11 - Orphan sweep, read cache, retention and bucket backup

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S11, four mechanisms exist, each with tests:

- The sweep deletes a blob that no pointer references, when the blob is older than the grace period.
- A read cache answers repeated reads of one blob without a second R2 read.
- The retention windows for claims, mentions and edges are configurable. The default is no deletion, until the owner sets a value (D-10).
- A backup copies the kinds that cannot be re-fetched to a second bucket (D-7).

## Read first

- `00-architecture.md`: Decided (read path, D-5), Invariants INV-1, INV-8.
- `01-rollout.md`: Parallel batches (batch 2, no migration), Per-chapter gate.
- `apps/api/app/features/discovery/services/retention.py` and `repositories/retention.py`: the existing prune job for fetch logs and events (180 days).
- `.github/workflows/`: the existing scheduled workflows, for the pattern.

## Coordination scope

**Add:**

- `apps/api/app/shared/static_content/sweep.py`: the orphan sweep.
- `apps/api/app/shared/static_content/read_cache.py`: the read cache.
- `apps/api/scripts/sweep_static_content.py`: the entry point for the sweep.
- `apps/api/scripts/static_content_backup.py`: the second-bucket copy.
- `.github/workflows/static-content-maintenance.yml`: the scheduled run of the sweep and the backup.
- `apps/api/tests/test_static_content_sweep.py`.

**Edit:**

- `apps/api/app/shared/static_content/store.py`: wire the read cache into `StaticContentStore.get`.
- `apps/api/app/features/discovery/services/retention.py` and `repositories/retention.py`: add the claim, mention and edge windows. Each window is optional and unset by default.

**Do not edit:**

- Any route or model file. The sweep reads the pointer columns by name, from the architecture's list.
- `apps/api/alembic/`. This chapter adds no migration.

## Work items

1. **Red.** Write the tests in `test_static_content_sweep.py`:
   - Happy: `test_sweep_deletes_unreferenced_blob_older_than_grace`. An orphan blob past the grace period is deleted.
   - Negative: `test_sweep_keeps_referenced_blob_and_young_orphan`. A referenced blob stays. A young orphan stays.
   - Happy: `test_cached_read_skips_second_r2_get`. A second read of one key makes no second get.
   - Negative: `test_retention_with_no_window_deletes_nothing`. With the windows unset, the retention run deletes no claim, mention or edge row.
   - Run the file and confirm all tests fail for the missing behaviour.
2. **Green.** Write the sweep as a function over the reference set and the object listing. Write the cache as a small mapping with a size limit. Add the window arguments to the retention service. The backup and the workflow have no test of their own in this chapter. The review gate checks them. Make the tests pass.
3. **Refactor.** The sweep and the retention each walk rows in batches. If they share a walk, extract it. Check the branch count of `retention.py` after the window arguments are added, and extract a helper per window. Re-run the tests after each step.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Sweep | `test_sweep_deletes_unreferenced_blob_older_than_grace` | `test_sweep_keeps_referenced_blob_and_young_orphan` |
| Read cache | `test_cached_read_skips_second_r2_get` | Not applicable (a miss is a normal read) |
| Retention windows | Not applicable (see the negative test) | `test_retention_with_no_window_deletes_nothing` |

## Review gate

- Every loop has a happy and a negative test, except the cache loop, which has a happy test only and is marked so.
- The sweep deletes nothing that a pointer references.
- The retention windows default to unset. The owner sets them (D-10).
- The backup copies to the second bucket only. It writes nothing to the primary bucket.
- The workflow runs on a schedule and on demand. It holds no credential value in the file.
- `./ci.sh` passes.

## Out of scope

- The window values. The owner sets them (D-10).
- The second bucket itself. The owner creates it (D-7).
- The backfill and the verify command. S9 owns them.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. REQUIRE_DB=0 uv run pytest tests/test_static_content_sweep.py tests/test_static_content_store.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports the new tests passed, and the S1 store tests still pass. `./ci.sh` exits 0.

## Refactor report

- **Shared walk.** None extracted. The retention walk repeats a delete per table and stops at the first batch that is not full. The sweep reference read pages on the storage key and yields key lists. The cursor and the result type differ, so one shared helper would have one caller per shape.
- **Branch count, `services/retention.py`.** Before: one arm, the `is_full` stop in the walk. After the window arguments, first draft: four arms (three `is None` guards and the stop). After the refactor: one arm (the stop in the walk). Unset windows leave the table list by a filter, not by an arm.
- **Deviation from the work item.** The work item asks for one helper per window. The three windows share one shape, so one helper takes the model and the cutoff. A helper per window would repeat the guard three times, which is the duplicated-code smell.
- **Other smells applied.** `retention.py` (repository): `PruneBatch` counts the windowed rows in one field. `sweep.py`: `plan_orphans` derives the kept counts from the set difference, so the verdict enum is gone.
- **Narrow suite.** `tests/test_static_content_sweep.py`, `tests/test_static_content_store.py` and `tests/test_discovery_retention.py`: green after each step.
- **Data-design re-check (after S2 integrated).** Smells found: none in the containing entities. `delete_orphans` gained one branch, the re-check before each delete. Refactor gate: no change needed for this step.

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s11`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
