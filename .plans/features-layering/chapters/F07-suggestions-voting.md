---
name: Chapter F07 - suggestions and voting
overview: "Moves the suggestions and voting features into the target layout. It updates the pinned path in the suggestion structure test, and it keeps the cycle between the two features unchanged."
id: F07
depends_on: [F04, F05, F06]
touches:
  - apps/api/app/features/suggestions/
  - apps/api/app/features/voting/
  - apps/api/tests/feature_layout/suggestions.txt
  - apps/api/tests/feature_layout/voting.txt
  - apps/api/tests/test_suggestion_core_structure.py
  - apps/api/app/features/discovery/candidate_emit.py
  - apps/api/app/features/discovery/candidate_emit_skip.py
  - apps/api/app/features/discovery/candidate_key.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/discovery/emit.py
  - apps/api/app/features/discovery/emit_submit.py
  - apps/api/tests/suggestion_support.py
  - apps/api/tests/test_discovery_candidate_emit.py
  - apps/api/tests/test_discovery_candidate_key.py
  - apps/api/tests/test_discovery_emit_service.py
  - apps/api/tests/test_guard_session.py
  - apps/api/tests/test_promote_new_document.py
  - apps/api/tests/test_promote_requirement_edge.py
  - apps/api/tests/test_shared_paging_locale.py
  - apps/api/tests/test_suggestion_duplicates.py
  - apps/api/tests/test_suggestion_list_filters.py
  - apps/api/tests/test_suggestion_requirement_kind.py
  - apps/api/tests/test_suggestion_service.py
  - apps/api/tests/test_suggestion_slugs.py
  - apps/api/tests/test_suggestion_submitters.py
  - apps/api/tests/test_suggestion_transitions.py
  - apps/api/tests/test_suggestions_machine_submit.py
  - apps/api/tests/test_thresholds.py
  - apps/api/tests/test_vote_endpoints.py
  - apps/api/tests/test_vote_service.py
  - apps/api/tests/test_vote_tally.py
execution: chapter-implementer
isProject: false
---

# F07 - suggestions and voting

**Depends on:** F04, F05, F06 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Both feature folders follow the target layout. The two features import each other (cycle K3). This chapter keeps that cycle, and it adds no new import between the two features (D10). The test `tests/test_suggestion_core_structure.py` pins `features/suggestions/service.py`. After F07, that pin names the new path, and the assertion it makes is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for both folders, their importers, their allow-list entries and their test files.
- `apps/api/tests/test_suggestion_core_structure.py`. Read it before you move `service.py`.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The modules under `apps/api/app/features/suggestions/` and `apps/api/app/features/voting/`.
- The import lines and patch strings that point at a moved module, in the importer files that `inventory.md` lists for F07. Change only those lines.
- `apps/api/tests/test_suggestion_core_structure.py`. Change the pinned path to the new location of `service.py`. Do not weaken the assertion. Do not remove a check.
- `apps/api/tests/feature_layout/suggestions.txt` and `apps/api/tests/feature_layout/voting.txt`. Remove the entries that F07 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any other line in the importer files.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F07 owns from both allow-list files. For F07 that is every entry in each file. Commit the change as `test(layout): empty the suggestions and voting allow-lists`. Run `uv run pytest tests/test_feature_layout.py -k "suggestions or voting" -q`. Confirm that both `test_no_unlisted_layout_violations[suggestions]` and `test_no_unlisted_layout_violations[voting]` fail and name each violating module.
2. **Green.** Move each module to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Rewrite each import and string-literal patch target that names a moved module (D19). Update the pinned path in `test_suggestion_core_structure.py` to the new location, and keep its assertion. Make no import that the code lacks today (D10). Run `uv run ruff check --fix --select I` on the touched files. Run the guard tests, both feature test sets and `test_suggestion_core_structure.py`. Commit the change as `refactor(suggestions): ...` or `refactor(voting): ...`.
3. **Happy path.** Both guard tests pass. The feature test files pass. `test_suggestion_core_structure.py` passes with the new path.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in both folders against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the feature tests after each extraction.

Refactor candidates:

- `suggestions/handlers.py` (285 lines). The handlers are HTTP entry points, so they probably belong in `controllers/`. Each handler that holds business logic moves that logic to `services/`. Split the module when it holds more than one independent group of handlers. Count every branch of each dispatch. Extract any chain of three or more arms into a named unit per arm.
- `suggestions/service.py` (178 lines). Keep it as one module when it holds one concern. Otherwise split it into `services/`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guards | `test_no_unlisted_layout_violations[suggestions]` and `test_no_unlisted_layout_violations[voting]` pass | Red step: both tests fail and name each violating module |
| Pinned path | `test_suggestion_core_structure.py` passes with the new path, and its assertion is unchanged | The old path fails the pin test (I6) |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Feature behavior | The test files for both folders pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Cycle unchanged | The import graph between the two features has no new edge | A new cross-feature import fails review (D10) |

## Review gate

- Both guard tests, both feature test sets and `test_suggestion_core_structure.py` pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- The diff of `test_suggestion_core_structure.py` changes only the pinned path.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F07.
- No new import appears between `suggestions` and `voting` (D10).
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Breaking the K3 cycle. This chapter keeps it.
- Documents and taxonomy. F06 owns them.
- Removing the allow-list files. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py tests/test_suggestion_core_structure.py <suggestions and voting test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f07 .worktrees/features-f07 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(suggestions): ...` or `refactor(voting): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f07`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f07`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
