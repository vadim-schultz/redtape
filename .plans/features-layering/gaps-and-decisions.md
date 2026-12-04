# Features layering - gaps and decisions

This file holds the settled decisions and the open items. Do not re-litigate a decision during implementation. Change one only through the user.

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| D1 | Scope is all 14 feature folders. | The user decided it on 2026-12-04. | F01 to F14 |
| D2 | One unit is a module. Two or more units form a plural package (`controllers/`, `services/`, `repositories/`). | Mirrors `rsb-test-storage`. | F01 to F14 |
| D3 | The release merges to `main` once CI is green. It does not wait for the queue-drain session. | The user decided it on 2026-12-04. | R1 |
| D4 | No import shims. Each chapter moves its modules and rewrites every importer in the same change. | A shim keeps the old path alive and hides callers that did not move. | F01 to F14 |
| D5 | Routers keep their paths (`features/<feature>/router.py`). `app/main.py` does not change. | The nine router imports are the public wiring. | F01 to F14 |
| D6 | Only `apps/api/app/features`, `apps/api/tests`, `apps/api/scripts` and the five live docs in D11 change. No route, schema, model or migration changes. | Behavior stays identical. | All |
| D7 | Historical `.plans/` records stay as they are. Live docs that cite moved paths change in Z1. | Plans are records. The queue-drain session owns its folder. | Z1 |
| D8 | Chapter work runs in git worktrees under `.worktrees/`, never in the main checkout of the repository. | The main checkout is on another session's branch with uncommitted ledger edits. | All |
| D9 | GitHub operations use `gh`. Pull requests, merges, workflow runs and API calls all go through `gh`. The GitLab steps in the chief-of-staff skill do not apply. | The user authorised `gh`. The repository is on GitHub. | All |
| D10 | No chapter adds an import from one feature into another. A chapter may move a module or split it at a layer seam. | The import cycles in the scan (K1 to K4) stay as they are. The inventory lists them. | All |
| D11 | Z1 updates these five live docs: `docs/operations/discovery-layer.md`, `docs/operations/candidate-view.md`, `docs/planning/STATUS.md`, `docs/planning/directions/backend-api/03-auth-and-roles.md`, and `docs/planning/directions/data-model-migrations/04-openplz-location-import.md`. | A search for `app/features` and `app.features` under `docs/` found exactly these files. This resolves plan item O4. | Z1 |
| D12 | The package reaches `main` through a docs branch and a pull request. | The git workflow forbids direct commits to `main`. This resolves plan item O5. | Before C0 |
| D13 | Batch numbers come from `depends_on`. The plan's batch numbers for F08 to F14, Z1 and R1 conflict with each other. Batches 4 to 14 hold one chapter each. | The chain F06, F07, F08 to F14, Z1 and R1 forces the order. See `01-rollout.md`. | Rollout |
| D14 | C1 adds `test_inventory_rejects_unmapped_module` as the negative path for the inventory loop. The plan lists no negative test for that loop. | Each TDD loop needs a happy path and a negative path. | C1 |
| D15 | Z1's red tests are `test_feature_layout_allow_lists_are_retired` (fails while `apps/api/tests/feature_layout/` exists) and `test_live_docs_cite_no_legacy_feature_path` (fails while a live doc cites a legacy path). The plan does not name a concrete red test for Z1. | Gives Z1 observable red steps. | Z1 |
| D16 | Each implementer return includes an `editorial gate` field and a `language gate` field. Each field records the outcome of the `on-writing-well` and `asd-ste100` passes on the return text. | The chief-of-staff skill blocks a chapter return that omits either field. | All implementer chapters |
| D17 | Commit trailers and pull request descriptions end with the attribution line that the session specifies. | The session attribution rule. | All |
| D18 | A chapter removes from its feature's allow-list only the entries it owns. Each entry in `inventory.md` names its owning chapter. For a feature with one chapter, that is every entry. | Discovery is split over F11 to F14. Emptying the whole file at F11 would fail the guard on violations that F12 and F13 own. This refines the plan's red step for each F chapter. | F01 to F14 |
| D19 | Each feature chapter that moves a string-literal patch target (for example in `mock.patch`) rewrites that string too. The inventory lists these targets. The scan found 13 of them. | A string that names a moved module fails at run time, not at import. | F01 to F14 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| O1 | Stop after C1 so the user can read `inventory.md` before any module moves? | User | F01 to R1 | Yes. The chief stops after C1, reports, and waits for confirmation. |
| O2 | What happens to the 51 modules over 100 lines? | User | F01 to F14 | Split a module when it mixes layers or holds more than one independent type. Keep any other module, and write the reason in the chapter's refactor report. |
| O3 | Release merge: confirm again, or merge on green? | User | R1 | Merge on green (D3). Do not merge while a `discovery-translate` or `discovery-llm` run is in progress. If the chief cannot confirm that no run is active, ask the user before merging. |
| O6 | Z1 deletes the stale-entry tests, so the collected test count drops. I5 forbids a drop. Which count rule applies? | User | Z1, R1 | Z1 names each retired test in its refactor report. The count gate becomes the C0 baseline less the retired tests. The chief records both numbers in the ledger. |
| O7 | What is the production base URL for the R1 live check? | User | R1 | Take the URL from the deployment notes under `docs/operations/`. If none states it, ask the user at R1. |
| O8 | Which Postgres serves the `REQUIRE_DB=1` test run? | User | C0 | Use the compose `db` service on `127.0.0.1:5432` when Docker is available. Create the database `redtape_pytest`. If neither Docker nor a server on that address works, C0 stops and asks. |
| O9 | Does `GET /schema` answer on the app? Only `/health` appears in `apps/api/app/routes.py`. | Chief of staff | C0, R1 | Litestar serves the OpenAPI document at `/schema` by default. C0 confirms it with a request. If the answer is 404, C0 records the path that works, and the Final gate uses that path. |

Resolved and recorded as decisions: O4 is D11. O5 is D12. The plan's batch conflict is D13.
