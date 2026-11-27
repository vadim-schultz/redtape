---
name: Chapter C0 - Gate hygiene
overview: "The API suite exits after its summary, the superseded requeue re-pends no more rows than its limit, and the web tests finish inside the gate."
id: C0
depends_on: []
touches:
  - apps/api/app/features/discovery/repository/task_clauses.py
  - apps/api/app/features/discovery/repository/tasks.py
  - apps/api/tests/conftest.py
  - apps/api/tests/litestar_route_caches.py
  - apps/api/tests/test_litestar_route_caches.py
  - apps/api/tests/test_discovery_task_superseded.py
  - apps/web/vite.config.ts
execution: chapter-implementer
isProject: false
---

# C0 - Gate hygiene

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After C0, two things hold on the loop branch.

1. The API pytest process exits after its summary. `./ci.sh all` returns instead of waiting at interpreter shutdown.
2. The superseded requeue re-pends at most `limit` rows. This holds under every join strategy that the planner may choose.
3. The web test step of the gate passes. The web test runner uses at most 8 workers, so the 15-second test timeout holds under the gate's load.

### Measured diagnosis

The implementer does not need to repeat these measurements. They are the basis for the design.

- **Exit hang.** Litestar 2.21.1 caches two functions with `functools.lru_cache(1024)`. One is `ASGIRouter.handle_routing`, keyed on the router. The other is `parse_path_params`. Their keys keep each test's app alive. On the measured full run, 43 Litestar apps survived 54 tests. At session end the process held 17.1 million live objects. Pytest's final `gc.collect()` took 72 seconds on that heap, and it runs again during unconfigure. The probe timed out at 60 seconds after the summary. Clearing both caches after each test left 32 apps alive. The final collection then took 6.5 seconds, and the full run exited after 14 minutes 12 seconds.
- **Not the cause.** About 780 daemon `logging` queue-listener threads remain after the run. Daemon threads do not block exit, so they are out of scope.
- **Superseded limit.** `superseded_ids_stmt` runs inside `UPDATE ... WHERE id IN (...)` with `LIMIT n FOR UPDATE SKIP LOCKED`. When the planner runs that subquery once per outer row, `LockRows` skips the rows that the same statement has already updated. Each run then returns other rows, and the union exceeds `limit`. The planner choice depends on table statistics, so the failure comes and goes. Two of three full runs failed. The default plan updates two rows. The strategy below updates three rows on a three-page fixture:
  `SET LOCAL enable_hashagg = off`, `enable_sort = off`, `enable_hashjoin = off`, `enable_mergejoin = off`, `enable_material = off`.
- **Web timeouts.** `npm test` in `apps/web` runs vitest with its default worker count. On this 56-core machine that count saturates the CPUs. The gate's web step then failed with 73 tests that timed out at 15 seconds, and the gate's load average was 57. The same suite with `--maxWorkers=8` on the same worktree, at a load of about 4, passed: 210 files, 1332 tests passed, one expected failure, no timeouts, in 5 minutes 42 seconds.
- **Transient requeue: not changed.** `requeue_transient_stmt` has a similar shape, but its subquery reads one table and no plan re-runs it per row. Each planner setting, alone and in the combination above, updated exactly two rows on a three-row fixture. No deterministic red test exists, so C0 leaves it alone. Revisit it if a plan that over-selects is found.

## Read first

- [00-architecture.md](../00-architecture.md): the invariants. C0 changes no route and no response.
- [gaps-and-decisions.md](../gaps-and-decisions.md): D17, which orders C0 before every other chapter.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.

## Coordination scope

**Add:**

- `apps/api/tests/litestar_route_caches.py`: `release_route_caches()`, which clears both Litestar caches.
- `apps/api/tests/test_litestar_route_caches.py`: the test of the helper.

**Edit:**

- `apps/api/tests/conftest.py`: one autouse fixture that calls `release_route_caches()` after each test.
- `apps/api/app/features/discovery/repository/task_clauses.py`: `requeue_superseded_stmt` takes an explicit list of ids. The selection of ids moves out of the `UPDATE`. `superseded_ids_stmt` is unchanged.
- `apps/api/app/features/discovery/repository/tasks.py`: `requeue_superseded` runs the locking `SELECT` first, then the `UPDATE` on the returned ids. The `UPDATE` is skipped when the list is empty.
- `apps/api/tests/test_discovery_task_superseded.py`: the new tests of item 2.
- `apps/web/vite.config.ts`: `test.maxWorkers` is set to 8 in the `test` block. No other web file changes.

**Do not edit:**

- `requeue_transient_stmt` and `DiscoveryRepository.requeue_transient`. They stay as they are (see the diagnosis).
- Every other web file, including the test files and the test setup under `apps/web/src/`.
- Every other file under `apps/api/app/`. The machine controllers and the flow package are not part of C0.
- `apps/api/alembic/`: no migration is added.
- Every existing test assertion, except where a test named in this chapter is the one that changes.
- `apps/web/` and the other chapters' files.

## Work items

Each item uses the TDD loop of the rules: red, green, refactor. Every red test fails for the stated reason before its green change.

### 1. Release the Litestar route caches after each test

