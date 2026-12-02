---
name: Chapter C6 - Screenshot drain for new mentions
overview: "The chief of staff drains the screenshot tasks that the new categorisations queue, and the one transient screenshot failure after its cooldown."
id: C6
depends_on: [C4, R1]
touches: []
execution: chief-of-staff
isProject: false
---

# C6 - Screenshot drain for new mentions

**Depends on:** C4, R1 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

The `capture_screenshot` queue holds no pending or claimed tasks. Every snapshot row with a candidate mention has a screenshot, and the missing-screenshot endpoint returns no items. The screenshots come from new mentions: the categorisations from C4 include the 153 rows queued under D5, so those rows create screenshot tasks too.

## Read first

- `plan.md` (`/mnt/projects/redtape/.plans/queue-drain-2026-12/plan.md`): "Baseline" (the `capture_screenshot` and `Screenshots` rows), "Findings that shape the plan" item 6, "Decisions" D8 and D9, process rule P2, and the `discovery-screenshot.yml` row in "Operational parameters".
- `00-architecture.md`: read the whole file. If this chapter and the architecture disagree, the architecture wins.
- `01-rollout.md`: read the whole file. Operations chapters that come after the release run only after R1 is merged.
- `docs/operations/discovery-online.md`: sections "Browser kinds (Cloudflare Browser Run)" and "Snapshots, screenshots and the storage limits".
- `run-ledger.md` (`/mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md`): the C4, C5 and R1 status rows.

## Coordination scope

**Add:**

- None.

**Edit:**

- `/mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md`: one row per run in the `## C6 screenshot drain runs` table, and the C6 row in `## Chapter status` when the chapter ends. Append rows. Do not rewrite rows that another chapter wrote.

**Do not edit:**

- Code and workflow files under `apps/` and `.github/workflows/`. C1 and C2 own the code changes. This chapter changes no code.
- `plan.md`, `00-architecture.md`, `01-rollout.md` and `gaps-and-decisions.md`. The plan owns them.
- Other chapter files in `chapters/`. Each chapter owns its own file.

## Work items

Preconditions:

- C4 is done, as its status row in `run-ledger.md` shows.
- R1 is merged into `main`, and the live endpoint accepts `kinds` (R1 step 8). Step 3 needs this.

Ordering note, not a dependency: start after C5 reaches a steady state or stops, as the rollout's batch 3 order says. The C5 status row in `run-ledger.md` shows which.

This chapter changes no code, so the red, green and refactor loop does not apply. Each step ends with a check. Run every drain in this session, one at a time, as a dispatch and a wait (plan P2). Do not start a background loop.

1. **Read the open count and the browser budget.** Record `pending_ready`, `pending_delayed` and `claimed`. `open` is their sum. Never print `DISCOVERY_API_KEY`.

```bash
source ~/.config/redtape/probe.env && curl -sS -H "X-API-Key: $DISCOVERY_API_KEY" \
  "$DISCOVERY_API_URL/api/v1/discovery/machine/tasks/summary?kinds=capture_screenshot" \
  | jq '{pending_ready, pending_delayed, claimed, open: (.pending_ready + .pending_delayed + .claimed)}'

source ~/.config/redtape/probe.env && curl -sS -H "X-API-Key: $DISCOVERY_API_KEY" \
  "$DISCOVERY_API_URL/api/v1/discovery/machine/budgets" \
  | jq '.items[] | select(.resource == "browser_seconds")'
```

Record the `cap`, `used`, `remaining` and `exhausted` values. The baseline ledger cap is 3,600 seconds a day, and the `discovery-screenshot.yml` input default is 570 seconds per run. If the cap is not 3,600 at the start of this chapter, stop for a check before step 4, because the stop rules in step 5 depend on it.

Check: the summary returns the three counts, and the budget returns one `browser_seconds` row.

2. **Count the missing screenshots.**

```bash
source ~/.config/redtape/probe.env && curl -sS -H "X-API-Key: $DISCOVERY_API_KEY" \
  "$DISCOVERY_API_URL/api/v1/discovery/machine/artifacts/missing-screenshot?limit=100" \
  | jq '.items | length'
```

Record the count. The endpoint checks capture tasks, not mentions: it lists each rendered page that has no screenshot and no capture task. Expect 0 at the end of this chapter.

Check: the count is recorded.

3. **Requeue the one transient failure.** Run this step only when both of these are true:
   - R1 is merged, and the live endpoint accepts `kinds` (R1 step 8).
   - The transient failure is at least 24 hours old. The baseline read at 2026-12-02 about 08:50 UTC showed the failure younger than 24 hours. Its cooldown therefore ends no later than 2026-12-03 08:50 UTC. The endpoint also returns only failures that are at least 24 hours old.

```bash
source ~/.config/redtape/probe.env && curl -sS -X POST "$DISCOVERY_API_URL/api/v1/discovery/machine/tasks/requeue-transient" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $DISCOVERY_API_KEY" \
  -d '{"limit": 5, "kinds": ["capture_screenshot"]}'
```

Expect `{"requeued": 0}` or `{"requeued": 1}`. Record the value. Send this call once in this chapter.

Negative path: never send a body without `kinds`. Without `kinds`, the endpoint requeues transient failures of every kind, including `llm_extract`. This chapter does not send such a body.

Check: the ledger shows the request body and the response.

4. **Drain until the open count is 0.** Repeat these sub-steps for each run.

   a. Record the dispatch time, then dispatch the run.

