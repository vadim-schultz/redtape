---
name: Chapter N2 - API limits
overview: "Remove the budget ledger and every spend cap and size cap from apps/api, and drop the ledger table."
id: N2
depends_on: [N1, N5]
touches: ["apps/api/", "apps/web/src/test/contract/openapi.schemas.json", "apps/web/src/test/contract/contract.test.ts", "docs/operations/", "render.yaml", ".plans/features-layering/inventory.md", "apps/discovery-ingest/tests/test_api_contract.py"]
execution: chapter-implementer
isProject: false
---

# N2 - API limits

**Depends on:** N1, N5 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The API holds no spend cap and no size cap. The budget ledger, its routes and its table are gone, and the admin flow
response has no allotment and no headroom field.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I6, I7 and I8. If this chapter and the architecture
  disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): Prerequisites and the per-chapter gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-1 and N-2.

Decisions of this chapter:

- **Keep the search circuit breaker** (`search/adapters/embedder_breaker.py`). It skips a provider that fails or times
  out, so search does not wait. That is not a spend cap. Remove the neuron reservation behind it. The cache stays.
- **Keep the stage state `budget_stopped`.** A provider quota (`browser_quota`, `llm_quota`) still stops a drain. So
  `apps/web/src/features/discovery-admin/types/values.ts` needs no change here.
- **Remove the `bytes_cap` fields** of the artifact status and the flow artifacts (N-28). N1 removed the only ingest
  reader. N3 removes the web reader, and Release 1 ships all three together.
- **Keep** every `StopReason` value, `SpendResource`, `RunFinishRequest.spend` and the column `discovery_run.spend`.
  The ingest contract test requires equal `StopReason` sets, and stored runs hold the values.
- **Keep** `search_rate_limit_per_minute`, the per-request limits (`ARTIFACT_LIMITS`), retries and politeness (I6).

No web code calls a budget route. Only the unused `queryKeys.discoveryAdmin.budgets` names one. Removing the flow
fields breaks `contract.test.ts`, so this chapter edits it. The admin flow page also reads the two fields, so it fails
in the browser until N3. Its tests use fixtures and still pass. Release 1 ships N2 and N3 together.

## Coordination scope

Paths without a root are under `apps/api/app/`. `D` is `features/discovery`.

**Add:** `apps/api/alembic/versions/20261229_drop_budget_ledger.py` and the new test files of the work items.

**Delete:**

- `D/controllers/`: `budget.py`, `database_headroom.py`
- `D/services/`: `budgets.py`, `budget_access.py`, `database_headroom.py`
- `D/domain/`: `budget_resources.py`, `budget_status.py`, `database_limit.py`
- `D/repositories/`: `budgets.py`, `database_size.py`
- `D/adapters/` (both files), `D/flow/domain/spend.py`, `features/search/services/embedder_budget.py`
- `schema/discovery/budgets.py`, `models/discovery/discovery_budget_ledger.py`, `shared/object_store/metered.py`

**Edit, application:**

- `config.py`, `models/discovery/__init__.py`, `D/router.py`, `D/dependencies.py`
- Guard users: `D/controllers/{machine_ingest,machine_tasks,candidate_machine,artifact_machine}.py`,
  `features/translation/controllers/{machine,snapshot_machine}.py`,
  `features/{search,resolution}/controllers/machine.py`
- Storage cap: `D/services/{artifact_upload,artifact_read,dependency_helpers}.py`,
  `D/domain/{errors,artifact_upload,artifact_policy}.py`, `schema/discovery/{artifacts,read}.py`
- Flow: `D/flow/service.py`, `D/flow/repositories/reads.py`,
  `D/flow/domain/{context,facts,present,stage,state,summary,thresholds,topology}.py`, `schema/discovery/flow.py`
- Ledger and store: `D/repositories/{__init__,composite}.py`, `features/{documents,candidates}/dependencies.py`,
  `features/resolution/{dependencies,router}.py`, `shared/object_store/{__init__,port,provider,errors}.py`
- Docstring only: `schema/discovery/machine.py`, `shared/object_store/http.py`, `features/translation/router.py`,
  `D/controllers/admin.py`
- Embedder: `features/search/dependencies.py`, `features/search/adapters/{embedder_factory,embedder_breaker}.py`,
  `features/search/domain/query_embedder.py`
