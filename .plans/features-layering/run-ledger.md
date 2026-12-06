# Features layering - run ledger

The chief of staff fills this ledger during the run.

## Run settings

- Release branch: `main`. Loop branch: `refactor/features-layering`, local only, based on `origin/main` at `a06368f1`.
- Loop worktree: `.worktrees/features-layering` (D8). `.worktrees/` is listed in the local `.git/info/exclude`, not in a tracked file.
- Host: GitHub through `gh`. `gh auth status` and `git remote get-url origin` pass (D9).
- Local gate: `./ci.sh`. The script takes no arguments, so `./ci.sh unit` runs the full gate.

## Git policy deviation

The rollout's "Git and host" section and C0 step 4 push the loop branch and open one pull request per chapter. The chief-of-staff git model and the global git workflow say that chapter branches stay local, chapters get no pull request, and the loop branch is pushed only with the release pull request. The run follows the local-first model:

- The loop branch is not pushed in C0. Nothing is pushed before R1.
- Each chapter merges into the loop branch with `git merge --no-ff`. No chapter pull request is opened.
- The chapter-implementer is told not to push and not to open a pull request.

## Baseline (C0, `origin/main` a06368f1)

| Item | Value | Runs |
| --- | --- | --- |
| Test count, `pytest --collect-only -q`, `REQUIRE_DB=1`, `redtape_pytest` | 2321 | 2 (2321, 2321) |
| `apps/web/src/test/contract/openapi.schemas.json` sha256 | `2fe1eec01aec1b8b3d2f65336fdc5e5af7ca6f86d7e67d3d25b4bdb31f4a7b56` | 2 (identical, tree clean) |
| `apps/api/tests/fixtures/discovery_machine_contract.json` sha256 | `c3e3359b42f2fd25c25810eea64527bce2f5674495feda88362f475ed630321e` | 2 (identical, tree clean) |
| `apps/api/tests/fixtures/machine_vocabulary.json` sha256 | `eb6134acc97dbf05ee4ce653b26acada64ed9f0b2e72d5452c0a97846dead439` | 2 (identical, tree clean) |

Commands, run from `apps/api` with `PYTHONPATH=.`:

- Count: `DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest --collect-only -q`
- OpenAPI: `uv run python scripts/export_openapi.py`, then `sha256sum` of the written file. The script writes to a file and does not print the JSON.
- Contract: `uv run python -m scripts.export_machine_contract`, then `sha256sum` of both written fixtures.

## Resolved open items

- O8: Postgres is the compose service `redtape-db-1` (`pgvector/pgvector:pg16`) on `127.0.0.1:5432`. Database `redtape_pytest` exists.
- O9: `GET /health` returns 200 and `GET /schema` returns 200. `/schema` is the OpenAPI path.

## Fallbacks and environment

- Registries: no `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` or `NPM_CONFIG_REGISTRY` is set. The public index answers. No public-index fallback was used.
- `apps/api/uv.lock` references `pypi.org` and `files.pythonhosted.org` only. `CLAUDE.md` says it references `pypi.packages.rsint.net`. The lock file was not changed.
- Dependencies: `uv sync --frozen` installs only the default set. Pytest, ruff and mypy come from the `dev` extra, so the run used `uv sync --frozen --extra dev`. Exit 0. The lock file is unchanged.

## Local gate result (C0, `a06368f1`)

- `./ci.sh` exits 2. C0 stops here. C1 does not start on a red baseline.
- Passed: API format, lint and mypy; migration round trip; pytest 2290 passed, 29 skipped, 2 xfailed (2321 collected, equal to the baseline); web lint (0 errors, 3 warnings), format, typecheck, test and build; discovery skill checks; actions scripts.
- Failed: discovery-ingest `uv run ruff format --check .`. `uv run` tries to download `anyio==4.15.1` from `pypi.packages.rsint.net`. The host does not resolve from this machine. `apps/discovery-ingest/uv.lock` names that host in 550 places.
- Diagnostic, with the CLAUDE.md fallback (rule 3): `uv export --frozen --no-hashes --no-emit-project` into the scratchpad, then `uv pip install --python .venv/bin/python --index-url https://pypi.org/simple`. Exit 0. The 59 pins came from the public index. Every pin matches the lock, except that `typing-inspection` moved from 0.4.5 to the locked 0.4.4. With that venv: `ruff format --check` passes (584 files), `ruff check` passes, `mypy discovery_ingest` passes (359 files), and `pytest` reports 2740 passed. The only failure is the `uv run` lookup.
- Side effect: the `npm install` in `ci.sh` removed 42 `libc` lines from `apps/web/package-lock.json`. Reverted with `git checkout`. The change was not committed.
- The lock files are unchanged. `ci.sh` drops and recreates `redtape_migrations` and `redtape_pytest` on every run.

