---
name: Chapter F02 - locations
overview: "Moves the locations feature, including the OpenPLZ client, into the controller, service, repository and adapter layout."
id: F02
depends_on: [C1]
touches:
  - apps/api/app/features/locations/
  - apps/api/tests/feature_layout/locations.txt
  - apps/api/scripts/import_openplz_locations.py
  - apps/api/tests/test_import_openplz_incremental.py
  - apps/api/tests/test_locations_repository.py
  - apps/api/tests/test_openplz_client.py
  - apps/api/tests/test_shared_paging_locale.py
execution: chapter-implementer
isProject: false
---

# F02 - locations

**Depends on:** C1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The locations feature follows the target layout. The OpenPLZ client is external I/O, so it moves under `adapters/`. The inventory records the final path. The locations feature imports no other feature, and no feature imports it. After F02, no locations module remains at a legacy path, the locations allow-list is empty, and behavior is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6. The rule for `adapters/` covers OpenPLZ.
- 01-rollout.md: Per-chapter gate.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for locations and `openplz/`, its importers, its allow-list entries and its test files.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The locations modules under `apps/api/app/features/locations/`, including `openplz/`.
- The import lines and patch strings that point at a moved module, in the importer files that `inventory.md` lists for F02. The plan expects the `scripts/` modules that use OpenPLZ to appear in that list. Change only those lines.
- `apps/api/tests/feature_layout/locations.txt`. Remove the entries that F02 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any module of another feature.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.
- `docs/planning/directions/data-model-migrations/04-openplz-location-import.md`. Z1 updates that doc.

## Work items

1. **Red.** Remove the entries that F02 owns from `apps/api/tests/feature_layout/locations.txt`. For F02 that is every entry. Commit the change as `test(layout): empty the locations allow-list`. Run `uv run pytest tests/test_feature_layout.py -k locations -q`. Confirm that `test_no_unlisted_layout_violations[locations]` fails and names each module that violates I1 or I2.
2. **Green.** Move each module to its target path in `inventory.md`. Move the OpenPLZ client to the path that `inventory.md` gives under `adapters/`. Split a module only when `inventory.md` marks it for a split. Rewrite every import and string-literal patch target that names a moved module (D19). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the locations tests. Commit the change as `refactor(locations): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[locations]` passes, and the locations test files pass.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in `features/locations/` against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the locations tests after each extraction.

Refactor candidates:

- `locations/openplz/client.py` (197 lines). The client sends HTTP requests and maps the responses. Split it when the two jobs are independent types or functions. Otherwise keep it, and record the reason.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[locations]` passes | Red step: the same test fails and names each violating module |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Locations behavior | The locations test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Adapter rule | The OpenPLZ client sits under `adapters/` and imports no litestar (I3) | A module under `adapters/` that imports litestar is flagged by the guard |

## Review gate

- The guard and the locations tests pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F02.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Every other feature. F01 and F03 to F14 own their moves.
- The OpenPLZ data-model doc. Z1 owns it.
- Removing the allow-list file. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <locations test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f02 .worktrees/features-f02 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(locations): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f02`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f02`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
