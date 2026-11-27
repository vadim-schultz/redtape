---
name: Chapter C1 - Flow aggregates
overview: "The flow response carries the coverage counters, the candidate and catalogue totals, and the budget fields that the removed admin views show."
id: C1
depends_on: [C0]
touches:
  - apps/api/app/features/discovery/flow/
  - apps/api/app/features/discovery/admin_service.py
  - apps/api/app/schema/discovery/flow.py
  - apps/api/tests/test_discovery_flow_route.py
  - apps/api/tests/test_discovery_flow_aggregates.py
  - apps/web/src/test/contract/openapi.schemas.json
  - apps/web/src/features/discovery-admin/types/flow.ts
execution: chapter-implementer
isProject: false
---

# C1 - Flow aggregates

**Depends on:** C0 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After C1, `GET /api/v1/discovery/admin/flow` returns the catalogue totals, the candidate totals, the source counts, the task totals, the LLM outcomes, the artifact totals against the storage cap, the fetch and stale counters, the failures by source, the last successful run, and the period and exhausted flag of each allotment. Each value equals the value that the coverage route returns for the same database.

## Read first

- [00-architecture.md](../00-architecture.md): the flow response contract, and invariants I1, I2 and I4. If this chapter and the architecture disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): D4, D6 and D11. O3 sets the refresh cost check.

## Coordination scope

**Add:**

- `apps/api/app/features/discovery/flow/summary.py`: the reader that builds the summary fields from the coverage counts and the catalogue summary.
- `apps/api/tests/test_discovery_flow_aggregates.py`: the new tests of this chapter.

**Edit:**

- `apps/api/app/features/discovery/flow/service.py`: wires the summary into `FlowService.flow()`.
- `apps/api/app/features/discovery/flow/present.py`: the allotment mapping gains `period` and `exhausted`.
- `apps/api/app/features/discovery/admin_service.py`: `coverage()` calls the mapping functions that now live in `flow/summary.py`. Make no other change in this file.
- `apps/api/app/schema/discovery/flow.py`: the new response models.
- `apps/api/tests/test_discovery_flow_route.py`: change an assertion only where it compares a whole response.
- `apps/web/src/features/discovery-admin/types/flow.ts`: type-only. It mirrors the eleven new fields of `DiscoveryFlowResponse` and the two new fields of `FlowAllotment`, with the same names and types as the API. No component changes. The web contract test checks that the mirror has exactly the API fields, so the mirror must move with the API. C4 still owns every component that shows these fields.
- `apps/web/src/test/contract/openapi.schemas.json`: regenerate it with `scripts/export_openapi.py`, the same render the snapshot test uses. Change no byte by hand. It is a generated file of the API contract, so C1 owns this change, and no other chapter changes it for C1's fields.

**Do not edit:**

- `apps/api/app/features/discovery/repository/`: read only. If a repository method is missing, stop and report it.
- `apps/api/app/features/discovery/admin_controller.py`: C6 owns the removals. C1 adds no route and removes none.
- `apps/web/`: C4 owns the frontend. The exceptions are the generated snapshot and the type mirror named under Edit. Neither exception changes any component.

## Work items

1. **Catalogue and candidate totals.**
   - **Red, happy path:** `test_flow_reports_catalogue_and_candidate_totals`. Seed two catalogue rows in two pipeline stages and one candidate in the `staged` status. The response has `catalogue.total == 2`, a `by_pipeline_stage` entry for each stage, `candidates.total == 1` and `candidates.staged == 1`.
   - **Red, negative path:** `test_flow_on_empty_database_reports_zero_totals`. An empty database returns `200`. Every total is zero, and `last_successful_run` is `null`. No error is raised.
   - **Green:** `summary.py` builds `catalogue` from `catalogue_summary()` and `candidates` from `fetch_coverage_metrics()`. `FlowService.flow()` includes both.
   - **Refactor candidates:** `FlowService.flow()` takes one `_summary(now)` helper. `service.py` stays under 100 lines.

2. **Coverage counters.**
   - **Red, happy path:** `test_flow_reports_coverage_counters_equal_to_coverage_route`. Seed one fixture. The flow fields `sources`, `tasks`, `llm_outcomes`, `artifacts`, `fetch_attempts_total`, `stale_claims`, `stale_runs`, `failures_by_source` and `last_successful_run` equal the values of `GET /api/v1/discovery/admin/coverage`. This parity test is removed with the coverage route in C6.
   - **Red, negative path:** `test_flow_summary_writes_nothing`. Count the rows of the task, run and catalogue tables. Call the flow route. The counts do not change (I4).
   - **Green:** `summary.py` maps the same `DiscoveryCoverageCounts` to the new fields. `admin_service.coverage()` imports the mapping functions from `summary.py`, so both routes share one mapping.
   - **Refactor candidates:** split the mapping into `task_totals`, `artifact_totals` and `last_run_read`, each under about five lines. `DiscoveryAdminService.coverage()` keeps one concern.