Decision (user): use the public index. The plan assumed a corporate index that this machine cannot reach. This is an error in the plan.

- Re-locked `apps/discovery-ingest/uv.lock` with `UV_DEFAULT_INDEX=https://pypi.org/simple uv lock`. This is the fallback that CLAUDE.md rule 4 requires the user to request.
- Checked against the old lock: package names, versions and all 517 artifact hashes are identical. Only the source URLs changed, from `pypi.packages.rsint.net` to `pypi.org` and `files.pythonhosted.org`.
- `apps/api/uv.lock` already pointed at the public index before this change, so both API locks now point at public registries.
- Re-run of `./ci.sh` with the new lock: exit 0. Pytest 2290 passed, 29 skipped, 2 xfailed (2321, equal to the baseline). Web test files 176 passed, tests 1041 passed. Actions scripts 60 passed. Discovery-ingest pytest 2740 passed. The web `package-lock.json` was not changed by this run.

## C1 result

- Chapter branch `refactor/features-c1` at `9f3cb322`: nine commits on `refactor/features-layering` at `eaaf6885`. Three red commits, all test-only: `4c13f39f`, `7ee11dc1` and `576b0b27`. Merged with `git merge --no-ff` at `b04b8e53`. Nothing was pushed, and no PR was opened.
- Chapter gate, run by the implementer on `9f3cb322`: `./ci.sh` exit 0.
- Loop gate after the merge, run by the chief on the loop worktree at `b04b8e53`: `./ci.sh` exit 0. API pytest 2329 passed, 29 skipped, 2 xfailed. Web tests 1041 passed. Discovery-ingest pytest 2740 passed. The plan-only commits that followed do not change code.
- Cleanup: `refactor/features-c1` deleted with `git branch -d` after the merge. Its worktree was removed.
- Changed files: 19, all on the C1 touches list. The chapter worktree was clean.
- Tests: collected 2360 with `REQUIRE_DB=1` (2329 passed, 29 skipped, 2 xfailed). The baseline is 2321, so the chapter added 39. The OpenAPI, contract and vocabulary hashes match the C0 baseline.
- Inventory, checked by a count of the module table: 288 rows, equal to the 288 modules on disk. 51 rows are over 100 lines. Allow-list entries total 219, by owner: F02 2, F03 5, F04 4, F06 4, F07 9, F08 23, F09 33, F10 27, F11 37, F12 14, F13 19, F14 42.
- Derived touches: every F chapter's frontmatter now lists its folders, its allow-list files, and each importer or D19 string target that moves with its modules. `app/main.py` is excluded (D5). The rollout table cells point to the frontmatter. The work-package check reports no findings.
- Batch 2 (F01, F02, F03): no overlap, so the three chapters may run in parallel.
- Batch 3 (F04, F05): overlap in `discovery/dependencies.py` and `suggestions/dependencies.py`, so F04 runs first, then F05.

Open items from the C1 return:

1. Two files stay over 100 lines. `apps/api/tests/test_architecture.py` is 288 lines, and `apps/api/tests/layout_ast.py` is 298 lines. The chapter asked for "near 100 lines". The implementer kept them, because a split needs new test files, and those files lie outside the touches list. Decide whether to allow new test files.
2. D19 count. `gaps-and-decisions.md` says the scan found 13 string targets. The inventory lists 17 rows: 7 runtime module strings, 2 docstring names and 8 guard strings. D19 was not re-decided. Confirm the count.
3. `features/__init__.py` is listed with owner F14, but no F chapter's touches include it, and it does not move. Confirm the owner.
4. The editorial gate, `on-writing-well`, is not installed on this machine. The implementer applied the technical-writing checklist by hand. D16 expects the skill, so the field is a hand check.
5. `tests/test_document_translation_api.py` imports `APP_ROOT` and `module_imports` from `test_architecture.py`. The import still works, and the file lies outside the touches list, so it was not changed.

