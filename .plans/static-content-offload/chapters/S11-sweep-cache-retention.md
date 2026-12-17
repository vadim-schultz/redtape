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

- The sweep deletes a static blob that no pointer references, when the blob is older than the grace period. The sweep reads a bucket listing from a file that an operator writes. The object store port has no list operation (chief decision B1).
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

## Operator listing (decision B1)

The sweep reads a listing file. An operator writes the file. The sweep never lists the bucket itself.

The file is JSON Lines. Each line is one object:

```json
{"key": "translations/v1/cand/de/title/abc.json", "size": 812, "last_modified": "2026-11-01T00:00:00Z"}
```

- `key`: a non-empty string.
- `size`: an integer, zero or more.
- `last_modified`: an RFC 3339 timestamp with an offset. A timestamp without an offset is refused.
- The file holds no credential.

The operator command is named in the docstring of `apps/api/scripts/sweep_static_content.py`:

```bash
aws s3api list-objects-v2 --endpoint-url "$OBJECT_STORE_ENDPOINT_URL" --bucket "$OBJECT_STORE_BUCKET" \
  --query 'Contents[].{key: Key, size: Size, last_modified: LastModified}' --output json \
  | jq -c '(. // [])[]' > listing.jsonl
```

Set `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_DEFAULT_REGION=auto` first. The command reads them from the environment.

Rules for the run:

- The run reads the whole listing before it reads any pointer row. A bad line stops the run and names the line. No pointer is read, and no blob is deleted.
- Only keys under the static kinds are candidates: `translations/`, `catalogue-payload/`, `catalogue-description/` and `discovery/`. Other keys are counted as outside the static kinds and left alone.
- `--listing` is required. `--grace-days` is required, with a minimum of one day.
- `--apply` is off by default. Without it, the run prints the plan and deletes nothing.

The workflow sweep job runs two steps in one job. The first step writes `$RUNNER_TEMP/listing.jsonl` with the command above. Its credentials come from `secrets.OBJECT_STORE_ACCESS_KEY_ID`, `secrets.OBJECT_STORE_SECRET_ACCESS_KEY` and `secrets.OBJECT_STORE_REGION`, by reference. The second step runs the sweep on that file. The file never reaches the repository.

Operating order for the first `--apply` run:

1. Run the backup job, once the second bucket exists, so that the non-refetchable blobs have a copy.
2. Run the sweep job with `apply` off. Read the plan.
3. Run the sweep job with `apply` on, only when the plan matches the orphans you expect.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Sweep | `test_sweep_deletes_unreferenced_blob_older_than_grace` | `test_sweep_keeps_referenced_blob_and_young_orphan` |
| Re-check before each delete | `test_recheck_before_delete_deletes_orphan_still_unreferenced` | `test_recheck_before_delete_keeps_orphan_that_gained_a_pointer` |
| Operator listing | `test_listing_plans_only_the_old_static_orphan` | `test_listing_with_bad_line_stops_before_any_pointer_read` (missing, malformed and offset-less timestamps) |
| Listing error text | Not applicable | `test_listing_error_names_the_line` |
| Reference set | `test_reference_set_includes_catalogue_pointers` | `test_reference_set_adds_nothing_for_catalogue_row_without_pointers` |
| Grace floor | `test_sweep_accepts_grace_of_one_day_or_more` | `test_sweep_refuses_grace_below_one_day` |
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

## Decisions and open items

- **D-7, static kinds for the backup: proposed, owner to confirm.** The proposed split copies the kinds that cannot be fetched again: `discovery` artifacts, `catalogue-payload` and `catalogue-description`. The translation blobs are not copied, because the translation provider can produce them again. The split follows the `refetchable` flag in `POINTER_SOURCES`. Nothing runs until the owner creates the second bucket. The backup job fails closed until the `STATIC_BACKUP_*` secrets exist.
- **D-10, retention windows: unset.** The windows ship unset, and the owner sets the values. This chapter does not wire the windows to settings, because `dependencies.py` is outside the touch list.
- **Grace period: the owner's choice.** `--grace-days` has no default. The floor is one day. The grace must outlast the longest put-to-pointer-commit window of any upsert in flight.
- **Deviations 1 to 6 from the work items: accepted by the chief of staff.** The chief of staff holds the numbered list. Three of them are visible in this chapter: the sweep reads an operator listing (decision B1), the three retention windows share one helper (refactor report), and the read cache lives in each store instance (follow-up below).
- **Follow-up, shared read cache.** `StaticContentStore` creates its own `ReadCache` when none is passed, so each store instance holds its own cache. A shared `ReadCache` must be passed in with `StaticContentStore(store, cache=...)` by the adapter owners in a later chapter.
- **Open item, pointer coverage (not a blocker).** Each of S3 to S7 adds its pointer column to `POINTER_SOURCES`. A column left out lets the sweep delete a blob that a row still references. The S12 gate must check coverage before any `--apply` run.
- **Open item, index on the reference walk (not a blocker).** Each page of the walk runs `WHERE storage_key > :after ORDER BY storage_key`. No index covers `storage_key`, so each page sorts the table. An index needs a migration, and this chapter adds none.
- **Open item, backup copies outlive the orphan.** The sweep deletes the primary copy only. A backup copy of a deleted orphan stays in the second bucket. The owner decides whether the backup keeps unreferenced copies, or whether the sweep deletes them too (D-7).