3. **Allotment period and exhausted flag.**
   - **Red, happy path:** `test_flow_allotments_report_period_and_exhausted`. Each allotment carries `period` as a string and `exhausted` as a boolean. Both equal the values of the budget snapshot.
   - **Red, negative path:** `test_flow_without_budget_rows_reports_unused_allotments`. With no budget rows, `allotments` lists every resource with `used` at zero, and the route answers `200`. The first version of this test asserted an empty list. That contradicted the existing contract test, which requires all six resources, so decision D18 changed the assertion.
   - **Green:** `present.py` maps the two fields. `FlowAllotmentRead` in `schema/discovery/flow.py` gains them.
   - **Refactor candidates:** `allotment_read` keeps one concern. It maps fields and does nothing else.

4. **Existing contract.** `tests/test_discovery_flow_route.py` stays green (I2). Change its assertions only where they compare a whole response, and then add the new keys to the expected value.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Catalogue and candidate totals | `test_flow_reports_catalogue_and_candidate_totals` | `test_flow_on_empty_database_reports_zero_totals` |
| Coverage counters | `test_flow_reports_coverage_counters_equal_to_coverage_route` | `test_flow_summary_writes_nothing` |
| Allotment period and exhausted flag | `test_flow_allotments_report_period_and_exhausted` | `test_flow_without_budget_rows_reports_unused_allotments` |

## Review gate

- Each new field has one happy-path test and one negative-path test. Each test was red before its green change.
- `tests/test_discovery_flow_route.py`, the machine API tests and the public candidate API tests pass.
- `summary.py` and `service.py` each stay under 100 lines.
- One mapping serves both the coverage route and the flow.
- The refactor report gives the query count and the elapsed time of one flow read against the test fixture (O3).

## Out of scope

- Per-stage task counts, the translation section and the recent failures. C3 owns them.
- Every frontend change. C4 owns them.
- Removing `coverage()` or any route. C6 owns the removals.

## Verification

```bash
# Run from the repository root. Postgres must answer on 127.0.0.1:5432, as ci.sh expects.
cd apps/api
PYTHONPATH=. DATABASE_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest" REQUIRE_DB=1 \
  uv run pytest tests/test_discovery_flow_aggregates.py tests/test_discovery_flow_route.py -q
PYTHONPATH=. DATABASE_URL="sqlite:///test.db" uv run ruff check . && uv run ruff format --check . && uv run mypy app
```

Expected: `pytest` exits 0. `ruff check`, `ruff format --check` and `mypy` exit 0.

## Refactor report

Item 1, catalogue and candidate totals: smells found: `read_summary` mixed repository reads with the mapping (Divergent Change, Long Function). Refactoring applied: Split Phase. `read_summary` reads, and `summary_of` maps without reading. Narrow suite green. Observed, not touched: `FlowService.flow()` is a long constructor call, which predates C1 and gained one line.

Item 2, coverage counters: smells found: Duplicated Code. The candidate and LLM-outcome mappings are one-line constructors in both `admin_service.coverage()` and `summary.read_summary()`. Outcome: observed, not extracted. Each is a one-line constructor with no logic, and the rule against one-line wrappers forbids extracting it. The shared mapping is `task_totals`, `artifact_totals` and `last_run_read`, each a few lines. The chief accepted this deviation.

Item 3, allotment period and exhausted flag: no change needed. `allotment_read` keeps one concern.

Item 4, existing contract: `tests/test_discovery_flow_route.py` is unchanged.

Sizes: `service.py` is 98 lines, and `summary.py` is under 100. `schema/discovery/flow.py` is 120 lines. It holds the response models of one route. Split it when C3 adds the translation and stage sections.

O3, one flow read, measured at c13a4ed9: `GET /api/v1/discovery/admin/flow` runs 40 SQL statements per request, including the admin guard and auth reads, with a median of 0.144 s over five requests after one warm-up. `read_summary` alone runs 16 statements, with a median of 0.020 s. The pre-C1 flow was not measured separately. By subtraction it is about 24 statements. This is an estimate.

Data-design gate: not applicable. The chapter adds read-only response fields over existing tables, with no write, migration or retry change (D11). Observed, not touched: the flow reads the coverage counts and the catalogue summary in separate statements with no shared snapshot.

Accepted deviations: the unused-allotment negative test (D18), no `_summary(now)` method, and the duplicated one-line constructors.

Flake, tracked: `src/app/routes.discoveryAdmin.test.tsx`, "renders the discovery coverage page at /admin/discovery/coverage", failed once in a full gate run with `Unable to find role="table" and name "Task queue"` after 7.6 s. It passed on two narrow reruns and on each later full run, including the gate of record. The file does not import flow code. C5 removes that view, so the test goes with it.

## Git workflow

- Check out the loop branch with `git checkout feat/plans-discovery-admin-flow`.
- Create the chapter branch with `git checkout -b feat/discovery-admin-flow-c1-aggregates`.
- Commit the red tests first, as `test(discovery-flow): ...`. Then commit the green change, as `feat(discovery-flow): ...`. Then commit the refactor, as `refactor(discovery-flow): ...`.
- Run the local gate on the chapter branch with `./ci.sh all`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
