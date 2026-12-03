---
name: Chapter C5 - Translation drain through the llm tail
overview: "The chief of staff drains the pending card and page translations for all six locales (en, tr, ru, uk, pl and ro) through the Workers AI tail, once the gate, the release and the model variable are in place."
id: C5
depends_on: [C3, R1]
touches: []
execution: chief-of-staff
isProject: false
---

# C5 - Translation drain through the llm tail

**Depends on:** C3, R1 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

Card translations and snapshot translations for all six locales (en, tr, ru, uk, pl and ro) are 0 pending. Every candidate page is translated (D4). The drain runs on the llm tail with the Mistral Small 3.1 model (D1, D2).

## Read first

- gaps-and-decisions.md in the plan folder: authoritative for every D-ID in this chapter. Where plan.md or this chapter disagrees with it, it wins.
- 00-architecture.md: invariants I3, I4, I5 and I9, and the note on the Render setting `TRANSLATION_TAIL_LOCALES`. If this chapter and the architecture disagree, the architecture wins, except for the snapshot job, where D12 option (i) applies. I4 sets a `time_budget_seconds` of 720 or less for the 20-minute card job. See Gate T1 for the timing check.
- 01-rollout.md: the C5 row, batch 3, and the gate for operations chapters.
- plan.md: "Operational parameters", "Findings" 3 to 5, and Decisions D1, D2, D3, D4, D7, D9 and D12. The decision IDs in this chapter are the package IDs in gaps-and-decisions.md: D1 is the translation model variable, D7 is the Render variable, D9 is the spend stop, and D12 is the snapshot budget.
- docs/operations/translation-engines.md: "Tail routing to Workers AI", and the GitHub and Render variable tables. The GitHub table also lists `TRANSLATION_TAIL_LOCALES`. Set it on Render only. The workflow does not read it. The API does (`apps/api/app/config.py`).
- `.github/workflows/discovery-translate.yml` on `main`: the `workflow_dispatch` inputs, the `drain` job and the `snapshot-drain` job.

## Coordination scope

**Add:**

- None.

**Edit:**

- `/mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md`, in the plan folder, not the loop worktree. Nothing else in the repository.
- Outside the repository: the chief sets the GitHub repository variable `TRANSLATION_LLM_MODEL` (precondition d). The user has already set the Render variable `TRANSLATION_TAIL_LOCALES` on `redtape-api` (D7, precondition c). This chapter does not set it. Both are recorded in `run-ledger.md`.

**Do not edit:**

- `.github/workflows/discovery-translate.yml`, `apps/api` and every other repository file. C1 and C2 own the code changes, and R1 releases them to `main` before any drain.
- `render.yaml`. Render variables are never set there.

## Work items

This chapter changes no code. Each step names its check, then its action. Run the steps in order. A failed check stops the chapter and goes to the user.

### Before any dispatch

**Status probe (named probe).** Every drain count in this chapter comes from this probe. Work item 5 reads the Azure ledger with the same probe environment. Each command sources the probe environment inside that one command only. It prints locale codes and counts, never a value from the environment. Do not add `-v` to `curl`, or `env`, because either can print the key.

```bash
(set -a; . ~/.config/redtape/probe.env; set +a; curl -sS -m 30 -H "X-API-Key: $DISCOVERY_API_KEY" "$DISCOVERY_API_URL/api/v1/discovery/machine/translations/summary" | jq -r '.locales[] | [.locale, .pending_ready, .claimed, .completed_24h, .failed_24h] | @tsv')
(set -a; . ~/.config/redtape/probe.env; set +a; curl -sS -m 30 -H "X-API-Key: $DISCOVERY_API_KEY" "$DISCOVERY_API_URL/api/v1/discovery/machine/snapshots/summary" | jq -r '.locales[] | [.locale, .pending_ready, .claimed, .failed, .translated] | @tsv')
```

The first line gives card counts. The second gives snapshot counts. Each row is one target locale.

**Precondition a: C3 passed for all six locales (D2, D3).** Check that `run-ledger.md` shows C3 passed, with a gate result for each of en, tr, ru, uk, pl and ro, and that the user approved the model (D2) and the tail locales (D3). If either is missing, stop. If a locale failed the gate, stop and report that locale to the user. Do not change the Render setting. Only locales that passed the gate may be in the tail.

**Precondition b: R1 is on `main`.** Run this command.

```bash
git -C /mnt/projects/redtape fetch origin main && git -C /mnt/projects/redtape show origin/main:.github/workflows/discovery-translate.yml | grep -c TRANSLATION_LLM_MODEL
```

Expected: a count of at least 2. Fewer than 2 means R1 is not on `main`. Stop.