```bash
DISPATCHED_AT=$(date -u +%FT%TZ)
gh workflow run discovery-screenshot.yml \
  -f kinds=capture_screenshot \
  -f max_tasks=5 \
  -f max_batches=40 \
  -f time_budget_seconds=900 \
  -f browser_budget_seconds=570
```

   b. Find the new run. Check that its `createdAt` is at or after `DISPATCHED_AT` and that its status is `queued` or `in_progress`. If the newest run is older, wait 15 seconds and list again.

```bash
gh run list --workflow discovery-screenshot.yml --event workflow_dispatch --limit 1 \
  --json databaseId,createdAt,status
RUN_ID=$(gh run list --workflow discovery-screenshot.yml --event workflow_dispatch --limit 1 \
  --json databaseId --jq '.[0].databaseId')
```

   c. Wait for the run to finish. `--exit-status` makes the command exit non-zero when the run fails.

```bash
gh run watch "$RUN_ID" --exit-status
```

   d. Read the report. The worker prints one JSON report in the job log.

```bash
gh run view "$RUN_ID" --log \
  | grep -E '"(stop_reason|claimed|completed|failed|browser_seconds_used|remaining)"'
```

   e. Repeat step 1 to read the open count and the browser budget.

   f. Record the run (step 5). Apply the stop rules. If none applies and the open count is above 0, go to sub-step a.

Runs in the `discovery-pipeline` concurrency group wait for each other. The job timeout is 20 minutes, and `time_budget_seconds` is 900, so each run ends well below one hour.

Check: each run has a ledger entry, and the loop ends at open 0 or at a stop rule.

5. **Record each run and apply the stop rules.** Add one row per run to the `## C6 screenshot drain runs` table in `run-ledger.md`. The row holds the run ID, the open count before and after the run, `completed`, `failed` and `browser_seconds_used`. The Notes column holds the dispatch time in UTC, `stop_reason`, `claimed`, and the browser seconds left for the day.

Stop the loop and report when any of these holds:

- `stop_reason` is `browser_quota`, `storage_unavailable` or `db_limit`. The next run would stop the same way.
- The run conclusion is `failure`.
- The day's browser seconds are exhausted. Check that `exhausted` is `true` or that `remaining` is below 30. Then wait for the next UTC day, read the budget again, and record the reset in `run-ledger.md`.
- Cloudflare billing shows more than $30 spent in this suite (D9 in `gaps-and-decisions.md`).
- `stop_reason` is `queue_empty` and the open count is still above 0. Only delayed tasks remain. Record `pending_delayed` and report. Do not start empty runs.

A run that ends on `browser_budget` with 30 or more seconds left for the day, on `time_budget` or on `batch_limit` is not a stop. Start the next run.

Check: every run has an entry, and each entry shows its browser seconds.

6. **Leave the earlier failures alone.** Do not requeue, delete or re-pend the failed screenshot tasks. The summary endpoint counts failures only for the last 24 hours (`failed_24h`), so the 130 failed screenshots come from a read-only database aggregate for `capture_screenshot` with status `failed`. Expect 130 before step 3. After step 3, expect 129 if the transient failure completed, or 130 if it failed again. Record any new failures from this chapter's runs separately, and report them.

Check: the failed count is recorded.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Open count | `pending_ready`, `pending_delayed` and `claimed` are all 0 for `capture_screenshot` | A non-zero open count is never recorded as done. The loop continues, or it stops on a stop rule. |
| Missing screenshots | `items` is empty for `limit=100` | Any item is a rendered page with no capture task. Record it and report it. |
| Requeue body | The body is `{"limit": 5, "kinds": ["capture_screenshot"]}`, and the response has `requeued` of 0 or 1 | A body without `kinds` is never sent. |

## Review gate

A reviewer checks each item below.

- Each run has a ledger entry with the run ID, `stop_reason`, the counts, `browser_seconds_used` and the open count after the run.
- Each run ended in under one hour. The job timeout is 20 minutes.
- The ledger shows the browser seconds of each run, and the day's total against the cap.
- No requeue call ran without `kinds`. The requeue call ran at most once, with the body `{"limit": 5, "kinds": ["capture_screenshot"]}`.
- The final open count is 0, and the missing-screenshot count is 0. If either is not, the ledger names the stop rule that applied.
- The C6 status row says `done`, or `stopped` with the reason.
- The failed count is 130, or 129 if the transient failure completed. No other failed task was requeued.

## Out of scope

- The 34 render failures ("execution context destroyed"). D6 keeps them failed.
- The translations. C5 owns them.
- The categorisation that queues these tasks. C4 owns it.
- The 130 earlier failed screenshots. Their causes are robots disallows or permanent errors, so no chapter retries them.
- The mention-level check across all snapshot rows. C8 runs it with read-only database aggregates.

## Verification

```bash
# Run from the repository root. Each command sources ~/.config/redtape/probe.env first. Never print the values.
source ~/.config/redtape/probe.env && curl -sS -H "X-API-Key: $DISCOVERY_API_KEY" \
  "$DISCOVERY_API_URL/api/v1/discovery/machine/tasks/summary?kinds=capture_screenshot" \
  | jq '{pending_ready, pending_delayed, claimed, open: (.pending_ready + .pending_delayed + .claimed)}'

source ~/.config/redtape/probe.env && curl -sS -H "X-API-Key: $DISCOVERY_API_KEY" \
  "$DISCOVERY_API_URL/api/v1/discovery/machine/artifacts/missing-screenshot?limit=100" \
  | jq '.items | length'
```

Expected: the first command prints `"open": 0`. The second command prints `0`.

## Refactor report

_no refactor needed: no repository code changes in this chapter._

## Git workflow

- No chapter branch. Stay on the loop branch `feat/queue-drain-2026-12`. This chapter does not switch branches.
- No repository code changes. The only file this chapter edits is `run-ledger.md`.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- No local gate runs for this chapter, because it changes no code.
