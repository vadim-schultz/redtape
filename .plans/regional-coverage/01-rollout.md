# Regional coverage - rollout

Four releases ship the code: R1, the N6 release (N-33), R2 and R3. Four live chapters load and publish the data.

The loop branch is `feat/regional-coverage`. The release branch is `main`. The host is GitHub. The local gate is
`./ci.sh`, run from the repository root. After each release, the loop branch stays. Work for the next release starts
after `main` is merged into it.

Prerequisites:

- Docker runs, because `./ci.sh` starts the Postgres service for the database tests.
- A fresh worktree needs `uv venv` in `apps/api` and in `apps/discovery-ingest` before the gate.
- Commit `.plans/regional-coverage/` before the loop branch is created. Chapter worktrees are created from the loop
  head, so an untracked plan folder is missing from them.
- Run one local gate at a time. The gate drops and recreates `redtape_pytest` and `redtape_migrations`.
- R1 needs S12 of `static-content-offload` recorded as passed. D1 needs S12, S14, R2 and S15 of that package done,
  and `main` merged into the loop branch (N-20).

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Touches |
| --- | --- | --- | ---: | --- |
| N1 | [Ingest limits](chapters/N1-ingest-limits.md) | none | 1 | `apps/discovery-ingest/`, `.github/workflows/`, `docs/operations/`, four doc tests in `apps/api/tests/`, `scripts/neuron_reconcile.py` |
| N5 | [Translation claim fix](chapters/N5-translation-claim.md) | none | 1 | `apps/api/app/config.py`, `apps/api/app/features/translation/`, `apps/api/scripts/upgrade_tail_translations.py`, translation tests in `apps/api/tests/`, `apps/web/src/test/contract/openapi.schemas.json`, `.plans/features-layering/inventory.md` |
| D0 | [Journey README](chapters/D0-journey-readme.md) | none | 1 | `docs/document-journey/` |
| L1 | [Providers and baseline](chapters/L1-providers-baseline.md) | none | 1 | none |
| N2 | [API limits](chapters/N2-api-limits.md) | N1, N5 | 2 | `apps/api/`, `apps/web/src/test/contract/openapi.schemas.json`, `apps/web/src/test/contract/contract.test.ts`, `docs/operations/`, `render.yaml`, `.plans/features-layering/inventory.md`, `apps/discovery-ingest/tests/test_api_contract.py` |
| N3 | [Dashboard limits](chapters/N3-dashboard-limits.md) | N2 | 3 | `apps/web/`, `apps/api/scripts/seed_data/translations/` |
| C2 | [All states](chapters/C2-all-states.md) | N2 | 3 | `apps/discovery-ingest/`, `apps/api/app/features/discovery/`, `apps/api/tests/`, `apps/api/scripts/print_jurisdiction_id.py`, `.github/workflows/discovery-catalogue.yml`, `docs/operations/`, `docs/discovery/government-data-sources.md` |
| N4 | [Retire Azure Translator](chapters/N4-retire-azure-translator.md) | N3, C2 | 4 | `apps/discovery-ingest/`, `apps/api/`, `apps/web/src/test/contract/openapi.schemas.json`, `.github/workflows/`, `docs/operations/`, `docs/document-journey/`, `render.yaml`, `.plans/features-layering/inventory.md` |
| R1 | [Release 1](chapters/R1-release.md) | N1, N2, N3, N4, N5, C2, D0, L1 | 5 | none |
| N6 | [Drop budget ledger table](chapters/N6-drop-budget-ledger.md) | R1 | 5a | `apps/api/alembic/versions/`, `apps/api/app/models/discovery/`, `apps/api/tests/` |
| D1 | [Registry and entries](chapters/D1-registry-entries.md) | R1 | 6 | `apps/api/`, `apps/discovery-ingest/`, `apps/web/src/test/contract/openapi.schemas.json`, `.github/workflows/`, `docs/`, `.plans/features-layering/inventory.md` |
| D2 | [Linking worker](chapters/D2-linking-worker.md) | D1 | 7 | `apps/discovery-ingest/`, `apps/api/app/features/items/`, `apps/api/tests/`, `docs/`, `.plans/regional-coverage/probes/linking/`, `apps/api/app/schema/items/`, `apps/api/app/config.py`, `apps/api/.env.example`, `apps/api/scripts/export_machine_contract.py`, `apps/web/src/test/contract/openapi.schemas.json`, `.plans/features-layering/inventory.md` |
| D3a | [Page API](chapters/D3a-page-api.md) | D2 | 8 | `apps/api/`, `apps/discovery-ingest/`, `apps/web/src/test/contract/openapi.schemas.json`, `docs/`, `.plans/features-layering/inventory.md` |
| D3b | [Web pages](chapters/D3b-web-pages.md) | D3a | 9 | `apps/web/`, `apps/api/scripts/seed_data/translations/`, `docs/` |
| D4a | [Item translation](chapters/D4a-item-translation.md) | D3b | 10 | `apps/api/`, `apps/web/`, `.plans/features-layering/inventory.md` |
| D4b | [Item search](chapters/D4b-item-search.md) | D4a | 11 | `apps/api/`, `apps/web/src/test/contract/`, `apps/discovery-ingest/`, `.github/workflows/`, `docs/`, `.plans/features-layering/inventory.md` |
| D4c | [Skip corrupt item rows](chapters/D4c-skip-corrupt-rows.md) | D4b | 11a | `apps/api/app/features/search/`, `apps/api/app/features/items/`, `apps/api/app/schema/items/`, `apps/api/tests/`, `apps/api/scripts/export_machine_contract.py`, `apps/api/tests/fixtures/discovery_machine_contract.json`, `apps/web/src/test/contract/openapi.schemas.json`, `apps/discovery-ingest/discovery_ingest/items/`, `apps/discovery-ingest/discovery_ingest/client/items_api.py`, `apps/discovery-ingest/tests/`, `.plans/features-layering/inventory.md` |
| R2 | [Release 2](chapters/R2-release.md) | D1, D2, D3a, D3b, D4a, D4b, D4c | 12 | none |
| L2 | [Load all states](chapters/L2-load-states.md) | R2 | 13 | none |
| L2b | [Bremen has no required entries](chapters/L2b-bremen-entries.md) | L2 | 13a | none |
| L3 | [Link and publish](chapters/L3-link-publish.md) | L2, L2b | 14 | none |
| E1 | [Municipal measurement](chapters/E1-municipal-measure.md) | L2 | 14 | none |
| E3 | [Source survey](chapters/E3-source-survey.md) | R2 | 14 | `docs/discovery/` |
| E2 | [Linked content](chapters/E2-linked-content.md) | L2 | 15 | `apps/discovery-ingest/`, `apps/api/`, `docs/operations/` |
| X1 | [Retire old layers](chapters/X1-retire-old-layers.md) | L3, E2 | 16 | `apps/`, `.github/workflows/`, `docs/`, `.plans/features-layering/inventory.md` |
| R3 | [Release 3](chapters/R3-release.md) | E2, E3, X1 | 17 | none |
| L4 | [Extend](chapters/L4-extend.md) | R3, E1 | 18 | none |