- Other docstrings that say "metered", "ledger" or "budget" in the features above

**Edit, scripts** (`apps/api/scripts/`): `backfill_common.py`, `backfill_search.py`, `backfill_search_locale.py`,
`backfill_translations.py`, `backfill_snapshot_translations.py`, `upgrade_tail_translations.py`,
`resolve_enqueue_all.py`, `export_machine_contract.py`.

**Tests** (`apps/api/tests/`):

- Delete: `test_db_headroom.py`, `test_budget_caps_ratio.py`, `test_discovery_budgets.py`,
  `test_discovery_budgets_api.py`, `features/discovery/test_budget_neuron_ceiling.py`, `test_object_store_metered.py`
- Guard: `test_discovery_candidate_edges_api.py`, `test_embedding_machine_api.py`, `test_translation_machine_api.py`,
  `test_backfill_{search,search_locale,static_content,static_limit,translations}.py`,
  `test_snapshot_enqueue_backfill.py`, `test_upgrade_tail_translations.py`
- Storage cap and flow: `test_discovery_artifacts_api.py`, `test_config_object_store.py`,
  `test_discovery_flow_{route,state,aggregates}.py`
- Embedder: `test_query_embedder.py`, `test_search_fallback.py`, `test_config_search.py`
- Ledger and meter: `machine_support.py`, `translation_read_support.py`, `search_support.py`,
  `features/resolution/controllers/support.py`, `features/documents/conftest.py`,
  `features/translation/test_evidence_translation.py`, `scripts/test_resolve_enqueue_all.py`,
  `test_candidates_{public,translation}_api.py`, `test_object_store.py`, `test_translation_complete.py`,
  `test_static_{document_metered,catalogue_payload,excerpt_readers,excerpt_bundle,fail_closed,claim_payload}.py`,
  `test_static_resolution_evidence.py`, `test_discovery_runs_stage.py`, `test_machine_contract_fixture.py`
- Migration: `test_discovery_models.py`, `test_discovery_staging_migration_retry.py`
- Documents: `test_deployment_checklist.py`, `test_crawlers_docs_structure.py`
- Documents that N1 changes first. Edit only what still pins an API setting or the free plan:
  `test_discovery_operations_runbook.py` (cap block, `BudgetResource`), `test_crawlers_docs.py` (507, `BUDGET_*`,
  `DB_SOFT_LIMIT_BYTES`), `test_extraction_docs.py` (free plan, `BUDGET_NEURONS_DAILY`)

**Edit, other:**

- `apps/api/.env.example`, `render.yaml` (the "Free-allocation caps" comment and `OBJECT_STORE_MAX_BYTES`)
- `tests/fixtures/discovery_machine_contract.json` and the web `openapi.schemas.json` (exported, never by hand)
- `apps/web/src/test/contract/contract.test.ts`
- `apps/discovery-ingest/tests/test_api_contract.py`: set `reads_subset` of the artifact status pair back to False
- `docs/operations/*.md`, only where N1 left API text: `deployment-checklist`, `scheduled-jobs`, `discovery-online`,
  `discovery-layer`, `crawlers-operator-checklist`, `crawlers-post-deploy-human-steps`,
  `extraction-operator-checklist`, `translation-engines`, `search-hybrid`, `local-development`, `candidate-view`,
  `document-resolution`, `static-content-runbook`
- `.plans/features-layering/inventory.md`: delete the row of each deleted module under `app/features/`

**Do not edit:**

- `apps/discovery-ingest/` except the one contract test line, `.github/workflows/` and `scripts/`: N1, then C2.
- All other files of `apps/web/` and `apps/api/scripts/seed_data/`: N3.
- Old Alembic revisions and every lock file.

## Work items

Set up a fresh worktree with `uv venv && uv pip install -e ".[dev]"` in `apps/api` and `apps/discovery-ingest`.

**Step 0. Check what N1 left.** Both commands must print nothing. If one prints, stop and report.

```bash
git grep -nE '/budgets|budget_models|BudgetAPI|"budgets\.|"BudgetResource"' -- apps/discovery-ingest/discovery_ingest apps/discovery-ingest/tests/test_api_contract.py
git grep -nE 'budget (show|report-minutes)' -- .github/workflows
```

In the red tests, set a doomed setting with `monkeypatch.setitem(settings.__dict__, name, value)`. This works before
and after the field is removed. `monkeypatch.setattr` fails on a removed field.

