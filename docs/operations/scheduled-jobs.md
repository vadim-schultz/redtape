# Scheduled jobs (platform maintenance)

This project has no GitLab CI — all scheduling runs on **GitHub Actions**. OpenPLZ import and discovery online share one workflow: [`.github/workflows/platform-maintenance.yml`](../../.github/workflows/platform-maintenance.yml).

## Workflow

`Platform maintenance` (`.github/workflows/platform-maintenance.yml`):

- **Triggers:** `schedule` — monthly cron `0 2 28 * *` (02:00 UTC on day 28, which exists in every month), and `workflow_dispatch` with a `job` input: `all` (default), `openplz`, or `discovery`.
- **Jobs on a scheduled run:** `openplz` first, then `discovery` (catalogue ingest: health wait, GovData fetch, PVOG run). `discovery` waits for `openplz` but still runs when it failed or was skipped.
- **No worker drain here.** Draining the task queue is the job of the stage workflows ([`discovery-drain.yml`](../../.github/workflows/discovery-drain.yml), [`discovery-render.yml`](../../.github/workflows/discovery-render.yml), [`discovery-llm.yml`](../../.github/workflows/discovery-llm.yml), [`discovery-screenshot.yml`](../../.github/workflows/discovery-screenshot.yml)); see § Worker drains.
- **OpenPLZ job steps:** checkout → Python 3.12 → `pip install -e .` in `apps/api` → `alembic upgrade head` → verify `uq_jurisdiction_kind_code` on `jurisdiction` → `python scripts/import_openplz_locations.py --language de`.

A manual dispatch runs only the job named in `job` (`all` runs both, in order).

## Repository secrets (GitHub Actions)

Configure these under **Settings → Secrets and variables → Actions** for the repo.

| Secret | OpenPLZ job | Discovery job | Notes |
| --- | --- | --- | --- |
| `DATABASE_URL` | yes | **no** | Supabase pooler URL; migrations + OpenPLZ import only |
| `DISCOVERY_API_URL` | no | yes | Render **host root**, e.g. `https://redtape-api.onrender.com` — ingest client adds `/api/v1/discovery/machine/...` |
| `DISCOVERY_API_KEY` | no | yes | `rt_…` from `python -m scripts.issue_api_key --name discovery-scheduled-gha` (`apps/api`) |
| `FEDERAL_JURISDICTION_ID` | no | yes | Live `jurisdiction.id` for `kind=COUNTRY`, `code=DE` — resolve with SQL or `python -m scripts.print_federal_jurisdiction_id` in `apps/api` (see [discovery-online.md](discovery-online.md) § Repository secrets). Local seed-only DBs often use `11111111-1111-1111-1111-111111111101`; after **OpenPLZ** import Germany is keyed by `(kind, code)` with a deterministic UUID (commonly `44107a34-a8d3-53f9-8dc2-da5b133c12bd` — **confirm on your DB**, do not assume). |

Optional workflow environment variables (defaults in [`discovery_ingest/config.py`](../../apps/discovery-ingest/discovery_ingest/config.py)):

| Variable | Purpose |
| --- | --- |
| `GOVDATA_CKAN_BASE_URL` | GovData CKAN API base |
| `PVOG_API_BASE_URL` | PVOG Suchdienst API base |
| `FIM_PORTAL_BASE_URL` | FIM portal base for enrich |

The discovery job only fetches the GovData and PVOG catalogues into staging. The bounded worker drains
(`discovery_run` report, see [discovery-online.md](discovery-online.md) § Bounded drain) run in
`discovery-drain.yml` and `discovery-render.yml`. **No scheduled job emits**, neither catalogue claims nor document
candidates; emit to suggestions is manual.

Discovery ingest never uses `DATABASE_URL` in GHA (machine API boundary). Operator runbook:
[`discovery-online.md`](discovery-online.md). Laptop debugging:
[`discovery-layer.md`](discovery-layer.md).

## Worker drains

Four workflows drain the task queue, one per pipeline stage; a fifth, [`discovery-embed.yml`](../../.github/workflows/discovery-embed.yml), drains the embedding queue and a sixth, [`discovery-translate.yml`](../../.github/workflows/discovery-translate.yml), the translation queue (see below). Chapter 2 of `discovery-throughput` split what used to be
two bundled workflows (`discovery-drain.yml`'s HTTP kinds, `discovery-render.yml`'s `capture_screenshot` kind)
into their own files and retimed every stage so each hop's consumer runs after its producer on the same UTC day. All
ship with their schedule switched off.

