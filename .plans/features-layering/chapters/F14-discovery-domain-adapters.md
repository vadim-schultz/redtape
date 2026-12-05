---
name: Chapter F14 - discovery domain, adapters, flow and leftovers
overview: "Moves the remaining discovery modules into domain, adapter and sub-domain packages, and clears the last discovery allow-list entries."
id: F14
depends_on: [F13]
touches:
  - apps/api/app/features/discovery/
  - apps/api/tests/feature_layout/discovery.txt
  - apps/api/app/features/candidates/domain/errors.py
  - apps/api/app/features/candidates/router.py
  - apps/api/app/features/candidates/services/screenshot.py
  - apps/api/app/features/candidates/services/candidates.py
  - apps/api/app/features/search/services/complete.py
  - apps/api/app/features/search/services/embedder_budget.py
  - apps/api/app/features/search/domain/errors.py
  - apps/api/app/features/search/repositories/leased_queue.py
  - apps/api/app/features/search/services/leased_settle.py
  - apps/api/app/features/search/services/queue.py
  - apps/api/app/features/search/services/task_settle.py
  - apps/api/app/features/translation/services/document_read.py
  - apps/api/app/features/translation/domain/errors.py
  - apps/api/app/features/translation/services/queue.py
  - apps/api/app/features/translation/services/translation.py
  - apps/api/app/features/translation/services/snapshot_completion.py
  - apps/api/app/features/translation/services/snapshot_queue.py
  - apps/api/app/schema/discovery/flow.py
  - apps/api/scripts/backfill_search.py
  - apps/api/scripts/consensus_ceiling_report.py
  - apps/api/scripts/export_machine_contract.py
  - apps/api/tests/test_c4_category_contract.py
  - apps/api/tests/test_candidate_completeness.py
  - apps/api/tests/test_candidate_completeness_tags.py
  - apps/api/tests/test_candidate_tag_scores.py
  - apps/api/tests/test_candidates_public_api.py
  - apps/api/tests/test_consensus_ceiling.py
  - apps/api/tests/test_discovery_artifacts_api.py
  - apps/api/tests/test_discovery_budgets.py
  - apps/api/tests/test_discovery_candidate_emit.py
  - apps/api/tests/test_discovery_candidate_emit_payload.py
  - apps/api/tests/test_discovery_candidate_key.py
  - apps/api/tests/test_discovery_candidate_tags.py
  - apps/api/tests/test_discovery_catalogue_refresh.py
  - apps/api/tests/test_discovery_emit_service.py
  - apps/api/tests/test_discovery_entity_dedup.py
  - apps/api/tests/test_discovery_fanout.py
  - apps/api/tests/test_discovery_flow_aggregates.py
  - apps/api/tests/test_discovery_flow_route.py
  - apps/api/tests/test_discovery_flow_stage_removed.py
  - apps/api/tests/test_discovery_flow_state.py
  - apps/api/tests/test_discovery_flow_topology.py
  - apps/api/tests/test_discovery_operations_runbook.py
  - apps/api/tests/test_discovery_phase_aware_claim_order.py
  - apps/api/tests/test_discovery_pipeline.py
  - apps/api/tests/test_discovery_render_epoch.py
  - apps/api/tests/test_discovery_render_gate.py
  - apps/api/tests/test_discovery_repository_characterization.py
  - apps/api/tests/test_discovery_runs_stage.py
  - apps/api/tests/test_discovery_service_errors.py
  - apps/api/tests/test_discovery_stage_sync.py
  - apps/api/tests/test_discovery_tags.py
  - apps/api/tests/test_discovery_task_queue.py
  - apps/api/tests/test_embedding_queue.py
  - apps/api/tests/test_extraction_docs.py
  - apps/api/tests/test_object_store_metered.py
  - apps/api/tests/test_query_embedder.py
  - apps/api/tests/test_search_fallback.py
  - apps/api/tests/test_snapshot_queue.py
  - apps/api/tests/test_translation_queue.py