### A. No database soft limit

- Red, happy (new `test_removed_database_limit.py`): `test_a_machine_write_succeeds_above_the_former_database_limit`.
  With `db_soft_limit_bytes` 1, an embedding claim and a translation claim answer as below the limit. Fails: 507.
- Red, negative: `test_an_invalid_write_above_the_former_limit_answers_422_not_507`. Fails: 507.
- Green: delete the guard, service, domain and size-read modules. Remove `DB_WRITE_GUARDS` from the eight
  controllers. Remove `Headroom`, `room_stop` and `StopReason.DB_LIMIT` from the scripts. Remove the setting. Update
  the guard tests, and `static-content-runbook.md` with `test_deployment_checklist.py` (`database_soft_limit`).
- Refactor: `_run_batch` in `backfill_common.py` becomes `_commit_batch`. Check `walk_source` and `_Walk`.

### B. No storage byte cap

- Red, happy (`test_discovery_artifacts_api.py`): `test_an_upload_succeeds_whatever_the_stored_bytes`. With
  `object_store_max_bytes` 1, the upload answers 201. Fails: 507.
- Red, negative: `test_the_status_holds_no_cap_field_and_is_disabled_without_a_store`: the response has no
  `bytes_cap` and `storage_enabled` is false. Fails: the field is there.
- Green: remove `StorageCapExceededError`, its 507 mapping, `_ensure_headroom`, `UploadPolicy.max_bytes`, the
  `max_bytes` argument of `ArtifactReadService` and the setting. `status()` reports `storage_enabled` when a store
  exists. Remove `bytes_cap` from the two schemas, from `flow/domain/summary.py` and from the flow line of
  `docs/operations/discovery-layer.md`. `contract.test.ts` maps no artifact field, so it needs no change for this. Set
  the contract pair flag. Replace the old cap tests.
- Refactor: check `ArtifactUploadService.upload` and `ArtifactReadService.status`.

### C. No neuron reservation for query embedding

- Red, happy (`test_query_embedder.py`): `test_the_shared_embedder_calls_the_provider_with_a_zero_neuron_setting`.
  Set the Cloudflare credentials and `budget_neurons_daily` 0, clear the cache of `get_query_embedder`, and patch the
  provider to return a vector. The vector comes back. Fails: `None`.
- Red, negative: `test_a_failing_provider_opens_the_breaker_without_a_reservation_step`.
  `build_query_embedder(config, http=...)` stops calling after `query_embed_breaker_failures` errors. Fails: the
  factory requires `reserve`.
- Green: delete `embedder_budget.py`, the `reserve` argument and `query_embed_neurons`. Remove the budget sentence from
  the breaker and port docstrings. Delete the reservation tests and keep the breaker tests.
- Refactor: check `build_query_embedder` and `CircuitBreakerQueryEmbedder`.

### D. No allotment and no headroom in the flow

- Red, happy (`test_discovery_flow_route.py`): `test_the_flow_response_has_no_allotment_and_no_headroom_field`.
- Red, negative: `test_a_zero_cap_setting_marks_no_stage_budget_stopped`. With `budget_browser_seconds_daily` 0 and a
  ready render task, `render` is not `budget_stopped`. Fails: the allotment is full.
- Green: remove `allotments`, `unused_headroom`, `FlowAllotmentRead`, `FlowHeadroomRead` and `FlowResource`. Remove
  `FlowService`'s use of `BudgetService`, `Stage.allotment`, `has_headroom`, `allotment_full`,
  `unused_headroom_share`, `spend.py` and `FlowReads.spend_since`. `_throttled` needs ready work and a clock stop.
  `_budget_stopped` needs ready work and a stop reason in `BUDGET_STOPS`. In `test_discovery_flow_state.py`, keep a
  case where `llm_quota` gives `budget_stopped`.
- In `contract.test.ts`: delete `FLOW_ALLOTMENT`, `FLOW_HEADROOM`, their two rows, the `FlowAllotment`,
  `FlowHeadroom` and `FLOW_RESOURCES` imports and the resource enum assertion. Type `FLOW_RESPONSE` as
  `Keys<Omit<DiscoveryFlowResponse, "allotments" | "unused_headroom">>` and drop the two keys. Export the snapshot.