## Execution rules for F01 to R1

Set by the chief of staff when the user asked for the work package to run to the end.

- Full gate `./ci.sh` runs only under `flock /tmp/claude-1000/s/571466353899/scratchpad/ci-gate.lock`. `ci.sh` recreates `redtape_pytest` and `redtape_migrations` on the shared Postgres, so two gates at once corrupt each other.
- Each parallel chapter runs its narrow pytest on its own database, `redtape_pytest_<id>`.
- Harness preflight: the loop head `b9c3e89a` passed `./ci.sh`. The chapter branches start from `05832094`, which adds only `.plans/` commits. Each chapter records the preflight as inherited, so chapters do not run the 17-minute gate before Red. This departs from the agent's own preflight step, and the run accepts that cost.
- Integration: when a chapter branch contains the current loop head, the merged tree equals the gated chapter tree. The chief then skips a second loop gate. When the loop has moved, the chief merges the loop into the chapter, re-gates the chapter under the lock, and merges. The loop gate runs only when the merged tree differs from the gated tree.
- Batch 3 runs F04 then F05 (the batch 3 overlap check).

## Rulings made during F01 to F03

- F01 ruling (chief of staff). The chapter assumed locales had layout violations and allow-list entries. At the loop head it has neither. Its six modules sit at their target paths, `locations` and `locales` have empty allow-lists, and `test_no_unlisted_layout_violations[locales]` passes. Locales imports no other feature. Its importers already use the target paths. The chapter's goal holds at C1, so F01 is done with no code change. The red-commit rule has no failure to show, so it does not apply. The chapter branch `refactor/features-f01` has no commit and is not merged.
- C1b gap (chief of staff). Invariant I3 says `test_architecture.py` was widened in C1 to cover `domain/` and `adapters/`. C1 did not do it, so `is_low_layer` misses both packages. F02 found this when it wrote its adapter negative test. C1b closes the gap as a small follow-up chapter. C1b must merge into the loop branch before F02, F04 and F14 integrate. Their adapter rules depend on it.
- F02 is blocked on C1b. Its chapter branch `refactor/features-f02` holds one red commit, `6c887fb6`. It resumes after C1b merges.

## Inventory sync rule (added at F03)

The guard `test_inventory_lists_every_feature_module` compares the Module column of `inventory.md` with the files on disk. The first chapter that moves a module breaks it, because the Module column still holds the legacy path. The rule is:

- Chapter implementers do not edit `.plans/`. The chief syncs the Modules table on each chapter branch, as a plan-only commit, before the chapter's full gate runs.
- The sync script is `/tmp/claude-1000/s/571466353899/scratchpad/sync_inventory.py`. It takes the chapter's mapping from each legacy path to its new paths. Moved rows take the first new path as Module, and list every new path as Target. Each further new path gets a row owned by the chapter. Unmoved rows stay byte-identical. Non-row lines stay where they are.
- After the sync, the Modules table again matches the disk, and the Target column keeps the planned final paths.

## Rulings made during F04

- Omitted module in the inventory negative test (chief of staff). `test_inventory_rejects_unmapped_module` hard-coded `auth/guards.py`, and F04 moves that file. The loop now omits `auth/repository.py` instead. That module keeps its path in the target layout. The change is a single test line in `apps/api/tests/test_feature_layout.py`. It was committed on the loop, outside any chapter's touches list.
- Feature services package gap (chief of staff). `is_low_layer` covers the top-level `services` package and files named `service.py` or `*_service.py`. It does not cover a plural `services/` package inside a feature, which F04 creates. C1c closes that gap, as C1b did for domain and adapters. C1c must merge before F04 integrates.

