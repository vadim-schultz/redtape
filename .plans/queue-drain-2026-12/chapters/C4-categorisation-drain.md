---
name: Chapter C4 - Categorisation drain under the llama model
overview: "The chief of staff drains the 552 llm_extract tasks queued under the llama key until none are ready or claimed."
id: C4
depends_on: [C0]
touches: []
execution: chief-of-staff
isProject: false
---

# C4 - Categorisation drain under the llama model

**Depends on:** C0 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

Every `llm_extract` task under the llama key `llm:9b658cbd` ends `completed` or permanently `failed`. That covers the 552 tasks already queued under the key and the 153 snapshot rows that never had an `llm_extract` task, which step 6 queues under the same key (D5). Each failure has a recorded reason in run-ledger.md.

## Read first

- `/mnt/projects/redtape/.plans/queue-drain-2026-12/gaps-and-decisions.md`: authoritative. Where this chapter or plan.md disagrees with it, it wins. D5 and D9 apply here.
- `apps/discovery-ingest/discovery_ingest/worker/llm_enqueue.py` (`llm_extract_request`, `llm_input_key`) and `apps/discovery-ingest/discovery_ingest/latest_snapshots.py`: the request and the newest-snapshot selection that the 552 tasks used.
- `00-architecture.md`: the sections on the bounded drain and on the `llm_extract` kind. If this chapter and the architecture disagree, the architecture wins.
- `01-rollout.md`: the sections on the categorisation batch and its order.
- `plan.md` in the plan folder: "Baseline" (the `llm_extract` row), "Findings" item 7, "Operational parameters", and "Decisions" D5 and D9.
- `/mnt/projects/redtape/docs/operations/discovery-online.md`: § Bounded drain (flags, stop reasons, run report, retry and backoff) and § LLM kind (neuron budget, `llm_quota`, result notes, triage).

## Coordination scope

**Add:**

- None.

**Edit:**

- `/mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md`, its `## Runs` and `## Failures` sections. Both sections exist.

**Do not edit:**

- Any repository file. This includes `.github/workflows/discovery-llm.yml`, the repository variable `DISCOVERY_LLM_MODEL`, and every file owned by C0, C5 or C6.

## Work items

This chapter changes no code, so the TDD loop does not apply. Each step names its check. The checks are in the table below. Run every wait in this session. Do not leave a background loop running (P2).

1. **Wait for the baseline run and prepare the ledger.**
   1. Run `gh run view 46843206570 --json status,conclusion,startedAt,updatedAt`.
   2. If `status` is `queued` or `in_progress`, run `gh run watch 46843206570 --exit-status`. Do not dispatch until it finishes.
   3. Read the report of run 46843206570 that C0 recorded.
   4. Update the baseline row for run 46843206570 in the `## Runs` section of run-ledger.md. The row exists already. Set its stop_reason from that report, and put its counts in Notes.

   Check: run 46843206570 is `completed`, and its baseline row has a stop reason.

2. **Read the open count.** Use the open-count probe. Source the probe environment inside this one command only. Never print, echo or write a value from it.

```bash
(
  set -a; . ~/.config/redtape/probe.env; set +a
  curl -sS -m 10 -H "X-API-Key: ${DISCOVERY_API_KEY}" \
    "${DISCOVERY_API_URL}/api/v1/discovery/machine/tasks/summary?kinds=llm_extract"
) | python3 -c 'import json,sys; d=json.load(sys.stdin); r, c, w, s = d["pending_ready"], d["claimed"], d["pending_delayed"], d["claimed_stale"]; print(f"ready={r} claimed={c} delayed={w} stale={s} open={r + c + w}")'
```

   Check: the command prints the three counts, `claimed_stale` and the open count. It prints no key.

   Before the first dispatch, if `claimed_stale` is above 0, stop and report. Do not dispatch. The stale claims come from the cancelled run 46843206570.

3. **Dispatch one bounded drain and wait.** Repeat while the open count is above 0.

   The daily neuron cap is 300,000. Source: the neurons row of `GET /api/v1/discovery/machine/budgets`, read 2026-12-02. Translation and embeddings draw on the same cap.
   1. Check that no `discovery-llm.yml` run is queued or running:

```bash
gh run list --workflow discovery-llm.yml --limit 5 --json databaseId,status,startedAt
```

   If one is, wait for it with `gh run watch <id> --exit-status`, then go on.

   2. Dispatch the drain:

```bash
gh workflow run discovery-llm.yml \
  -f llm_model='@cf/meta/llama-3.3-70b-instruct-fp8-fast' \
  -f kinds=llm_extract \
  -f max_tasks=5 \
  -f max_batches=120 \
  -f time_budget_seconds=720 \
  -f neuron_budget=120000 \
  -f concurrency=8
```

   Why `time_budget_seconds` is 720 (plan.md, Operational parameters): the job in `discovery-llm.yml` has `timeout-minutes: 20`. GitHub cancels the job at 20 minutes, before the drain prints its report. The time budget is checked after each batch. A 720-second budget ends the run a little later and still inside the 20-minute limit. A longer budget needs a workflow change first, which is out of scope here.

   3. Get the run id. Take the newest `workflow_dispatch` run, and confirm its `startedAt` is after the dispatch:

```bash
gh run list --workflow discovery-llm.yml --event workflow_dispatch --limit 1 --json databaseId,status,startedAt
```

   4. Wait for the run:

```bash
gh run watch <RUN_ID> --exit-status
```

   A failed run exits non-zero. Go to step 4 anyway, so the failure is recorded.

   Check: the run id is new (not the baseline run or a run already in the ledger), and the run reaches a conclusion.

4. **Read the drain report and record the run.**
   1. Run `gh run view <RUN_ID> --log`. Find the JSON that the step `Drain llm_extract tasks` prints. Read `stop_reason`, `claimed`, `completed`, `failed`, `neurons_used`, `llm_calls` and `remaining` from it. The job summary repeats the same JSON. Use only the step's copy.
   2. If the step shows as skipped, the budget check found fewer than 300 neurons left. Record the stop reason as `skipped (neurons used up)`. Step 5 treats it as `llm_budget`.
   3. Read the open count (step 2).
   4. Read the recent `llm_extract` failures of this run on the flow page (`/admin/discovery/flow`). Count them by note. Add one row per distinct note to the `## Failures` section of run-ledger.md, with the count in the note text.
   5. Add one row to the `## Runs` section of run-ledger.md. Its columns are Run, Chapter, Workflow, Conclusion, stop_reason and Notes. Put the start time, the counts, the open count after the run and the cumulative spend in Notes.
   6. Cumulative spend comes from the Cloudflare billing page for this suite (D9). Do not compute it from neurons. If billing cannot be read, stop and report, because D9 cannot be checked.

   Check: the run row has a stop reason and a spend value, and every failure note has its own row.

5. **Apply the stop rules after each run.** Check them in this order. The first rule that matches decides.
   1. The conclusion is `failure` or `cancelled`. Stop and report. Do not dispatch.
   2. The stop reason is `error`. Stop and report. Do not dispatch.
   3. A failure note reads `Model has been deprecated` under the llama key. Stop and report. Do not retry. Do not change the model.
   4. The stop reason is `llm_quota` or `llm_budget`, or the drain step was skipped. Record the time. Stop and report. The loop resumes at step 2 after 00:00 UTC on the next day.
   5. The cumulative spend is above $30 (D9). Stop and report. Do not dispatch.
   6. `pending_ready` and `claimed` are both 0, and `pending_delayed` is above 0. Stop and report. Delayed retries wait up to three hours (runbook § Retry and backoff). A dispatch now would end at once with `queue_empty`.
   7. The run completed no task and failed no task, and the open count is above 0. Stop and report. The loop makes no progress.
   8. Otherwise, if the open count is above 0, go to step 3. If it is 0 and `## Runs` has no `enqueue-153` row, go to step 6. If it is 0 and it has one, go to step 7.

6. **Queue the 153 snapshot rows under the llama key (D5).** Run this once, when the 552 rows reach open 0 (step 5, rule 8). If `## Runs` already has an `enqueue-153` row, do not queue again: go to step 2. The set is the catalogue rows with an `html_snapshot` and no `llm_extract` task of any status. The request is the one the 552 used: the newest snapshot of each row, through `llm_extract_request` with the llama model.
   1. Run the command below. The first part selects the set with a read-only aggregate (U4) from the apps/api venv. The second part enqueues from the apps/discovery-ingest venv, and it refuses to run unless exactly 153 rows are selected and 153 newest snapshots match. The probe environment is sourced inside this command only. The command prints counts, never a row ID, a connection string or a value.

