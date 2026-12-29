---
name: Chapter N1 - Ingest limits
overview: "apps/discovery-ingest holds no spend cap and no size cap, and it calls no budget route of the API."
id: N1
depends_on: []
touches: ["apps/discovery-ingest/", ".github/workflows/", "docs/operations/", "apps/api/tests/test_crawlers_docs.py", "apps/api/tests/test_discovery_operations_runbook.py", "apps/api/tests/test_extraction_docs.py", "apps/api/tests/test_extraction_docs_structure.py", "scripts/neuron_reconcile.py"]
execution: chapter-implementer
isProject: false
---

# N1 - Ingest limits

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Ingest runs stop only for an empty queue, a caller-set bound, time or a real failure (429, quota, auth, storage, API).
No ingest code, workflow or worker runbook holds a spend cap, and ingest calls no `/budgets` route.

## Read first

- [00-architecture.md](../00-architecture.md): invariant I6. If this chapter and the architecture disagree, the
  architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-2 and N-15. [01-rollout.md](../01-rollout.md): rows N1 and N2.

## Coordination scope

Paths without a prefix are under `apps/discovery-ingest/discovery_ingest/`.

**Add:**

- `usage.py`: a thread-safe usage counter that never refuses a call. It replaces every meter.

**Edit:** (inventory by group; "delete" means the whole file)

- Ledger, delete: `budget.py`, `budget_models.py`, `client/budget_api.py`, `operations/budget.py`, `cli/budget/`. Edit:
  `client/{__init__,ingest_client}.py`, `cli/main.py` (`budget_app`, two help strings), `cli/options.py`
  (`budget_resource`, `budget_requirement`, `positive_minutes`), `resolution/machine.py` (`.budget`).
- Meters, delete: `extract/llm/{meter,ledger_reserve}.py`, `extract/embedding/meter.py`,
  `translation/{meter,character_meter,subscription_meter}.py`, `worker/{floored_meter,translate_meter}.py`,
  `browser/budget.py`, `resolution/budget.py`.
- LLM, embed, resolve, eval: `worker/{llm_drain,llm_call,llm_extract,llm_setup,llm_answer,embed_drain,embed_batch,
  embed_refusal,resolve_batch,policy,drain,drain_deps,tally,report,run}.py`, `resolution/{run,adjudicate,refusal,drain}.py`,
  `operations/{drain,embed_drain,eval}.py`, `extract/llm/evaluation/{runner,page,setup,report,report_json,results}.py`.
- Translation: `translation/{metered,settings,engine}.py`, `translation/adapters/`,
  `worker/{translate_drain,snapshot_batch,snapshot_settle}.py`,
  `operations/{translate_drain,snapshot_drain,translate_ui}.py`.
- Browser: `worker/{browser_spend,browser_setup,handler_table,render,render_fused,capture,browser_steps}.py`.
- `db_limit`: `client/errors.py`, `worker/{batch,lease_settle,browser_steps,render_fused}.py`.
- Storage cap field: `artifacts.py` (`ArtifactStatus.bytes_cap`).
- Page caps: `govdata/ckan.py`, `operations/{catalogue,catalogue_refresh}.py`. Keep `page_budget.py`.
- Pipeline: `operations/pipeline/`, `cli/pipeline/`.
- Probes: `extract/llm/{probe,probe_report}.py`, `browser/{probe,canary_run}.py`, `translation/probe*.py`,
  `operations/{probes,translate_probe}.py`.
- CLI: `cli/{worker,embed,resolve,llm,i18n,browser,translate,catalogue,govdata}/commands.py`, `cli/translate/queue.py`.
- Other: `apps/discovery-ingest/README.md` and `.env.example`.
- Workflows: `.github/workflows/discovery-{catalogue,daily,drain,embed,llm,llm-probe,browser-probe,render,screenshot,
  resolve,translate}.yml`. `platform-maintenance.yml` needs no change.
