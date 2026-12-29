---
name: Chapter L2 - Load all states
overview: "Load the federal and all 16 state service descriptions into production, drain the task queues and record size, rows and spend."
id: L2
depends_on: [R2]
touches: []
execution: chief-of-staff
isProject: false
---

# L2 - Load all states

**Depends on:** R2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Production holds the federal and the 16 state service descriptions, complete for each scope, with their required
entries in `service_requirement`. The run ledger records the sizes, row counts, queue counts and provider spend. The
public site still serves `DOCUMENTS_SOURCE=resolved`.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants (I5, I6), Decided and Data model. If this chapter and the
  architecture disagree, the architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-2, N-6, N-12, N-15, O-2, O-4 and O-5.
- [L1-providers-baseline.md](L1-providers-baseline.md): Command helpers, and the recorded baseline and alert amounts.
- [C2-all-states.md](C2-all-states.md): work items 7 to 11 (state crawl, report line, workflow).
- The D1 chapter, and on `main` the files `.github/workflows/discovery-catalogue.yml`, `discovery-drain.yml`,
  `discovery-render.yml` and `discovery-embed.yml`. N1, C2, D1 and D4b change them. Where an input or a report line
  differs from this chapter, stop, amend the chapter and show the user the change.

## Coordination scope

**Add:**

- None in the repository. Run files go to `~/redtape-probes/regional-coverage/L2/`.

**Edit:**

- None. The chief of staff records the result in the run ledger.

**Do not edit:**

- Every chapter file, every chapter branch, `.plans/static-content-offload/` and `~/.config/redtape/probe.env`.

## Work items

The chief of staff runs every step from the repository root, on a clean checkout of `main` at the deployed commit.
No implementer runs this chapter. Run a step that exceeds the command timeout in the background.

### Command helpers

Define `pick` and `ro_sql` as [L1](L1-providers-baseline.md) states. Add these functions to each command block that
uses them. Do not use `set -x`.

```bash
snapshot() {
  date -u +%FT%TZ
  ro_sql "SELECT pg_database_size(current_database())"
  ro_sql "SELECT kind, status, count(*) FROM discovery_task GROUP BY 1, 2 ORDER BY 1, 2"
}

# Start one workflow run, wait for it and print its drain report. Arguments: workflow file, then gh -f inputs.
drain_once() {
  local workflow="$1" run code; shift
  gh workflow run "$workflow" --ref main "$@" || return 1
  sleep 15
  run="$(gh run list --workflow "$workflow" --event workflow_dispatch --limit 1 --json databaseId --jq '.[0].databaseId')"
  gh run watch "$run" --exit-status >/dev/null; code=$?
  echo "run=$run"; gh run view "$run" --log | grep '"succeeded"'
  return "$code"
}
```

All discovery workflows share one concurrency group. GitHub keeps one pending run for a group, and a newer run cancels
it. Start one run at a time and wait until it ends.

### Watch and stop rules

The code has no spend cap and no size cap (I6). The chief of staff is the stop. Run `snapshot` after the crawl and
after every five drain runs, and read each drain report. Ask the owner for the Cloudflare and Supabase dashboard
figures at the start, after the crawl, after each drain kind and at the end. During a long drain, ask at least once a
day.

Stop all work when one of these is true. The two limits are defaults that the owner confirms in step 3.

| Signal | Stop condition |
| --- | --- |
| Database size | Above 4,000,000,000 bytes (half of the 8 GB that Pro includes) |
| Provider spend | A billing alert from L1 fires, or the month's figure passes the amount agreed in step 3 |
| Supabase compute or disk | The dashboard shows an exhausted disk IO budget, low free disk or a read-only database |
| Drain report | `stop_reason` is `error`, `llm_quota`, `browser_quota`, `rate_limited` or `storage_unavailable` |
| Failed tasks | More than 20 in each 100 claimed tasks of one run fail |
| Progress | Two runs in a row do not lower the pending count, or the count rises for no known reason |
| Service | `/health` does not answer, or two runs of one workflow fail |

