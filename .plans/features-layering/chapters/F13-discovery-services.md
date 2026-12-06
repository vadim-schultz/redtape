---
name: Chapter F13 - discovery services
overview: "Moves the discovery service modules into the target layout. The discovery service module is the largest service in the feature, and this chapter splits it at its concern seams."
id: F13
depends_on: [F12]
touches:
  - apps/api/app/features/discovery/service.py
  - apps/api/app/features/discovery/services/
  - apps/api/tests/feature_layout/discovery.txt
  - apps/api/app/features/candidates/dependencies.py
  - apps/api/app/features/discovery/candidate_emit.py
  - apps/api/app/features/discovery/controllers/candidate_machine.py
  - apps/api/app/features/discovery/candidate_service.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/discovery/emit.py
  - apps/api/app/features/discovery/flow/queues.py
  - apps/api/app/features/discovery/controllers/machine_ingest.py
  - apps/api/app/features/search/services/embedder_budget.py
  - apps/api/app/features/translation/services/document_read.py
  - apps/api/app/features/translation/router.py
  - apps/api/app/features/translation/domain/snapshot_checks.py
  - apps/api/app/features/translation/services/snapshot_completion.py
  - apps/api/app/features/translation/services/snapshot_queue.py
  - apps/api/scripts/backfill_search.py
  - apps/api/tests/machine_support.py
  - apps/api/tests/test_candidates_public_api.py
  - apps/api/tests/test_discovery_artifacts_api.py
  - apps/api/tests/test_discovery_budgets.py
  - apps/api/tests/test_discovery_candidate_emit.py
  - apps/api/tests/test_discovery_claim_lock.py
  - apps/api/tests/test_discovery_emit_service.py
  - apps/api/tests/test_discovery_enqueue_artifact.py
  - apps/api/tests/test_discovery_flow_aggregates.py
  - apps/api/tests/test_discovery_idempotency.py
  - apps/api/tests/test_discovery_machine_collaborators.py
  - apps/api/tests/test_discovery_repository_characterization.py
  - apps/api/tests/test_discovery_retention.py
  - apps/api/tests/test_discovery_service_errors.py
  - apps/api/tests/test_discovery_stage_sync.py
  - apps/api/tests/test_discovery_task_queue.py
  - apps/api/tests/test_discovery_task_requeue.py
  - apps/api/tests/test_discovery_task_superseded.py
  - apps/api/tests/test_object_store_metered.py
  - apps/api/tests/test_query_embedder.py
  - apps/api/tests/test_search_fallback.py
  - apps/api/tests/test_snapshot_enqueue_backfill.py
  - apps/api/tests/test_snapshot_enqueue_upload.py
  - apps/api/app/features/discovery/page_reads.py
  - apps/api/app/features/discovery/controllers/machine_tasks.py
  - apps/api/app/features/discovery/controllers/machine_reads.py
  - apps/api/app/features/discovery/controllers/artifact_machine.py
  - apps/api/app/features/discovery/controllers/budget.py
  - apps/api/app/features/discovery/services/dependency_helpers.py
  - apps/api/app/features/discovery/services/machine_lists.py
  - apps/api/app/features/discovery/fanout.py
  - apps/api/app/features/discovery/budget_meter.py
  - apps/api/app/features/discovery/flow/context.py
  - apps/api/app/features/discovery/flow/facts.py
  - apps/api/app/features/discovery/flow/present.py
  - apps/api/app/features/discovery/artifact_read.py
  - apps/api/app/features/discovery/domain/
  - .plans/crawlers/00-architecture.md
  - .plans/crawlers/chapters/04-retry-and-backoff.md
  - .plans/crawlers/chapters/03-kind-filtered-claim.md
  - .plans/crawlers/chapters/11-candidate-emit.md
  - apps/api/app/features/translation/services/snapshot_enqueue.py
execution: chapter-implementer
isProject: false
---

# F13 - discovery services

**Depends on:** F12 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The discovery service modules follow the target layout. Two or more service units form a `services/` package (D2). A single unit stays `service.py`. Services import no controller or router (I2) and no litestar (I3). After F13, the allow-list entries that F13 owns are gone. The discovery service module is 291 lines. This chapter splits it at its concern seams. Orchestration, transformation and I/O each become their own named unit.

## Read first

- 00-architecture.md: Layout, and invariants I2 and I3.
- 01-rollout.md: Per-chapter gate, and the batch note for the discovery chapters.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the discovery service rows, the importers, the allow-list entries that F13 owns, and the test files.
- The method that F12 added to `service.py`. F13 keeps it, and it moves with the module.

## Coordination scope

**Add:** `apps/api/app/features/discovery/services/`, with the modules that the inventory names. Create it only when the inventory names two or more service units.

**Edit:**

- `apps/api/app/features/discovery/service.py`, and the other service modules that the inventory names.
- The import lines and patch strings that name a moved service module, in the importer files that `inventory.md` lists for F13. Change only those lines.
- `apps/api/tests/feature_layout/discovery.txt`. Remove only the entries that F13 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Controller modules and `dependencies.py`. F12 owns them.
- Repository modules. F11 owns them.
- Entries in `discovery.txt` that F14 owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove from `apps/api/tests/feature_layout/discovery.txt` only the entries that F13 owns. The inventory marks them with `F13`. Commit the change as `test(layout): empty the discovery service allow-list entries`. Run `uv run pytest tests/test_feature_layout.py -k discovery -q`. Confirm that `test_no_unlisted_layout_violations[discovery]` fails and names each service module that violates I2 or I3.
2. **Green.** Split the discovery service module at the concern seams that `inventory.md` names. Orchestration, transformation and I/O each become a named unit. Place the units in `services/` when there are two or more, or keep one `service.py` when there is one. Move each unit to its target path in `inventory.md`. Keep every public function name that the importers use, or rewrite each importer (D4). Rewrite each import and string-literal patch target that names a moved module (D19). Make no import that the code lacks today (D10). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the discovery test files. Commit the change as `refactor(discovery): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[discovery]` passes with the F14 entries still listed. The discovery test files pass. Every service function returns the same result for the same input.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every service unit against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the discovery tests after each extraction.

Refactor candidates:

- `discovery/service.py` (291 lines). Split it into orchestration, transformation and I/O units. Each unit describes one concern without "and". Keep the orchestration function short. Move each branch of a decision that has three or more arms into a named unit.
- The inventory names every other discovery service module over 100 lines. Audit each one.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[discovery]` passes. The F14 entries stay listed. | Red step: the test fails and names each violating service module |
| Services rules | No service imports a controller or a router, and no service imports litestar (I2, I3) | `test_service_importing_controller_is_flagged` fails if a service imports a controller |
| Synthetic violations (C1) | Still pass after the split | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_repository_importing_service_is_flagged` |
| Service behavior | Each service function returns the same result for the same input | A changed result fails the discovery tests |
| Discovery behavior | The discovery test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |

## Review gate

- The guard and the discovery tests pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `discovery.txt` holds no entry marked `F13`. Every entry marked `F14` is still there.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F13.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Controllers and `dependencies.py`. F12 owns them.
- Domain, adapter, flow and leftover modules. F14 owns them.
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
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f13 .worktrees/features-f13 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(discovery): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f13`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f13`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