| Workflow | Kinds | Schedule (UTC) | Gate variable | Job timeout |
| --- | --- | --- | --- | --- |
| [`discovery-drain.yml`](../../.github/workflows/discovery-drain.yml) | `fetch_url`, `enrich_metadata`, `harvest_payload` | daily 02:00 | `DISCOVERY_DRAIN_SCHEDULE=enabled` | 30 min |
| [`discovery-render.yml`](../../.github/workflows/discovery-render.yml) | `render_page` | daily 03:00 | `DISCOVERY_RENDER_SCHEDULE=enabled` | 20 min |
| [`discovery-llm.yml`](../../.github/workflows/discovery-llm.yml) | `llm_extract` | daily 04:30 | `DISCOVERY_LLM_SCHEDULE=enabled` | 20 min |
| [`discovery-screenshot.yml`](../../.github/workflows/discovery-screenshot.yml) | `capture_screenshot` | daily 05:00 | `DISCOVERY_SCREENSHOT_SCHEDULE=enabled` | 20 min |

`schedule:` triggers fire only from the default branch, so none of them runs on a schedule before the release reaches `main`.
Manual dispatch always works once the file is on `main`.

**Drain inputs.** `discovery-drain.yml`: `max_tasks` (50), `max_batches` (20), `time_budget_seconds` (empty: the variable
`DISCOVERY_DRAIN_BUDGET_SECONDS`, else 900), `kinds` (`fetch_url,enrich_metadata,harvest_payload`). `discovery-render.yml`:
`max_tasks` (5), `max_batches` (40), `time_budget_seconds` (900), `kinds` (`render_page`).
`discovery-llm.yml`: `llm_model` (default
`@cf/qwen/qwen3-30b-a3b-fp8`, the X16 choice, decided 2026-10-30), `max_tasks` (5), `max_batches` (20), `time_budget_seconds` (600),
`kinds` (`llm_extract`). `discovery-screenshot.yml`: `max_tasks` (5), `max_batches` (40),
`time_budget_seconds` (900), `kinds` (`capture_screenshot`). Browser and LLM drains use
small batches because a limit releases every task of the batch.

**The LLM drain workflow.** `discovery-llm.yml` runs `worker drain --kinds llm_extract`. A scheduled run takes the
model from the repository variable `DISCOVERY_LLM_MODEL` and runs only when `DISCOVERY_LLM_SCHEDULE` is `enabled`; with
no model it skips itself and says so in the job summary. It does not claim the browser kinds. Its four secrets are `DISCOVERY_API_URL`, `DISCOVERY_API_KEY`, `CLOUDFLARE_ACCOUNT_ID` and
`CLOUDFLARE_AI_API_TOKEN`; the Workers AI token is used only by this workflow and the probe, and is not a Render
variable. `discovery-render.yml` sets `LLM_ENQUEUE: "true"` (and `LLM_MODEL`) in its job `env` by default, so scheduled renders
queue `llm_extract` automatically (details in [discovery-online.md](discovery-online.md) § LLM kind).

**The embedding drain workflow.** `discovery-embed.yml` (search-first, chapter 6) runs `embed drain`: it claims the
embedding tasks that the API queues when a candidate's search text changes, embeds them on Workers AI
(`@cf/qwen/qwen3-embedding-0.6b`) and posts the vectors. It is not a `discovery_task` kind, so it has its own queue and
summary route. Schedule: **06:10 and 18:10 UTC**, only when `DISCOVERY_EMBED_SCHEDULE` is `enabled`; manual dispatch
always works. Dispatch inputs: `max_tasks` (20), `max_batches` (60), `time_budget_seconds` (600). The job skips itself,
without failing, at the queue precheck (`embed summary --require-pending` exits 3 when `GET /embeddings/summary` reports
`pending_ready = 0`), which saves the drain step. It shares the group `discovery-pipeline` and fails only when the
report's `succeeded` is false. Secrets: `DISCOVERY_API_URL`,
`DISCOVERY_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_API_TOKEN` (the Workers AI token is a GitHub secret and is
never printed; the same token serves `discovery-llm.yml`).

