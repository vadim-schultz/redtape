---
name: Chapter C7 - Embedding drain for translated pages and cards
overview: "The chief of staff drains the embeddings that the new translations queue, until none are pending."
id: C7
depends_on: [C5]
touches: []
execution: chief-of-staff
isProject: false
---

# C7 - Embedding drain for translated pages and cards

**Depends on:** C5 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

The embedding queue reads 0 pending, 0 claimed and 0 failed after the translation drain. Every new translation in all six locales (en, tr, ru, uk, pl and ro) has an embedding under the search model, `@cf/qwen/qwen3-embedding-0.6b`.

## Read first

Paths are relative to the repository root, `/mnt/projects/redtape`.

- `00-architecture.md` (this plan folder): the embedding queue and search model sections. If this chapter and the architecture disagree, the architecture wins.
- `01-rollout.md` (this plan folder): the C7 step.
- `.plans/queue-drain-2026-12/gaps-and-decisions.md`: the decisions. It wins over plan.md and this chapter where they differ. D9 sets the spend stop at $30 of Cloudflare billing.
- `.plans/queue-drain-2026-12/plan.md`: "Baseline" (embeddings row), "Operational parameters" (`discovery-embed.yml` row) and "Decisions" D7 and D9.
- `docs/operations/discovery-online.md`: "Run report" and "Stop reasons".
- `docs/operations/translation-engines.md`: the `llm` row of the engine table, and `QUERY_EMBED_RESERVE`. Both draw on the same neuron ledger.
- `.github/workflows/discovery-embed.yml`: the inputs, the neuron budget check and the queue check.
- `apps/discovery-ingest/README.md`: the `embed drain` section. It states that `EMBEDDING_MODEL` must equal the API setting.

## Coordination scope

**Add:**

- None.

**Edit:**

- `.plans/queue-drain-2026-12/run-ledger.md`, the `## C7 embedding drain runs` section only. This chapter edits only its own rows. C8 may also append rows.

**Do not edit:**

- Any repository code, workflow, runbook or variable. The code changes belong to C1 and C2. This chapter makes none.

## Work items

Each step names its red check, its green change and its refactor candidates. This chapter changes no code, so every refactor line reads "none".

### 1. Pre-flight: confirm the model and read the queue

1. Red: the queue is not drained. `pending_ready` or `claimed` is above 0. The step is also red when the two model strings in step 2 differ.
2. Confirm the model string in code.

```bash
# Run from the repository root.
grep -n 'qwen3-embedding' apps/api/app/config.py apps/discovery-ingest/discovery_ingest/llm_settings.py
```

Expected: two lines, both `@cf/qwen/qwen3-embedding-0.6b`. The workflow sets no `EMBEDDING_MODEL`, so the ingest default applies. If the strings differ, stop and report both. Do not change either one.

3. Read the summary. The command below sources the probe environment inside its own subshell, and every later read of the summary uses this same command. Do not run it with `set -x`. Print counts only, never a value.

```bash
(
  set -a
  . ~/.config/redtape/probe.env
  set +a
  curl -sS -m 20 -H "X-API-Key: ${DISCOVERY_API_KEY}" \
    "${DISCOVERY_API_URL}/api/v1/discovery/machine/embeddings/summary?model=@cf/qwen/qwen3-embedding-0.6b" \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps({k: d[k] for k in ("pending_ready","claimed","failed","stale_candidates","completed_24h")}))'
)
```

4. If `pending_ready` and `claimed` are both 0, no run is needed. Go to step 5 and write no row.
5. Otherwise, go to step 2.

Refactor: none. No repository code changes.

### 2. Dispatch one drain run and wait for it

Per P2, the chief of staff runs this drain in the session, as dispatch and wait steps. No background loop outlives the session. Before each dispatch, check the spend stop: if Cloudflare billing shows more than $30 spent in this suite, stop and report (D9).

1. Dispatch the run on `main`.

```bash
gh workflow run discovery-embed.yml --ref main -f max_tasks=20 -f max_batches=60 -f time_budget_seconds=600 -f neuron_budget=3000
```

2. Read the new run id. Its `createdAt` must be later than the dispatch time. If it is earlier, wait 10 seconds and run the command again.

```bash
gh run list --workflow discovery-embed.yml --event workflow_dispatch --limit 1 --json databaseId,createdAt --jq '.[0] | "\(.databaseId) \(.createdAt)"'
```

Shell state does not carry between calls. Put the run id in each later command where this chapter shows `<RUN_ID>`.

3. Wait for the run to finish. The watch can take about 15 minutes. If the shell call times out, run the same command again with the same run id.

```bash
gh run watch <RUN_ID> --exit-status
```

4. Read the conclusion, the timing and the drain report.

```bash
gh run view <RUN_ID> --json conclusion,startedAt,updatedAt,url
gh run view <RUN_ID> --log | grep -E '"(batches|claimed|completed|failed|skipped|remaining|stale|released|stop_reason|succeeded|neurons_used|llm_calls)"'
```

If the grep prints nothing, a step skipped the drain. Open the `url` and read the step summary. The summary reads "Discovery embed skipped: the neurons are used up" or "Discovery embed skipped: nothing to embed". Use the table in step 4.

5. Read the summary again with the command in step 1.3, which sources the probe environment itself. Keep the counts for the ledger.

Refactor: none. No repository code changes.

### 3. Record the run in run-ledger.md