## Data-design gate

Applies: yes. The chapter adds a cache, a worker job and a config input.

Reviewed: the sweep job and its listing step, `read_listing`, `plan_orphans`, `delete_orphans`, the read cache and the backup job.

Numbers assumed: none stated for the listing staleness. The grace period is the owner's choice, with a floor of one day.

| # | rule | evidence | class | fix (cost) | action |
| --- | --- | --- | --- | --- | --- |
| 1 | DD21, DD15 | A put after the listing refreshes the object's `last_modified`, but the plan keeps the listed time. The re-check runs before each delete, so a pointer committed before the delete keeps its blob. A pointer committed after the re-check does not (`sweep.py`, `delete_orphans`). | integrity | a head call per key in the port (a port change, out of scope), or a cap on the listing-to-delete window | accepted-risk. Trigger: an upsert path that re-puts an existing key, or a listing-to-delete window over one hour. The listing and the sweep run in one job to keep the window short. |
| 2 | DD30 | A backup copy of an orphan stays in the second bucket. The sweep does not touch that bucket. | integrity | the sweep deletes backup copies too (owner decision, D-7) | observed. Open item. |
| 3 | DD24 | The reference walk orders by `storage_key` with no index (`_page_keys`). | timeliness | an index per pointer column (a migration) | observed. Open item. |
| 4 | DD30 | `POINTER_SOURCES` must list every pointer column. | integrity | a coverage check in the S12 gate | observed. Open item. |
| 5 | DD26 | The listing step has only the AWS CLI retry. It has no step timeout. The job timeout of 120 minutes bounds it. | operability | a step `timeout-minutes` (a workflow field; no test harness) | accepted-risk. Trigger: a listing that runs past the job timeout. |
| 6 | DD32 | A first `--apply` run deletes with no undo. | operability | the operating order above: backup, dry run, then apply | apply, as runbook text. No code. |

Checked, clean:

- DD14: the delete is idempotent. S3 treats a missing key as success (`s3.py`, `delete`).
- DD15: two overlapping runs delete the same unreferenced keys, so neither run can do more harm than the other.
- DD28: `--grace-days` is required and has a floor. `--apply` defaults to off.
- DD33: the listing holds keys and sizes only. It lives under `$RUNNER_TEMP` and is removed with the runner.
- Parser: a malformed line stops the run before any read or delete.

## Refactor report

- **Shared walk.** None extracted. The retention walk repeats a delete per table and stops at the first batch that is not full. The sweep reference read pages on the storage key and yields key lists. The cursor and the result type differ, so one shared helper would have one caller per shape.
- **Branch count, `services/retention.py`.** Before: one arm, the `is_full` stop in the walk. After the window arguments, first draft: four arms (three `is None` guards and the stop). After the refactor: one arm (the stop in the walk). Unset windows leave the table list by a filter, not by an arm.
- **Deviation from the work item.** The work item asks for one helper per window. The three windows share one shape, so one helper takes the model and the cutoff. A helper per window would repeat the guard three times, which is the duplicated-code smell.
- **Other smells applied.** `retention.py` (repository): `PruneBatch` counts the windowed rows in one field. `sweep.py`: `plan_orphans` derives the kept counts from the set difference, so the verdict enum is gone.
- **Narrow suite.** `tests/test_static_content_sweep.py`, `tests/test_static_content_store.py` and `tests/test_discovery_retention.py`: green after each step.
- **Data-design re-check (after S2 integrated).** Smells found: none in the containing entities. `delete_orphans` gained one branch, the re-check before each delete. Refactor gate: no change needed for this step.
- **Operator listing (commits `b52c4ace`, `a49b3d52`).** Smells found, then refactorings applied:
  - `scripts/sweep_static_content.py`, `main`: the delete block sat inside the `with` and `if` layers. Applied: extracted `_delete_planned(session, plan)`. `main` keeps one `if`.
  - `app/shared/static_content/sweep.py` (127 lines): the listing reader stays with the sweep. The tests import `read_listing` and `ListingError` from this module, so a split would change the test imports. Trigger to split: a second listing format.
  - `scripts/sweep_static_content.py` (175 lines): the reference walk shares the file with the CLI and the plan output. The walk is the candidate to move to `app/shared/static_content/references.py`. The tests and `static_content_backup.py` import it from this path, so the move waits. Trigger: S3 to S7 add their pointer columns.
  - The listing parser uses one Pydantic model, `_ListingRecord`, at the file boundary. No branch arm has more than two paths.
- **Test added after the green change.** `timestamp-without-offset` joined the bad-line cases after the green change was in place. It passed on the first run. A mutation check confirmed it: with the offset guard removed, that case fails.
- **Narrow suite.** `tests/test_static_content_sweep.py`, `tests/test_static_content_store.py` and `tests/test_discovery_retention.py`: 25 passed after each step.

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s11`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
