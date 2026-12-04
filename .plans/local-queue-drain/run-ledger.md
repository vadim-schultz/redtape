# Local queue drain — Run ledger

**Plan:** [01-rollout.md](01-rollout.md) · **Decisions:** [gaps-and-decisions.md](gaps-and-decisions.md)

## Scope (operator, 2026-12-03)

- The operator dropped the local workers. Chapters C0 to C10 do not run. The queues drain on the remote workers: the GitHub Actions drains, Cloudflare Workers AI and Cloudflare Browser Run.
- Hosted minutes are unmetered (D1).
- The production ledger caps are already above the code defaults. `budget show` on 2026-12-03 reports 300,000 neurons and 3,600 Browser Run seconds a day. No cap changed.
- Spend limit: $30, estimated at list price. Workers AI costs $0.011 per 1,000 neurons above the free 10,000 a day. Browser Run costs $0.09 per hour above 10 included hours. The estimate credits no free allowance, so it overstates.

## Queue state at start

| Queue | Latest evidence | State |
| --- | --- | --- |
| Embedding | run 47054939715, 2026-12-03 07:04 | 318 pending, drained to 0 |
| Render | run 47015604296, 2026-12-03 01:56 | nothing claimed, queue empty |
| Screenshot | run 47036349282, 2026-12-03 04:35 | nothing claimed, queue empty |
| LLM extract | run 47032512929, 2026-12-03 04:04 | 3 claimed, 1 completed, 2 failed, queue empty |
| Translation | run 46902311638, 2026-12-02 14:25 | 4,804 pending over six locales; one 10-minute pass left 4,637 |
| Seed (`fetch_url` and related) | none | not measured |

## Blockers found

1. The daily pipeline failed on 2026-12-02 and 2026-12-03 for two reasons. The embedding stage received `max_tasks=50`, and it allows 20. The pipeline selected `azure-translator`, but its job has no `AZURE_TRANSLATOR_KEY` or `AZURE_TRANSLATOR_REGION`. Not fixed yet.
2. A manual LLM dispatch uses the workflow input `llm_model`, whose default (`@cf/qwen/qwen3-30b-a3b-fp8`) differs from the repository variable `DISCOVERY_LLM_MODEL`. The driver passes the variable's value explicitly.

## Drain driver

The driver dispatches the drains on `main` in order, waits for each run, and records its report. Each round ends when every drain reports `queue_empty`, or when the estimated spend reaches $30. Its journal is in the session scratchpad, not in the repository.

Translation is not in the driver's plan after the first run. The `llm` engine claims only tail locales, so the translate drain can run no further than the tail. Its journal is `drain-run-2/journal.jsonl` in the same scratchpad.

## Decisions (operator, 2026-12-03)

- Card translation uses the `llm` engine, not Azure. The Azure engine is not named in any pipeline stage.
- Card tasks in the non-tail locales (en, ru, pl, ro) stay unclaimed until the API's `TRANSLATION_TAIL_LOCALES` lists every target locale and `TRANSLATION_TAIL_PRIORITY_MIN` is lowered. That is an API environment change, and the operator makes it. The API's own description asks for a `translate probe --engine llm` result of 90% valid or more per locale first.

## Code

- Pull request [#466](https://github.com/vadim-schultz/redtape/pull/466) on branch `fix/pipeline-card-llm-engine` (commit `37766304`). It makes the card stage use `llm`, and it caps the embedding stage at 20 texts. It is open and not merged.
- Local gates: `pytest` in `apps/discovery-ingest` (2740 passed), `ruff`, and `mypy discovery_ingest` (359 files).

## Runs