To stop: cancel the active run with `gh run cancel <RUN ID>`, keep the schedules paused, run
`gh workflow disable discovery-catalogue.yml`, record `snapshot` and report. Start again only with the owner's answer.

### 1. Preconditions (read-only)

1. Confirm that the run ledger shows R2 and L1 `done`. Record the R2 merge commit.
2. Confirm that `grep -nE '^\| (S12|S14|R2|S15) ' .plans/static-content-offload/run-ledger.md` shows S12 passed and
   S14, the offload release R2 and S15 done (O-4). On 2026-12-28 the S12 backfill failed at the excerpts step, because
   a key was longer than `excerpt_bundle_storage_key` allows. L2 does not fix it.
3. Confirm that `systemctl --user is-active redtape-s12-backfill` does not print `active`.
4. The owner confirms on Render that the R2 merge commit or a later commit is deployed, and that `DOCUMENTS_SOURCE`
   is not `registry`.
5. Confirm that `ro_sql "SELECT version_num FROM alembic_version"` equals the output of
   `(cd apps/api && .venv/bin/alembic heads)`.
6. Check the code on `main`:

   ```bash
   git show origin/main:.github/workflows/discovery-catalogue.yml |
     grep -nE 'CATALOGUE_STATES|STATE_JURISDICTION_IDS|land all|timeout-minutes|MAX_PAGES'
   git show origin/main:apps/api/app/features/discovery/services/fanout.py | grep -n 'PVOG_HARVESTER_VERSION ='
   ```

   The workflow must read `CATALOGUE_STATES` and `STATE_JURISDICTION_IDS`. The harvester version must be higher than
   `1`. An upsert queues a new harvest task only under a new version key. With version `1`, the existing federal rows
   get no required entries.

**Stop** when a check fails. **Recovery:** none needed, because nothing changed.

### 2. Baseline (read-only)

Record each output in the run folder.

```bash
# pick, ro_sql, snapshot
snapshot
ro_sql "SELECT relname, pg_total_relation_size(relid) FROM pg_catalog.pg_statio_user_tables ORDER BY 2 DESC LIMIT 12"
ro_sql "SELECT CASE WHEN external_id ~ '^pvog:[0-9]{2}:lb:' THEN split_part(external_id, ':', 2) ELSE source::text END,
  count(*) FROM catalogue_service GROUP BY 1 ORDER BY 1"
ro_sql "SELECT count(*) FROM discovery_document_candidate"
ro_sql "SELECT count(*) FROM service_requirement"
ro_sql "SELECT status, count(*) FROM embedding_task GROUP BY 1"
ro_sql "SELECT status, count(*) FROM translation_task GROUP BY 1"
ro_sql "SELECT status, count(*) FROM snapshot_translation_task GROUP BY 1"
gh variable list
gh workflow list --all
```

The owner reads the Cloudflare figures (R2 storage and operations, Browser Run, Workers AI) and the Supabase figures
(disk, compute, egress) from the dashboards. The owner also confirms that the Supabase dashboard shows a backup from
the last 24 hours.

**Stop** without a backup.

### 3. Owner go-ahead (O-5)

Make no production write and no variable change before a clear yes. Name each write:

- Pause the schedule variables of step 4.
- Import missing state rows, with their district, municipality and locality rows (only if step 5 finds a gap).
- Set the repository variables `STATE_JURISDICTION_IDS` and `CATALOGUE_STATES=all`, and enable the weekly catalogue
  workflow. It then crawls all 17 scopes each Sunday.
- Crawl: update federal rows, insert state rows, write R2 objects and queue tasks.
- Drain `fetch_url`, `harvest_payload`, `render_page` and embeddings. The drains request government portal pages,
  write fetch logs, snapshots and required entries, and spend browser time. The federal backlog of step 2 runs too.
- Requeue transient fetch failures.
- Queue, and do not run, `llm_extract`, translation and resolution tasks.

Then ask:

1. May the chief of staff use `DATABASE_URL`, `DISCOVERY_API_URL` and `DISCOVERY_API_KEY` from the probe environment
   in this chapter? The S12 permission covered S12 only.