- Docs in `docs/operations/`: `discovery-online.md`, `extraction-operator-checklist.md`, `scheduled-jobs.md`,
  `translation-engines.md`, `crawlers-operator-checklist.md`, `gha-budget.md`, `deployment-checklist.md`,
  `discovery-layer.md`, `pipeline-activation.md`, `candidate-view.md`, `document-resolution.md`, `local-development.md`,
  `locales.md`, `crawlers-post-deploy-human-steps.md`, `discovery-online-production-setup.md`,
  `static-content-runbook.md`, `search-hybrid.md`. Leave `loops/`: it is history.
- Outside the ingest package (see the last group of work item 10): four doc tests in `apps/api/tests/` and
  `scripts/neuron_reconcile.py`.

Tests, under `apps/discovery-ingest/tests/`:

- Delete with their subject: `test_{budget_guard,budget_models,cli_budget,browser_budget,character_meter,embed_meter,
  floored_meter,llm_budget,llm_budget_clamp,llm_budget_fallback,neuron_meter,neuron_meter_concurrency,resolve_budget,
  translation_subscription_meter,ledger_check}.py` and `ledger_fakes.py`. First move any assertion about quota, auth or
  usage counting to a test that stays.
- Edit: fakes (`{capture,render,embed,resolve,translate,translation,snapshot,pipeline}_fakes.py`, `cli_adapters.py`),
  drain tests, probe tests, `test_pipeline_{plan,cli,run}.py`, `test_payload_models.py`, `test_machine_routes.py`,
  `test_api_contract.py`, `test_cli_{contract,typer_shape,invocations}.py`, `cli_contract.py`, `cli_invocations.py`,
  `test_catalogue_{refresh,workflow}.py`, `test_*_workflow*.py`. Find the rest with
  `grep -rlE 'budget|neuron|db_limit|max_pages' apps/discovery-ingest/tests`.
- Golden help in `golden/help/`: delete `budget.txt`, `budget-show.txt`, `budget-report-minutes.txt`. Edit `root`,
  `worker-drain`, `embed-drain`, `translate-drain`, `translate-probe`, `llm-eval`, `llm-probe`, `i18n-translate-ui`,
  `browser-probe`, `catalogue-refresh`, `govdata-fetch` (`.txt`). `worker resolve` flags are in no golden file.

**Do not edit:**

- `apps/api/` except the four doc tests (N2). `apps/web/` (N3).
- `StopReason` in `schemas.py`. `test_enum_sets_are_equal` requires it to equal the API enum. `db_limit`,
  `llm_budget` and `browser_budget` stay as values that no code produces.
- The `spend` field of the run finish request. It reports usage.
- Doc text about API settings (`BUDGET_*`, `DB_SOFT_LIMIT_BYTES`, budget routes): N2.
- Request spacing (`worker/pacing.py`), `robots.txt`, retries, `worker/storage_guard.py`, per-request size limits.

## Work items

Rules for every item: each flag removal updates, in the same item, the workflow lines that pass it, `cli_contract.py`,
`cli_invocations.py`, `test_cli_contract.py` and the golden file. Keep the order. It keeps the tree green.

Keep these caller-set bounds: `--max-pages` (no default), `--max-records`, `--max-rows`, `--max-tasks`, `--max-batches`,
`--time-budget-seconds`, `--limit`, `--sample`, `--concurrency`, `--daily-budget` (it only projects days).

1. **Page caps.** `govdata fetch --max-pages` loses its default 150. `iter_record_pages(max_pages: int | None = None)`.
   `catalogue refresh` loses `--govdata-max-pages` and `--pvog-max-pages`; `refresh_bound` returns `max(0, requested)`.
   `discovery-catalogue.yml` loses `GOVDATA_MAX_PAGES`, `PVOG_MAX_PAGES` and the four flags.
   - Red happy: `test_govdata_fetch_without_max_pages_walks_past_150_pages`.
   - Red negative: `test_ckan_walk_stops_with_an_error_on_a_repeated_full_page`. Call with `max_pages=None`. Serve one
     full page three times, then an empty page. Expect `GovDataCkanError`. Without a cap, a feed that ignores `page`
     would never end.
   - Refactor: `iter_record_pages` (move fetch and repeat check to helpers), `catalogue_refresh.py`.