execution: chapter-implementer
isProject: false
---

# F14 - discovery domain, adapters, flow and leftovers

**Depends on:** F13 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Every module that F11 to F13 did not move follows the target layout. Pure logic and value types move to `domain/`. External I/O moves to `adapters/`. A cohesive sub-domain, such as the discovery flow, moves to its own package with the same rules inside (for example `flow/`). The feature root holds only the I1 files and the layer names. After F14, `discovery.txt` holds no entries, and the discovery feature passes the guard with no allow-list.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6. The rules for `domain/`, `adapters/` and sub-domain packages are there.
- 01-rollout.md: Per-chapter gate, and the batch note for the discovery chapters.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: every discovery row that F14 owns, the importers, the allow-list entries that F14 owns, and the test files.

## Coordination scope

**Add:** the packages and modules that `inventory.md` names for `domain/`, `adapters/` and each sub-domain.

**Edit:**

- The remaining discovery modules that `inventory.md` assigns to F14, including `task_queue.py`.
- The import lines and patch strings that name a moved module, in the importer files that `inventory.md` lists for F14. Change only those lines.
- `apps/api/tests/feature_layout/discovery.txt`. Remove the entries that F14 owns. After F14, the file holds no entries.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Modules that F11 to F13 moved, except for the import lines named above.
- Entries in `discovery.txt` that another chapter owns. After F13, F14 owns every entry that remains.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove from `apps/api/tests/feature_layout/discovery.txt` the entries that F14 owns. The inventory marks them with `F14`. Commit the change as `test(layout): empty the discovery allow-list`. Run `uv run pytest tests/test_feature_layout.py -k discovery -q`. Confirm that `test_no_unlisted_layout_violations[discovery]` fails and names each remaining module that violates I1, I2 or I3.
2. **Green.** Move each remaining module to its target path in `inventory.md`, and decide each one by what it does:
   - Pure logic and value types go to `domain/`. They do no I/O and import no litestar.
   - External I/O, such as HTTP, LLM calls and object storage, goes to `adapters/`.
   - A cohesive sub-domain goes to its own package, such as `flow/`, with the same rules inside it.
   - A module at the feature root must be one of the I1 files. Every other module moves under a layer name.

   Split a module only when `inventory.md` marks it for a split. Rewrite each import and string-literal patch target that names a moved module (D19). Make no import that the code lacks today (D10). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the discovery test files. Commit the change as `refactor(discovery): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[discovery]` passes with no allow-list entries. The discovery test files pass.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module that this chapter moved against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the discovery tests after each extraction.

Refactor candidates:

- `task_queue.py` (154 lines). Decide its layer first. Split it when it mixes queue rules with I/O.
- The inventory names every other remaining discovery module over 100 lines. Audit each one. The plan's count places eighteen discovery modules over 100 lines in total. Each of them must appear in a refactor report, in F11, F12, F13 or F14.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[discovery]` passes with no allow-list entries | Red step: the test fails and names each remaining violating module |
| Stale-entry guard (C1) | `test_no_stale_layout_allow_list_entries[discovery]` passes with an empty list | The test fails if an entry survives that no longer matches a violation |
| Synthetic violations (C1) | Still pass after the moves | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Discovery behavior | The discovery test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Adapter and domain rules | No `domain/` or `adapters/` module imports litestar, directly or through a hub (I3) | A litestar import under `domain/` or `adapters/` fails the guard |

## Review gate

- The guard and the discovery tests pass, with no allow-list entries for discovery.
- Every moved module matches its target in `inventory.md`. No discovery module remains at a legacy path (I6).
- `discovery.txt` holds no entries.
- The feature root holds only the I1 files and the layer names.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F14.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Controllers, repositories and services of discovery. F11 to F13 own them.
- Removing the allow-list file. Z1 owns that.
- The live docs that cite discovery paths. Z1 owns them.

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

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason. Cover every discovery module over 100 lines that this chapter moved._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f14 .worktrees/features-f14 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(discovery): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f14`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f14`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