2. What are the two stop limits: database bytes and monthly spend?
3. May the chief of staff drain `enrich_metadata`? State rows get no such task (C2). Federal rows do, and the task
   calls `fimportal.de`, which the architecture puts out of scope. The default is **no**.

Record the answers and the date. **Stop** without a go-ahead.

### 4. Pause the schedules

```bash
for name in PIPELINE_ORCHESTRATOR DISCOVERY_DRAIN_SCHEDULE DISCOVERY_RENDER_SCHEDULE DISCOVERY_LLM_SCHEDULE \
  DISCOVERY_SCREENSHOT_SCHEDULE DISCOVERY_EMBED_SCHEDULE DISCOVERY_TRANSLATE_SCHEDULE SNAPSHOT_TRANSLATE_SCHEDULE; do
  gh variable set "$name" --body paused
done
gh run list --limit 20 --json workflowName,status
```

`PIPELINE_ORCHESTRATOR` must be paused. Its pipeline has its own `llm` stage and drains `enrich_metadata`, so
`DISCOVERY_LLM_SCHEDULE=paused` alone does not stop them (O-2). `DISCOVERY_RESOLVE_SCHEDULE` stays unset.
`DISCOVERY_ITEMS_SCHEDULE` stays unset, and this chapter does not start the item workflow. Check each workflow that
D1 to D4b added for a schedule variable, and pause it.

Wait until no discovery run is queued or in progress. **Recovery:** step 10 restores the values of step 2.

### 5. State rows

```bash
# pick, ro_sql
ro_sql "SELECT r.code, r.id, r.name_i18n->>'de' FROM jurisdiction r JOIN jurisdiction c ON c.id = r.geographic_parent_id
  WHERE r.kind = 'REGION' AND c.kind = 'COUNTRY' AND c.code = 'DE' ORDER BY r.code"
```

Expected: 16 rows, codes `01` to `16`. If codes are missing, run a dry run, then the import, for those codes only:

```bash
# pick
url="$(pick DATABASE_URL)"; cd apps/api
DATABASE_URL="${url:?}" .venv/bin/python -m scripts.import_openplz_locations --states <CODES> --dry-run
DATABASE_URL="${url:?}" .venv/bin/python -m scripts.import_openplz_locations --states <CODES>
```

Run the query again. **Stop** when the import fails or a code is still missing. **Recovery:** the import uses stable
ids and `(kind, code)`, so a second run is safe.

### 6. Crawl all scopes

The workflow crawls the federal level with no `--land`, and the 16 states with `--land all`. It reads the state ids
from the repository variable `STATE_JURISDICTION_IDS`, a JSON map from state code to id. Delete
`CATALOGUE_PVOG_MAX_PAGES` if `gh variable list` shows it, because a page bound truncates the crawl (N-15).

```bash
# pick
ids="$(cd apps/api && DATABASE_URL="$(pick DATABASE_URL)" .venv/bin/python -m scripts.print_jurisdiction_id all)" &&
  gh variable set STATE_JURISDICTION_IDS --body "$ids" &&
  gh variable set CATALOGUE_STATES --body all &&
  gh workflow enable discovery-catalogue.yml &&
  gh workflow run discovery-catalogue.yml --ref main
sleep 15
run="$(gh run list --workflow discovery-catalogue.yml --event workflow_dispatch --limit 1 --json databaseId --jq '.[0].databaseId')"
gh run watch "$run" --exit-status
gh run view "$run" --log | grep 'pvog run:'
```

Expected: the run succeeds, and 17 lines `pvog run: scope=<DE or state abbreviation> status=ok ... truncated=false`
appear. Record `pages_fetched`, `rows_posted` and `rows_skipped` for each scope. A failed state shows
`status=failed`. It does not stop the other states, and the run then exits 1. Count the rows:

```bash
# pick, ro_sql, snapshot
ro_sql "SELECT CASE WHEN external_id ~ '^pvog:[0-9]{2}:lb:' THEN split_part(external_id, ':', 2) ELSE source::text END,
  count(*) FROM catalogue_service GROUP BY 1 ORDER BY 1"
ro_sql "SELECT count(*) FROM catalogue_service c JOIN jurisdiction j ON j.id = c.jurisdiction_id
  WHERE c.external_id ~ '^pvog:[0-9]{2}:lb:' AND (j.kind <> 'REGION' OR j.code <> split_part(c.external_id, ':', 2))"
snapshot
```

