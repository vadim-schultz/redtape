---
name: Chapter C0 - Gate hygiene
overview: "The API suite exits after its summary, and both requeues re-pend no more rows than their limit."
id: C0
depends_on: []
touches:
  - apps/api/app/features/discovery/repository/task_clauses.py
  - apps/api/app/features/discovery/repository/tasks.py
  - apps/api/tests/conftest.py
  - apps/api/tests/litestar_route_caches.py
  - apps/api/tests/test_litestar_route_caches.py
  - apps/api/tests/test_discovery_task_superseded.py
  - apps/api/tests/test_discovery_task_requeue.py
execution: chapter-implementer
isProject: false
---

# C0 - Gate hygiene

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After C0, two things hold on the loop branch.

1. The API pytest process exits after its summary. `./ci.sh all` returns instead of waiting at interpreter shutdown.
2. The superseded requeue and the transient requeue re-pend at most `limit` rows. This holds under every join strategy that the planner may choose.

### Measured diagnosis

The implementer does not need to repeat these measurements. They are the basis for the design.

- **Exit hang.** Litestar 2.21.1 caches two functions with `functools.lru_cache(1024)`. One is `ASGIRouter.handle_routing`, keyed on the router. The other is `parse_path_params`. Their keys keep each test's app alive. On the measured full run, 43 Litestar apps survived 54 tests. At session end the process held 17.1 million live objects. Pytest's final `gc.collect()` took 72 seconds on that heap, and it runs again during unconfigure. The probe timed out at 60 seconds after the summary. Clearing both caches after each test left 32 apps alive. The final collection then took 6.5 seconds, and the full run exited after 14 minutes 12 seconds.
- **Not the cause.** About 780 daemon `logging` queue-listener threads remain after the run. Daemon threads do not block exit, so they are out of scope.
- **Superseded limit.** `superseded_ids_stmt` runs inside `UPDATE ... WHERE id IN (...)` with `LIMIT n FOR UPDATE SKIP LOCKED`. When the planner runs that subquery once per outer row, `LockRows` skips the rows that the same statement has already updated. Each run then returns other rows, and the union exceeds `limit`. The planner choice depends on table statistics, so the failure comes and goes. Two of three full runs failed. The default plan updates two rows. The strategy below updates three rows on a three-page fixture:
  `SET LOCAL enable_hashagg = off`, `enable_sort = off`, `enable_hashjoin = off`, `enable_mergejoin = off`, `enable_material = off`.
- **Transient limit.** `requeue_transient_stmt` has the same shape: an `UPDATE ... IN (SELECT ... LIMIT ... FOR UPDATE SKIP LOCKED)`.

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
- `apps/api/app/features/discovery/repository/task_clauses.py`: the two requeue statements take an explicit list of ids. The selection of ids moves out of the `UPDATE`.
- `apps/api/app/features/discovery/repository/tasks.py`: `requeue_superseded` and `requeue_transient` run the locking `SELECT` first, then the `UPDATE` on the returned ids. The `UPDATE` is skipped when the list is empty.
- `apps/api/tests/test_discovery_task_superseded.py`: the new tests of item 2.
- `apps/api/tests/test_discovery_task_requeue.py`: the new tests of item 3.

**Do not edit:**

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
- **Refactor candidates:** `task_clauses.py` already holds 135 lines, above the 100-line guideline. Move the requeue statements to `requeue_clauses.py` and leave the predicates in `task_clauses.py`. Check the containing class `DiscoveryRepository` in `tasks.py` for the same shape. The two requeue methods each keep one step, the locking read, then one write.

### 3. Transient requeue re-pends at most `limit` rows

- **Red, happy path:** `test_transient_requeue_honours_the_limit_under_the_same_strategy`. Same settings. Seed three failed fetch tasks with transient failure class, older than the cooldown. Call `_requeue(db_session, limit=2)`. Assert the result is `2`. Expected failure today: `3`.
- **Red, negative path:** `test_transient_rows_beyond_the_limit_stay_failed`. Same settings and seed. After the requeue, exactly one row remains `failed` with failure class `transient`. Expected failure today: none remains failed.
- **Green:** `requeue_transient_stmt` takes the ids instead of building the `IN (SELECT ... LIMIT ...)` subquery. `DiscoveryRepository.requeue_transient` runs the locking `SELECT`, then the `UPDATE` on those ids.
- **Refactor candidates:** the selection keeps `ORDER BY updated_at, id`, so the chosen rows stay the oldest. The two requeue methods share the same two steps. A shared helper is allowed only if it stays one concern. Otherwise leave them separate and state why.

**Confirm the strategy first.** Before the red step, run item 2's happy-path test on the unmodified code and check that it returns `(3, 3)`. If it returns `(2, 2)`, the strategy does not reproduce on this fixture. Report that to the chief of staff, and stop. Do not pick a different setting without the chief's decision. Repeat the same check for item 3 with the transient fixture.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Route caches | `test_release_clears_the_routing_caches` | none. The helper has no failure mode. |
| Superseded limit | `test_the_limit_holds_under_the_join_strategy_that_reruns_the_page_query` | `test_rows_beyond_the_limit_keep_their_old_key_under_the_same_strategy` |
| Transient limit | `test_transient_requeue_honours_the_limit_under_the_same_strategy` | `test_transient_rows_beyond_the_limit_stay_failed` |
| Exit | `./ci.sh all` returns, and the pytest step exits within 60 seconds of its summary | not applicable |

## Review gate

- Each red test was red before its green change, and the report names the failure it showed.
- The strategy-forced tests fail on the parent commit and pass on the chapter branch.
- `./ci.sh all` exits 0 on the chapter branch.
- The pytest step of the gate exits within 60 seconds of its summary line. Record the wall time of that step.
- No file outside the touches list changed.
- `task_clauses.py` and `tasks.py` each stay within the guideline, or the report names the reason they do not.

## Out of scope

- The daemon `logging` queue-listener threads. They do not block exit. A later chapter may stop them.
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

Expected: `pytest` exits 0. `ruff check`, `ruff format --check` and `mypy` exit 0. The `flock` run exits 0. The lock serializes the database use across chapter worktrees.

## Refactor report

_Pending. The implementer fills this in after the refactor pass. It must name each candidate, state its outcome, and give the wall time of the pytest step of the gate._

## Git workflow

- Create the chapter worktree from the loop branch: `git worktree add -b feat/discovery-admin-flow-c0-gate-hygiene <path> feat/plans-discovery-admin-flow`. Do not check out the loop branch inside the worktree, because the chief of staff already has it checked out.
- Commit the red tests first, as `test(api): ...`. Then commit the green change, as `fix(discovery): ...`. Then commit the refactor, as `refactor(discovery): ...`.
- Run the local gate in the worktree with the `flock` command above. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
