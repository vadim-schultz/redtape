---
name: Chapter F11 - discovery repositories
overview: "Renames the discovery repository folder to a repositories package and moves each repository module into it, or to the feature root when it starts background work. Discovery is split over F11 to F14."
id: F11
depends_on: [F10]
touches:
  - apps/api/app/features/discovery/repository/
  - apps/api/app/features/discovery/repositories/
  - apps/api/tests/feature_layout/discovery.txt
  - apps/api/app/features/candidates/domain/detail.py
  - apps/api/app/features/candidates/domain/links.py
  - apps/api/app/features/candidates/repositories/card_repository.py
  - apps/api/app/features/candidates/repositories/cards.py
  - apps/api/app/features/candidates/repositories/descriptions.py
  - apps/api/app/features/candidates/repositories/public_filter.py
  - apps/api/app/features/candidates/repositories/public_order.py
  - apps/api/app/features/candidates/repositories/screenshots.py
  - apps/api/app/features/candidates/repositories/tag_scores.py
  - apps/api/app/features/candidates/repositories/translations.py
  - apps/api/app/features/discovery/candidate_list_items.py
  - apps/api/app/features/search/repositories/embedding.py
  - apps/api/app/features/search/services/enqueue.py
  - apps/api/app/features/search/repositories/keyword.py
  - apps/api/app/features/search/repositories/search.py
  - apps/api/app/features/translation/repositories/translation.py
  - apps/api/app/features/translation/services/snapshot_enqueue.py
  - apps/api/app/features/translation/repositories/snapshot.py
  - apps/api/app/features/translation/repositories/source.py
  - apps/api/app/features/translation/repositories/task.py
  - apps/api/tests/completeness_world.py
  - apps/api/tests/test_candidate_completeness.py
  - apps/api/tests/test_candidate_completeness_tags.py
  - apps/api/tests/test_candidate_tag_scores.py
  - apps/api/tests/test_discovery_phase_aware_claim_order.py
  - apps/api/tests/test_discovery_repository_split.py
  - apps/api/tests/test_snapshot_enqueue_backfill.py
  - apps/api/tests/test_snapshot_enqueue_layering.py
  - apps/api/tests/test_task_page_completeness.py
  - apps/api/app/features/candidates/repositories/composite.py
  - apps/api/app/features/candidates/services/candidates.py
  - apps/api/app/features/discovery/artifact_list_query.py
  - apps/api/app/features/discovery/artifact_machine_controller.py
  - apps/api/app/features/discovery/artifact_read.py
  - apps/api/app/features/discovery/artifact_upload.py
  - apps/api/app/features/discovery/budgets.py
  - apps/api/app/features/discovery/candidate_admin_service.py
  - apps/api/app/features/discovery/candidate_emit_payload.py
  - apps/api/app/features/discovery/candidate_emit.py
  - apps/api/app/features/discovery/candidate_emit_request.py
  - apps/api/app/features/discovery/candidate_list_query.py
  - apps/api/app/features/discovery/candidate_machine_controller.py
  - apps/api/app/features/discovery/candidate_service.py
  - apps/api/app/features/discovery/candidate_source_query.py
  - apps/api/app/features/discovery/candidate_tags.py
  - apps/api/app/features/discovery/catalogue_upsert.py
  - apps/api/app/features/discovery/claim_ingest.py
  - apps/api/app/features/discovery/claim_service.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/discovery/edge_service.py
  - apps/api/app/features/discovery/emit.py
  - apps/api/app/features/discovery/fanout.py
  - apps/api/app/features/discovery/flow/context.py
  - apps/api/app/features/discovery/flow/queues.py
  - apps/api/app/features/discovery/flow/summary.py
  - apps/api/app/features/discovery/list_query.py
  - apps/api/app/features/discovery/lookups.py
  - apps/api/app/features/discovery/machine_controller.py
  - apps/api/app/features/discovery/page_reads.py
  - apps/api/app/features/discovery/retention.py
  - apps/api/app/features/discovery/run_service.py
  - apps/api/app/features/discovery/service.py
  - apps/api/app/features/discovery/stage_sync.py
  - apps/api/app/features/discovery/task_enqueue.py
  - apps/api/app/features/discovery/task_queue.py
  - apps/api/app/features/search/services/embedder_budget.py
  - apps/api/app/features/translation/repositories/snapshot_enqueue.py
  - apps/api/scripts/backfill_search.py
  - apps/api/tests/machine_support.py
  - apps/api/tests/test_candidates_public_api.py
  - apps/api/tests/test_discovery_artifacts_api.py
  - apps/api/tests/test_discovery_budgets.py
  - apps/api/tests/test_discovery_candidate_emit.py
  - apps/api/tests/test_discovery_catalogue_refresh.py
  - apps/api/tests/test_discovery_claim_lock.py
  - apps/api/tests/test_discovery_emit_service.py
  - apps/api/tests/test_discovery_enqueue_artifact.py
  - apps/api/tests/test_discovery_fanout.py
  - apps/api/tests/test_discovery_flow_aggregates.py
  - apps/api/tests/test_discovery_idempotency.py
  - apps/api/tests/test_discovery_list_providers.py
  - apps/api/tests/test_discovery_machine_api.py
  - apps/api/tests/test_discovery_machine_collaborators.py
  - apps/api/tests/test_discovery_queue_summary.py
  - apps/api/tests/test_discovery_render_epoch.py
  - apps/api/tests/test_discovery_render_gate.py
  - apps/api/tests/test_discovery_repository_characterization.py
  - apps/api/tests/test_discovery_retention.py
  - apps/api/tests/test_discovery_run.py
  - apps/api/tests/test_discovery_runs_hygiene.py
  - apps/api/tests/test_discovery_runs_stage.py
  - apps/api/tests/test_discovery_service_errors.py
  - apps/api/tests/test_discovery_stage_sync.py
  - apps/api/tests/test_discovery_task_queue.py
  - apps/api/tests/test_discovery_task_requeue.py
  - apps/api/tests/test_discovery_task_superseded.py
  - apps/api/tests/test_discovery_text_extracted.py
  - apps/api/tests/test_object_store_metered.py
  - apps/api/tests/test_query_embedder.py
  - apps/api/tests/test_search_fallback.py
  - apps/api/tests/test_snapshot_enqueue_upload.py
  - apps/api/app/features/discovery/domain/
  - apps/api/app/features/discovery/db_errors.py
  - apps/api/app/features/discovery/services/page_reads.py