- Refactor: check `FlowService.flow`, `_gather`, `StageFacts` and `present.py`.

### E. No ledger, no routes, no meter

- Red, happy (new `test_removed_budget_ledger.py`): `test_an_upload_succeeds_with_a_zero_r2_operation_setting`. With
  `budget_r2_class_a_monthly` 0, the upload answers 201. Fails: 503.
- Red, negative: `test_every_budget_route_answers_404` for `GET /machine/budgets` and `POST` reserve, adjust and
  exhaust, with the machine key. Fails: 200 or 409.
- Green:
  - Delete the ledger controller, schema, services, repository, domain modules and meter. Remove all `budget_*`
    settings and `actions_ci_reserve_minutes`.
  - Delete the meter port: `MeteredObjectStore`, `ObjectStoreMeter`, `OperationClass`, `noop_meter` and
    `ObjectStoreQuotaError`. It has no other user. `get_object_store()` takes no argument.
  - Discovery, documents, candidates and resolution register the shared `provide_object_store`. Scripts call
    `get_object_store()`. Tests patch `app.shared.object_store.provider.get_object_store`.
  - Keep the degrade tests. Replace "budget exhausted" with a store that raises `ObjectStoreUnavailableError`.
  - In `export_machine_contract.py`, remove the budget models and the `BudgetResource` enum. Delete
    `test_the_checked_in_fixture_lists_the_azure_translator_budget`. Export the fixture.
- Refactor: check `router_dependencies` of the four features and `_walk_and_print`. Add no one-line store wrapper.

### F. Drop the table

- Red, happy (new `test_budget_ledger_drop_migration.py`): `test_upgrade_head_leaves_no_budget_ledger_table`.
- Red, negative: `test_the_downgrade_recreates_the_ledger_without_the_old_rows`. Upgrade to
  `20261218_static_excerpt_bundle`, insert one row, upgrade to head, downgrade to that revision. The table exists and
  is empty. Fails: the row is still there. Reuse the helpers of `test_discovery_staging_migration_retry.py`.
- Green: run `alembic heads` and use its output as `down_revision`. `upgrade` drops the table. `downgrade` copies the
  `create_table` of `20261028_discovery_budget_ledger.py`. Delete the model and its tests. In the retry test, assert
  that the table is absent at head.
- Refactor: none expected.

### G. Documents and examples

- Red, happy (new `test_removed_limit_settings.py`):
  `test_no_operator_document_or_example_names_a_removed_limit`. Read `docs/operations/*.md` (not `loops/`),
  `.env.example` and `render.yaml`. None holds `BUDGET_R2_`, `BUDGET_BROWSER_`, `BUDGET_NEURONS_`, `BUDGET_AZURE_`,
  `BUDGET_ACTIONS_`, `ACTIONS_CI_RESERVE_MINUTES`, `DB_SOFT_LIMIT_BYTES`, `OBJECT_STORE_MAX_BYTES`,
  `QUERY_EMBED_NEURONS`, `/budgets`, `database_soft_limit` or `allotment`.
- Red, negative: `test_the_checklist_names_no_removed_string_key`. No key matches
  `discovery_admin.artifacts.(budget_*|stored_of_cap|stored_nearly_full)`.
- Red, happy (`test_extraction_docs.py`): `test_the_operator_docs_state_the_paid_workers_plan`. It replaces
  `..._and_the_plan_stays_free`. It keeps the token assertions, and requires "Workers Paid" in the deployment
  checklist and in OP3 (N-1).
- Red, negative (same file): `test_no_operator_document_requires_the_free_workers_plan`. No `docs/operations/*.md`
  holds "Workers Free", "Workers **Free**", "no Workers Paid" or "Do not upgrade to Workers Paid".
- Guard: `test_a_leftover_cap_variable_is_ignored`. `Settings` loads with `DB_SOFT_LIMIT_BYTES` set and has no field
  for it. Render may keep old variables.
