---
name: Chapter S2b - Summary task, store and dispatch
overview: "Completes S2 by adding the summary resolution task kind, its claim and result models, the worker dispatch, the store step with origin and input hash, and the hash check before enqueue."
id: S2b
depends_on: ["S2"]
touches: ["apps/api/app/models/document.py", "apps/api/app/models/resolution.py", "apps/api/app/schema/resolution/machine.py", "apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py", "apps/api/app/features/resolution/", "apps/api/alembic/versions/", "apps/api/tests/features/resolution/test_document_summary_synthesis.py"]
execution: chapter-implementer
isProject: false
---

# S2b - Summary task, store and dispatch

**Depends on:** S2 · **Rollout:** [01-rollout.md](../01-rollout.md)

## Why this chapter exists

S2 integrated the worker half: the prompt, the parse, the guard and `synthesise_summary`, tested in `discovery-ingest`. S2's touches did not cover the API half. S2b covers it, with the touches the S2 implementer listed as blocked. The S2 chapter's Loop 1 and Loop 2 still define the behaviour. This chapter takes those tests.

## Goal

After S2b, a document summary task runs end to end. A claim carries the packet. The worker synthesises the summary and posts the result. The API stores it with `summary_origin` and `summary_input_hash` in one update, fenced on the input hash. An unchanged hash enqueues nothing.

## Read first

- [S2](S2-llm-summary-synthesis.md): Loops 1 and 2, and the test names.
- `apps/discovery-ingest/discovery_ingest/resolution/summary.py`, `summary_prompt.py` and `summary_guard.py`: the worker half S2 merged.
- `apps/api/app/models/resolution.py`: `ResolutionTaskKind` is a native enum, `resolution_task_kind`. A new value needs `ALTER TYPE` in a migration.
- `apps/api/app/models/document.py`: add nullable `summary_origin` and `summary_input_hash`.
- `apps/api/app/schema/resolution/machine.py`: the claim and complete models.
- `apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py`: the batch consumes claims. The summary kind must dispatch to `synthesise_summary` and post the result.
- The `sqlalchemy-alembic` rules. `ci.sh` runs `alembic check` through `scripts/check_migrations.sh`. Model and migration must agree, or the gate fails.

## Coordination scope

**Edit:** the seven files in the touches.

**Do not edit:** the S2 worker modules (except to dispatch), the web, lock files, or the OpenAPI snapshot. The chief regenerates the snapshot after integration.

**Migration:** one revision, after the current single head `20261210_procedure_categories`. `alembic heads` must print one head before and after.

## Work items

1. **Loop 1, API half: store with origin and hash.**
   - Red, happy: `test_synthesis_stores_summary_with_origin_and_input_hash` (the name from S2). The stored summary carries `summary_origin` and a hash of its inputs.
   - Red, negative: `test_summary_with_an_invented_number_is_rejected_and_falls_back` (the name from S2). The guard rejects the output, and the document keeps rung 1.
   - Green: the migration adds the two nullable columns and the enum value; the models and the claim models change; the worker dispatch posts the result; the apply step writes `description_i18n["de"]`, `summary_origin` and `summary_input_hash` in one `UPDATE`, fenced on the input hash.
   - Refactor: keep the apply step separate from the guard. Walk the audit over the feature service.
2. **Loop 2: no re-summary when nothing changed.**
   - Red, happy partner: `test_changed_inputs_resummarise` asserts that a new input hash enqueues one task.
   - Red, negative: `test_unchanged_inputs_do_not_resummarise` asserts that the same hash enqueues nothing and writes nothing.
   - Green: compare the stored hash with the packet's hash before the task is enqueued.
   - Refactor: share the closed packet and parse pattern with the adjudicator, as S2's Loop 2 says. No second client.

## Data-design findings to close

These came from the S2 review. Each one is a requirement for this chapter.

| Rule | Finding | Requirement |
| --- | --- | --- |
| DD18 | `synthesise_summary` returns `None` on invalid output. The caller must record the step outcome. | The batch records the outcome. An invalid output marks the item blocked and writes no summary. |
| DD20 | The excerpt list is unbounded. | The API packet caps the number of excerpts and their length. |
| DD15, DD19 | The apply step must write three fields together. | One `UPDATE` writes `description_i18n["de"]`, `summary_origin` and `summary_input_hash`, fenced on the input hash. A stale hash writes nothing. |
| DD26 | The timeout lives in `ResolveModelClient`, which is outside this chapter. | No change. Report it. |

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Store | `test_synthesis_stores_summary_with_origin_and_input_hash` | `test_summary_with_an_invented_number_is_rejected_and_falls_back` |
| Re-summary | `test_changed_inputs_resummarise` | `test_unchanged_inputs_do_not_resummarise` |

## Review gate

- Each red test failed for the stated reason before the green change.
- `alembic heads` prints one head, and `alembic check` passes.
- The data-design findings above are each closed or reported.

## Verification

```bash
cd apps/api && uv run pytest tests/features/resolution/test_document_summary_synthesis.py --no-cov
cd apps/discovery-ingest && uv run pytest tests/test_summary_synthesis.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow runs pass. The gate exits 0, except that the OpenAPI snapshot test may fail, because the new fields change the schema. Report that failure with its test name. The chief regenerates the snapshot. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-s2b` on branch `feat/document-view-s2b` from the loop head, after S2 is integrated.
- Commit the red tests first, then the green change.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff regenerates the OpenAPI snapshot on the branch, then merges the branch with `git merge --no-ff`.
