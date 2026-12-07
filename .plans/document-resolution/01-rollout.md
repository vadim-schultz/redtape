# Document resolution - rollout

Run the chapters in batch order, not in list order. The chief of staff integrates each chapter into `feat/document-resolution` with `git merge --no-ff`, in the integration order below.

**Loop settings**

- Release branch: `main`. Loop branch: `feat/document-resolution`.
- Local gate: `./ci.sh`. It starts Docker Compose for the database. Narrow test commands use the `DATABASE_URL` that `./ci.sh` gives pytest.
- At most two implementers run at once. The workstation is shared with development, so the chief of staff keeps compute capped and records the reason in the run ledger.
- Chapters D0, D7, D13, D14 and R1 are run by the chief of staff. They are live or release steps.
- D0 is integrated before batch 3, so the D4 seed can start from the gold set (C-9).

**Loop bootstrap**

The chief of staff runs these steps once, before batch 1.

1. Run `git checkout main && git pull --ff-only origin main`.
2. Run `git checkout -b feat/document-resolution`. Skip this step when the branch exists.
3. In each fresh worktree, run `cd apps/api && uv venv`. Without the virtualenv, `./ci.sh` stops at its first step.
4. Check whether any registry variable is set: `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` or `NPM_CONFIG_REGISTRY`. If one is set, probe it. If it does not answer, use the public registry and name the fallback in the run ledger.
5. Record the OpenAPI export hash of `main` in the run ledger. Use it for the additive-diff check (I6).

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Touches |
| --- | --- | --- | ---: | --- |
| D0 | [Baseline, gold set and measurements](chapters/D0-baseline-gold-set.md) | none | 1 | `.plans/document-resolution/probes/`, `.plans/document-resolution/run-ledger.md` |
| D1 | [Schema and models](chapters/D1-schema-models.md) | none | 1 | `apps/api/alembic/versions/20261207_document_resolution.py`, `apps/api/app/models/document.py`, `apps/api/app/models/resolution.py`, `apps/api/app/models/__init__.py`, `apps/api/tests/test_document_resolution_models.py` |
| D2 | [Pure domain](chapters/D2-pure-domain.md) | none | 1 | `apps/api/app/features/resolution/__init__.py`, `apps/api/app/features/resolution/domain/`, `apps/api/app/config.py`, `apps/api/tests/features/resolution/domain/` |
| D3 | [Repositories](chapters/D3-repositories.md) | D1, D2 | 2 | `apps/api/app/features/resolution/repositories/`, `apps/api/tests/features/resolution/repositories/` |
| D8 | [Document list cards](chapters/D8-document-cards.md) | D1, D2 | 2 | `apps/api/app/features/documents/controllers/`, `apps/api/app/features/documents/services/`, `apps/api/app/features/documents/repositories/`, `apps/api/app/features/documents/dependencies.py`, `apps/api/app/schema/document/read.py`, `apps/api/tests/features/documents/`, `apps/api/app/features/candidates/`, `apps/api/app/shared/`, `apps/web/src/test/contract/openapi.schemas.json` |
| D4 | [Resolver service](chapters/D4-resolver-service.md) | D1, D2, D3 | 3 | `apps/api/app/features/resolution/services/`, `apps/api/app/features/resolution/dependencies.py`, `apps/api/app/features/resolution/data/seed_v1.json`, `apps/api/tests/features/resolution/services/`, `apps/api/app/shared/`, `apps/api/app/features/suggestions/domain/slugs.py` |
| D9 | [Document detail](chapters/D9-document-detail.md) | D8 | 3 | `apps/api/app/features/documents/`, `apps/api/app/schema/document/`, `apps/api/tests/features/documents/`, `apps/web/src/test/contract/openapi.schemas.json` |
| D5 | [Queue and machine API](chapters/D5-queue-machine-api.md) | D4 | 4 | `apps/api/app/features/resolution/controllers/`, `apps/api/app/features/resolution/router.py`, `apps/api/app/features/resolution/services/queue.py`, `apps/api/app/schema/resolution/`, `apps/api/tests/features/resolution/controllers/`, `apps/api/app/features/search/repositories/leased_queue.py`, `apps/api/app/features/search/services/`, `apps/api/app/main.py`, `apps/api/tests/fixtures/discovery_machine_contract.json`, `apps/web/src/test/contract/openapi.schemas.json` |
| D10 | [Document search](chapters/D10-document-search.md) | D9 | 4 | `apps/api/app/features/search/repositories/retrieval.py`, `apps/api/app/features/search/repositories/fusion.py`, `apps/api/app/features/search/domain/`, `apps/api/app/features/documents/`, `apps/api/tests/features/search/`, `apps/api/tests/features/documents/` |
| D6 | [Worker and workflow](chapters/D6-worker-workflow.md) | D5 | 5 | `apps/discovery-ingest/discovery_ingest/resolution/`, `apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py`, `apps/discovery-ingest/discovery_ingest/worker/embed_batch.py`, `apps/discovery-ingest/discovery_ingest/cli/resolve/`, `apps/discovery-ingest/tests/`, `.github/workflows/discovery-resolve.yml` |
| D11 | [Web flagged path](chapters/D11-web-flagged-path.md) | D10 | 5 | `apps/web/src/features/documents/`, `apps/web/src/vite-env.d.ts`, `apps/web/src/features/candidates/` |
| D7 | [Adjudicator probe](chapters/D7-adjudicator-probe.md) | D0, D6 | 6 | `.plans/document-resolution/probes/`, `.plans/document-resolution/run-ledger.md`, `apps/api/app/features/resolution/data/calibration_v1.json` |
| D12 | [Document groups](chapters/D12-document-groups.md) | D6, D9 | 6 | `apps/api/app/features/resolution/controllers/`, `apps/api/app/features/resolution/domain/`, `apps/api/app/features/resolution/repositories/`, `apps/api/app/features/resolution/services/`, `apps/api/app/features/resolution/dependencies.py`, `apps/api/app/features/documents/`, `apps/api/app/schema/document/`, `apps/api/tests/features/resolution/`, `apps/api/tests/features/documents/`, `apps/web/src/test/contract/openapi.schemas.json`, `apps/discovery-ingest/discovery_ingest/resolution/group_prompt.py`, `apps/discovery-ingest/tests/` |
| D13 | [Shadow backfill and metrics](chapters/D13-shadow-backfill.md) | D7, D12 | 7 | `.plans/document-resolution/probes/`, `.plans/document-resolution/run-ledger.md` |
| D15 | [Docs](chapters/D15-docs.md) | D11, D12 | 7 | `docs/operations/document-resolution.md`, `docs/operations/candidate-view.md`, `docs/operations/discovery-layer.md`, `.plans/README.md` |
| D14 | [Cutover gate](chapters/D14-cutover-gate.md) | D11, D13 | 8 | `.plans/document-resolution/run-ledger.md` |
| R1 | [Release](chapters/R1-release.md) | D14, D15 | 9 | none |

