---
name: Chapter C1 - Kind filter for the transient requeue
overview: "POST /tasks/requeue-transient accepts an optional list of task kinds, so an operator can requeue only the kinds it names."
id: C1
depends_on: []
touches: [apps/api/app/schema/discovery/machine.py, apps/api/app/features/discovery/machine_controller.py, apps/api/app/features/discovery/service.py, apps/api/app/features/discovery/task_queue.py, apps/api/app/features/discovery/repository/tasks.py, apps/api/app/features/discovery/repository/task_clauses.py, apps/api/tests/test_discovery_task_requeue.py, docs/operations/discovery-online.md]
execution: chapter-implementer
isProject: false
---

# C1 - Kind filter for the transient requeue

**Depends on:** none · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

`POST /api/v1/discovery/machine/tasks/requeue-transient` takes an optional `kinds` list. When the list is given, the endpoint returns only failed transient tasks of those kinds to pending. When `kinds` is omitted, the endpoint behaves as it does today.

## Read first

- `00-architecture.md`: the sections on the machine task API and the task queue. If this chapter and the architecture disagree, the architecture wins.
- `01-rollout.md`: the C1 entry and the early release. The early release is process rule P1 in `plan.md`.
- `plan.md` in this folder: Findings item 6 (`requeue-transient` has no kind filter), process rule P1 (early release), and Findings item 9 (the local gate is `./ci.sh`).
- The code, read in full before any edit:
  - `apps/api/app/schema/discovery/machine.py`: `TaskRequeueRequest`. `TaskClaimRequest` in the same file already has a `kinds` field; use it as the model.
  - `apps/api/app/features/discovery/machine_controller.py`: `requeue_transient_tasks`.
  - `apps/api/app/features/discovery/service.py`: `DiscoveryMachineService.requeue_transient`.
  - `apps/api/app/features/discovery/task_queue.py`: `TaskQueue.requeue_transient`.
  - `apps/api/app/features/discovery/repository/tasks.py`: `TaskRepository.requeue_transient`.
  - `apps/api/app/features/discovery/repository/task_clauses.py`: `requeue_transient_stmt`.
  - `apps/api/tests/test_discovery_task_requeue.py`: the existing helpers `_failed`, `_requeue` and `_row`, and the existing tests.
  - `apps/api/tests/test_discovery_machine_api.py`: the source of the HTTP test fixtures `_keep_open`, the `client` fixture and `_issue_key`, which step 1 copies. Read only; it is not in `touches`.

## Coordination scope

**Add:**

- None.

**Edit:**

- `apps/api/app/schema/discovery/machine.py`
- `apps/api/app/features/discovery/machine_controller.py` (only if a signature needs it; the route passes `data` through)
- `apps/api/app/features/discovery/service.py`
- `apps/api/app/features/discovery/task_queue.py`
- `apps/api/app/features/discovery/repository/tasks.py`
- `apps/api/app/features/discovery/repository/task_clauses.py`
- `apps/api/tests/test_discovery_task_requeue.py`
- `docs/operations/discovery-online.md`

**Do not edit:**

- `apps/api/tests/test_discovery_machine_api.py` and `apps/api/tests/fixtures/discovery_machine_contract.json`: outside `touches`. The first holds the existing HTTP requeue test. The second is checked by the contract freshness test (see Review gate).
- `apps/discovery-ingest`: no chapter edits it. `kinds` is optional, so the client keeps working unchanged.
- `.github`: the translate workflow change belongs to C2.
- Any file under `.plans`: owned by the chief of staff.
- `apps/api/uv.lock`, `apps/discovery-ingest/uv.lock` and `package-lock.json`: they must not change (repo `CLAUDE.md`).

## Work items

Work in TDD order. Each loop has two tests: a happy path and a negative path. Each step names its phase: red, green or refactor. Do not start step 4 until steps 1 to 3 show both tests failing.

Rules that apply:

- `tdd.md`: one loop is one happy test and one negative test. Confirm both fail before green. Run the refactor gate after green.
- `refactor-step.md`: audit the containing entity and report the outcome of every check.
- `code-structure.md`: about 5 lines per function, one level of nesting, the rule of three, guard clauses, and no one-line wrappers.
- `type-hinting.md`: strict types. Do not use `Any` or `object`.
- `docstrings.md`: keep the docstrings of the changed public names accurate.

1. **Red, happy path.** Add `test_transient_requeue_takes_only_the_named_kinds` to `apps/api/tests/test_discovery_task_requeue.py`.
   - Seed one transient `render_page` row and one transient `llm_extract` row. Both are `failed` and 25 hours old.
   - POST `{"limit": 50, "kinds": ["render_page"]}` to `/api/v1/discovery/machine/tasks/requeue-transient`.
   - Assert: status 200 and body `{"requeued": 1}`; the `render_page` row is `pending`; the `llm_extract` row is still `failed`.
   - Docstring, in the file's style: `discovery requeue · happy: a named kind returns to pending and another transient kind stays failed.`
   - Test support: this file has no HTTP client. Copy `_keep_open`, the `client` fixture and `_issue_key` from `apps/api/tests/test_discovery_machine_api.py` (about lines 44 to 56 and 71 to 76), with the imports they need. Do not import from that file, because it is outside `touches`.
   - Give the existing `_failed` helper a keyword argument `kind: DiscoveryTaskKind = DiscoveryTaskKind.FETCH_URL`. Existing tests keep their behavior. `_failed` sets `updated_at` from `NOW` (2026-11-19). That date is older than the real cutoff, so the HTTP path selects these rows.

2. **Red, negative path.** Add `test_an_empty_kinds_list_is_refused_without_side_effects` to the same file.
   - Seed one transient `render_page` row, `failed` and 25 hours old.
   - POST `{"limit": 50, "kinds": []}` to the same route.
   - Assert: status 422, and the row is still `failed`.
   - Docstring: `discovery requeue · negative: an empty kinds list is a validation error and changes no row.`

3. **Confirm red.** Run the focused test file (see Verification). Both new tests must fail on their assertions. A failure on import, fixture or setup is not red for the right reason.
   - Expected, from reading the code: `TaskRequeueRequest` has no `kinds` field, so Pydantic ignores the key. The happy test then gets `{'requeued': 2}`. The negative test gets status 200.
   - Commit the tests as the red commit (see Git workflow) after the failures are confirmed.
   - Recorded failure, happy path: the implementer records here the failing assertion and its message from the red run.
   - Recorded failure, negative path: the implementer records here the failing assertion and its message from the red run.

4. **Green.** Change production code only as far as both new tests need.
   - Schema: add this field to `TaskRequeueRequest` in `apps/api/app/schema/discovery/machine.py`:
     `kinds: list[DiscoveryTaskKind] | None = Field(default=None, min_length=1)`.
     This is the same form that `TaskClaimRequest.kinds` uses in that file. I checked it with a standalone model in Pydantic 2.13.4 from `apps/api/.venv`. An omitted field and `None` give `None`. `[]` fails with `too_short`. An unknown kind fails with an enum error. A Pydantic validation error gives HTTP 422 in this app, as the existing `limit` test shows. Update the class docstring to name the kinds.
   - Service: `DiscoveryMachineService.requeue_transient` in `service.py` passes `kinds=body.kinds`.
   - Queue: `TaskQueue.requeue_transient` in `task_queue.py` takes `kinds: Sequence[DiscoveryTaskKind] | None = None` and passes it to the repository.
   - Repository: `TaskRepository.requeue_transient` in `repository/tasks.py` takes the same parameter and passes it to `requeue_transient_stmt`.
   - Statement: `requeue_transient_stmt` in `repository/task_clauses.py` takes `kinds`. It adds the kind predicate only when `kinds` is given. A helper `_kind_filter(kinds)` holds that one decision. It returns `()` when `kinds` is `None`, and `(DiscoveryTask.kind.in_(kinds),)` otherwise.
   - Controller: `requeue_transient_tasks` already passes `data` through. Edit it only if a signature needs it.
   - Keep `None` as the default on the queue and repository layers, so existing callers and tests do not change. Before you change a signature, grep for its callers. Before this change, the callers were the four layers and the existing tests.
   - Use `Sequence[DiscoveryTaskKind] | None` in the lower layers. `TaskQueue.claim_pending` already takes `kinds: Sequence[DiscoveryTaskKind]`, so the name and type match it.
   - Run the focused test file. The two new tests and every existing test in it must pass.
   - Refactor candidates, named now and checked in step 5: `requeue_transient_stmt` gains a second statement, so extract `_transient_due(cutoff, limit, kinds)`. The return line in `DiscoveryMachineService.requeue_transient` passes 120 columns once `kinds=body.kinds` is added, so assign `requeued` to a local variable first.