execution: chapter-implementer
isProject: false
---

# F11 - discovery repositories

**Depends on:** F10 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The repository modules of the discovery feature move into a `repositories/` package, because the folder holds two or more units (D2). A module in that folder moves to the feature root instead when it starts background work. After F11, the repository layer of discovery follows the target layout, and the allow-list entries that F11 owns are gone. The entries that F12, F13 and F14 own stay in `discovery.txt`, and they still match their violations.

Discovery has 63 top-level modules and about 210 importers across app code, tests and scripts. This chapter rewrites only the import lines that name a moved repository module.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6. The rule for the feature root covers `tasks.py`.
- 01-rollout.md: Per-chapter gate, and the batch note for the discovery chapters.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the discovery rows, the importers of each repository module, the allow-list entries that F11 owns, and the test files.
- `apps/api/tests/test_snapshot_enqueue_layering.py`: the discovery repository guard (`_discovery_repository_hits`) matches `app.features.discovery.repository` by its prefix. C1 widened it to match the plural package.

## Coordination scope

**Add:**

- `apps/api/app/features/discovery/repositories/`, with the modules that the inventory names.
- The feature-root module `apps/api/app/features/discovery/tasks.py`, only when the inventory assigns a background entry point to it.

**Edit:**

- The modules under `apps/api/app/features/discovery/repository/`, and the modules that the inventory moves out of it.
- The import lines and patch strings that name a moved module, in the importer files that `inventory.md` lists for F11. Change only those lines.
- `apps/api/tests/feature_layout/discovery.txt`. Remove only the entries that F11 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Controller, service and domain modules, except for the import lines named above. F12 to F14 own those modules.
- Entries in `discovery.txt` that F12, F13 or F14 own.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove from `apps/api/tests/feature_layout/discovery.txt` only the entries that F11 owns. The inventory marks them with `F11`. Leave every other entry in place. Commit the change as `test(layout): empty the discovery repository allow-list entries`. Run `uv run pytest tests/test_feature_layout.py -k discovery -q`. Confirm that `test_no_unlisted_layout_violations[discovery]` fails and names each repository module that violates I1 or I2.
2. **Green.** Rename `repository/` to `repositories/`. Move each module to its target path in `inventory.md`. Decide each module by what it does (00-architecture.md):
   - A module that runs SQL stays in `repositories/`.
   - A module that starts background work moves to the feature root as `tasks.py`. The inventory says whether it merges with an existing root `tasks.py`.
   - Split a module only when `inventory.md` marks it for a split.

   Rewrite each import and string-literal patch target that names a moved module (D19). Change no other import line. Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the discovery test files. Commit the change as `refactor(discovery): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[discovery]` passes with the entries that F12 to F14 own still listed. The discovery test files pass. `test_discovery_check_matches_plural_package` passes for `repositories/`.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module that moved, and every module left in `repositories/`, against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the discovery tests after each extraction.

Refactor candidates, all in the repository layer:

- `repository/tasks.py` (160 lines). Decide its layer first. A module that starts background work belongs at the feature root.
- `repository/task_clauses.py` (154 lines). Query clauses are one concern. Split it only when it holds more than one independent group of clauses.
- `repository/queue_metrics.py` (150 lines).
- `repository/artifacts.py` (137 lines).
- `repository/artifact_listing.py` (137 lines).

The inventory names every other repository module over 100 lines. Audit each one.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[discovery]` passes. The F12 to F14 entries still match and stay listed. | Red step: the test fails and names each repository module that violates I1 or I2 |
| Plural repository guard (C1) | `test_discovery_check_matches_plural_package` passes for `repositories/` | The guard fails if a repository module at the legacy path is not caught |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Discovery behavior | The discovery test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Legacy path | No import names `app.features.discovery.repository` | An import of the legacy path fails the test run (I6) |

## Review gate

- The guard and the discovery tests pass.
- Every moved module matches its target in `inventory.md`. No module remains under `repository/` (I6).
- `discovery.txt` holds no entry marked `F11`. Every entry marked `F12`, `F13` or `F14` is still there.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F11.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Controllers, services, dependencies and the rest of discovery. F12 to F14 own them.
- The three controller-to-repository imports. F12 owns them.
- Removing the allow-list file. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <discovery test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f11 .worktrees/features-f11 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(discovery): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f11`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f11`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