- Green:
  - Remove the text of the caps, routes and allotments. Reword dated records that name a removed variable.
  - Replace the free Workers plan with Workers Paid in `deployment-checklist`, `crawlers-operator-checklist` (S19),
    `crawlers-post-deploy-human-steps`, `extraction-operator-checklist` (OP3) and `discovery-layer`. Keep the step ids
    and their open boxes.
  - `discovery-layer.md` (flow rows) and `deployment-checklist.md` (flow check): no allotment, no headroom.
  - Operator checklist S21: keep the step id and its open box. Say that no cap exists and that the owner sets billing
    alerts. Tests require the rows S1 to S21.
  - Operator checklist "German strings": remove the nine keys (seven `budget_*`, `stored_of_cap`,
    `stored_nearly_full`) and correct the group counts. In `test_crawlers_docs_structure.py`, change
    `len(listed) >= 46` to `>= 37`. N3 then deletes the strings without a test change.
  - Keep the line of N1 in `discovery-online.md` that names `db_limit`, `llm_budget` and `browser_budget`.
  - Delete the tests that pin removed text. `test_the_translation_runbook_covers_...` pins the figures of the Azure
    cap, so change its needles with the text.
- Refactor: delete `_CAP_DEFAULTS`, `_OLD_CAP_DEFAULTS`, `_CAP_DOCS` and helpers without a caller.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Database limit | `test_a_machine_write_succeeds_above_the_former_database_limit` | `test_an_invalid_write_above_the_former_limit_answers_422_not_507` |
| Storage cap | `test_an_upload_succeeds_whatever_the_stored_bytes` | `test_the_status_holds_no_cap_field_and_is_disabled_without_a_store` |
| Embedder | `test_the_shared_embedder_calls_the_provider_with_a_zero_neuron_setting` | `test_a_failing_provider_opens_the_breaker_without_a_reservation_step` |
| Flow | `test_the_flow_response_has_no_allotment_and_no_headroom_field` | `test_a_zero_cap_setting_marks_no_stage_budget_stopped` |
| Ledger | `test_an_upload_succeeds_with_a_zero_r2_operation_setting` | `test_every_budget_route_answers_404` |
| Migration | `test_upgrade_head_leaves_no_budget_ledger_table` | `test_the_downgrade_recreates_the_ledger_without_the_old_rows` |
| Removed names | `test_no_operator_document_or_example_names_a_removed_limit` | `test_the_checklist_names_no_removed_string_key` |
| Workers plan | `test_the_operator_docs_state_the_paid_workers_plan` | `test_no_operator_document_requires_the_free_workers_plan` |

## Review gate

- `git diff --name-only feat/regional-coverage...HEAD` lists only paths in `touches`. Under `apps/web/` it lists the
  snapshot and `contract.test.ts` only. Under `apps/discovery-ingest/` it lists `test_api_contract.py` only.
- One Alembic head exists. No lock file changed (I7).
- The breaker, the search rate limit and the per-request limits are unchanged.
- The `StopReason` values and the `spend` field are unchanged.
- The red tests are committed before the green change. The refactor report is filled in.

## Out of scope

- Ingest meters, budget options, stop paths, the ingest README and `scripts/neuron_reconcile.py`: N1.
- Flow meters, the storage cap display, web types and all strings: N3.
- The web types and the storage cap display: N3.
- Production variables, provider plans and data. L1 upgrades the plans. R1 deploys the migration.

## Verification

Run one gate at a time, because `./ci.sh` recreates the test databases.

```bash
# Run from the repository root.
(cd apps/api && export PYTHONPATH=. DATABASE_URL=sqlite:///test.db \
  && .venv/bin/python scripts/export_openapi.py && .venv/bin/python -m scripts.export_machine_contract)
(cd apps/api && .venv/bin/alembic heads)
git grep -nE 'BudgetService|BudgetResource|ledger_meter|MeteredObjectStore|ObjectStoreQuotaError|DB_WRITE_GUARDS|db_headroom|db_soft_limit|object_store_max_bytes|budget_[a-z0-9_]+_(daily|monthly)|actions_ci_reserve|query_embed_neurons|FlowAllotmentRead|FlowHeadroomRead' -- apps/api/app apps/api/scripts
git grep -nE 'artifacts\.(budget_|stored_of_cap|stored_nearly_full)' -- docs/operations
git diff --exit-code -- apps/api/tests/fixtures apps/web/src/test/contract/openapi.schemas.json
./ci.sh
```

Expected: the export writes both files. `alembic heads` prints `20261229_drop_budget_ledger (head)` only. Both
`git grep` commands print nothing. `git diff` prints nothing after the commit. `./ci.sh` prints
`✅ All CI checks passed!`.

## Refactor report

_Not filled in yet._

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-n2`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