**Precondition c: the Render variable (D7).** The user has already set `TRANSLATION_TAIL_LOCALES` to `en tr ru uk pl ro` on the Render service `redtape-api`, and has set `TRANSLATION_TAIL_PRIORITY_MIN` to 0 (D3, amended 2026-12-03). The chapter does not ask the user to set it. The chief cannot read the Render value from this session. Record the user's statement in the ledger with its date. Each tail locale must also be a target locale: `TRANSLATION_TARGET_LOCALES` on Render must list all six. If Render is deploying when the chief starts, wait for the deploy to finish before the confirmation run. The confirmation run (work item 1) is the check that the tail takes effect.

**Precondition d: the model variable (D1, D2).** Run this only after precondition b passes, because the workflow reads the variable only from `main`. Set the repository variable `TRANSLATION_LLM_MODEL` to the model that the `## C3 gate results` section of `run-ledger.md` records as passing for all six locales. That model is expected to be `@cf/mistralai/mistral-small-3.1-24b-instruct`. Use only the id that C3 recorded. If the section records a different id, use that id in the command below instead.

```bash
gh variable set TRANSLATION_LLM_MODEL --repo vadim-schultz/redtape --body '@cf/mistralai/mistral-small-3.1-24b-instruct'
gh variable list --repo vadim-schultz/redtape
```

Expected: the list shows `TRANSLATION_LLM_MODEL` with the model id, and `TRANSLATION_ENGINE` set to `llm`. Record the change and its time in the ledger.

**Precondition e: the scheduled run (D1).** The scheduled drain runs at 17:10 UTC every day when `DISCOVERY_TRANSLATE_SCHEDULE` is `enabled`. A run reads `TRANSLATION_LLM_MODEL` when it starts. If that variable is not set, it reads `DISCOVERY_LLM_MODEL`, which is the categorisation model. The variable must be set before the first dispatch of this package. On the day precondition d runs, check the scheduled runs before 17:10 UTC, so the variable is in place before the scheduled start:

```bash
gh run list --repo vadim-schultz/redtape --workflow discovery-translate.yml --event schedule --limit 3 --json databaseId,createdAt,status,conclusion
```

If precondition d ran after 17:10 UTC, the scheduled run of that day started with `DISCOVERY_LLM_MODEL`. Run the same command after 17:10 UTC to get its run id, record it in the ledger, and report it to the user before the first dispatch. Record precondition e as met in the ledger. No dispatch happens before that record.

**Gate T1: timing gate.** Read the timing limits of the workflow on `main`.

```bash
gh api 'repos/vadim-schultz/redtape/contents/.github/workflows/discovery-translate.yml?ref=main' --jq .content | base64 -d | grep -n 'timeout-minutes\|TIME_BUDGET_SECONDS\|MAX_BATCHES\|NEURON_BUDGET\|SNAPSHOT_TRANSLATE_SCHEDULE'
```

The file sets these limits today.

- The `drain` job (cards) has `timeout-minutes: 20`. GitHub stops the job at 20 minutes. The old `time_budget_seconds` of 2700 never finished in that job. That value is history, not a current dispatch. A card budget of 720 seconds leaves about eight minutes of that 20 for checkout, install and the Render health wait. `time_budget_seconds` stays at 720 for every card dispatch. The confirmation run uses 300.
- The `snapshot-drain` job (pages) runs after `drain`, because it needs `drain`. It runs only when the repository variable `SNAPSHOT_TRANSLATE_SCHEDULE` is `enabled`. It has `timeout-minutes: 330`, and it sets `TIME_BUDGET_SECONDS` to `"18000"` and `MAX_BATCHES` to `"1000"`. It ignores the dispatch's time budget and batch limit. It runs until its queue is empty, its neuron budget is spent, or five hours pass.
- Neurons. Both jobs read `NEURON_BUDGET` from the dispatch's `neuron_budget` input, which defaults to 2500. The snapshot job's 52,000 default applies only when that input is empty, as in a scheduled run. A dispatch never leaves it empty. So on a dispatch the snapshot job uses the dispatch's `neuron_budget`: 2000 for the confirmation run and 20000 for the full loop.

So one dispatch can run for hours. The two jobs together can pass one hour, even with a card budget of 720. Under D12 option (i) the one-hour rule does not apply to the snapshot job. The warning still holds: a run over one hour is closed as stale by the next run's start. The chief therefore waits for each run to end before the next dispatch (work item 2.3).

**D12 record (decided).** Before the first dispatch, record in the `## C5 translation drain runs` section of `run-ledger.md`: "D12 option (i): the snapshot job keeps its configured budget of 18,000 seconds, 1,000 batches and a 330-minute job cap. The one-hour rule does not apply to the snapshot job. The snapshot job is dispatched with the card job. On a dispatch its neuron budget is the dispatch's `neuron_budget` value (Gate T1)."

