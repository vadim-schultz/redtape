---
name: Chapter F01 - locales
overview: "Moves the locales feature into the controller, service and repository layout with no change in behavior."
id: F01
depends_on: [C1]
touches:
  - apps/api/app/features/locales/
  - apps/api/tests/feature_layout/locales.txt
  - apps/api/scripts/enable_locale.py
  - apps/api/tests/test_seed_i18n.py
execution: chapter-implementer
isProject: false
---

# F01 - locales

**Depends on:** C1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The locales feature follows the target layout. It imports no other feature, and no feature imports it. Its importers sit outside the feature folder, in app code, tests and scripts. After F01, no locales module remains at a legacy path, the locales allow-list is empty, and behavior is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for locales, its importers, its allow-list entries and its test files.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The locales modules under `apps/api/app/features/locales/`.
- The import lines and patch strings that point at a moved module, in the importer files that `inventory.md` lists for F01. Change only those lines.
- `apps/api/tests/feature_layout/locales.txt`. Remove the entries that F01 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any module of another feature. No other feature moves in F01.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F01 owns from `apps/api/tests/feature_layout/locales.txt`. For F01 that is every entry. Commit the change as `test(layout): empty the locales allow-list`. Run `uv run pytest tests/test_feature_layout.py -k locales -q`. Confirm that `test_no_unlisted_layout_violations[locales]` fails and names each module that violates I1 or I2.
2. **Green.** Move each module in `features/locales/` to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Rewrite every import and string-literal patch target that names a moved module (D19). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the locales tests. Commit the change as `refactor(locales): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[locales]` passes, and the locales test files pass.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in `features/locales/` against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the locales tests after each extraction.

Refactor candidates: the plan names no module over 100 lines for locales. Audit every module anyway, and report the result.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[locales]` passes | Red step: the same test fails and names each violating module |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Locales behavior | The locales test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |

## Review gate

- The guard and the locales tests pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F01.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Every other feature. F02 to F14 own their moves.
- Removing the allow-list file. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <locales test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f01 .worktrees/features-f01 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(locales): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f01`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f01`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