Each batch holds chapters whose `Touches` paths do not overlap.

E1, E2, E3, X1 and L4 are provisional. Their scope depends on results that do not exist yet. Revise each one before it
starts.

## Parallel batches

| Batch | Chapters | Why the batch is safe |
| ---: | --- | --- |
| 1 | N1, N5, D0, L1 | N1 owns the ingest package, the workflows and four API doc tests. N5 owns the translation feature of the API and its tests. D0 owns one new folder. L1 changes no file. |
| 2 | N2 | One chapter. |
| 3 | N3, C2 | N3 owns the web app. C2 owns the crawler, the discovery feature and the catalogue workflow. |
| 4 to 13 | N4, R1, D1, D2, D3a, D3b, D4a, D4b, R2, L2 (in this order) | One chapter each. |
| 5a | N6 | Runs alone, after R1 is live. It is its own release (N-33), so it does not wait for the release that holds D1 to D4b. |
| 11a | D4c | One chapter. Runs alone after D4b and before R2, so the release carries the fix. |
| 14 | L3, E1, E3 | L3 and E1 change no file. E3 owns `docs/discovery/`. |
| 15 to 18 | E2, X1, R3, L4 (in this order) | One chapter each. |

## Integration order

1. N1 - Ingest limits
2. N5 - Translation claim fix
3. D0 - Journey README
4. N2 - API limits
5. N3 - Dashboard limits
6. C2 - All states
7. N4 - Retire Azure Translator
8. L1 - Providers and baseline
9. R1 - Release 1
9a. N6 - Drop budget ledger table (its own release, after R1 is live)
10. D1 - Registry and entries
11. D2 - Linking worker
12. D3a - Page API
13. D3b - Web pages
14. D4a - Item translation
15. D4b - Item search
15a. D4c - Skip corrupt item rows
16. R2 - Release 2
17. L2 - Load all states
18. L3 - Link and publish
19. E3 - Source survey
20. E1 - Municipal measurement
21. E2 - Linked content
22. X1 - Retire old layers
23. R3 - Release 3
24. L4 - Extend

## Critical path

N1 -> N2 -> C2 -> N4 -> R1 -> D1 -> D2 -> D3a -> D3b -> D4a -> D4b -> D4c -> R2 -> L2 -> L3 -> X1 -> R3 -> L4

## Per-chapter gate

A chapter passes the gate when all of the following are true:

1. The red tests are committed and fail for the stated reason.
2. The verification commands of the chapter pass on the chapter branch.
3. `./ci.sh` passes on the chapter branch, with the loop branch merged in.
4. The refactor report is filled in.
5. The chief of staff merges the chapter branch into the loop branch with `--no-ff`, and `./ci.sh` passes on the
   loop branch.

A live chapter (L1 to L4, E1) passes when its verification commands pass and the run ledger records the result.

Chapters do not push and get no remote CI. Each release chapter runs remote CI once, on its pull request into `main`.

## Final gate

A release pull request opens only when all of the following are true:

- Every chapter that the release chapter names is integrated into the loop branch.
- `./ci.sh` passes on the loop branch head.
- The preconditions of the release chapter hold.

The chief of staff runs each release. It opens one pull request from the loop branch into `main`, watches the remote
checks, and merges only after they pass. No tag is created.
