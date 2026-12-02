# Queue drain to full coverage - architecture

This work package drains the discovery queues until every discovery page has its snapshot, screenshot, categorisation, translation and embedding. It uses the existing queues and workflows, and adds two small code changes to the API and the translate workflow.

## Purpose

The outputs feed concept and entity resolution, which is the next stage. That stage is out of scope here.

Out of scope:

- Concept and entity resolution, and the knowledge graph.
- Changes to Azure or Cloudflare account settings, billing, or the budget ledger caps. Those are operator decisions.
- Any change to `DISCOVERY_LLM_MODEL`. Changing it re-keys future extractions.
- Registering a GitHub self-hosted runner.
- Changes to lock files. The lock files point at a corporate mirror and stay as they are.

The plan is in `plan.md` beside this file. It holds the baseline, the findings and the proposed decisions. Chapter files use its facts and do not restate them.

## Invariants

| ID | Invariant | Check that enforces it |
| --- | --- | --- |
| I1 | Every `llm_extract` task that this package queues uses the llama key `llm:9b658cbd`. | C4 dispatches only with `llm_model=@cf/meta/llama-3.3-70b-instruct-fp8-fast`. C8 counts extractions by key prefix. |
| I2 | `DISCOVERY_LLM_MODEL` is not changed during this package. | C0 records the value. C8 compares it with the recorded value. |
| I3 | The tail covers all six locales (D3). Each locale must show a `translate probe --engine llm` valid share of 0.90 or more before its translations are claimed. A locale below the gate is reported to the user, and nothing else changes. | C3 writes each probe result to run-ledger.md under "## C3 gate results". C5 precondition a. |
| I4 | Each drain run ends inside its workflow's `timeout-minutes`. The llm and translate card jobs cap at 20 minutes, so their `time_budget_seconds` is 720 or less. The snapshot job keeps its configured 5-hour budget under D12 option (i), and the one-hour rule does not apply to it. Other runs stay under the one-hour stale-run window. | Dispatch inputs in C4 and C5. Each run's conclusion and report are recorded in the run ledger. |
| I5 | No Azure call is made. The translate job runs with `TRANSLATION_ENGINE=llm`. | C5 reads each run report. The engine variable is recorded in C0 and C8. |
| I6 | A requeue never changes a task's kind or input key. A requeue names its kinds. | C1 tests. C6 and R1 send `kinds` in every requeue request. |
| I7 | A code chapter passes the local gate, `./ci.sh`, on its own worktree before the chief of staff merges it. The repository's `ci.sh` takes no stage argument. | Each code chapter's verification section. R1 step 2. |
| I8 | No chapter branch is pushed. No pull request is opened before the user confirms it. No force push. | R1 steps 3 and 4. The git model in chief-of-staff. |
| I9 | Cloudflare spend stays within the user's $30 cap. The chief of staff stops and reports when billing reaches $30 (D9). | C4, C5, C6 and C7 stop rules. C8 final check. |
| I10 | The probe environment file is sourced only inside the single command that needs a service. No value from it is printed. | Each chapter that reads an API or runs a probe. Memory note `probe-env-for-prod-services`. |
| I11 | Each code chapter works in its own worktree, created from the loop branch. The chief of staff merges the chapter branch into the loop branch with `--no-ff`. | C1 and C2 git workflow. R1 step 1. |
| I12 | The release pull request targets `main` and is opened only after the user confirms it. | R1 steps 4 and 5. |
| I13 | Every operations chapter (C0 and C3 to C8) changes no repository code. Those chapters write only run-ledger.md, the probes folder and external settings. | Each operations chapter's coordination scope. |

## Decided

Decisions are recorded in `gaps-and-decisions.md`. In short:

- The translation engine is Workers AI. It is already set in the GitHub variable `TRANSLATION_ENGINE`, which has been `llm` since 2026-12-01 12:00 UTC.
- Failed fetches and renders are retried through a requeue that names its kinds (C1).
- Failed categorisations are re-run under the llama model (C4), for the 552 rows in the plan.
- Database reads are read-only aggregates, approved by the user for this work.
- Drains run in the session, one bounded dispatch at a time (P2 in the plan).

## Open

None. The user answered every question in `gaps-and-decisions.md` on 2026-12-02. Only D6 remains as a standing reason for a row to stay open: the 34 unclassified render failures stay failed by decision.