```bash
(
  set -e -a
  . ~/.config/redtape/probe.env
  set +a
  wanted=$(/mnt/projects/redtape/apps/api/.venv/bin/python -I - <<'PY'
import os
import sys

from sqlalchemy import create_engine, text

SQL = """
SELECT DISTINCT a.catalogue_service_id::text
FROM discovery_artifact a
WHERE a.kind = 'html_snapshot'
  AND NOT EXISTS (
    SELECT 1 FROM discovery_task t
    WHERE t.catalogue_service_id = a.catalogue_service_id AND t.kind = 'llm_extract'
  )
"""

engine = create_engine(os.environ["DATABASE_URL"])
with engine.connect() as conn:
    conn.exec_driver_sql("SET TRANSACTION READ ONLY")
    ids = [row[0] for row in conn.execute(text(SQL))]
print(f"rows_without_llm_extract={len(ids)}", file=sys.stderr)
print("\n".join(ids))
PY
  )
  WANTED="$wanted" /mnt/projects/redtape/apps/discovery-ingest/.venv/bin/python -I - <<'PY'
import os
import sys

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.config import load_ingest_settings
from discovery_ingest.latest_snapshots import latest_snapshots
from discovery_ingest.operations.requeue import Counts, enqueue_counted
from discovery_ingest.worker.llm_enqueue import llm_extract_request, llm_input_key

MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
EXPECTED = 153

wanted = set(os.environ["WANTED"].split())
client = DiscoveryIngestClient.from_settings(load_ingest_settings())
try:
    rows = [a for a in latest_snapshots(client, None, 100_000) if str(a.catalogue_service_id) in wanted]
    if len(wanted) != EXPECTED or len(rows) != EXPECTED:
        sys.exit(f"refused: {len(wanted)} rows selected, {len(rows)} newest snapshots, expected {EXPECTED}")
    counts = Counts(pages=len(rows))
    for artifact in rows:
        enqueue_counted(client, llm_extract_request(artifact, MODEL), counts)
    print(
        f"key={llm_input_key(MODEL)} pages={counts.pages} queued={counts.queued} "
        f"already_queued={counts.already_queued} failed={counts.failed}"
    )
finally:
    client.close()
PY
)
```

   2. Record one row in `## Runs`: Run `enqueue-153`, Chapter `C4`, Workflow `none (API enqueue, key llm:9b658cbd)`, Conclusion `completed`, stop_reason `not applicable`. In Notes, put the start time, `rows_without_llm_extract`, `pages`, `queued`, `already_queued` and `failed`. If `failed` is above 0, add one Failures row with its count, then stop and report. Do not dispatch.
   3. Read the open count (step 2). It is above 0, so go to step 3.

   Check: the command prints `rows_without_llm_extract=153` and `pages=153`, `queued` is 153 and `failed` is 0, and the ledger has one `enqueue-153` row. If the command stops with an error, nothing was queued: stop and report.

7. **Finish.** Read the open count once more (step 2). Report to the user: the number of runs, the total neurons and LLM calls, the enqueue counts for the 153 rows, the final cumulative spend, and the final open count.

Rules that do not change for this chapter:

- Never change `DISCOVERY_LLM_MODEL`.
- Never dispatch with a different `llm_model`. Both rules keep the llama key consistent.
- Never queue the 153 rows under another key, and never queue them twice.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Open count reaches 0 | The last summary read shows `pending_ready` 0, `claimed` 0 and `pending_delayed` 0 for `kinds=llm_extract`. | Only delayed retries remain (stop rule 6). The chapter stops and does not dispatch into an empty queue. |
| 153 rows queued under the llama key (step 6) | The command prints `rows_without_llm_extract=153` and `pages=153`, `queued` is 153 and `failed` is 0, and the ledger gains one `enqueue-153` row. | The guard refuses (a selected count other than 153, or a snapshot mismatch). It exits before the enqueue loop, so nothing is queued. Stop and report. |
| Failure reasons are permanent and recorded | Every failed llama-key task has a note in the Failures table. | No task ends with a reason other than the recorded permanent ones (an invalid-answer failure after one retry, runbook § Triage by task kind). A `Model has been deprecated` note under the llama key stops the loop, and no retry follows. |

## Review gate

- run-ledger.md has one Runs row for the baseline run, one row for each dispatched run, and one `enqueue-153` row for the step 6 enqueue.
- Each run ended in under one hour. Check with `gh run view <RUN_ID> --json startedAt,updatedAt` for each run.
- Each run's stop reason is recorded in its Runs row.
- The last open count is 0, or the chapter stopped and reported a reason from step 5.

## Out of scope

- The screenshots queued by these extractions: C6.
- The translations: C5.
- Raising the 20-minute job timeout in `discovery-llm.yml`. Not needed: a `time_budget_seconds` of 720 fits inside it. A change to the cap would be a workflow change that no chapter owns.

## Verification

Run from the repository root.

1. Open count for `llm_extract`. The probe environment is sourced inside this command only. It prints counts, never a key.

```bash
(
  set -a; . ~/.config/redtape/probe.env; set +a
  curl -sS -m 10 -H "X-API-Key: ${DISCOVERY_API_KEY}" \
    "${DISCOVERY_API_URL}/api/v1/discovery/machine/tasks/summary?kinds=llm_extract"
) | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["pending_ready"], d["claimed"], d["pending_delayed"])'
```

2. Run rows in the `## Runs` section: the baseline row plus one row per dispatched run.

```bash
sed -n '/^## Runs/,/^## Failures/p' .plans/queue-drain-2026-12/run-ledger.md | grep -cE '^\| [0-9]{8,} \|'
```

3. The enqueue row, after step 6.

```bash
grep -c '^| enqueue-153 |' .plans/queue-drain-2026-12/run-ledger.md
```

Expected: command 1 prints `0 0 0`. Command 2 prints 1 plus the number of dispatched runs; the `enqueue-153` row is not counted there, because its Run cell is not a run id. Command 3 prints 1.

## Refactor report

_no refactor needed: no repository code changes in this chapter._

## Git workflow

- No chapter branch. Do not run `git checkout -b`.
- No repository code changes. The local gate does not apply to this chapter, and no commit is required.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- No chapter branch is merged.
