---
name: Chapter Z1 - Close
overview: "Makes the layout guards strict, removes the allow-lists, and updates the five live docs that cite moved paths."
id: Z1
depends_on: [F01, F02, F03, F04, F05, F05b, F06, F07, F08, F09, F10, F10b, F10c, F11, F12, F13, F14]
touches:
  - apps/api/tests/feature_layout/
  - apps/api/tests/test_feature_layout.py
  - apps/api/tests/test_architecture.py
  - docs/operations/discovery-layer.md
  - docs/operations/candidate-view.md
  - docs/planning/STATUS.md
  - docs/planning/directions/backend-api/03-auth-and-roles.md
  - docs/planning/directions/data-model-migrations/04-openplz-location-import.md
execution: chapter-implementer
isProject: false
---

# Z1 - Close

**Depends on:** F01 to F14 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Every feature passes the layout guards with no allow-list. The allow-list folder and the stale-entry tests are gone. The five live docs in D11 cite only the new paths. Historical `.plans/` records stay as they are (D7).

The stale-entry tests and the allow-list reader are removed, so the collected test count may drop. O6 sets the count rule. The chapter names each retired test in its refactor report.

## Read first

- 00-architecture.md: Invariants I1 to I6.
- 01-rollout.md: Per-chapter gate, and Final gate.
- gaps-and-decisions.md: D7, D11, D15, D17 and O6.
- inventory.md: the legacy paths that Z1 checks in the live docs.

## Coordination scope

**Add:**

- `apps/api/tests/test_feature_layout.py`: the two red tests named below, if they are not already there.

**Edit:**

- `apps/api/tests/test_feature_layout.py`. Remove the allow-list reader and the stale-entry tests. Make `test_no_unlisted_layout_violations` strict, so it fails on any violation.
- `apps/api/tests/test_architecture.py`. Remove any helper that only the allow-list code used.
- The five live docs in D11. Change each legacy path to its new path.

**Delete:**

- `apps/api/tests/feature_layout/`, with its 14 files.

**Do not edit:**

- Any file under `.plans/`. D7 keeps the historical records.
- Any module under `apps/api/app/`. F01 to F14 finished the moves.
- Any other doc under `docs/`.

## Work items

1. **Red.** Add two tests to `test_feature_layout.py`:
   - `test_feature_layout_allow_lists_are_retired` (D15). It fails while `apps/api/tests/feature_layout/` exists.
   - `test_live_docs_cite_no_legacy_feature_path` (D15). It reads the legacy paths from `inventory.md` and fails while any of the five docs cites one.

   Commit the red tests as `test(layout): add allow-list retirement cases`. Run them. Confirm that both fail for the stated reason.
2. **Green.**
   - Delete `apps/api/tests/feature_layout/`.
   - Remove the allow-list reader and the stale-entry tests. Make `test_no_unlisted_layout_violations` strict. It now runs for every feature with no allow-list.
   - Update the five docs in D11. Replace each legacy path with the new path from `inventory.md`.
   - Run the strict guard. If it finds a violation, fix the violating module under the owning F chapter's rules. Do not restore an allow-list.

   Commit the change as `refactor(layout): retire feature layout allow-lists`. Commit the doc change as `docs(planning): point live docs at the new feature layout`.
3. **Happy path.** The strict guard passes for all 14 features. The allow-list test is gone. `test_feature_layout_allow_lists_are_retired` passes. `test_live_docs_cite_no_legacy_feature_path` passes.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The live-doc test fails when a legacy path is put back into one of the five docs. Test that once, then revert the change.
5. **Refactor.** Audit `test_feature_layout.py` and `test_architecture.py` against the refactor-step checklist. Delete any helper that the allow-list removal left unused. Add no test in this step.

Record each retired test by name in the refactor report. The chief needs this list for O6.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Strict guard | `test_no_unlisted_layout_violations` passes for all 14 features with no allow-list | Any new violation fails the strict guard |
| Allow-list retirement | `test_feature_layout_allow_lists_are_retired` passes once the folder is deleted | The test fails while the folder exists |
| Live docs | `test_live_docs_cite_no_legacy_feature_path` passes once the five docs are updated | The test fails when a legacy path is put back into a doc |
| Synthetic violations (C1) | `test_conforming_synthetic_feature_passes` passes | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Count (I5, O6) | Collected count equals the C0 baseline, less the retired tests named in the refactor report | Collected count is below that number: stop and report |

## Review gate

- The strict guard passes with no allow-list.
- No file under `apps/api/tests/feature_layout/` remains.
- Each of the five docs in D11 cites only new paths. A search of `docs/` for each legacy path finds none.
- The refactor report names every retired test, and the count before and after.
- `git diff --name-only` lists only the files in the touches list.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Any module move. F01 to F14 finished them.
- Any `.plans/` record (D7).
- Any doc that is not one of the five in D11.
- The release. R1 owns it.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py -q
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest --collect-only -q | tail -n 1
cd ../.. && grep -rn "app/features/\(discovery/repository\|suggestions/service\.py\|translation/snapshot_enqueue\)" docs/ ; ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. The collected count matches the value in the refactor report. The grep prints nothing, because no live doc cites a legacy path. The grep pattern lists three examples. The implementer adds every legacy path from `inventory.md` to the pattern. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each retired test by name, the collected count before and after, and the outcome of the refactor pass. Write "no refactor needed" with the reason, if that applies._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-z1 .worktrees/features-z1 origin/refactor/features-layering`.
- Commit the red tests first, as `test(layout): ...`. Then commit the green change as `refactor(layout): ...` and the doc change as `docs(planning): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-z1`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-z1`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
