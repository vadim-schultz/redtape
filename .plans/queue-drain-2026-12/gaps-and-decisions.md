# Queue drain to full coverage - gaps and decisions

One ID means one thing in every file of this package. U-IDs are approvals the user gave before the plan. D-IDs are the open questions, and the user has answered every one of them on 2026-12-02. P-IDs are process rules that this package follows.

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| U1 | Translation runs on Workers AI, through the `llm` tail, after the quality gate passes. | The user asked for it. The Azure character allowance for period 2026-12 is spent (1,225 characters left). The `llm` engine is already set in the GitHub variable `TRANSLATION_ENGINE`. | C3, C5, C7 |
| U2 | Failed fetches and renders are retried with a requeue that names its kinds. | The user asked for a kinds-scoped drain. The unfiltered requeue would also requeue any transient `llm_extract` failure, under the wrong model. | C1, R1, C6 |
| U3 | The 552 failed categorisation rows are re-run under the llama model. | The user asked for a re-run of the failed pages only. The Qwen model is retired, and 736 failures are its deprecation error. Rows already completed under Qwen are not re-run. | C4, C8 |
| U4 | Database reads are read-only aggregates, run from the apps/api venv. Nothing is written to the database. | The user approved the read. | C0, C4, C8 |
| U5 | Drains may run now, outside the daily schedules. | The user said scheduled drains are acknowledged, and the workpackage may drain immediately. | C0, C4, C5, C6, C7 |
| U6 | The Cloudflare spend cap is $30, set by the user. This package stops and reports at $30 (D9). | Set by the user in the Cloudflare account. | C4, C5, C6, C7 |
| D1 | Translation uses its own model variable, `TRANSLATION_LLM_MODEL`, read by the translate workflow with `DISCOVERY_LLM_MODEL` as the fallback. Categorisation keeps the llama model. | User: default ok. | C2, C5 |
| D2 | The translation model is `@cf/mistralai/mistral-small-3.1-24b-instruct`. | User: "mistral small 3.1 sounds very good, just stick with that." The gate in C3 still measures each locale, and a locale that fails stops the chapter for a report. | C3, C5 |
| D3 | The tail covers all six locales: en, tr, ru, uk, pl and ro. `TRANSLATION_TAIL_PRIORITY_MIN` is 0 on Render. This amends the first version, which kept it at 600. | User: "all locales." On 2026-12-02 the Mistral gate measured tr at 0.88 and uk at 0.86, below 0.90. The user then chose to keep all six in the tail, and the failed attempts are retried. On 2026-12-03 the user set the priority minimum to 0 and asked the plan to match. | C3, C5 |
| D4 | Whatever is still pending is translated with the means available, so that 100% of candidate pages are translated. The `llm` tail with Mistral is the means now. Azure is used only when its allowance is available again. | User: both engines reach the same goal, so use whichever is available. | C5, C8 |
| D5 | The 153 snapshot rows that never had an `llm_extract` task are queued under the llama key, as categorisation. | User: "queue the 153 snapshot rows." | C4, C8 |
| D6 | The 34 render failures marked "execution context destroyed" stay failed. | User: default ok. | C8 |
| D7 | `TRANSLATION_TAIL_LOCALES` is set to `en tr ru uk pl ro` on the Render service `redtape-api`. The user set it, and the chapters check it rather than set it again. | User: "already set to en tr ru uk pl ro." | C5 |
| D8 | The release pull request (R1) is opened and merged into `main`. | User: "yes go ahead. merge PR with the work package to main." | R1 |
| D9 | Spend stop at $30 of Cloudflare billing. | User: "you can go up to $30." | C4, C5, C6, C7 |
| D10 | No release tag. | User: "no tag." | R1 |
| D11 | Render deploys the API from `main`. | User: "render deploys from main." | R1, C5 |
| D12 | The snapshot translation job keeps its configured budget: an 18,000-second time budget, 1,000 batches, inside a 330-minute job cap. Its neuron budget is the dispatch's `neuron_budget` input, which the card job also reads, so the package passes 20,000 for each full loop and 2,000 for the confirmation run. The one-hour rule does not apply to this job. | User: "choose the cap accordingly" for the most reliable completion of all snapshots. A single job with the full budget finishes more pages per dispatch than a 720-second cap, and it needs no workflow change. The cost is that a run longer than an hour is closed as stale by the next run's start. Its report and the job's progress are still recorded in the run ledger. | C5, C8 |
| P1 | Early release. The C1 and C2 changes reach `main` before any translation drain, as one pull request (R1). The operations chapters that follow change no code. | The translate workflow file and the API change must be on the default branch before the drain dispatches them. | C1, C2, R1, C5, C6 |
| P2 | The chief of staff runs every drain itself, in the session, as dispatch, wait and read steps. No background loop outlives the session. | Keeps every production write visible in the session and in the run ledger. | C4, C5, C6, C7 |
| P3 | The plan folder `.plans/queue-drain-2026-12/` is pushed to `main` through a worktree. It holds documents only. | User: "plan folder: go ahead and push to main." Memory note `plans-docs-direct-to-main` allows this for `.plans/`-only changes. | R1 |

## Open

None. Every question in this package has an answer. A new question must be added here, with an owner and a default, before a chapter depends on it.