## F05 ruling (chief of staff)

The chapter assumed events had layout violations. At the loop head its four modules sit at their target paths, its allow-list is empty, the guards pass, and it has no cross-feature import. The chapter's goal holds, so F05 is done with no code change and no chapter commit. The red-first rule has no failure to show.

Open item, outside the layout scope: `EventLogService.record` takes five arguments besides `self`. `code-structure.md` sets three as the limit, and a parameter object would change six importers. It is not part of F05's move, so it stays open for you to decide.

## F06 rulings (chief of staff)

- B1: `documents/document_read.py` goes to `documents/services/document_read.py`, not `domain/`. The module imports `TaxonomyService`, and I2 forbids domain from importing a service. The inventory's own rule puts non-pure modules in services.
- D2: `documents/repository.py` stays one module. The O2 default and the inventory both keep it, because it is one class.
- D3: `__init__.py` files for the new packages are approved. The sync adds their inventory rows, owner F06.

## F09 rulings (chief of staff)

- B1: `search/retrieval.py` goes to `search/repositories/retrieval.py`, not `services/`. It builds SQL, and the inventory's own rule makes such a module a repository. Candidate domain and repository modules import it, and I2 forbids those layers from importing a service.
- B2: `lease_task` moves from `search/task_settle.py` into `search/repositories/leased_queue.py`, next to its only caller. It writes the attempt count, which is I/O, so it does not belong in domain. `leased_queue.py` keeps its "keep" row.
- Plan defect: the F09 touches list named five `candidates/` paths that F08 had already moved. The touches list now uses the new paths.
- Forward risk for F14, not an F09 failure: `discovery/flow/queues.py` imports `search.services.queue`, `translation.services.queue` and `translation.services.snapshot_queue`. Its target is a repository, so F14 will hit I2 when it moves that file. Resolve it in F14, not now.

## F10 rulings (chief of staff)

- B1, `translation/events.py`: split at the layer seam. `domain/events.py` keeps the pure `StoredSubscriber` alias. `services/events.py` holds `TranslationStoredEvents`, which opens savepoints and calls subscribers, so it does database I/O. The architecture keeps I/O out of domain.
- B2, `translation/coverage.py`: moves to `services/coverage.py`, not `repositories/coverage.py`. The module builds no SQL and only calls repositories, so the inventory's own rule makes it a service. The guard that forbids discovery from importing a translation repository then passes, because discovery imports a service.
- N1 to N5: approved as the agent proposed. `test_snapshot_enqueue_layering.py` gets the import, pinned-path and synthetic-input rewrites. `test_translation_complete.py` gets the one import rewrite. The red commit uses the `test(features)` prefix.

## F11 rulings (chief of staff)

- Blocker 1, importers: F11 touches now include the 72 importer files that the agent found, from inside discovery, candidates, search, translation, scripts and tests. D4 requires the moving chapter to rewrite every importer in the same change, and the inventory's importer section lists only modules outside the feature folder. The touches list also gains `apps/api/app/features/discovery/domain/`. F12 to F14 keep their own edits in those files.
- Blocker 2, `task_target.py`: re-owned to F11, target `discovery/domain/task_target.py`. It builds SQL clauses and runs none, the same rule as `lanes.py` and `search/domain/task_states.py`. F14 then holds 41 entries. The inventory owner changes at the sync.
- Defaults accepted: the split modules re-export from `repositories/__init__.py`. The guard keeps its legacy prefix. `repository/tasks.py` stays in `repositories/`.

- F11 blocker 3, stale F12 entry: F11 removes `discovery/machine_controller.py I2 F12` in its Green commit. The repository import that caused it has moved to `domain/task_target.py`. F12 keeps its I1 entry for that module.
- F11 blocker 4, `page_reads.py`: moves to `discovery/services/page_reads.py`, not `repositories/`. It builds no SQL and calls `DiscoveryRepository`, so the inventory rule makes it a service. The F10 snapshot-enqueue guard then passes.
- F11 touches gain `discovery/db_errors.py` and `discovery/services/page_reads.py`.