2. **Pipeline without the ledger.** Remove snapshot reads, headroom, stage resource, cap and floor, "allotment short"
   and the query-embed reserve. Stage argv passes no spend flag. Rename `ledger_error` to `plan_error`.
   - Red happy: `test_the_plan_runs_each_stage_with_pending_work_and_reads_no_ledger`.
   - Red negative: `test_a_failed_summary_read_sets_plan_error_and_starts_no_stage`.
   - Refactor: `StageSpec`, `_Pass`, `PlanContext`, `PipelineReport`.
3. **LLM, embedding, resolve, eval.** Add `usage.py`. Count `neurons_used` (reported neurons, else priced tokens) and
   `llm_calls`. No estimate, reservation, refund or exhaust call. Remove `DrainPolicy.neuron_budget`,
   `DrainReport.ledger_unavailable`, every `--neuron-budget` of these commands, and their workflow flags, inputs and
   `NEURON_BUDGET` variables. A model without a price is accepted and counts 0 unreported neurons. Keep the price
   tables. Quota still gives `llm_quota`; auth still gives `error`.
   - Red happy: `test_a_drain_passes_the_old_neuron_allotment_and_reports_neurons_used`. Cover llm, embed and resolve.
   - Red negative: `test_a_quota_error_stops_with_llm_quota_releases_the_rest_and_calls_no_budget_route`.
   - Also: `test_a_model_without_a_neuron_price_drains`.
   - Refactor: `ModelCaller`, `open_llm_drain`, `refuse`, `drain` in `worker/drain.py` (`_open_spend`, early returns).
4. **Translation, snapshot, UI strings.** Remove the character, floor and token meters, document shares, the daily
   pace, `QUERY_EMBED_RESERVE`, `AZURE_DOCUMENT_BUDGET_SHARE`, `AZURE_DAILY_CHAR_PACE`, `AZURE_WINDOW_ANCHOR`,
   `AZURE_TRANSLATOR_MIN_REMAINING_CHARS` and the `--neuron-budget` flags. Still report `characters_used`,
   `tokens_used` and `neurons_used`. Delete `TranslationEngine.estimate` if item 7 leaves it without a caller.
   - Red happy: `test_a_snapshot_drain_translates_with_no_document_share_or_daily_pace`.
   - Red negative: `test_azure_403001_stops_with_llm_quota_releases_open_tasks_and_calls_no_budget_route`.
   - Refactor: `snapshot_drain.py` (about 290 lines; split what remains), `MeteredTranslator` (rename it to match its
     job), `TranslateDeps`.
5. **Browser.** Remove `BrowserBudget`, `--browser-budget-seconds`, `browser_budget_seconds` and the workflow input and
   variable. Still report `browser_seconds_used`.
   - Red happy: `test_a_render_drain_runs_past_570_browser_seconds_and_reports_them`.
   - Red negative: `test_a_provider_429_stops_with_browser_quota_releases_the_rest_and_calls_no_budget_route`.
   - Refactor: `BrowserSpend` (rename if only the error mapping remains), `DrainPolicy` validators.
6. **Database limit.** Remove `is_database_limit`, `DATABASE_LIMIT_DETAIL` and every `db_limit` raise. A 507 is an
   ordinary refusal. On an artifact upload, it stays in `STORAGE_UNAVAILABLE_STATUSES`.
   - Red happy: `test_a_507_on_an_artifact_upload_stops_with_storage_unavailable` (use the soft-limit detail).
   - Red negative: `test_a_507_on_complete_stops_as_error_releases_the_batch_and_never_reports_db_limit`.
   - Refactor: `_api_stop`, `refusal_for`, `_dispatch`, `_stops_drain`.
   - Also remove `ArtifactStatus.bytes_cap` (N-28). Set `reads_subset=True` on its pair in `test_api_contract.py`,
     because the API sends the field until N2. Update `test_artifact_client.py` and `render_fakes.py`.
     Red happy: `test_artifact_status_reads_a_response_without_bytes_cap`. Red negative:
     `test_artifact_status_rejects_a_response_without_storage_enabled`.
