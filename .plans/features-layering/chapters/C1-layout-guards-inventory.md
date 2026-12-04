---
name: Chapter C1 - Layout guards and inventory
overview: "Widens the layer guards to plural names, adds the layout checker, and writes the module inventory that fixes the touches of every feature chapter."
id: C1
depends_on: [C0]
touches:
  - apps/api/tests/test_architecture.py
  - apps/api/tests/test_snapshot_enqueue_layering.py
  - apps/api/tests/test_feature_layout.py
  - apps/api/tests/layout_ast.py
  - apps/api/tests/feature_layout/
  - .plans/features-layering/inventory.md
execution: chapter-implementer
isProject: false
---

# C1 - Layout guards and inventory

**Depends on:** C0 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After C1, every guard recognises plural layer names. A layout checker exists. It passes on today's code, because the allow-lists hold every current violation. `inventory.md` maps all 288 modules to a target layer and a target path. It lists the importers of each feature, and it names the chapter that owns each allow-list entry.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I4.
- 01-rollout.md: Per-chapter gate.
- gaps-and-decisions.md: D2, D10, D14, D16, D18, D19 and O2.
- `apps/api/tests/test_architecture.py` and `apps/api/tests/test_snapshot_enqueue_layering.py`. Read both before the first red test.

## Coordination scope

**Add:**

- `apps/api/tests/test_feature_layout.py`
- `apps/api/tests/layout_ast.py`
- `apps/api/tests/feature_layout/<feature>.txt`, one file for each of the 14 features
- `.plans/features-layering/inventory.md`

**Edit:**

- `apps/api/tests/test_architecture.py`
- `apps/api/tests/test_snapshot_enqueue_layering.py`

**Do not edit:**

- Any file under `apps/api/app/`. C1 moves no module. F01 to F14 own the moves.
- Any file under `.plans/features-layering/chapters/`, and `01-rollout.md`. The chief of staff updates the touches lists after C1 merges.
- `run-ledger.md`. Only the chief of staff edits it.

Allow-list format: one line for each violation. The line holds the module path relative to `apps/api/app/features/`, one space, and the rule ID (I1 or I2). Each line ends with the owning chapter ID, for example `discovery/repository/tasks.py I2 F11`.

## Work items

### Loop 1: widen layer detection

1. **Red.** Add four tests:
   - `test_plural_layer_packages_count_as_low_layer` (happy path, `test_architecture.py`): a `repositories/` package counts as a low layer, as `repository.py` does today.
   - `test_repositories_module_importing_litestar_is_flagged` (negative path, `test_architecture.py`): a module in `repositories/` that imports litestar is flagged.
   - `test_translation_check_matches_plural_package` (`test_snapshot_enqueue_layering.py`): the translation check matches a plural package.
   - `test_discovery_check_matches_plural_package` (`test_snapshot_enqueue_layering.py`): the discovery check matches a plural package.
   Commit the red tests as `test(layout): add plural layer cases`. Run them. Confirm that all four fail, because the detection does not match plural names yet.
2. **Green.** Widen `is_low_layer` and the two `*_repository_hits` helpers. Match both the singular name and the plural package. Keep the change minimal. All four new tests pass, and every existing test still passes.
3. **Refactor.** Move the AST helpers that both files use into `layout_ast.py`. After this move, `test_snapshot_enqueue_layering.py` no longer imports helpers from a test module. Re-run both files after each extraction. Audit `test_architecture.py` (312 lines) against the refactor-step checklist. Extract named helpers until each unit is near 100 lines. Add no test in this step.

### Loop 2: root flatness and dependency direction

1. **Red.** Create `test_feature_layout.py` with five tests:
   - `test_conforming_synthetic_feature_passes` (happy path): a synthetic feature under `tmp_path` holds only allowed root files, a router, a controller, a service and a repository. It passes.
   - `test_extra_root_module_is_flagged` (negative path): a module at the feature root that I1 does not allow is flagged.
   - `test_controller_importing_repository_is_flagged` (negative path).
   - `test_service_importing_controller_is_flagged` (negative path).
   - `test_repository_importing_service_is_flagged` (negative path).
   Stub the checker in `layout_ast.py` so that it raises `NotImplementedError`. Commit the red tests as `test(layout): add layout rule cases`. Run them. Confirm that all five fail for the missing behavior.