- F11 blocker 5, `page_reads.py`: it stays at the discovery root in F11. Its root I1 allow-list entry moves from F11 to F13, and F13 moves the file into `services/page_reads.py` with the other service modules. Creating `discovery/services/` in F11 would trip the duplicate-layer rule against the root `service.py`, and it would also need an F13-owned entry. The F10 snapshot-enqueue import of this module stays for now. The guard passes, because the root module is not a repository. Open item for you: a dependency-injection port in F10 would remove the translation repository's dependency on a discovery module.
- F11 blocker 3: F11 removes the stale `discovery/machine_controller.py I2 F12` entry in its Green commit.

## User decisions (answers to the open-decision list)

- Crawlers link test, option A: update the broken link targets to the new paths, per chapter. This amends D7 for link targets only. Each chapter that breaks a link fixes it on its own branch, before its merge.
- O6: the count gate becomes the C0 baseline less the tests that Z1 retires and records. Accepted.
- O7: the production base URL is `redtape.cc`. The R1 live check uses it.
- Stale docstring at `apps/api/app/i18n_resolution.py:21`: fix in its own commit. It names `suggestions/slugs.py`, which moves in F07, so the fix lands right after F07 merges.
- O2 module sizes: do not change in this pass.
- D19: 17 string targets. Accepted.
- `on-writing-well`: the skill is not installed, so that check is skipped.
- `CLAUDE.md` step 4: updated to say the API locks point at the public index.
- `EventLogService.record`: fix by creating a DTO. It is a new chapter, F05b, after F14 and before Z1, because its callers move in F07 and in F12 to F14.
- Local-first git: confirmed. The loop branch stays unpushed, chapters get no PR, and the only PR is the release PR at R1. The loop also gets a CI run after each merge.
- Plan additions C1b and C1c, the derived touches, and the chief's inventory sync on each chapter branch: confirmed.
- No-op chapters F01 and F05, and the F06 deviations: confirmed.
- F10 follow-up: fix with a Litestar DI provider, as a general rule for cross-feature collaborators. It is a new chapter, F10b, after F14 and before Z1.
- Test commit prefixes: `test(features)` accepted in place of `test(layout)`.
- Release PR: opened and merged to `main` only after R1 conditions hold. Remote CI must be green, and every chapter must be done. The user's go-ahead on 2026-12-05 covers exactly that condition.

## F10b and F10c (chief of staff)

