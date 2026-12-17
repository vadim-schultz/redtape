---
name: Chapter S10 - Writer guard
overview: "A test lists every write route and fails when a route writes a listed static column inline instead of through the store."
id: S10
depends_on: [S2, S3, S4, S5, S6, S7]
touches:
  - apps/api/tests/test_static_writer_guard.py
execution: chapter-implementer
isProject: false
---

# S10 - Writer guard

**Depends on:** S2, S3, S4, S5, S6, S7 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S10, one test walks the write routes and the static columns of the architecture. It passes only when each write route to a listed column goes through `StaticContentStore`. A route that writes a listed column inline fails the test. The guard keeps INV-1 and INV-3 true for every later change.

## Read first

- `00-architecture.md`: Static content still in Postgres, and Invariants INV-1, INV-2, INV-3.
- `01-rollout.md`: Final gate, the writer guard item.
- `apps/api/tests/layout_ast.py` and `apps/api/tests/test_architecture.py`: existing AST checks in this repository, for the pattern.

## Coordination scope

**Add:**

- `apps/api/tests/test_static_writer_guard.py`. It holds the list of write routes, the list of static columns, and the AST walk.

**Edit:**

- None.

**Do not edit:**

- Any route or model file. This chapter only reads them.

## Work items

1. **Red.** Write both tests in `test_static_writer_guard.py`:
   - Happy: `test_every_write_route_writes_listed_columns_through_store`. Each write route in the list passes the AST walk.
   - Negative: `test_route_writing_listed_column_inline_fails_guard`. A fixture module that assigns a listed column inline fails the walk with a message that names the column and the route.
   - Run the file. Before S2 to S7 are integrated, the happy test fails for the right reason: a route still writes a column inline. The negative test fails because the walk is missing.
2. **Green.** Write the AST walk and the two lists. The lists come from the inventory table in `00-architecture.md`. Make the tests pass, with the chapters S2 to S7 already integrated.
3. **Refactor.** The walk and the list checks sit in one function. Split the walk into a collector for routes and a checker for columns, and keep each under the size rule. Re-run the tests after each step.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Writer guard over routes | `test_every_write_route_writes_listed_columns_through_store` | `test_route_writing_listed_column_inline_fails_guard` |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- The route list and the column list match the inventory table in `00-architecture.md`.
- The guard runs under `./ci.sh` through pytest, with no network call.

## Out of scope

- The routes themselves. S2 to S7 own them.
- Suggestions and votes. They stay in Postgres, so the guard does not list them.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. REQUIRE_DB=0 uv run pytest tests/test_static_writer_guard.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports 2 tests passed. `./ci.sh` exits 0.

## Refactor report

_Filled in by the implementer. The expected outcome is "no refactor needed" if the walk and the checks are two small functions. Record the function sizes._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s10`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