Each batch holds chapters whose `Touches` paths do not overlap. The disjointness check for each batch is in the next section.

## Parallel batches

- Batch 1: D0, D1, D2. D0 writes only under the probes folder and the ledger. D1 writes the migration and models. D2 writes the pure domain and `config.py`. No path is shared.
- Batch 2: D3, D8. D3 writes `features/resolution/repositories/`. D8 writes `features/documents/` and the candidate and shared card pieces. No path is shared.
- Batch 3: D4, D9. D4 writes `features/resolution/services/`, the seed and the shared slug logic. D9 writes `features/documents/` and `schema/document/`. No path is shared.
- Batch 4: D5, D10. D5 owns `leased_queue.py`, the search services folder, `main.py` and the machine fixture. D10 owns the retrieval and fusion modules, the search domain and the documents feature. D10 does not touch the OpenAPI snapshot (C-11). The two chapters share no path.
- Batch 5: D6, D11. D6 writes the discovery-ingest and workflow files. D11 writes the web. No path is shared.
- Batch 6: D7, D12. D7 writes the probes, the ledger and `data/calibration_v1.json`. D12 writes the resolution subfolders, but not `data/` (C-2). No path is shared.
- Batch 7: D13, D15. D13 writes the probes and the ledger. D15 writes the docs and the README. No path is shared.
- Batch 8: D14 runs alone.
- Batch 9: R1 runs alone.

Refactor candidates that move code are listed in the touches of their chapter (C-8). A chapter that needs a path outside its touches stops and reports the path. It does not edit the file.

## Integration order

1. D0 - Baseline, gold set and measurements
2. D1 - Schema and models
3. D2 - Pure domain
4. D3 - Repositories
5. D8 - Document list cards
6. D4 - Resolver service
7. D9 - Document detail
8. D5 - Queue and machine API
9. D10 - Document search
10. D6 - Worker and workflow
11. D11 - Web flagged path
12. D7 - Adjudicator probe
13. D12 - Document groups
14. D13 - Shadow backfill and metrics
15. D15 - Docs
16. D14 - Cutover gate
17. R1 - Release

## Critical path

D1 -> D3 -> D4 -> D5 -> D6 -> D7 -> D13 -> D14 -> R1

## Per-chapter gate

A chapter passes the gate when all of the following are true:

1. The red tests are committed and fail for the stated reason. The failure is missing behavior, not a typo or a setup error.
2. The narrow verification command in the chapter passes on the chapter branch.
3. The local gate, `./ci.sh`, passes on the chapter branch with the loop branch merged in.
4. The refactor report is filled in. It states what the pass changed, or it states why no change was needed.
5. The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`. The local gate passes on the loop branch.

Chapters do not push and get no remote CI. The release chapter, R1, runs remote CI once, on the pull request into `main`.

## Final gate

The loop branch must meet these conditions before the release pull request opens.

- Every implementable chapter is integrated into the loop branch. Each one has a recorded result in the run ledger.
- `./ci.sh` passes on the loop branch head.
- The OpenAPI diff against the baseline is additive (I6). The web default is still `candidates` (D-13).
- D14 has a recorded result. A pass lets the user decide on the flip. A fail keeps `candidates`, and the release waits for the user's decision.

R1 runs this gate once. The chief of staff executes it. No implementer runs it.