Then check the snapshot variable:

```bash
gh variable list --repo vadim-schultz/redtape
```

Expected: `SNAPSHOT_TRANSLATE_SCHEDULE` shows `enabled`. The snapshot job runs only when it is. If it does not, stop and report to the user. This chapter does not set it.

**1. Confirmation run.** This run checks that the tail routes work. Its card budget is 300 seconds. The snapshot job runs after the card drain, with the dispatch's neuron budget of 2000 and its fixed time budget (Gate T1). So the whole run can take longer than the card drain.

- **1.1** Dispatch the run.

  ```bash
  gh workflow run discovery-translate.yml --repo vadim-schultz/redtape --ref main -f max_tasks=10 -f max_batches=5 -f time_budget_seconds=300 -f neuron_budget=2000
  ```

- **1.2** Find the run id. Check that `event` is `workflow_dispatch` and that `createdAt` is later than the dispatch. A scheduled run can be the newest one. If the id is old, wait 10 seconds and list again. Record the id in the `## C5 translation drain runs` section of the ledger.

  ```bash
  gh run list --repo vadim-schultz/redtape --workflow discovery-translate.yml --limit 1 --json databaseId,createdAt,status,event
  ```

- **1.3** Wait for the run to end.

  ```bash
  gh run watch <run-id> --repo vadim-schultz/redtape --exit-status
  ```

- **1.4** Read the run conclusion and the drain report. The report is the JSON that `translate drain` prints. It holds `claimed`, `completed`, `failed`, `stop_reason` and `neurons_used`. The card job and the snapshot job each print one.

  ```bash
  gh run view <run-id> --repo vadim-schultz/redtape --json conclusion --jq .conclusion
  gh run view <run-id> --repo vadim-schultz/redtape --log | grep -E '"(claimed|completed|failed|stop_reason|neurons_used)"'
  ```

- **1.5** Run the status probe.

- **1.6** Pass when all of these hold.
  - `claimed` is above 0. The probe shows `completed_24h` or `failed_24h` above 0 for at least one of the six locales.
  - `failed` is 10 percent of `claimed` or less.
  - `completed` is 90 percent of `claimed` or more. This is the valid share.

- **1.7** If `claimed` is 0, stop. Ask the user to check `TRANSLATION_TAIL_LOCALES` on Render, which the user set under D7. Do not start the full loop.

**2. Full loop.** Start only when the confirmation run passed.

- **2.1** Run the status probe. These counts are the "before" values for the ledger. The plan baseline for the tr and uk snapshot pages was 301 and 299. Record their before values with the others.
- **2.2** Dispatch. Use `time_budget_seconds=720`, the card budget (Gate T1).

  ```bash
  gh workflow run discovery-translate.yml --repo vadim-schultz/redtape --ref main -f max_tasks=10 -f max_batches=200 -f time_budget_seconds=720 -f neuron_budget=20000
  ```

- **2.3** Find the run id and wait for the run, as in 1.2 and 1.3. Do not dispatch while a run is still in progress. A run over one hour is closed as stale by the next run's start.
- **2.4** Read the conclusion and the report, as in 1.4.
- **2.5** Run the status probe. These counts are the "after" values.
- **2.6** Record the run, as in work item 3.
- **2.7** Check the stop rules in work item 4. If none applies, and cards or snapshots for any of the six locales still show `pending_ready` above 0, go back to 2.2.
- **2.8** Done when cards and snapshots both show `pending_ready` 0 and `claimed` 0 for all six locales.

The card count can reach 0 before the snapshot count does. Keep dispatching until both reach 0.

**3. Record each run.** Record each run in the `## C5 translation drain runs` section of `run-ledger.md`. Write one row per dispatch, including the confirmation run.

| Column | Value |
| --- | --- |
| Run id | The GitHub run id |
| Dispatch | `confirmation` or `full loop`, with the four input values |
| Started (UTC) and duration | From `createdAt` and `updatedAt` |
| Cards pending, before and after | `pending_ready` for all six locales |
| Snapshots pending, before and after | `pending_ready` for all six locales |
| Claimed and failed | From the drain report. Card and snapshot jobs separately |
| Valid share | `completed` divided by `claimed` |
| Neurons used | `neurons_used` from each report |
| Stop reason | `stop_reason` from each report |
| Conclusion | The run conclusion |
| Cloudflare spend, cumulative | Read from the Cloudflare billing page after the run |

If the session cannot read the billing page, ask the user for the figure before the next dispatch.

**4. Stop rules.** Stop the loop and report to the user when any of these holds.