Expected: 16 state codes with rows, a federal count that did not fall, and `0` in the second query (I5). The sample of
2026-12-28 had these state rows: `09` (BY) 1,175, `05` (NW) 1,078, `11` (BE) 768 and `14` (SN) 1,121.

**Stop** when a scope is truncated or missing, has no rows, or one of the four sampled states differs by more than 20
percent with no known reason. **Recovery:** the crawl upserts by source and external id, so a second run is safe.
Start the workflow once more after a `status=failed` line or a job timeout. After a second failure, stop and report
which scopes are loaded.

### 7. Drain harvest, fetch and render

Drain in this order. Repeat each command until `snapshot` shows no `pending` and no `claimed` task of that kind, or
only delayed retries. Check the Watch and stop rules after each run.

1. Harvest, which needs no external site:

   ```bash
   drain_once discovery-drain.yml -f kinds=harvest_payload -f max_tasks=50 -f max_batches=200 -f time_budget_seconds=1500
   ```

2. Fetch, which keeps the request spacing and `robots.txt` of the worker:

   ```bash
   drain_once discovery-drain.yml -f kinds=fetch_url -f max_tasks=50 -f max_batches=200 -f time_budget_seconds=1500
   ```

3. Render. Read the inputs on `main` first, because N1 removes the budget inputs.

   ```bash
   drain_once discovery-render.yml -f kinds=render_page -f max_batches=200
   ```

4. Enrich, only with a yes to question 3 of step 3: command 1 with `kinds=enrich_metadata`.

Do not add `enrich_metadata`, `llm_extract` or `capture_screenshot` to any other command. A render can queue
`llm_extract` and page translation tasks. They stay queued.

After the fetch drain, requeue transient failures. The route takes tasks that failed 24 hours ago or earlier, at most
200 for each call. Then drain fetch once more.

```bash
# pick
printf 'X-API-Key: %s\n' "$(pick DISCOVERY_API_KEY)" | curl -fsS -m 90 -H @- -H 'Content-Type: application/json' \
  -X POST "$(pick DISCOVERY_API_URL)/api/v1/discovery/machine/tasks/requeue-transient" \
  -d '{"limit": 200, "kinds": ["fetch_url"]}'
```

**Stop** as the Watch and stop rules state. **Recovery:** a released or delayed task returns to the queue, so a second
drain is safe. No command removes the data that a drain wrote. Keep it and report.

### 8. Check the required entries

After the harvest drain, run:

```bash
# pick, ro_sql
ro_sql "SELECT CASE WHEN c.external_id ~ '^pvog:[0-9]{2}:lb:' THEN split_part(c.external_id, ':', 2) ELSE 'DE' END,
  count(DISTINCT c.id), count(DISTINCT r.catalogue_service_id), count(r.id)
  FROM catalogue_service c LEFT JOIN service_requirement r ON r.catalogue_service_id = c.id
  WHERE c.external_id LIKE 'pvog:%' GROUP BY 1 ORDER BY 1"
ro_sql "SELECT input_key, status, count(*) FROM discovery_task WHERE kind = 'harvest_payload' GROUP BY 1, 2 ORDER BY 1, 2"
ro_sql "SELECT count(*) FROM discovery_document_candidate"
```

Expected: each of the 17 levels has entries. No harvest task of the new version key is pending or failed. The
candidate count did not rise from required entries. D1 states whether a form entry still creates a candidate. Every
other increase is a failure.

**Stop** when a level has no entries, a harvest task failed, or old code created candidates. **Recovery:** a fix needs
a code chapter and a higher harvester version. The next crawl then queues the rows again.

### 9. Embeddings

D1 creates no candidate from a required entry, so the harvest adds little or nothing to the embedding queue. Item
names, links and pages do not exist yet. Read the queue, and drain only when tasks are pending:

```bash
# pick, ro_sql
ro_sql "SELECT status, count(*) FROM embedding_task GROUP BY 1"
drain_once discovery-embed.yml -f max_tasks=20 -f max_batches=200 -f time_budget_seconds=900
```

Embedding completion can queue resolution tasks. Count them and do not drain them:
`ro_sql "SELECT status, count(*) FROM resolution_task GROUP BY 1"`.

**Stop** when more tasks are pending than the candidate changes of step 8 explain. **Recovery:** a second drain is
safe.

### 10. Restore and record

1. Run the step 2 commands again and read the dashboards. Compare with the baseline.
2. Call `/health` and record the answer.
3. Restore the variables to the values of step 2, with these exceptions:
   - `DISCOVERY_LLM_SCHEDULE` stays `paused` (O-2).
   - `PIPELINE_ORCHESTRATOR` stays `paused` while `llm_extract` or `enrich_metadata` tasks are open.
   - `DISCOVERY_DRAIN_SCHEDULE` stays `paused` while `enrich_metadata` tasks are open and question 3 was no. Its
     default kinds include them.
   - Restore the two translation variables only after the owner has seen the pending counts and agrees to the spend.
4. Keep `CATALOGUE_STATES=all` and `STATE_JURISDICTION_IDS`. Keep the catalogue workflow enabled unless the owner says no.
5. Record in the run ledger: the go-ahead and limits, the run ids, the report line of each scope, database and table
   sizes before and after, rows per level, entries per level, queue counts, R2 storage, provider spend before and
   after, each variable that stays paused and each stop.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Preconditions | R2 deployed, offload S12, S14, R2 and S15 done, harvester version above 1 | One fails: stop. Nothing is written. |
| Go-ahead | The ledger holds the answers and the date | No clear yes: no write and no variable change. |
| State rows | 16 region rows | A code is still missing after the import: no crawl. |
| Crawl | 17 scopes with `status=ok` and `truncated=false` | A failed, truncated or empty scope: no drain starts. |
| State identity | No state row has another jurisdiction (I5) | A count above 0: stop and report. |
| Drains | No open harvest, fetch or render task, apart from delayed retries | A stop signal: cancel the run and keep the schedules paused. |
| Entries | Each of the 17 levels has entries | A level without entries: stop. L3 does not start. |
| Spend | Size and spend stay below the two limits | A limit or alert is reached: stop all work. |

## Review gate

- The ledger holds the go-ahead before the first write time.
- The ledger holds the report line of each of the 17 scopes and the figures before and after.
- No `llm_extract` task was claimed after step 4, and no `enrich_metadata` task without a yes.
- Each schedule variable has its step 2 value, or the ledger states why not.
- The ledger and the run files hold no secret value and no database URL.

## Out of scope

- The fix and run of the offload backfill and its contract release. `static-content-offload` owns them.
- Item names, linking, the second list, pages, `DOCUMENTS_SOURCE=registry` and `DISCOVERY_ITEMS_SCHEDULE`. L3 owns
  them.
- LLM extraction (O-2), resolution and the removal of old candidates. X1 owns the removal.
- Municipal services. E1 and L4 own them.
- Deleting loaded data. No machine route deletes rows. A removal needs a new plan and the owner's go-ahead.

## Verification

```bash
# Run from the repository root. Read-only. Define pick, ro_sql and snapshot first.
snapshot
ro_sql "SELECT count(DISTINCT split_part(external_id, ':', 2)) FROM catalogue_service WHERE external_id ~ '^pvog:[0-9]{2}:lb:'"
ro_sql "SELECT count(*) FROM service_requirement"
gh variable list
grep -n '| L2 ' .plans/regional-coverage/run-ledger.md
```

Expected: a size below the agreed limit, `16` state codes, an entry count above 0, `CATALOGUE_STATES` as `all`,
`DISCOVERY_LLM_SCHEDULE` as `paused`, and an L2 row that records the result.

## Refactor report

_no refactor needed: this chapter changes no code._

## Git workflow

- Create no chapter branch. The chief of staff works from a clean checkout of `main`.
- Commit no code. Record the result in the run ledger only.
- Do not push, and do not open a pull request.
