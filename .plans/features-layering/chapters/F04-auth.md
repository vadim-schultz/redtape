---
name: Chapter F04 - auth
overview: "Moves the auth feature into the target layout. Auth is imported by four other features, so this chapter rewrites those imports too."
id: F04
depends_on: [C1]
touches:
  - apps/api/app/features/auth/
  - apps/api/tests/feature_layout/auth.txt
  - apps/api/app/features/discovery/candidate_machine_controller.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/discovery/guards.py
  - apps/api/app/features/discovery/machine_controller.py
  - apps/api/app/features/search/machine_controller.py
  - apps/api/app/features/suggestions/dependencies.py
  - apps/api/app/features/suggestions/submission.py
  - apps/api/app/features/suggestions/submitter.py
  - apps/api/app/features/translation/machine_controller.py
  - apps/api/app/features/translation/snapshot_machine_controller.py
  - apps/api/scripts/issue_api_key.py
  - apps/api/scripts/set_user_role.py
  - apps/api/tests/auth_support.py
  - apps/api/tests/discovery_support.py
  - apps/api/tests/test_api_key_service.py
  - apps/api/tests/test_auth_request_resolution.py
  - apps/api/tests/test_current_user.py
  - apps/api/tests/test_discovery_emit.py
  - apps/api/tests/test_discovery_entity_dedup.py
  - apps/api/tests/test_discovery_fanout.py
  - apps/api/tests/test_discovery_flow_aggregates.py
  - apps/api/tests/test_discovery_flow_route.py
  - apps/api/tests/test_discovery_idempotency.py
  - apps/api/tests/test_discovery_machine_api.py
  - apps/api/tests/test_discovery_machine_catalogue_read.py
  - apps/api/tests/test_discovery_machine_entities.py
  - apps/api/tests/test_discovery_run.py
  - apps/api/tests/test_discovery_runs_hygiene.py
  - apps/api/tests/test_discovery_runs_stage.py
  - apps/api/tests/test_discovery_task_requeue.py
  - apps/api/tests/test_guard_session.py
  - apps/api/tests/test_issue_api_key_script.py
  - apps/api/tests/test_jwt_verifier.py
  - apps/api/tests/test_me_endpoint.py
  - apps/api/tests/test_principal.py
  - apps/api/tests/test_role_guards.py
  - apps/api/tests/test_set_user_role.py
  - apps/api/tests/test_suggestion_requirement_kind.py
  - apps/api/tests/test_suggestions_machine_submit.py
  - apps/api/tests/test_suggestions_read.py
  - apps/api/tests/test_suggestions_submit.py
  - apps/api/tests/test_vote_endpoints.py
execution: chapter-implementer
isProject: false
---

# F04 - auth

**Depends on:** C1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The auth feature follows the target layout. Auth imports no other feature. Four features import auth: discovery, search, suggestions and translation. This chapter rewrites only the import lines that point at moved auth modules, in those features and in the tests and scripts. After F04, no auth module remains at a legacy path, the auth allow-list is empty, and behavior is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate, and the note on batch 3.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for auth, its importers, its allow-list entries and its test files.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The auth modules under `apps/api/app/features/auth/`.
- The import lines and patch strings that point at a moved auth module. The importer files are in discovery, search, suggestions and translation, and in the tests and scripts that `inventory.md` lists for F04. Change only those lines.
- `apps/api/tests/feature_layout/auth.txt`. Remove the entries that F04 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any other line in the importer files. Those files may hold lines that other chapters move.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F04 owns from `apps/api/tests/feature_layout/auth.txt`. For F04 that is every entry. Commit the change as `test(layout): empty the auth allow-list`. Run `uv run pytest tests/test_feature_layout.py -k auth -q`. Confirm that `test_no_unlisted_layout_violations[auth]` fails and names each module that violates I1 or I2.
2. **Green.** Move each auth module to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Rewrite each import and string-literal patch target that names a moved module, in the importer files named above (D19). Change no other line in those files. Run `uv run ruff check --fix --select I` on the touched files. Run the guard test and the auth test files. Commit the change as `refactor(auth): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[auth]` passes, and the auth test files pass.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in `features/auth/` against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the auth tests after each extraction.

Refactor candidates:

- `auth/dependencies.py` (164 lines). `dependencies.py` stays at the feature root (I1), so it holds only the DI providers. Move any business rule or I/O that the file holds into `services/` or `adapters/`. Keep each provider as a short named function.
- The inventory names the other auth modules over 100 lines. Audit each of them too.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[auth]` passes | Red step: the same test fails and names each violating module |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Auth behavior | The auth test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Importer lines | The importer files import each moved module from its new path | An import that still names a legacy auth path fails the test run (I6) |

## Review gate

- The guard and the auth tests pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `git diff` of each importer file changes only the import lines and patch strings that name a moved auth module.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F04.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Discovery, search, suggestions and translation, except for the import lines named above. Their own chapters own their moves (F08 to F14, F07 and F10).
- Events. F05 owns it.
- Removing the allow-list file. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <auth test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f04 .worktrees/features-f04 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(auth): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f04`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f04`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
