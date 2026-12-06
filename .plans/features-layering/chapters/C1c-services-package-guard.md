---
name: Chapter C1c - Feature services package guard
overview: "Widens the litestar guard so that a services/ package inside a feature counts as a low layer, as invariants I3 and I4 require. C1 and C1b did not cover it, and F04 needs it."
id: C1c
depends_on: [C1b]
touches:
  - apps/api/tests/test_architecture.py
execution: chapter-implementer
isProject: false
---

# C1c - Feature services package guard

**Depends on:** C1b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Why this chapter exists

Invariant I3 says that services import no litestar, directly or through a hub. Invariant I4 says every guard recognises singular and plural layer names. `is_low_layer` covers two forms of services only: the top-level `services` package (`_is_low_layer_package`) and a module named `service.py` or `*_service.py` (`_is_service_module`). A plural `services/` package inside a feature is neither, so a litestar import in it passes the guard. F04 found this when it split `auth/service.py` into a `services/` package. This chapter closes the gap before F04 integrates.

## Goal

After C1c, `is_low_layer` returns True for any module under a `services` package inside a feature. The guard therefore flags a litestar import in such a module, both directly (A-3) and through a non-hub module (A-4). No current feature module is under a feature `services/` package, so the existing tests still pass.

## Read first

- `apps/api/tests/test_architecture.py`: `is_low_layer`, `_is_low_layer_package`, `_is_service_module`, `_is_domain_or_adapter_module`, `_litestar_hits`, `low_layer_files`, and the tests near `test_domain_or_adapters_module_importing_litestar_is_flagged`. Copy their style.
- 00-architecture.md: I3 and I4.
- gaps-and-decisions.md: D16 and D18.

## Coordination scope

**Edit:** `apps/api/tests/test_architecture.py` only.

**Do not edit:** any other file. Do not change `layout_ast.py`, any feature folder, any allow-list, or `LITESTAR_HUBS`.

## Work items

### Loop 1: a feature services package counts as a low layer

1. **Red.** Add two tests to `test_architecture.py`:
   - `test_feature_services_package_counts_as_low_layer` (happy path). `is_low_layer` returns True for a module under `features/<feature>/services/`.
   - `test_feature_services_module_importing_litestar_is_flagged` (negative path). A synthetic `_synthetic.py` under `features/<feature>/services/` that imports `from litestar import Request` gets a non-empty `_litestar_hits`, and it is low-layer.
   Commit the red tests as `test(layout): add feature services package guard cases`. Confirm both fail because `is_low_layer` returns False for these paths.
2. **Green.** Add a predicate for a `services` segment that sits under `features`, and include it in `is_low_layer`. Keep the change minimal. Every existing test must still pass.
3. **Refactor.** Add the predicate to the table that C1b introduced. Check that no other predicate in the table has the same shape. Audit `test_architecture.py` against the refactor-step checklist. Keep it as one guard concern. Report the outcome.

Before you widen the guard, check that no feature module is under a `services/` package today. If one is, stop and report it as a blocker. Also confirm that the existing top-level `services` rule still holds.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Layer detection | `test_feature_services_package_counts_as_low_layer` | `test_feature_services_module_importing_litestar_is_flagged` |
| Existing guards | `test_services_and_repositories_import_no_litestar` and `test_services_and_repositories_reach_no_litestar_except_through_hubs` still pass on today's code | none |
| Behavior (I5) | OpenAPI and contract hashes equal the baseline | none |

## Review gate

- Both new tests fail first for the named reason, then pass.
- Only `apps/api/tests/test_architecture.py` changes.
- The per-chapter gate in `01-rollout.md` passes.

## Out of scope

- Any feature module. F04 creates the first feature `services/` package, and it runs after this chapter.
- `LITESTAR_HUBS`. It does not grow (I3).

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest_c1c REQUIRE_DB=1 uv run pytest tests/test_architecture.py -q
cd ../.. && flock /tmp/claude-1000/s/571466353899/scratchpad/ci-gate.lock ./ci.sh
```

Expected: the narrow run passes. `./ci.sh` exits 0 under the lock.

## Git workflow

- Branch: `refactor/features-c1c` from the local loop branch. Worktree: `.worktrees/features-c1c`.
- Commit the red tests as `test(layout): ...`, and the green and refactor changes as `refactor(layout): ...`.
- Do not push. Do not open a pull request. The chief of staff merges with `git merge --no-ff`.

## Refactor report

_Filled in by the implementer._
