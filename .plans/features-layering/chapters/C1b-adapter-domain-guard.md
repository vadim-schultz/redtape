---
name: Chapter C1b - Adapter and domain guard
overview: "Widens the litestar guard so that domain/ and adapters/ packages count as low layers, as invariant I3 requires. C1 did not deliver this, and F02, F04 and F14 need it."
id: C1b
depends_on: [C1]
touches:
  - apps/api/tests/test_architecture.py
execution: chapter-implementer
isProject: false
---

# C1b - Adapter and domain guard

**Depends on:** C1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Why this chapter exists

Invariant I3 in `00-architecture.md` says that `test_architecture.py` was widened in C1 to cover `domain/` and `adapters/`. C1 widened only the singular and plural service and repository names. As a result, `is_low_layer` returns False for a module under `domain/` or `adapters/`, so a litestar import there passes the guard. F02 found this when it wrote its adapter negative test. This chapter closes the gap before F02 resumes.

## Goal

After C1b, `is_low_layer` returns True for any module under a `domain` or `adapters` package in a feature. The guard therefore flags a litestar import in such a module, both directly (A-3) and through a non-hub module (A-4). No current module is under those packages, so the existing tests still pass.

## Read first

- `apps/api/tests/test_architecture.py`: `is_low_layer`, `_is_low_layer_package`, `_is_repository_module`, `_is_service_module`, `_litestar_hits`, `low_layer_files`, and the tests near lines 263 to 285. Copy the style of `test_repositories_module_importing_litestar_is_flagged`.
- 00-architecture.md: I3 and I4.
- gaps-and-decisions.md: D16 and D18.

## Coordination scope

**Edit:** `apps/api/tests/test_architecture.py` only.

**Do not edit:** any other file. Do not change `layout_ast.py`, the feature folders, or any allow-list.

## Work items

### Loop 1: domain and adapters count as low layers

1. **Red.** Add two tests to `test_architecture.py`:
   - `test_domain_and_adapters_modules_count_as_low_layer` (happy path). `is_low_layer` returns True for a module under `features/<feature>/domain/` and for a module under `features/<feature>/adapters/`.
   - `test_domain_or_adapters_module_importing_litestar_is_flagged` (negative path). It is parametrised over `domain` and `adapters`. A synthetic `_synthetic.py` under that package that imports `from litestar import Request` gets a non-empty `_litestar_hits`, and it is in `low_layer_files()` at test time.
   Commit the red tests as `test(layout): add domain and adapter guard cases`. Run them. Confirm both fail for the right reason: `is_low_layer` returns False.
2. **Green.** Add a predicate for the `domain` and `adapters` segments, and include it in `is_low_layer`. Keep the change minimal. All existing tests must still pass. Run `test_architecture.py` after the change.
3. **Refactor.** `is_low_layer` now combines four predicates in one `or` chain. Replace the chain with a tuple of predicates, and evaluate it with `any`. Audit the containing module (`test_architecture.py`, about 290 lines) against the refactor-step checklist. Keep the file as one guard concern. Report the outcome.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Layer detection | `test_domain_and_adapters_modules_count_as_low_layer` | `test_domain_or_adapters_module_importing_litestar_is_flagged` |
| Existing guards | `test_services_and_repositories_import_no_litestar` and `test_services_and_repositories_reach_no_litestar_except_through_hubs` still pass on today's code | none |
| Behavior (I5) | OpenAPI and contract hashes equal the baseline | none |

## Review gate

- Both new tests fail first for the named reason, then pass.
- The file boundary holds: only `apps/api/tests/test_architecture.py` changes.
- The per-chapter gate in `01-rollout.md` passes.

## Out of scope

- Any feature module. No `domain/` or `adapters/` package exists yet, and the feature chapters create them.
- Any change to `LITESTAR_HUBS`. It does not grow (I3).

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest_c1b REQUIRE_DB=1 uv run pytest tests/test_architecture.py -q
cd ../.. && flock /tmp/claude-1000/s/571466353899/scratchpad/ci-gate.lock ./ci.sh
```

Expected: the narrow run passes. `./ci.sh` exits 0 under the lock.

## Git workflow

- Branch: `refactor/features-c1b` from the local loop branch. Worktree: `.worktrees/features-c1b`.
- Commit the red tests as `test(layout): ...`, and the green and refactor changes as `refactor(layout): ...`.
- Do not push. Do not open a pull request. The chief of staff merges with `git merge --no-ff`.

## Refactor report

_Filled in by the implementer._
