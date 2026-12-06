---
name: Chapter F09 - search
overview: "Moves the search feature into the target layout. Search stays in the import cycle K1, and this chapter adds no new cross-feature import."
id: F09
depends_on: [F04, F08]
touches:
  - apps/api/app/features/search/
  - apps/api/tests/feature_layout/search.txt
  - apps/api/app/features/candidates/domain/card_builder.py
  - apps/api/app/features/candidates/controller.py
  - apps/api/app/features/candidates/dependencies.py
  - apps/api/app/features/candidates/repositories/card_search.py
  - apps/api/app/features/candidates/repositories/cards.py
  - apps/api/app/features/candidates/repositories/public_filter.py
  - apps/api/app/features/candidates/domain/search_plan.py
  - apps/api/app/features/discovery/candidate_service.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/discovery/flow/queues.py
  - apps/api/app/features/discovery/flow/service.py
  - apps/api/app/features/discovery/router.py
  - apps/api/app/features/translation/queue.py
  - apps/api/app/features/translation/repository.py
  - apps/api/app/features/translation/router.py
  - apps/api/app/features/translation/service.py
  - apps/api/app/features/translation/snapshot_completion.py
  - apps/api/app/features/translation/snapshot_outcomes.py
  - apps/api/app/features/translation/snapshot_queue.py
  - apps/api/app/features/translation/snapshot_repository.py
  - apps/api/app/features/translation/task_repository.py
  - apps/api/scripts/backfill_search.py
  - apps/api/scripts/backfill_search_locale.py
  - apps/api/scripts/backfill_translations.py
  - apps/api/scripts/upgrade_tail_translations.py
  - apps/api/tests/features/search/test_leased_queue_phase_grouping.py
  - apps/api/tests/integration/fair_selection/conftest.py
  - apps/api/tests/integration/fair_selection/test_rollback.py
  - apps/api/tests/integration/fair_selection/test_stress.py
  - apps/api/tests/query_embedder_support.py
  - apps/api/tests/search_locale_support.py
  - apps/api/tests/search_query_world.py
  - apps/api/tests/search_support.py
  - apps/api/tests/test_embedding_complete.py
  - apps/api/tests/test_embedding_phase.py
  - apps/api/tests/test_embedding_queue.py
  - apps/api/tests/test_query_embedder.py
  - apps/api/tests/test_search_enqueue.py
  - apps/api/tests/test_search_fallback.py
  - apps/api/tests/test_search_fusion.py
  - apps/api/tests/test_search_hashing.py
  - apps/api/tests/test_search_locale_enqueue.py
  - apps/api/tests/test_search_locale_text.py
  - apps/api/tests/test_search_query.py
  - apps/api/tests/test_search_rate_limit.py
  - apps/api/tests/test_search_scoring.py
  - apps/api/tests/test_search_service.py
  - apps/api/tests/test_search_text.py
  - apps/api/tests/test_search_translated_retrieval.py
  - apps/api/tests/test_snapshot_queue.py
  - apps/api/tests/test_translation_queue.py
  - apps/api/tests/test_vector_scan.py
execution: chapter-implementer
isProject: false
---

# F09 - search

**Depends on:** F04, F08 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The search feature follows the target layout. The feature belongs to cycle K1. This chapter keeps that cycle, and it adds no new import between features (D10). After F09, no search module remains at a legacy path, the search allow-list entries that F09 owns are gone, and behavior is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate, and the batch note for K1.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for search, its importers, its allow-list entries and its test files.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The search modules under `apps/api/app/features/search/`.
- The import lines and patch strings that point at a moved search module, in the importer files that `inventory.md` lists for F09. Change only those lines.
- `apps/api/tests/feature_layout/search.txt`. Remove the entries that F09 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any other line in the importer files.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F09 owns from `apps/api/tests/feature_layout/search.txt`. For F09 that is every entry. Commit the change as `test(layout): empty the search allow-list`. Run `uv run pytest tests/test_feature_layout.py -k search -q`. Confirm that `test_no_unlisted_layout_violations[search]` fails and names each module that violates I1 or I2.
2. **Green.** Move each search module to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Rewrite each import and string-literal patch target that names a moved module (D19). Make no import that the code lacks today (D10). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the search test files. Commit the change as `refactor(search): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[search]` passes, and the search test files pass.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in `features/search/` against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the search tests after each extraction.

Refactor candidates:

- `search/phase.py` (149 lines). Keep it as one module when it holds one concern. Otherwise split it at the layer seam that `inventory.md` gives. Extract each branch of a phase decision into a named unit when the decision has three or more arms.
- `search/leased_queue.py` (148 lines). A lease queue mixes queue state and the repository calls that persist it. Split the persistence calls into `repositories/` when they are independent of the queue rule.
- The scan counts three modules in search over 100 lines. `inventory.md` names the third one. Audit it too.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[search]` passes | Red step: the test fails and names each violating module |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Search behavior | The search test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Cycle unchanged | No new cross-feature import appears | A new cross-feature import fails review (D10) |

## Review gate

- The guard and the search tests pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F09.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Candidates, which F08 owns.
- Translation, which F10 owns.
- Breaking the K1 cycle. This chapter keeps it.
- Removing the allow-list file. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <search test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f09 .worktrees/features-f09 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(search): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f09`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f09`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
