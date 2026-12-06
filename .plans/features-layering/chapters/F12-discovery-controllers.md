---
name: Chapter F12 - discovery controllers
overview: "Moves the discovery controller modules into the target layout and routes their three direct repository calls through the discovery service, so each controller imports only services."
id: F12
depends_on: [F11]
touches:
  - apps/api/app/features/discovery/machine_controller.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/discovery/controllers/
  - apps/api/tests/feature_layout/discovery.txt
  - apps/api/app/features/candidates/dependencies.py
  - apps/api/app/features/discovery/candidate_machine_controller.py
  - apps/api/app/features/discovery/router.py
  - apps/api/app/features/discovery/taxonomy_machine_controller.py
  - apps/api/app/features/search/controllers/machine.py
  - apps/api/app/features/translation/controllers/machine.py
  - apps/api/app/features/translation/controllers/snapshot_machine.py
  - apps/api/scripts/backfill_common.py
  - apps/api/scripts/backfill_search.py
  - apps/api/scripts/backfill_snapshot_translations.py
  - apps/api/scripts/backfill_translations.py
  - apps/api/scripts/upgrade_tail_translations.py
  - apps/api/tests/test_backfill_search.py
  - apps/api/tests/test_backfill_search_locale.py
  - apps/api/tests/test_backfill_translations.py
  - apps/api/tests/test_candidates_public_api.py
  - apps/api/tests/test_db_headroom.py
  - apps/api/tests/test_discovery_artifacts_api.py
  - apps/api/tests/test_discovery_list_providers.py
  - apps/api/tests/test_discovery_machine_collaborators.py
  - apps/api/tests/test_embedding_machine_api.py
  - apps/api/tests/test_guard_session.py
  - apps/api/tests/test_shared_paging_locale.py
  - apps/api/tests/test_snapshot_enqueue_backfill.py
  - apps/api/tests/test_snapshot_enqueue_upload.py
  - apps/api/tests/test_translation_machine_api.py
  - apps/api/tests/test_upgrade_tail_translations.py
  - apps/api/tests/translation_read_support.py
execution: chapter-implementer
isProject: false
---

# F12 - discovery controllers

**Depends on:** F11 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The discovery controller modules follow the target layout. Two or more controller units form a `controllers/` package (D2). A single unit stays a module. `dependencies.py` stays at the feature root (I1). It holds only the DI providers. The scan found three controller-to-repository imports in discovery. After F12, each controller imports only services. The discovery service module at `service.py` still exists in this chapter, because F13 moves it. So F12 routes those calls through that module. After F12, the allow-list entries that F12 owns are gone, and behavior is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I3. I2 says that a controller imports services, not repositories or adapters.
- 01-rollout.md: Per-chapter gate, and the batch note for the discovery chapters.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the discovery controller rows, the importers, the allow-list entries that F12 owns, and the test files.

## Coordination scope

**Add:**

- `apps/api/app/features/discovery/controllers/`, with the modules that the inventory names. Create it only when the inventory names two or more controller units.
- A method on the discovery service module, only when a controller's repository call needs one. Add it to `service.py`, which F13 moves later.

**Edit:**

- `apps/api/app/features/discovery/machine_controller.py`, and the other controller modules that the inventory names.
- `apps/api/app/features/discovery/dependencies.py`. Move business rules or I/O out of it, and keep the providers.
- The import lines and patch strings that name a moved controller module, in the importer files that `inventory.md` lists for F12. Change only those lines.
- `apps/api/tests/feature_layout/discovery.txt`. Remove only the entries that F12 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path. A route keeps its path, its method and its response.
- Repository modules. F11 owns them.
- The discovery service module, except to add the method named above. F13 owns its move.
- Entries in `discovery.txt` that F13 or F14 own.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove from `apps/api/tests/feature_layout/discovery.txt` only the entries that F12 owns. The inventory marks them with `F12`. Those entries include the three controller-to-repository violations. Commit the change as `test(layout): empty the discovery controller allow-list entries`. Run `uv run pytest tests/test_feature_layout.py -k discovery -q`. Confirm that `test_no_unlisted_layout_violations[discovery]` fails and names each controller that violates I1 or I2.
2. **Green.** Move each controller module to its target path in `inventory.md`. Create `controllers/` only when two or more controller units exist. Replace each of the three direct repository calls with a call to a method on the discovery service module. The method performs the same query and returns the same result. Keep every route's path, method and response unchanged. Reduce `dependencies.py` to the DI providers, and move the rest to a named unit in `services/` or `adapters/` that the inventory names. Rewrite each import and string-literal patch target that names a moved module (D19). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the discovery test files. Commit the change as `refactor(discovery): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[discovery]` passes with the entries that F13 and F14 own still listed. The discovery test files pass. Every route returns the same status code and body for the same request.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every controller module and `dependencies.py` against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the discovery tests after each extraction.

Refactor candidates:

- `machine_controller.py` (254 lines). A controller holds one route group per handler. Split the module into one unit per route group when the groups are independent. Keep each handler short. Move each branch of a dispatch that has three or more arms into a named unit.
- `dependencies.py` (179 lines). Keep the providers as short named functions. Move any logic to a named unit in `services/` or `adapters/`.

The inventory names every other discovery controller module over 100 lines. Audit each one.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[discovery]` passes. The F13 and F14 entries stay listed. | Red step: the test fails and names each violating controller |
| Controller-to-repository rule | No controller imports a repository. A search of the discovery controllers finds no `repository` import. | `test_controller_importing_repository_is_flagged` fails if a controller imports a repository |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Route behavior | Each route returns the same status code and body as before | A changed status code or body fails the discovery tests |
| Discovery behavior | The discovery test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |

## Review gate

- The guard and the discovery tests pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `discovery.txt` holds no entry marked `F12`. Every entry marked `F13` or `F14` is still there.
- `dependencies.py` holds DI providers only.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F12.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Repository modules. F11 owns them.
- The discovery service module's move. F13 owns it.
- Removing the allow-list file. Z1 owns that.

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

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f12 .worktrees/features-f12 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(discovery): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f12`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f12`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