5. **Refactor audit.** Scope: the requeue path across the four layers and the statement builder. Run the focused test file after each extraction. Check every item below, and record each outcome in the Refactor report section.
   - Extraction 1: `_transient_due(cutoff, limit, kinds)` in `task_clauses.py` returns the selection subquery. `requeue_transient_stmt` keeps only the update.
   - Extraction 2: `_kind_filter(kinds)` holds the kind decision. The arms of that decision are `None` and "given": 2 in total. The rule of three needs a factory only above 2, so no factory is needed. Record the count.
   - Service: split the long return line (see step 4).
   - Functions: about 5 lines each.
   - Module: `task_clauses.py` is 136 lines before this change, over the default of about 100. It holds three concerns: expiry, transient requeue and superseded requeue. Splitting it would touch unrelated clauses, so record it and do not split it in this chapter.
   - Single concern per unit: the statement builders select and update; they do not decide policy.
   - One level of nesting: this change adds no nesting.
   - Dispatch only: no `match` is added.
   - Duplication: check the new predicates against the superseded clauses in `task_clauses.py`.
   - Boolean parameters: none added. `kinds` is a collection, not a flag.
   - Data clump: `limit`, `now` or `cutoff`, and `kinds` pass through four layers, three arguments each. The three-parameter rule does not require a DTO. Record it.
   - Names: `_kind_filter` and `_transient_due` say what they do.
   - Types and docstrings: update the docstrings of `DiscoveryMachineService.requeue_transient`, `TaskQueue.requeue_transient`, `TaskRepository.requeue_transient` and `TaskRequeueRequest` so each names `kinds`.
   - Commit the refactor as `refactor(api): ...` only if it changes code.

6. **Docs.** Add one paragraph to `### Retry and backoff` in `docs/operations/discovery-online.md`, after the existing paragraphs. Use this text, with style changes only:

   > To requeue only some kinds, send `kinds` with `limit` to `POST /api/v1/discovery/machine/tasks/requeue-transient`:
   >
   > ```json
   > {"limit": 50, "kinds": ["render_page"]}
   > ```
   >
   > Only failed transient tasks of the named kinds, failed at least 24 hours ago, return to pending. Other transient kinds stay `failed`. Omit `kinds` to requeue every transient kind, as before. An empty `kinds` list is refused with HTTP 422, and nothing changes.

   Commit as `docs(ops): describe kinds on requeue-transient`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Kind filter on requeue-transient (new) | `test_transient_requeue_takes_only_the_named_kinds` | `test_an_empty_kinds_list_is_refused_without_side_effects` |
| Cooldown (existing, must still pass) | `test_a_transient_failure_is_requeued_only_after_the_cooldown` | `test_a_permanent_failure_and_a_login_wall_are_never_requeued` |
| Fresh attempt count (existing, must still pass) | `test_a_requeued_task_starts_with_a_fresh_attempt_count` | None. The slice adds no new failure mode. |
| Omitted `kinds` (existing, must still pass) | `test_post_requeue_transient_returns_the_count_of_tasks_put_back` in `test_discovery_machine_api.py` | None. Omitted `kinds` is not a failure. |
| Retry section paragraph (new, document check) | Reviewer checks that the JSON body matches `TaskRequeueRequest` | Reviewer checks that the paragraph states HTTP 422 for an empty list |

## Review gate

A reviewer checks these before merge:

- The two new tests exist with the exact names. Each has a docstring in the file's style.
- The red commit comes before the green commit. The red commit has no production change.
- The recorded red failures in step 3 show assertion failures, not setup errors.
- Every changed file is in `touches`. The lock files, `.github`, `apps/discovery-ingest` and `.plans` are unchanged.
- `kinds` uses the same field form as `TaskClaimRequest.kinds`.
- The kind predicate is added only when `kinds` is given.
- The refactor report answers each check in step 5.
- `./ci.sh` exits 0. It runs `ruff format --check`, `ruff check`, `mypy app scripts`, the migration check and the full pytest run with `REQUIRE_DB=1`.
- `tests/test_machine_contract_fixture.py` passes. `TaskRequeueRequest` is not in the fixture's model list, so the fixture should not change. If the freshness test fails, stop and report. The fixture is outside `touches`.

## Out of scope

- The translation model variable (`TRANSLATION_LLM_MODEL`) and the translate workflow: C2.
- The early release to `main`: R1. The user confirms that merge (D8).
- Any drain run, including a requeue against the live API: the chief of staff runs drains in the session (process rule P2).
- Unclassified failures (the 390 render failures with no failure class). This change selects only `failure_class = transient`. The 34 "execution context destroyed" failures stay failed by default (D6).
- Changing the 24-hour cooldown or the attempt cap.
- Any change to the client in `apps/discovery-ingest`.

## Verification

Run from the chapter worktree, `/mnt/projects/redtape-wt-C1`. Postgres must be up first: `docker compose up -d --wait db`.

The focused run needs `REQUIRE_DB=1` and `DATABASE_URL` pointing at the `redtape_pytest` database. Without them the DB-backed tests skip instead of running, so a skipped run proves nothing. `ci.sh` sets the same two variables: `REQUIRE_DB="${REQUIRE_DB:-1}"`, and `DATABASE_URL` for `redtape_pytest`. The command below sets both inline.

```bash
# Focused tests. REQUIRE_DB=1 makes a missing database fail instead of skip.
(cd apps/api && REQUIRE_DB=1 PYTHONPATH=. DATABASE_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest" .venv/bin/python -m pytest tests/test_discovery_task_requeue.py -q)

# Local gate.
./ci.sh
```

Expected: both commands exit 0. The summary line of the first command shows no skipped tests.

Setup notes:

- The database `redtape_pytest` must exist. `./ci.sh` creates it. To create it alone, run `docker compose exec -T db psql -U postgres -c "CREATE DATABASE redtape_pytest;"`.
- A fresh worktree has no `apps/api/.venv`. Create it before the first run. Check the registry variables first, as the repo `CLAUDE.md` says. If no corporate registry answers, install from `https://pypi.org/simple` and name that fallback in the report. Do not reuse the main checkout's `.venv`, because its editable install points at the main checkout's code.

## Refactor report

_Implementer fills this in after step 5: what the pass changed and the outcome of each check, or "no refactor needed" with the reason._

## Git workflow

- Precondition: the loop branch `feat/queue-drain-2026-12` and its worktree `/mnt/projects/redtape-queue-drain` must exist before this chapter starts. The chief of staff creates them from `main`. When this chapter was drafted, neither existed.
- Create the chapter worktree and branch from the loop branch: `git -C /mnt/projects/redtape-queue-drain worktree add -b feat/requeue-kind-filter /mnt/projects/redtape-wt-C1 feat/queue-drain-2026-12`.
- Work only in `/mnt/projects/redtape-wt-C1`. Run `git branch --show-current` there. It must print `feat/requeue-kind-filter` before any edit.
- Commit the red tests first: `test(api): expect requeue-transient to take named kinds`.
- Then commit the green change: `feat(api): accept kinds on requeue-transient`.
- Then commit the refactor, if it changes code: `refactor(api): split the requeue-transient statement builder`.
- Then commit the docs: `docs(ops): describe kinds on requeue-transient`.
- Stage the touched paths by name. `.claude/` and `.vscode/` stay out of commits.
- End each commit message with `Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>`.
- Run the local gate on the chapter branch. `./ci.sh` must exit 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff feat/requeue-kind-filter`.