**The translation drain workflow.** `discovery-translate.yml` (search-first, chapter 15) runs `translate drain`: it claims
the translation tasks that the API queues for each candidate card (title and description) and target locale, translates
them with the engine in `TRANSLATION_ENGINE` (default `llm`: Cloudflare Workers AI; see [translation-engines.md](translation-engines.md)),
checks them, repairs failures once where the engine can repair (`llm` and `claude-code`) and posts the text, which the API stores in R2. It has its own queue and summary route
(`GET /translations/summary`). Schedule: **17:10 UTC once a day**, only when `DISCOVERY_TRANSLATE_SCHEDULE` is `enabled`:
after the 06:10 embed drain and the discovery drains of the same day, and an hour before the 18:10 embed drain, which
embeds the fresh translations. Manual dispatch always works. Dispatch inputs: `max_tasks` (10), `max_batches` (60),
`time_budget_seconds` (600). The job skips itself, without failing, at the queue precheck
(`translate summary --require-pending` exits 3 when `pending_ready` is 0 in every locale). It shares the group
`discovery-pipeline` and fails only when the report's `succeeded` is false. Secrets: `DISCOVERY_API_URL` and `DISCOVERY_API_KEY` always, and the Workers AI
pair `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN` only for `llm` (the token is never printed). The engine is one
repository variable (`TRANSLATION_ENGINE`, unset means `llm`). The Workers AI pair reaches the job when the engine is `llm`,
which is also the default. `TRANSLATION_GLOSSARY_MODE` (`strict` by default) says whether a glossary
miss on a card fails the card (`strict`) or is logged while the card is posted (`advisory`). Interface strings stay strict.

**The items workflow.** `discovery-items.yml` (D4b) runs the item steps once a day at **08:10 UTC**, after the weekly
crawl has stored the new services. It runs only when `DISCOVERY_ITEMS_SCHEDULE` is `enabled`. Manual dispatch always
works. Like the other workflows, its schedule fires only from `main`. Its jobs run in this order:

- `build` runs `items name`, `items link`, `items describe` and `items refresh`. A failed step does not stop the next
  step, and the job still fails. The link step always runs `items link`. The command skips, and the job summary says so,
  when the API approves no linker version. The linker steps are in [linking.md](linking.md).
- `translate` runs `translate drain` after `build`, unless `build` was skipped. It runs in the environment
  `discovery-translate` with the engine settings of `discovery-translate.yml`. The Workers AI pair reaches it when the
  engine is `llm`.
- `index` runs `items refresh` and then `items embed`. It runs after `build` and `translate`, unless `build` was skipped.

Dispatch inputs: `max_batches` (60) and `time_budget_seconds` (600). The translate drain takes both, as
`--max-batches` and `--time-budget-seconds`. The `items` commands take neither. Secrets: `DISCOVERY_API_URL`,
`DISCOVERY_API_KEY`, `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN`. The link step reads the four `LINK_*`
variables in the table below. An empty variable is unset before the command runs, so the code default applies.

**The snapshot translation job.** The `snapshot-drain` job of `discovery-translate.yml` runs `translate drain --unit
snapshot` after the card drain, in the same group. It translates the text of procedure pages with the engine in
`TRANSLATION_ENGINE`, and reads the secrets of that engine from the same environment. It skips when no page is ready. It
runs only when `SNAPSHOT_TRANSLATE_SCHEDULE` is `enabled`, which is off by default and applies to manual dispatch too.
Up to five pages a claim, 1,000 claims and 18,000 seconds a run. The backfill, the first manual drain and the rollback
are in [translation-engines.md](translation-engines.md).