7. **Probe caps.** Remove `llm probe --max-neurons`, `browser probe --max-browser-seconds`,
   `translate probe --max-usage`, the Azure probe character cap, `MAX_PAGES` in `translation/probe_sample.py`, and the
   matching workflow inputs and variables. The browser probe still stops on 401, 403 and 429.
   - Red happy: `test_llm_probe_runs_every_model_and_page_with_no_neuron_cap`.
   - Red negative: `test_the_probe_commands_reject_the_removed_cap_flags` (exit 2, parametrized).
   - Refactor: `run_probe`, `run_canary`, `ProbeOptions`, `Session.reserve`.
8. **Workflow budget steps.** Remove every `budget show` step, `steps.budget.outputs.skip` condition,
   `DRAIN_STARTED_AT` step, `report-minutes` step and `QUERY_EMBED_RESERVE` line. In `discovery-llm.yml`, keep the
   "no model" skip and rename the step id to `model`. Delete the tests that require the old steps. Keep
   `test_the_workflow_files_are_found` green: 21 CLI statements remain, and it needs 20.
   - Red happy: `test_each_drain_step_depends_only_on_the_queue_and_model_checks`.
   - Red negative: `test_no_workflow_calls_a_budget_command`.
   - Refactor: one parametrized workflow test in place of the per-file budget tests.
9. **Delete the ledger.** Delete the CLI group, client API, models and guard. The CLI contract drops to 15 groups and
   28 commands. Rename the "thirty" and "sixteen" tests. Move the exit-code samples that use `budget` to another
   command. Delete `test_budget_show_exit_3_is_the_skip_signal_the_workflows_test_for`. In `test_api_contract.py`,
   remove the `BudgetResource` enum set, `budget_models`, three budget pairs and two `ROUTE_BODY` rows. In
   `test_machine_routes.py`, remove the budget route rows and the reserve 409 test.
   - Red happy: `test_the_help_lists_fifteen_groups_and_twenty_eight_commands`.
   - Red negative: `test_the_budget_group_is_an_unknown_command` (exit 2).
   - Refactor: `DiscoveryIngestClient`, `cli/options.py`.
10. **Docs.** Remove spend flags, ledger commands, skip rules and allotment tables from the README and the runbooks.
    State that provider quotas and billing alerts are now the only spend stop. Keep a line in `discovery-online.md`
    that names `db_limit`, `llm_budget` and `browser_budget` as no longer reported: an API test requires every
    `StopReason` value. Reduce `gha-budget.md` to that statement and keep the file (links point at it).
    - Red happy: change the four API doc tests to require the new text
      (`test_crawlers_docs.py`, `test_discovery_operations_runbook.py`, `test_extraction_docs.py`,
      `test_extraction_docs_structure.py`).
    - Red negative: `test_the_worker_docs_name_no_removed_flag_or_budget_command` in `test_extraction_docs.py`.
    - Delete `scripts/neuron_reconcile.py`. It runs `budget show`. No test or document names it.
    - Refactor: delete doc assertions that only repeat the removed caps.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Page caps | `..._walks_past_150_pages` | `..._error_on_a_repeated_full_page` |
| Pipeline | `..._reads_no_ledger` | `..._sets_plan_error_and_starts_no_stage` |
| Neurons | `..._passes_the_old_neuron_allotment...` | `..._stops_with_llm_quota...no_budget_route` |
| Translation | `..._no_document_share_or_daily_pace` | `..._azure_403001_stops_with_llm_quota...` |
| Browser | `..._past_570_browser_seconds...` | `..._429_stops_with_browser_quota...` |
| Database limit | `..._upload_stops_with_storage_unavailable` | `..._complete_stops_as_error...never_reports_db_limit` |
| Probes | `..._with_no_neuron_cap` | `..._reject_the_removed_cap_flags` |
| Workflows | `..._only_on_the_queue_and_model_checks` | `test_no_workflow_calls_a_budget_command` |
| Ledger gone | `..._fifteen_groups_and_twenty_eight_commands` | `..._budget_group_is_an_unknown_command` |
| Docs | the four changed API doc tests | `..._name_no_removed_flag_or_budget_command` |