- **Red, happy path:** `test_release_clears_the_routing_caches`. Route one request through a small Litestar app whose path has a parameter. Then `ASGIRouter.handle_routing.cache_info().currsize` and `parse_path_params.cache_info().currsize` are both greater than zero. Call `release_route_caches()`. Both sizes are zero. Expected failure: `ImportError`, because the helper does not exist yet. That is a missing behavior, not a typo.
- **Negative path:** none. The helper takes no input and has no failure mode. Name this reason in the red report.
- **Green:** `litestar_route_caches.py` clears both caches with `cache_clear()`. `conftest.py` adds the autouse fixture `_release_route_caches`. It yields, then calls the helper.
- **Refactor candidates:** the helper has one concern. The fixture stays a single `yield` with one call after it. State the outcome in the refactor report.

### 2. Superseded requeue re-pends at most `limit` rows

- **Red, happy path:** `test_the_limit_holds_under_the_join_strategy_that_reruns_the_page_query`. Inside `db_session`, run the five `SET LOCAL` statements above. Seed three superseded pages with the existing helpers. Call `_requeue(db_session, limit=2)`. Assert `(matched, requeued) == (2, 2)`. Expected failure today: `(3, 3)`.
- **Red, negative path:** `test_rows_beyond_the_limit_keep_their_old_key_under_the_same_strategy`. Same settings and seed. Requeue with `limit=2`. Assert that exactly one row still has the old key and status `completed`, and that exactly two rows now have the current key. Expected failure today: no row keeps the old key.
- **Green:** `task_clauses.py` changes `requeue_superseded_stmt` to take `Sequence[UUID]` and to update `WHERE id IN (ids)`. `tasks.py` runs `superseded_ids_stmt(...).with_for_update(skip_locked=True, of=DiscoveryTask)` as a top-level `SELECT`, reads its ids, and returns `[]` when there are none. Otherwise it runs the `UPDATE` with those ids. The dry-run path is unchanged.
- **Refactor candidates:** `task_clauses.py` already holds 135 lines, above the 100-line guideline. If it stays above that, move `requeue_superseded_stmt` to `requeue_clauses.py` and leave the predicates in `task_clauses.py`. Check the containing class `DiscoveryRepository` in `tasks.py`. The requeue method keeps one step, the locking read, then one write.

**Confirm the strategy first.** Before the red step, run item 2's happy-path test on the unmodified code and check that it returns `(3, 3)`. If it returns `(2, 2)`, the strategy does not reproduce on this fixture. Report that to the chief of staff, and stop. Do not pick a different setting without the chief's decision.

### 4. Bound the web test workers

- **Red:** none. This is configuration, with no behavior of the product. The rules allow no red step for config changes, so the check is the gate itself.
- **Green:** add `maxWorkers: 8` to the `test` block of `apps/web/vite.config.ts`. Then run `npm test` in `apps/web` and check that it exits 0 with no timeouts.
- **Refactor candidates:** none. The change is one line.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Route caches | `test_release_clears_the_routing_caches` | none. The helper has no failure mode. |
| Superseded limit | `test_the_limit_holds_under_the_join_strategy_that_reruns_the_page_query` | `test_rows_beyond_the_limit_keep_their_old_key_under_the_same_strategy` |
| Exit | `./ci.sh all` returns, and the pytest step exits within 60 seconds of its summary | not applicable |
| Web step | `npm test` in `apps/web` exits 0 inside the gate, with no timeout | not applicable |

## Review gate

- Each red test was red before its green change, and the report names the failure it showed.
- The strategy-forced tests fail on the parent commit and pass on the chapter branch.
- `./ci.sh all` exits 0 on the chapter branch.
- The pytest step of the gate exits within 60 seconds of its summary line. Record the wall time of that step.
- The web step of the gate exits 0, with no test timeout.
- No file outside the touches list changed.
- `task_clauses.py` and `tasks.py` each stay within the guideline, or the report names the reason they do not.

## Out of scope

- The daemon `logging` queue-listener threads. They do not block exit. A later chapter may stop them.
- The transient requeue. See the diagnosis. It has no deterministic repro.
- Migration tests that failed only in a scratch database. They do not fail in the gate database `redtape_pytest`.
- Any change to the flow, the admin views or the routes. C1 to C7 own them.

## Verification

```bash
# Run from the repository root. Postgres must answer on 127.0.0.1:5432, as ci.sh expects.
cd apps/api
PYTHONPATH=. DATABASE_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest" REQUIRE_DB=1 \
  uv run pytest tests/test_litestar_route_caches.py tests/test_discovery_task_superseded.py \
  tests/test_discovery_task_requeue.py tests/test_discovery_machine_api.py -q
PYTHONPATH=. DATABASE_URL="sqlite:///test.db" uv run ruff check . && uv run ruff format --check . && uv run mypy app
cd ../..
flock "$(git rev-parse --path-format=absolute --git-common-dir)/redtape-ci.lock" ./ci.sh all
```

Expected: `pytest` exits 0. `ruff check`, `ruff format --check` and `mypy` exit 0. The `flock` run exits 0. The lock serializes the database use across chapter worktrees. The transient requeue tests in `test_discovery_task_requeue.py` run as a regression check, and they must still pass.

## Refactor report

_Pending. The implementer fills this in after the refactor pass. It must name each candidate, state its outcome, and give the wall time of the pytest step of the gate._

## Git workflow

- Create the chapter worktree from the loop branch: `git worktree add -b feat/discovery-admin-flow-c0-gate-hygiene <path> feat/plans-discovery-admin-flow`. Do not check out the loop branch inside the worktree, because the chief of staff already has it checked out.
- Commit the red tests first, as `test(api): ...`. Then commit the green change, as `fix(discovery): ...`. Then commit the refactor, as `refactor(discovery): ...`.
- Run the local gate in the worktree with the `flock` command above. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