**The probe (operator, manual, never in CI).** Run `translate probe` by hand, as [translation-engines.md](translation-engines.md#probe-operator-manual-never-in-ci) describes. It stores nothing. Record the report and the `recommended_glossary_mode` in the run ledger, then set `TRANSLATION_GLOSSARY_MODE` to match.

**Concurrency.** All seven drains and the items workflow share the group `discovery-pipeline` with
`cancel-in-progress: false`, so they never overlap. GitHub keeps one pending run per group, so a later queued run cancels the older pending one.

**Spend.** The stage workflows check no budget before or after a drain. A drain counts what it uses and reports it.
Provider quotas and billing alerts are the only spend stop. When a provider refuses a call, the drain releases its tasks
and stops with `llm_quota` or `browser_quota`; see [discovery-online.md](discovery-online.md#stop-reasons).

**Actions minutes.** This repository is public, so its standard runners are not metered (D17). No minute cap binds, and
this page keeps no monthly comparison with GitHub's usage report; [gha-budget.md](gha-budget.md) records the statement.
A drain on a laptop costs no Actions minutes.

Set these under **Settings → Secrets and variables → Actions → Variables**:

| Variable | Purpose |
| --- | --- |
| `DISCOVERY_DRAIN_BUDGET_SECONDS` | Wall-clock budget of one scheduled `discovery-drain.yml` run in seconds. Unset means 900. Raise it when other repositories on the account use fewer minutes. |
| `DISCOVERY_DRAIN_SCHEDULE` | Set to `enabled` to turn on the daily seed drain (`fetch_url`, `enrich_metadata`, `harvest_payload`). Any other value leaves only manual dispatch. Keep it unset until the checklist step S13. |
| `DISCOVERY_RENDER_SCHEDULE` | Set to `enabled` to turn on the daily `render_page` drain. Because `discovery-render.yml`'s job `env` sets `LLM_ENQUEUE: "true"` by default (chapter 2 of `discovery-throughput`), enabling this schedule also turns on the `llm_extract` fan-out, not rendering alone. It is removed in activation step 6 of [pipeline-activation.md](pipeline-activation.md), not before. |
| `DISCOVERY_LLM_SCHEDULE` | Set to `enabled` to turn on the daily `llm_extract` drain. Keep it unset until activation step 1 of [pipeline-activation.md](pipeline-activation.md) passes; delete it to pause (manual dispatch keeps working). |
| `DISCOVERY_EMBED_SCHEDULE` | Set to `enabled` to turn on the twice-daily `embed drain`. Set it only after the search-text backfill (chapter 4) has queued the tasks and the API has `EMBEDDING_MODEL` at its default or the same value as the workers. Any other value leaves only manual dispatch. |
| `DISCOVERY_TRANSLATE_SCHEDULE` | Set to `enabled` to turn on the daily `translate drain`. Set it only after `backfill_translations.py` has queued the card tasks, and the API has its R2 object-store variables (without them every `complete` answers `unavailable`). Narrowing `TRANSLATION_TARGET_LOCALES` on Render is the lever if the translation quota runs short. Any other value leaves only manual dispatch. |
| `TRANSLATION_ENGINE` | The registered engine the translate drain and `translate-ui` use; unset means `llm`. Set `claude-code` to run it by hand (see [translation-engines.md](translation-engines.md)). |
| `TRANSLATION_GLOSSARY_MODE` | `strict` (unset) or `advisory`: how a glossary miss on a card counts. Any other value fails the drain at settings load. Set it from the probe's `recommended_glossary_mode`. |
| `SNAPSHOT_TRANSLATE_SCHEDULE` | Set to `enabled` to turn on the snapshot translation job, after one inspected manual drain. Any other value leaves it off, including on manual dispatch. |
| `DISCOVERY_SCREENSHOT_SCHEDULE` | Set to `enabled` to turn on the daily `capture_screenshot` drain. Any other value leaves only manual dispatch. |
| `DISCOVERY_LLM_MODEL` | The Workers AI model id a scheduled run extracts with. Without a price row, unreported neurons count as 0. Unset means a scheduled run skips. |
| `DISCOVERY_ITEMS_SCHEDULE` | Set to `enabled` to turn on the daily items workflow (`discovery-items.yml`). Any other value leaves only manual dispatch. |
| `LINK_FINDER_MODEL` | The Workers AI model that proposes a link in `items link`. Unset means the code default, listed in the [discovery-ingest README](../../apps/discovery-ingest/README.md). |
| `LINK_CONFIRM_MODEL` | The Workers AI model that confirms a proposed link. Unset means the code default. |
| `LINK_EMBEDDING_MODEL` | The embedding model that retrieves the candidate items of an entry. Unset means the code default. |
| `LINK_CONCURRENCY` | The entries that `items link` decides at the same time. Unset means the code default. |

## Static content maintenance

Workflow: [`static-content-maintenance.yml`](../../.github/workflows/static-content-maintenance.yml). It has two jobs,
and each job has a job timeout of 120 minutes. The cutover steps that use these jobs are in
[static-content-runbook.md](static-content-runbook.md).

| Job | When it runs | What it does |
| --- | --- | --- |
| `backup` (default) | Only on demand. The weekly schedule is off until a paid plan with automatic backups (D-7). | Copies the blobs that cannot be fetched again to the second bucket. It writes only to the backup bucket. It needs the `STATIC_BACKUP_*` secrets. |
| `sweep` | Only on demand (`job=sweep`). | Plans the deletion of orphan blobs past the grace period. Deletes them only with `apply` on. |

Sweep inputs:

- `apply` defaults to off. Off means a dry run. The run prints the plan and deletes nothing.
- `grace_days` is required for a sweep. The minimum is 1 day.

Caps:

- The job timeout is 120 minutes for each job.
- The backup and the sweep hold no budget. Their R2 operations count against the R2 free-tier
  allowances. The allowances are in the runbook.
- The backup job reads the `STATIC_BACKUP_*` secrets. The second bucket is created by the owner (D-7).

## Probe and fixture workflows (manual only)

| Workflow | Needs | Purpose |
| --- | --- | --- |
| [`discovery-storage-probe.yml`](../../.github/workflows/discovery-storage-probe.yml) | the five `OBJECT_STORE_*` secrets | Proves the R2 bucket end to end (put, get, presigned GET, delete) and recommends the checksum variant |
| [`discovery-browser-probe.yml`](../../.github/workflows/discovery-browser-probe.yml) | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_BROWSER_API_TOKEN` | Calls each Cloudflare quick action once and records the response shape and browser time |
| [`discovery-llm-probe.yml`](../../.github/workflows/discovery-llm-probe.yml) | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_API_TOKEN` | Sends one cleaned fixture page to each listed Workers AI model and records envelope, usage and neurons (inputs `models`, `fixture`) |
| [`discovery-fim-probe.yml`](../../.github/workflows/discovery-fim-probe.yml) | none | Checks that live steckbrief keys return `leistungsschluessel` |
| [`discovery-fixture-capture.yml`](../../.github/workflows/discovery-fixture-capture.yml) | `DISCOVERY_API_URL`, `DISCOVERY_API_KEY` | Downloads stored snapshots of one host as a 7-day Actions artifact for extractor tests |

**Secrets.** Storage credentials reach GitHub only as the probe's five secrets; no drain workflow receives them, and
the API reads the same values from Render. The Cloudflare secrets are used only by the render workflow and the browser
probe. The Workers AI secret `CLOUDFLARE_AI_API_TOKEN` is used only by `discovery-llm.yml`, `discovery-embed.yml`, `discovery-translate.yml` and `discovery-llm-probe.yml`.
The Cloudflare tokens are not Render variables, and the API never reads them.

**`gh workflow run` answers 404 for a workflow file that is not on `main` yet.** Until the release, run the probes on a
laptop:

```bash
# Storage: the Render values exported (never committed); reads OBJECT_STORE_* from the environment
cd apps/api && set -a; source <env file>; set +a; .venv/bin/python -m scripts.object_store_probe
# Browser: only the two Cloudflare variables are needed
python -m discovery_ingest browser probe --url https://example.com --variant content
# FIM keys: public portal, no credentials
python -m discovery_ingest fim probe --keys 99154021000000,99070016261000
```

## Manually triggering a run

GitHub → **Actions** → **Platform maintenance** → **Run workflow**, or via the CLI:

```bash
# Run one job
gh workflow run platform-maintenance.yml -f job=openplz
gh workflow run platform-maintenance.yml -f job=discovery

# Run both, OpenPLZ first
gh workflow run platform-maintenance.yml -f job=all

# Drain the HTTP kinds, a short run
gh workflow run discovery-drain.yml -f max_batches=3 -f time_budget_seconds=600

# Render a few pages (spends Cloudflare browser time)
gh workflow run discovery-render.yml -f max_tasks=5 -f max_batches=2 -f time_budget_seconds=300

# Extract from stored snapshots (spends Workers AI neurons; the model is required)
gh workflow run discovery-llm.yml -f llm_model=<model id> -f max_batches=2

# Capture a few screenshots (spends Cloudflare browser time)
gh workflow run discovery-screenshot.yml -f max_tasks=5 -f max_batches=2 -f time_budget_seconds=300
```

## Related

- Manual steps that unlock live gates: [crawlers-operator-checklist.md](crawlers-operator-checklist.md) and [extraction-operator-checklist.md](extraction-operator-checklist.md)
- Spend and Actions usage: [gha-budget.md](gha-budget.md)
- Discovery online operations: [discovery-online.md](discovery-online.md)
- Import script details: [openplz-import.md](openplz-import.md)
- Import script: [`apps/api/scripts/import_openplz_locations.py`](../../apps/api/scripts/import_openplz_locations.py)