- F10b is narrowed to option A. The translation repository takes a Protocol that translation defines, and it imports nothing from discovery. `SnapshotEnqueuer` builds the discovery reads by default. Every live caller builds the service from a session, and the discovery providers sit in files F10b may not touch, so a provider would have no consumer.
- Deviation from the user's DI rule: the translation service still imports the discovery reads at its default. This is recorded for you to review.
- F10c, after F14 and before Z1: remove the service's default import. Callers in `discovery/dependencies.py`, `translation/services/enqueue.py`, `translation/services/translation.py`, `translation/router.py`, and the scripts get the reads through Litestar providers.
- F13 rewrites the translation service's `page_reads` import when it moves `page_reads.py`. That file is on F13's touches list.
- F10c rulings (chief of staff, 2026-12-06), on top of the user's DI rule:
  - Translation defines `SnapshotPageReads` (a Protocol that extends the F10b `PageCandidateReads`) and `PageSnapshot` (a read-only `sha256`). The translation services import no discovery module except discovery domain value types. An AST test enforces this.
  - `pages` is a required keyword argument on `SnapshotEnqueuer` and `TranslationEnqueuer`. `TranslationCompletion` takes `pages` too.
  - `ProcedurePageReads` is provided by `discovery/dependencies.py`, under the key `procedure_page_reads`, not by `translation/dependencies.py`. Discovery builds its own reads. The handover named the translation file; the chief moved it, because translation must not construct discovery objects.
  - Scripts and tests are composition roots. They call `ProcedurePageReads.for_session(session)` and pass the result as `pages=`. The handover asked that scripts use providers. A Litestar provider cannot be injected into a plain script, so this is a deviation from the handover's wording, and it is recorded for review.
  - Negative-path guard: no module under `app/`, outside `translation/dependencies.py` and `translation/services/`, may call `SnapshotEnqueuer(` or `TranslationEnqueuer(`.
  - First implementer run, stopped (report on `a2c561a2`): two blockers. The chapter is amended on its branch at `946a3752`. The loop receives the amendment at the merge.
  - Blocker 1, touches gap (chief's omission). The chief's grep covered `TranslationCompletion(` and not the `provide_*(` functions. Two test files call the changed providers. `tests/test_search_locale_text.py` and `tests/test_snapshot_enqueue_upload.py` are now on the touches list.
  - Blocker 2, duplicate provider. `procedure_page_reads` in both the translation router and the discovery map fails in Litestar (`ImproperlyConfiguredException`, because `Provide` equality compares the callable). The translation machine and snapshot routers nest under `discovery_machine_router`, which carries the discovery map. The key is registered once, in the discovery map. The translation router keeps only `translation_completion`.
  - Approved deviations: `SnapshotPageReads` is `@runtime_checkable`, because Litestar's `isinstance` check returns 500 without it. Loop A may carry temporary wiring, which loop B removes. The enqueuer keys are registered in the discovery map only, because no translation handler uses them.

## Z1 (chief of staff, 2026-12-06)

- O6 count rule, applied. The floor is the C0 baseline (2321) less the retired tests (14), which is 2307. The Z1 branch collects 2362, which clears the floor. The two tests Z1 adds raise the count, so the count is not required to equal the baseline. The chapter's "equals" wording in its happy-path row is an error, and the floor rule governs (rollout gate item 5, I5).
- Retired tests, by name: the 14 parametrized cases of `test_no_stale_layout_allow_list_entries`, one per feature (auth, candidates, discovery, documents, events, fair_selection, locales, locations, metrics, search, suggestions, taxonomy, translation, voting). The helper `_read_allow_list` was removed.
- Preflight substitute confirmed. The root `ci.sh` has no `unit` stage, so the narrow baseline ran. The full gate ran under the lock on the chapter branch.
- Follow-up, not in Z1's touches list: `apps/api/tests/layout_ast.py`, the docstring of `_module_key`, still says "as allow-lists key it". Fix it in a later pass. It does not block R1.
- The Z1 chapter's git section described an origin-based worktree and a per-chapter pull request. The chief amended it to the local-first model on the chapter branch (`26fa772d`).

## F05b (chief of staff, 2026-12-06)

- Owner of the two new inventory rows is `F05`, not `F05b`. The layout guard reads the owner column with `F\d{2}` (`tests/layout_ast.py`). The suffix made both rows unmapped, and the guard failed on the first gate. Changing the guard is outside F05b's touches. `F05` is the events feature's chapter, so the rows keep their feature owner.
- The loop head moved by plan-only commits after the chapter base. The subagent's merge of the loop into `refactor/features-f05b` was denied by the auto-mode classifier, and it was not retried. The user chose "Merge chapter into loop now". The chief merged the chapter into the loop with `--no-ff`. The loop's `apps/` tree is identical on both heads, so the merged code is the code the chapter gate ran on. The gate ran on the chapter branch, not after a loop-into-chapter merge. This departs from the ledger's merge rule, and it is recorded here.
- The chapter worktree was created with a relative path from the loop worktree, which nested it under `.worktrees/features-layering/`. It was moved to `.worktrees/features-f05b`. The move broke the absolute shebangs in the chapter's `.venv`, so the venv was rebuilt with `uv sync --frozen --extra dev`. The chapter gate ran three times: the first run failed on the broken venv, the second failed on the owner code, and the third passed.
- Gate on the chapter: exit 0. 2339 passed, 29 skipped, 2 xfailed. 2370 collected, against the loop head's 2368 and the C0 baseline's 2321. The OpenAPI and contract hashes equal the baseline. `apps/web/package-lock.json` was rewritten by `ci.sh` and reverted.

## F14 ruling (chief of staff, forward risk from F13)

- A module that imports a service may not sit in `domain/` or `repositories/`. It either moves to `services/`, or its service import is replaced by a value type that moves into `domain/`, the same seam split used for `LatestSnapshot`. Prefer the second when the module's logic is pure. Otherwise use the first.
- `discovery/domain/fanout.py`, `flow/domain/context.py`, `flow/domain/facts.py`, `flow/domain/present.py`, and `flow/repositories/queues.py` fall under this rule. F14 decides each one by the rule and reports it.
- `discovery/list_query.py` (`DiscoveryListQuery`) has no user after F12. F14 deletes it, after confirming with a search that nothing imports it.

## Chapter status

The loop branch `refactor/features-layering` is local and unpushed. The table records the merge commits.

| Chapter | Status | Notes |
| --- | --- | --- |
| C0 | done | baseline recorded; gate green after the public-index re-lock of discovery-ingest |
| C1 | merged `b04b8e53` | layout guards and inventory |
| C1b | merged `feadf7ed` | domain and adapters count as low layers (guard gap) |
| C1c | merged `b22e9b21` | feature services package counts as low layer (guard gap) |
| F01 | no-op | locales already at target; no chapter commit |
| F02 | merged `16bcf414` | locations |
| F03 | merged `b5587ef1` | fair_selection and metrics |
| F04 | merged `7be367b4` | auth |
| F05 | no-op | events already at target; no chapter commit |
| F05b | merged `bb22ad50` | DTO `SuggestionEventDraft` for `EventLogService.record`. Chapter commits `1b9c3b39`, `a01ddea0`, `c8e9e8a1`; inventory sync `33aa83ae`, `ef2b3976`. Full gate on the chapter: 2339 passed, 2370 collected, the three hashes match. The loop CI after the merge: exit 0 (2339 passed, 29 skipped, 2 xfailed). |
| F06 | merged `b0407615` | documents and taxonomy |
| F07 | merged `12228961` | suggestions and voting |
| F08 | merged `31fa807b` | candidates |
| F09 | merged `deb98150` | search |
| F10 | merged `7ff295c1` | translation |
| F10b | merged `356cf2e4` | translation repository takes page reads through its constructor (option A) |
| F10c | merged `81f38547` | full Litestar DI for `SnapshotEnqueuer` and the translation service (user ruling 2026-12-06). Chapter commits `cc5a332b`, `5b522759`, `dbbc3d97`, `f55fc21f`; chapter amendment `946a3752`; inventory sync `1b0475c8`. Gate on the chapter: exit 0, 2343 passed, 2374 collected, hashes match the baseline. Loop CI after the merge: exit 0 (2343 passed, 29 skipped, 2 xfailed). |
| F11 | merged `39628ed6` | discovery repositories |
| F12 | merged `f8845fd6` | discovery controllers |
| F13 | merged `0f419465` | discovery services |
| F14 | merged `f837cae3` | discovery domain, adapters, flow and leftovers; allow-list empty |
| Z1 | merged `ba3f0b72` | close: deleted the 14 allow-list files, retired 14 stale-entry test cases (`test_no_stale_layout_allow_list_entries`, one per feature), updated four D11 docs (`discovery-layer.md` already cited the new path). Chapter commits `a8867972`, `a6615b7c`, `c372e4d1`, `3f51871b`. Chapter gate: exit 0, 2331 passed, 2362 collected (floor 2307). Loop CI after the merge: exit 0 (2331 passed). |
| R1 | pending | release: final gate, PR to `main`, merge when remote CI is green, live check against `redtape.cc` |
| Final gate | pending | run at R1 |

## Handover, 2026-12-06

### Decisions made by the user in this session

- DI rule (general): a cross-feature collaborator is wired through a Litestar DI provider, not imported into a repository or a domain module. Saved to memory.
- F10c is done before the release, not after it. It covers `SnapshotEnqueuer` and the translation service, so the translation service also takes its discovery reads through DI, with no default import of discovery.
- O3 is resolved. The discovery queues are drained, so R1 merges when it is ready, with no run check.
- O6 is accepted. The gate count becomes the C0 baseline less the tests Z1 retires and records.
- O7: the production base URL is `redtape.cc`.
- Crawlers link test: option A. Broken link targets are updated to the new paths, per chapter, on the chapter's branch. This amends D7 for link targets only.
- O2 module sizes: do not change in this pass.
- D19 count: 17 string targets, accepted.
- on-writing-well: skip the check, since the skill is not installed.
- CLAUDE.md step 4: updated (public index). Done.
- Stale docstring in `app/i18n_resolution.py`: fixed in its own commit. Done.
- EventLogService.record: fix by a DTO. Chapter F05b, before Z1.
- Local-first git: confirmed. The loop branch is unpushed, chapters get no PR, and the only PR is the release PR at R1. Run the CI on the loop after each merge.
- Plan additions C1b, C1c, F10b, F10c, the derived touches, and the chief's inventory sync per chapter branch: confirmed.
- F01 and F05 no-ops and the F06 deviations: confirmed.
- Test commit prefixes: `test(features)` accepted in place of `test(layout)`.
- Release: open the PR to `main` and merge it when remote CI is green. This applies only when every chapter is done, including F05b, F10c, and Z1.

### Current state

- Loop branch `refactor/features-layering` is at the F14 merge, `f837cae3`, plus the status and handover docs. It was pushed to `origin` at `b24ba26b` on the user's request, after the loop CI for F14 exited 0. No PR is open. The PR to `main` still waits for R1.
- The loop CI after the F14 merge was queued at handover. Check its log before F05b starts. If it fails, fix it first.
- The loop has no open chapter branch and no open worktree. Check with `git worktree list` before creating one.

### Next steps, in order

1. **F05b.** Write the chapter file. The DTO replaces the five-argument `EventLogService.record`. Find the callers with a search at run time, since F07 through F14 moved several of them. Gate, merge, and run the loop CI.
2. **F10c.** Write the chapter file. Add `translation/dependencies.py`, with providers for `ProcedurePageReads`, `SnapshotEnqueuer` and `TranslationEnqueuer`. Remove the discovery default import from `translation/services/snapshot_enqueue.py`. Move the constructions in `discovery/dependencies.py`, `translation/services/enqueue.py`, `translation/services/translation.py`, `translation/router.py` and the three backfill and upgrade scripts onto the providers. Update the tests that build these from a session. Gate, merge, and run the loop CI.
3. **Z1.** Read `Z1-close.md`. Delete the allow-list files. Retire the stale-entry tests and record each one, per O6. Update the five D11 live docs. Check the Z1 touches list for stale paths first. Gate, merge, and run the loop CI.
4. **R1.** Run the final gate on the loop head. Push the loop with `git push -u origin refactor/features-layering`. Open the PR to `main` with `gh pr create`. Use `--body-file` for the body. Wait for remote CI with `gh pr checks --watch`. Merge with `gh pr merge --merge` only when remote CI is green. Run the live check: `GET https://redtape.cc/health` returns 200, and the served OpenAPI hash equals the C0 baseline. Record the PR URL, the merge SHA and the live result in the Final gate row.

### Method to keep

- Each chapter runs in `.worktrees/features-<id>`, branched from the loop head, with its own test database `redtape_pytest_<id>`. Create the database with `docker exec redtape-db-1 psql -U postgres -tAc "CREATE DATABASE redtape_pytest_<id>"`.
- Every full gate runs under one shared `flock` lock, from the worktree root: `flock <lock> ./ci.sh`. Use one lock path for all gates. The session scratch path can change, so set it in the new session and use it for every gate.
- Before each merge: merge the loop into the chapter branch, sync the inventory on the chapter branch (plan-only commit), fix broken crawlers links on the branch, then run the gate once. Merge with `git merge --no-ff`. Remove the worktree, then `git branch -d` from the loop worktree.
- Revert `apps/web/package-lock.json` after each gate. `ci.sh` rewrites it. Never commit a lock file.
- Use `uv run` for pytest. Check `ruff format --check`, `ruff check` and `ruff check --select I` before each commit.
- Sync script: a helper that takes a chapter's legacy-to-new mapping, and writes the Modules table. It keeps unmoved rows byte-identical, and it reports any disk module that has no row. The helper lives in the session scratch directory, and it may need recreating: it keeps moved rows, adds rows for new files, and never removes non-row lines.