1. Append one row for each run to the `## C7 embedding drain runs` section of `.plans/queue-drain-2026-12/run-ledger.md`. Write no row in any other section, including `## Runs`. The section already exists, with the columns `Run`, `Pending before`, `Pending after`, `Completed`, `Failed`, `Neurons` and `Notes`. Fill them as follows.
   - `Run`: the run id from step 2.2.
   - `Pending before`: `pending_ready` from the summary in step 1.3.
   - `Pending after`: `pending_ready` from the summary in step 2.5.
   - `Completed`, `Failed`, `Neurons`: `completed`, `failed` and `neurons_used` from the drain report in step 2.4.
   - `Notes`: `dispatched` (UTC, from `date -u`), `model` (from step 1.2), `claimed`, `stop_reason` and `conclusion` (from step 2.4), and `seconds` (`updatedAt` minus `startedAt`, from step 2.4), as `key value` pairs separated by `;`.

Red: the ledger has no row for the run. Green: append the row. Refactor: none.

### 4. Decide: repeat, stop or wait

Check the rows in order. Stop at the first row that applies.

| After a run | Action |
| --- | --- |
| Cloudflare billing shows more than $30 spent in this suite (D9) | Spend stop. Stop and report the billing figure. Do not dispatch again. |
| `conclusion` is `failure`, or `gh run watch` exits non-zero | Stop. Report the run id and the failed step. Do not dispatch again. |
| `failed` is above 0 for the search model | Stop. Report the model string. Do not change the model. |
| `stop_reason` is `queue_empty` and `pending_ready` is above 0 | Stop. The ingest model may differ from the API model. Report both strings. Do not change either one. |
| `stop_reason` is `llm_budget` or `llm_quota` | Budget stop. Stop, and wait for the next UTC day. Then go to step 1. |
| The step summary reads "the neurons are used up" | Budget stop. Same action as the row above. |
| `claimed` is above 0 | Wait 15 minutes for the leases to expire. Read the summary again. Apply this table again. |
| `stop_reason` is `time_budget` or `batch_limit`, and `pending_ready` is above 0 | Not a budget stop. Go to step 2. |
| `pending_ready` and `claimed` are both 0 | Done. Go to step 5. |

Negative path: a vector whose model differs from the search model is rejected at completion. The completion step checks each posted vector's `model` against the task's model. On a mismatch it fails the task as permanent, with the reason `model '<posted>' is not the task's model '<task>'`. So `failed` rises. Stop, report both model strings, and change no model.

Refactor: none. No repository code changes.

### 5. Close the chapter

1. Read the summary one last time, with the command in step 1.3. Expected: `pending_ready` 0, `claimed` 0, `failed` 0.
2. Run the ledger row count in the verification section.
3. Report the run ids, the model string, the total neurons used, each `stop_reason` and `stale_candidates`. The chief decides what to do with a `stale_candidates` count above 0.

Red: the ledger row count differs from the run count, or the summary is not 0, 0, 0. Green: fix the ledger, or run the loop again from step 2. Refactor: none. No repository code changes.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Queue drained (summary, search model) | Every new translation in all six locales (en, tr, ru, uk, pl, ro) has an embedding. `pending_ready` and `claimed` read 0 after the last run. | `failed` stays at 0 after every run. If it rises, step 4 stops the loop and reports the model string. |
| Model match at completion | Every posted vector carries the task's model, so `failed` stays at 0. | A vector with another model is rejected at completion. Step 4 stops the loop. No model is changed. |

## Review gate

The chief checks these before the chapter closes.

1. Each run's `conclusion` is `success`.
2. Each run ends in less than 3600 seconds. The workflow job times out at 20 minutes. A run at or above 3600 seconds is a finding for the chief.
3. The model in the `Notes` of every row is `@cf/qwen/qwen3-embedding-0.6b`, or the string that step 1.2 found.
4. Every row names a `stop_reason`.
5. No run is dispatched on a UTC day after a budget stop until that day has begun.
6. No secret value appears in the ledger, the report or any log excerpt.

## Out of scope

- The translations, the card and snapshot drains and their queues. Owned by C5.
- The screenshots. Owned by C6.
- The query-time embedder and its reserve. The workflow keeps the reserve. Do not change it.
- The embedding model. This chapter does not change `EMBEDDING_MODEL`, the API's `embedding_model` setting or any repository variable. A model change is the user's decision.
- The final verification and the final ledger. Owned by C8.

## Verification

```bash
# Run from the repository root.

# 1. Summary of the search model. Expect pending_ready 0, claimed 0, failed 0.
(
  set -a
  . ~/.config/redtape/probe.env
  set +a
  curl -sS -m 20 -H "X-API-Key: ${DISCOVERY_API_KEY}" \
    "${DISCOVERY_API_URL}/api/v1/discovery/machine/embeddings/summary?model=@cf/qwen/qwen3-embedding-0.6b" \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps({k: d[k] for k in ("pending_ready","claimed","failed","stale_candidates","completed_24h")}))'
)

# 2. One ledger row per run, counted in the C7 section only.
sed -n '/^## C7 embedding drain runs$/,/^## /p' .plans/queue-drain-2026-12/run-ledger.md | grep -c -E '^\| [0-9]+ '

# 3. Conclusion of each run dispatched in this chapter.
gh run list --workflow discovery-embed.yml --event workflow_dispatch --limit 10 --json databaseId,conclusion,createdAt
```

Expected: 1. `{"pending_ready": 0, "claimed": 0, "failed": 0, ...}`, which covers the translations in all six locales (en, tr, ru, uk, pl, ro). The `stale_candidates` and `completed_24h` values are recorded, not checked. 2. A count equal to the number of runs dispatched in this chapter, or 0 when no run was needed. 3. Each of those runs shows `"conclusion": "success"`.

## Refactor report

_no refactor needed: no repository code changes in this chapter_

## Git workflow

- No chapter branch. Do not create one.
- No repository code changes. Make no commit in this chapter.
- The chief decides when `run-ledger.md` is committed.
- Do not push. Do not open a pull request.