## Review gate

- Every quota, 429 and auth test that existed before still has a counterpart that passes.
- No ingest request path contains `/budgets`.
- `StopReason` and the run finish `spend` field are unchanged.
- No new `Any` or `object`; ruff `D` passes; no lock file changed.

## Out of scope

- API budget ledger, routes, 507 guards, settings, migration and their docs: N2.
- Web meters and strings: N3. All 16 states and the catalogue scope: C2. Provider plans and alerts: L1.

## Verification

```bash
# Run from the repository root.
(cd apps/discovery-ingest && uv run pytest -q && uv run ruff check . && uv run mypy discovery_ingest)
grep -rnE 'BudgetGuard|/budgets|neuron_budget|browser_budget_seconds|is_database_limit' apps/discovery-ingest/discovery_ingest
grep -rnE -- '--neuron-budget|--browser-budget-seconds|--max-neurons|--max-browser-seconds|--max-usage|budget show|report-minutes|(govdata|pvog)-max-pages|MAX_PAGES' .github apps/discovery-ingest/discovery_ingest apps/discovery-ingest/README.md scripts
(cd apps/api && uv run pytest -q tests/test_crawlers_docs.py tests/test_extraction_docs.py tests/test_extraction_docs_structure.py tests/test_discovery_operations_runbook.py)
./ci.sh
```

Expected: the ingest tests, ruff and mypy pass. Both `grep` commands print nothing (exit 1). The API doc tests pass.
`./ci.sh` exits 0.

## Refactor report

One refactor pass followed each green step. The narrow tests stayed green after each pass.

| Item | Smell | Change |
| --- | --- | --- |
| 1 Page caps | Long method: `iter_record_pages` fetched, checked and counted | Extracted `_walk_feed`, `_fetch_rows` and `_refuse_repeated_page`. Simplified `catalogue_refresh.py` |
| 2 Pipeline | Data and helpers that only served the ledger | Removed `_Pass` and `_grant`. Reduced `StageSpec`, `PlanContext` and `PipelineReport` |
| 3 LLM, embedding, resolve, eval | Duplicated code: the quota and credential mapping | Extracted `workers_ai_stop` into `worker/stop.py`. `CountedModel.answer` and `ModelAdjudicator._decide` both count neurons. There is no third copy, so they stay |
| 4 Translation | Large file `snapshot_drain.py`. A class named after the removed meter. Duplicated tally assignment | Rewrote `snapshot_drain.py`. Renamed `MeteredTranslator` to `EngineRun`. Trimmed `TranslateDeps`. Added `EngineRun.record_into` |
| 5 Browser | Lazy classes around the browser time | Merged `_Cost` and `_run` into `BrowserSpend.call` and `_count`. Renamed `_check_batches` to `_check_bounds`. `BrowserSpend` keeps its name: it still counts the time |
| 6 Database limit | Functions with one trivial line | Inlined `_api_stop` and `_stops_drain`. Removed the `try` in `_dispatch` |
| 7 Probe caps | Dead code | Deleted `TranslationEngine.estimate`, the price estimate and the `model` parameter of `LlmTranslator`. Merged the two canary loop conditions. `run_probe` and `ProbeOptions` need no more change |
| 8 Workflow steps | Duplicated tests per workflow file | One parametrized test replaces them |
| 9 Ledger | None | No change in `DiscoveryIngestClient` (removal only) or `cli/options.py` (two bounded parsers). Corrected the docstrings of the resolution machine |
| 10 Docs | Assertions about removed caps. A property that priced the removed reservation | Deleted the overshoot, ledger table, 960 minute and unused ledger tests, and a second test of the six budget resources. Deleted `ResolveRequest.input_chars`. Three doc tests repeat the spend sentence, because their support module is outside this chapter |

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-n1`.
- Commit the red tests first, then the green change, for each work item.
- Run the local gate `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push or open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
