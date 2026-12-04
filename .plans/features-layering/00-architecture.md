# Features layering - architecture

This work package moves the 14 feature folders in `apps/api/app/features` to a controller, service and repository layout. Behavior does not change.

## Purpose

The 14 feature folders hold 288 Python modules. Discovery alone holds 63 top-level modules. A reader cannot tell a controller from a service or from a pure helper by looking at a folder.

The `rsb-test-storage/backend` project shows the target. Each feature has a router, controllers, services, repositories, dependency providers and task entry points. This work package gives all 14 features that layout. Whatever is not a controller, service or repository moves into a named submodule: `domain/`, `adapters/`, or a sub-domain package such as `discovery/flow/`.

Out of scope:

- Routes, request and response schemas, models and migrations (D6).
- The router imports in `app/main.py`. Routers keep their paths (D5).
- Historical records under `.plans/`. The five live docs in D11 change (D7).
- Compatibility shims for old import paths (D4).

## Facts

Checked against `origin/main` on 2026-12-04:

- `apps/api/app/features` holds 14 feature folders and 288 Python files.
- `is_low_layer` is in `apps/api/tests/test_architecture.py`.
- `_translation_repository_hits` and `_discovery_repository_hits` are in `apps/api/tests/test_snapshot_enqueue_layering.py`.
- `features/suggestions/service.py` and `features/translation/snapshot_enqueue.py` are pinned by tests.
- Five live docs cite feature paths: `docs/operations/discovery-layer.md`, `docs/operations/candidate-view.md`, `docs/planning/STATUS.md`, and two files under `docs/planning/directions/`.
- `apps/api/scripts/export_openapi.py` and `apps/api/scripts/export_machine_contract.py` exist.
- `apps/api/app/routes.py` defines `/health`. The OpenAPI path `/schema` is not in that file (O9).

## Layout

```text
features/<feature>/
  __init__.py
  router.py                      route registration only; path unchanged
  controller.py | controllers/   HTTP: request, status codes, error mapping; may import litestar
  service.py | services/         business rules and orchestration; no litestar
  repository.py | repositories/  SQL and ORM access; no litestar
  dependencies.py                DI providers
  tasks.py                       background job entry points, when the feature has them
  domain/                        pure logic and value types; no I/O, no litestar
  adapters/                      external I/O: HTTP, LLM, object storage, OpenPLZ
  <sub-domain>/                  cohesive sub-domain, for example discovery/flow/; same rules inside
```

One unit is a module, for example `controller.py`. Two or more units form a package, for example `controllers/`. This follows the `rsb-test-storage` layout (D2).

Decide a module's layer by what the module does, not by its name. A module in `repository/` whose name suggests a task is a repository if it runs SQL. It is a task entry point only if it starts background work. The inventory (C1) records the decision for each module.

## Invariants

| ID | Invariant | Enforced by |
| --- | --- | --- |
| I1 | A feature root holds only `__init__.py`, `router.py`, `dependencies.py`, `tasks.py`, and one module or package per layer name. | `test_feature_layout.py`, added in C1 |
| I2 | Controllers import services, not repositories or adapters. Services import no controller or router. Repositories and `domain/` import no service or controller. | `test_feature_layout.py` |
| I3 | Services, repositories, `domain/` and `adapters/` import no litestar, directly or through a hub. `LITESTAR_HUBS` does not grow. | `test_architecture.py`, widened in C1 |
| I4 | Every guard recognises singular and plural layer names. | `test_architecture.py` and `test_snapshot_enqueue_layering.py`, widened in C1 |
| I5 | Behavior is identical. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline. The collected test count does not drop below the C0 baseline, less any tests that Z1 retires and records (O6). | Per-chapter gate, Final gate, R1 |
| I6 | No module remains at a legacy path after its chapter. | I1 and import errors |

## Decided

The full table is in [gaps-and-decisions.md](gaps-and-decisions.md). These decisions shape the layout:

- One unit is a module. Two or more units form a plural package (D2).
- No import shims. Each chapter moves its modules and rewrites every importer in the same change (D4).
- Routers keep their paths. `app/main.py` does not change (D5).
- Only the feature folders, tests, scripts and the five live docs change (D6, D7, D11).
- A chapter removes only the allow-list entries it owns (D18).

## Open

The Open table in [gaps-and-decisions.md](gaps-and-decisions.md) lists each open item with its default. A default applies when no one answers.

## Host and tools

- The host is GitHub, repository `vadim-schultz/redtape`. Every host step uses `gh`. The GitLab steps in the chief-of-staff `host-workflow.md` do not apply (D9).
- Package installs follow [CLAUDE.md](../../CLAUDE.md). Probe the registry first. Fall back to the public index when it does not answer. Never commit `uv.lock`.
- Chapter work runs in git worktrees under `.worktrees/`, never in the main checkout (D8).
