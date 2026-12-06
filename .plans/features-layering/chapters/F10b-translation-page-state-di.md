---
name: Chapter F10b - Translation page-state through Litestar DI
overview: "Removes the translation repository's import of a discovery module. The page reads reach the repository through a Litestar DI provider, as the general rule for cross-feature collaborators requires."
id: F10b
depends_on: [F10]
touches:
  - apps/api/app/features/translation/repositories/snapshot_enqueue.py
  - apps/api/app/features/translation/services/snapshot_enqueue.py
  - apps/api/app/features/translation/dependencies.py
  - apps/api/tests/test_snapshot_enqueue_layering.py
execution: chapter-implementer
isProject: false
---

# F10b - Translation page-state through Litestar DI

**Depends on:** F10 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Why this chapter exists

`translation/repositories/snapshot_enqueue.py` imports `ProcedurePageReads` from `discovery/page_reads.py` and builds it inside `PageStateRepository.__init__`. The F10 guard let the import through, because the discovery module sat at the feature root and was not named as a repository. F11 and F13 move that module, and then the import becomes a service import from a repository, which I2 forbids. The user ruled that a cross-feature collaborator is wired through a Litestar DI provider, not imported into a repository.

## Goal

After F10b, `translation/repositories/snapshot_enqueue.py` imports no module of another feature. The page reads arrive through the repository's constructor. A Litestar provider in `translation/dependencies.py` builds the discovery `ProcedurePageReads` and hands it to the service, which passes it on. Behaviour is unchanged (I5).

## Read first

- `apps/api/app/features/translation/repositories/snapshot_enqueue.py`: `PageStateRepository`, and the call that builds `ProcedurePageReads`.
- `apps/api/app/features/translation/services/snapshot_enqueue.py`: where `PageStateRepository` is constructed and where `ProcedurePageReads` is imported.
- `apps/api/app/features/discovery/page_reads.py`: the type you inject. It stays at the discovery root until F13.
- `apps/api/tests/test_snapshot_enqueue_layering.py`: the guard that names the repository.
- The Litestar dependency pattern used by other features' `dependencies.py` files.

## Coordination scope

**Add:** `apps/api/app/features/translation/dependencies.py`, with the provider.

**Edit:** the two files under `repositories/` and `services/` named above, and the guard test only if it pins a path.

**Do not edit:** any discovery module. Any file under `apps/api/app/main.py`. Any allow-list entry.

## Work items

1. **Red.** Add two tests:
   - `test_page_state_repository_uses_the_reads_it_is_given` (happy path). A `PageStateRepository` built with a fake page reads uses those reads, and the result is the same as before.
   - `test_snapshot_enqueue_repository_imports_no_other_feature` (negative path). An AST check of `translation/repositories/snapshot_enqueue.py` finds no import from `app.features.` other than `app.features.translation`.
   Commit the red tests as `test(features): ...`. Confirm both fail for the right reason: the constructor does not accept the reads, and the repository still imports discovery.
2. **Green.** Give `PageStateRepository` a constructor parameter of a Protocol type that the translation feature defines. Add the provider in `translation/dependencies.py` that builds the discovery reads and passes them to the service. The service passes them on. Keep behaviour identical.
3. **Refactor.** Walk `snapshot_enqueue.py` (repository and service) against the refactor-step checklist. Report the outcome.

## Gate

1. Red commits first, each failing for the named reason.
2. `redtape_pytest_f10b`: the narrow suite for `tests/test_snapshot_enqueue*.py` and `tests/test_translation*.py` passes.
3. The full `./ci.sh` runs under the lock on the final commit. Only the inventory test may fail.
4. The three hashes equal the baseline.
5. The collected count is at or above the loop head's count.
6. `git diff --name-only refactor/features-layering...refactor/features-f10b` lists only the touches above.

## Git workflow

- Branch: `refactor/features-f10b` from the local loop branch. Worktree: `.worktrees/features-f10b`.
- Do not push. Do not open a pull request. The chief of staff merges with `git merge --no-ff`.
- Use `uv run` for pytest, not `.venv/bin/pytest`.