- The run conclusion is `failure`.
- The valid share of a run is below 0.90.
- Cumulative Cloudflare spend is above $30. This is decision D9, the spend stop.
- A locale has failures above 10 percent of its claims. For cards, the share is `failed_24h` divided by the sum of `completed_24h` and `failed_24h`, from the status probe. For snapshots, the share is the snapshot job's `failed` divided by its `claimed`, from the report. Stop. Name the locale and its share, and ask the user to decide. Do not requeue or retry those rows in a loop. The dispatch inputs have no locale switch. Only the user can remove a locale from `TRANSLATION_TAIL_LOCALES` on Render.
- Claims are 0 during the full loop while cards for any of the six locales are still pending. Stop, and ask the user to check the tail variable.

A run that ends on a limit is not a failure. Values such as `time_budget`, `batch_limit`, `llm_budget` and `queue_empty` are normal ends. Record the value and continue.

**5. Azure ledger check (D4).** This chapter runs the llm tail only, and it does not change `TRANSLATION_ENGINE`. Run this after 2.8, or when a stop rule ends the loop. Read the `azure_translator_chars` ledger before any Azure use:

```bash
(set -a; . ~/.config/redtape/probe.env; set +a; curl -sS -m 30 -H "X-API-Key: $DISCOVERY_API_KEY" "$DISCOVERY_API_URL/api/v1/discovery/machine/budgets" | jq -r '.items[] | select(.resource == "azure_translator_chars") | [.cap, .used, .remaining] | @tsv')
```

Record the cap, used and remaining in the ledger. Do not use Azure while the ledger is short. On 2026-12-02 the 2026-12 allowance had 1,225 characters left (U1), below the workflow's default minimum of 20,000. A short or unreadable ledger means no Azure use, and the pending pages stay with the llm tail.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Card translations for en, tr, ru, uk, pl, ro | Status probe: `pending_ready` 0 and `claimed` 0 for each of the six locales | Confirmation run claims 0: stop, ask the user to check `TRANSLATION_TAIL_LOCALES` on Render, no full loop |
| Snapshot translations for en, tr, ru, uk, pl, ro | Status probe: snapshot `pending_ready` 0 for each of the six locales | A locale above 10 percent failures: loop stopped, user decides, no retry loop |
| Azure use (D4) | Ledger read shows the allowance is short: no Azure use, and the llm tail drains the pages | Ledger short or unreadable: no Azure use, and the reading goes to the user |

## Review gate

A reviewer checks these before the chapter is marked passed.

- Preconditions a to e are recorded as met. Each record names its source: the ledger line for C3, the `git show` count for R1, the user's statement for Render (D7), the `gh variable list` output for the model and the snapshot variable, and the `gh run list` output for the scheduled run.
- D12 option (i) is recorded in the ledger before the first dispatch.
- Each run is recorded in the ledger, with its run id, counts, claims, failures, neuron usage, stop reason and spend.
- Each card drain ends below 20 minutes. Each snapshot job ends within its 330-minute cap. A run over one hour is recorded against D12 option (i).
- The ledger holds the user's statement that `TRANSLATION_TAIL_LOCALES` is `en tr ru uk pl ro` on `redtape-api` (D7), and the confirmation run shows that the tail takes effect.
- Cumulative Cloudflare spend is at or below $30 (D9). Above $30, the chapter stopped and reported.
- The Azure ledger reading is recorded (work item 5), and no Azure use happened while the ledger was short.

## Out of scope

- Embeddings (C7).
- Screenshots (C6).
- Categorisation (C4).
- Azure translation while the `azure_translator_chars` ledger is short (D4). Work item 5 only reads the ledger.
- Any repository change, including any workflow timing change. That belongs to a separate change, owned by the user or a new chapter.

## Verification

```bash
# 1. Run the status probe from "Before any dispatch".
# 2. Count the ledger rows for this chapter. Each run id starts a row.
awk '/^## C5/{f=1; next} /^## /{f=0} f' /mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md | grep -c '^| [0-9]\{8,\} '
```

Expected: for all six locales, `pending_ready` is 0 and `claimed` is 0 for cards and for snapshots. The count from the second command equals the number of `gh workflow run` dispatches made in this chapter.

## Refactor report

_no refactor needed: no repository code changes in this chapter._

## Git workflow

- No chapter branch. Do not run `git checkout -b`. This chapter changes no repository code.
- Work in the loop worktree (`/mnt/projects/redtape-queue-drain`, branch `feat/queue-drain-2026-12`). Edit the ledger at `/mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md`, not at a worktree path. Do not commit it unless the user asks.
- No commits, and no local gate. The ledger shows the local gate as `not applicable (no code)`.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- Nothing is merged for this chapter.
