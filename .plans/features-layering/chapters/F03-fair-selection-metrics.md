---
name: Chapter F03 - fair_selection and metrics
overview: "Moves the fair_selection and metrics features into the target layout. The two folders import each other, and this chapter keeps that cycle unchanged."
id: F03
depends_on: [C1]
touches:
  - apps/api/app/features/fair_selection/
  - apps/api/app/features/metrics/
  - apps/api/tests/feature_layout/fair_selection.txt
  - apps/api/tests/feature_layout/metrics.txt
  - apps/api/tests/features/fair_selection/test_snapshot_pipeline_key.py
  - apps/api/tests/features/fair_selection/test_state_transitions.py
  - apps/api/tests/features/metrics/test_fair_selection_metrics.py
  - apps/api/tests/integration/fair_selection/test_coverage_tracking.py
  - apps/api/tests/integration/fair_selection/test_phase_transitions.py
  - apps/api/tests/test_fair_selection_state_machine.py
execution: chapter-implementer
isProject: false
---

# F03 - fair_selection and metrics

**Depends on:** C1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Both feature folders follow the target layout. The two folders import each other (cycle K4). This chapter keeps that cycle, and it adds no new import between the two features (D10). After F03, no module in either folder remains at a legacy path, both allow-lists are empty for the entries that F03 owns, and behavior is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for both folders, their importers, their allow-list entries and their test files.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The modules under `apps/api/app/features/fair_selection/` and `apps/api/app/features/metrics/`.
- The import lines and patch strings that point at a moved module, in the importer files that `inventory.md` lists for F03. Change only those lines.
- `apps/api/tests/feature_layout/fair_selection.txt` and `apps/api/tests/feature_layout/metrics.txt`. Remove the entries that F03 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any module of another feature.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F03 owns from both allow-list files. For F03 that is every entry in each file. Commit the change as `test(layout): empty the fair_selection and metrics allow-lists`. Run `uv run pytest tests/test_feature_layout.py -k "fair_selection or metrics" -q`. Confirm that both `test_no_unlisted_layout_violations[fair_selection]` and `test_no_unlisted_layout_violations[metrics]` fail and name each violating module.
2. **Green.** Move each module to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Rewrite every import and string-literal patch target that names a moved module (D19). Make no import that the code lacks today (D10). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and both feature test sets. Commit the change as `refactor(fair_selection): ...` or `refactor(metrics): ...`.
3. **Happy path.** Both guard tests pass, and the feature test files for both folders pass.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in both folders against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the feature tests after each extraction.

Refactor candidates:

- `fair_selection/state_machine.py` (379 lines). The state machine may hold states, transitions and side effects together. Split it at the layer seams that `inventory.md` gives. Keep the transition table in one place, and keep each transition handler in its own named unit.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guards | `test_no_unlisted_layout_violations[fair_selection]` and `test_no_unlisted_layout_violations[metrics]` pass | Red step: both tests fail and name each violating module |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Feature behavior | The test files for both folders pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Cycle unchanged | The import graph between the two features has no new edge | A new cross-feature import fails review (D10) |

## Review gate

- Both guard tests and both feature test sets pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F03.
- No new import appears between `fair_selection` and `metrics` (D10).
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Every other feature. F01, F02 and F04 to F14 own their moves.
- Breaking the K4 cycle. This chapter keeps it.
- Removing the allow-list files. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <fair_selection and metrics test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f03 .worktrees/features-f03 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(fair_selection): ...` or `refactor(metrics): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f03`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f03`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