2. **Green.** Implement the checker in `layout_ast.py`. It checks I1 for the feature root and I2 for each import direction. Make the five tests pass. Then add two parametrised tests to `test_feature_layout.py`:
   - `test_no_unlisted_layout_violations[<feature>]` fails for any violation that the feature's allow-list does not hold.
   - `test_no_stale_layout_allow_list_entries[<feature>]` fails for any allow-list entry that no longer matches a violation.
   Seed `apps/api/tests/feature_layout/<feature>.txt` for each of the 14 features with every current violation. Each line names its owning chapter, from `inventory.md`. The guard passes on today's code.
3. **Refactor.** Split the checker into one named function for each rule: root, controller, service and repository. Replace any chain of `if` branches over the layer names with a mapping from layer name to rule. Audit `layout_ast.py` and `test_feature_layout.py` against the refactor-step checklist. Re-run the five tests after each extraction.

### Loop 3: inventory

1. **Red.** Add two tests to `test_feature_layout.py`:
   - `test_inventory_lists_every_feature_module` (happy path): every Python module under `apps/api/app/features` has one row in `inventory.md`, with a target layer and a target path.
   - `test_inventory_rejects_unmapped_module` (negative path, D14): an inventory that omits one module makes the check fail. The test builds that inventory in `tmp_path`.
   Commit the red tests as `test(layout): add inventory cases`. Run them. Confirm that both fail. The file is missing, and the check function is a stub.
2. **Green.** Write `.plans/features-layering/inventory.md`. Generate the 288 rows with a script, then review each layer decision by hand. Each row holds:
   - the module path, and its layer.
   - the target path.
   - the owning chapter (F01 to F14).
   - the module's line count, and a flag when it exceeds 100 lines.

   Below the rows, record these sections:
   - the importers of each feature, outside the feature folder: app code, tests and scripts.
   - each string-literal module path that a patch target names (D19).
   - the import cycles K1 to K4 from the scan.
   - the legacy paths that Z1 must check in the live docs.

   Mark every allow-list entry with its owning chapter. Make the two inventory tests pass.
3. **Refactor.** Audit the inventory check function and its helpers against the refactor-step checklist. Add no test in this step.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Layer detection (loop 1) | `test_plural_layer_packages_count_as_low_layer`, `test_translation_check_matches_plural_package`, `test_discovery_check_matches_plural_package` | `test_repositories_module_importing_litestar_is_flagged`. The existing singular tests still pass. |
| Layout rules (loop 2) | `test_conforming_synthetic_feature_passes` | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Allow-lists (loop 2) | `test_no_unlisted_layout_violations` passes for all 14 features on today's code | `test_no_stale_layout_allow_list_entries` fails when an entry no longer matches a violation |
| Inventory (loop 3) | `test_inventory_lists_every_feature_module` | `test_inventory_rejects_unmapped_module` |
| Behavior (I5) | OpenAPI JSON hash and machine contract hash equal the C0 baseline | Collected test count is at or above the C0 baseline |

## Review gate

- `inventory.md` has exactly one row for each of the 288 modules. It has no row for a module that does not exist.
- Each allow-list entry names its owning chapter. Each feature's importer list is complete.
- The chief of staff checks the touches of each F chapter against `inventory.md`. The chief then updates the chapter frontmatter and `01-rollout.md`, and waits for O1.
- The return includes the fields that D16 requires.

## Out of scope

- Moving any module. F01 to F14 own the moves.
- Removing any allow-list. Z1 owns that.
- Changing any live doc. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. The pytest run passes. Every test in the Layer detection, Layout rules, Allow-lists and Inventory rows passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline in the run ledger.

## Refactor report

_Filled in by the implementer. Record the outcome of each audit step: the split or extraction made, or "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-c1 .worktrees/features-c1 origin/refactor/features-layering`.
- Commit the red tests first, as `test(layout): ...`. Then commit the green change, as `test(layout): ...` or `refactor(layout): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-c1`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-c1`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
