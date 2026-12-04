---
name: Chapter F05 - events
overview: "Moves the events feature into the target layout. Events is imported by three other features, so this chapter rewrites those imports too."
id: F05
depends_on: [C1]
touches:
  - apps/api/app/features/events/
  - apps/api/tests/feature_layout/events.txt
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/suggestions/dependencies.py
  - apps/api/app/features/suggestions/service.py
  - apps/api/app/features/suggestions/transitions.py
  - apps/api/app/features/voting/dependencies.py
  - apps/api/app/features/voting/service.py
  - apps/api/tests/suggestion_support.py
  - apps/api/tests/test_discovery_candidate_emit.py
  - apps/api/tests/test_discovery_emit_service.py
  - apps/api/tests/test_promote_new_document.py
  - apps/api/tests/test_promote_requirement_edge.py
  - apps/api/tests/test_suggestion_duplicates.py
  - apps/api/tests/test_suggestion_event_log.py
  - apps/api/tests/test_suggestion_list_filters.py
  - apps/api/tests/test_suggestion_service.py
  - apps/api/tests/test_suggestion_transitions.py
  - apps/api/tests/test_vote_service.py
execution: chapter-implementer
isProject: false
---

# F05 - events

**Depends on:** C1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The events feature follows the target layout. Events imports no other feature. Three features import events. This chapter rewrites only the import lines that point at moved events modules. After F05, no events module remains at a legacy path, the events allow-list is empty, and behavior is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate, and the note on batch 3.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for events, its importers, its allow-list entries and its test files.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The events modules under `apps/api/app/features/events/`.
- The import lines and patch strings that point at a moved events module, in the importer files that `inventory.md` lists for F05. Change only those lines.
- `apps/api/tests/feature_layout/events.txt`. Remove the entries that F05 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any other line in the importer files. Those files may hold lines that other chapters move.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F05 owns from `apps/api/tests/feature_layout/events.txt`. For F05 that is every entry. Commit the change as `test(layout): empty the events allow-list`. Run `uv run pytest tests/test_feature_layout.py -k events -q`. Confirm that `test_no_unlisted_layout_violations[events]` fails and names each module that violates I1 or I2.
2. **Green.** Move each events module to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Rewrite each import and string-literal patch target that names a moved module (D19). Change no other line in the importer files. Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the events test files. Commit the change as `refactor(events): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[events]` passes, and the events test files pass.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in `features/events/` against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the events tests after each extraction.

Refactor candidates: the plan names no module over 100 lines for events. Audit every module anyway, and report the result.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[events]` passes | Red step: the same test fails and names each violating module |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Events behavior | The events test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |

## Review gate

- The guard and the events tests pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `git diff` of each importer file changes only the import lines and patch strings that name a moved events module.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F05.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Every other feature. F04 owns the auth imports, and F06 to F14 own their own moves.
- Removing the allow-list file. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <events test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f05 .worktrees/features-f05 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(events): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f05`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f05`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
