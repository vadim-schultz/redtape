---
name: Chapter F08 - candidates
overview: "Moves the candidates feature into the target layout and routes its one controller-to-repository import through a service. The feature stays in the import cycle K1."
id: F08
depends_on: [F04, F06]
touches:
  - apps/api/app/features/candidates/
  - apps/api/tests/feature_layout/candidates.txt
  - apps/api/app/features/translation/document_read_service.py
  - apps/api/app/features/translation/read_service.py
  - apps/api/app/features/translation/source.py
  - apps/api/tests/test_candidate_completeness_tags.py
  - apps/api/tests/test_candidates_browse.py
execution: chapter-implementer
isProject: false
---

# F08 - candidates

**Depends on:** F04, F06 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The candidates feature follows the target layout. The feature belongs to cycle K1 with discovery, search and translation. This chapter keeps that cycle, and it adds no new import between features (D10). The scan found one controller that imports a repository directly. After F08, that controller calls a service method instead. The service method keeps the same behavior.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate, and the batch note for K1.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for candidates, its importers, its allow-list entries and its test files.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names. Add a service method only when the controller's repository call needs one.

**Edit:**

- The candidates modules under `apps/api/app/features/candidates/`.
- The import lines and patch strings that point at a moved candidates module, in the importer files that `inventory.md` lists for F08. Change only those lines.
- `apps/api/tests/feature_layout/candidates.txt`. Remove the entries that F08 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any other line in the importer files.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F08 owns from `apps/api/tests/feature_layout/candidates.txt`. For F08 that is every entry. Commit the change as `test(layout): empty the candidates allow-list`. Run `uv run pytest tests/test_feature_layout.py -k candidates -q`. Confirm that `test_no_unlisted_layout_violations[candidates]` fails and names each module that violates I1 or I2. The controller that imports a repository must appear in that list.
2. **Green.** Move each module to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Replace the controller's direct repository call with a call to a service method. The service method performs the same query and returns the same result. Rewrite each import and string-literal patch target that names a moved module (D19). Make no import that the code lacks today (D10). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the candidates test files. Commit the change as `refactor(candidates): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[candidates]` passes, and the candidates test files pass. The controller's HTTP responses are unchanged.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in `features/candidates/` against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the candidates tests after each extraction.

Refactor candidates:

- The scan counts three modules in candidates over 100 lines. `inventory.md` names them. Audit each one. Split a module when it mixes layers or holds more than one independent type. Otherwise keep it, and write the reason.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[candidates]` passes | Red step: the test fails and names the controller that imports a repository |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Candidates behavior | The candidates test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Controller behavior | The controller returns the same status codes and bodies for the same requests | A changed status code or body fails the candidates tests |

## Review gate

- The guard and the candidates tests pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- No controller imports a repository. A search of the candidates controllers finds no `repository` import.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F08.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Search and translation, which share cycle K1. F09 and F10 own them.
- Breaking the K1 cycle. This chapter keeps it.
- Removing the allow-list file. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <candidates test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f08 .worktrees/features-f08 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(candidates): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f08`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f08`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
