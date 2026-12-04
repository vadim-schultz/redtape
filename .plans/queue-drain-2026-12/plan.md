# Queue drain to full coverage: plan

Date: 2026-12-02. Repository: `/mnt/projects/redtape`, branch `main`. Owner: Vadim Schultz.
Written for: the chief of staff, and the implementers it launches, in a new session.

## Goal

Every discovery page has the outputs the next stage needs: snapshots, screenshots, categorisations, translations and embeddings. The next stage is concept and entity resolution, which is out of scope here.

## What "available" means

| Output | Done when |
| --- | --- |
| Snapshots | Every catalogue row that can be rendered has an `html_snapshot`. Each remaining failed render or fetch has a permanent reason (robots, 401, 403, 404, redirect loop), or is listed in D6. |
| Screenshots | Every snapshot row with a candidate mention has a `screenshot`. `capture_screenshot` has 0 pending, and the missing-screenshot endpoint returns no items. |
| Categorisation | Every snapshot row has a completed `llm_extract` under any key, except the rows listed in D5. The 552 failed rows that U3 re-ran have a completed extraction under the llama key `llm:9b658cbd`, or a permanent failure with its reason recorded. Rows already completed under the Qwen key keep those results. |
| Translations | Card translations for en, ru, pl and ro: 0 pending, or each remaining failure is recorded. Snapshot translations for en, ru, pl and ro: 0 pending. tr and uk snapshot pages follow D4. |
| Embeddings | 0 pending after the translation drain. |
| Spend | Cloudflare spend stays within the user's $30 cap. Each run's neurons and browser seconds are recorded in the run ledger. |

## Baseline (2026-12-02, about 08:50 UTC)

Read from the machine API, the budget ledger, and read-only database aggregates.

| Stage | State |
| --- | --- |
| `render_page` | 1,317 completed, 553 failed, 0 pending. Failed: 390 with no failure class, 132 robots, 31 permanent. |
| `fetch_url` | 2,001 completed, 434 failed, 0 pending. The 67 transient failures were requeued and failed again with permanent errors. |
| `capture_screenshot` | 1,118 completed, 130 failed, 0 pending. One transient failure is younger than 24 h. |
| `llm_extract` | 550 completed (351 under the old Qwen key, 199 under the llama key), 743 failed (738 permanent: "Model has been deprecated", Cloudflare code 5028), 0 pending before this plan. 552 tasks were created under the llama key at about 08:37 UTC. Run 46843206570 was in progress at 08:45 UTC. |
| Snapshots | 1,251 `html_snapshot` artifacts over 1,248 catalogue rows. 153 snapshot rows have never had an `llm_extract` task. 706 rows lack a completed extraction under any key: those 153, plus 553 with only failed tasks. Of the 553, 552 were queued under the llama key, and one already has a failed llama-key task (the two current-key failures). |
| Screenshots | The missing-screenshot list is empty. |
| Embeddings | 5,068 completed in the last 24 h. 0 pending, 0 failed. |
| Card translations | Pending: en 1,018, ru 1,014, pl 1,012, ro 1,018. All four are at priority 1000. Completed: tr 4,722, uk 4,743. |
| Snapshot translations | Pending: en 358, ru 358, pl 358, ro 358, tr 301, uk 299. |
| Budgets (2026-12-02) | Neurons: cap 300,000 a day, 8 used at the start of the day. Browser seconds: cap 3,600 a day, 0 used. Azure characters: 1,898,775 of 1,900,000 used in period 2026-12 (1,225 left). |
| Variables | `TRANSLATION_ENGINE=llm` (GitHub, set 2026-12-01 12:00 UTC). `DISCOVERY_LLM_MODEL=@cf/meta/llama-3.3-70b-instruct-fp8-fast`. `SNAPSHOT_TRANSLATE_SCHEDULE=enabled`. |
| Render API | `TRANSLATION_TAIL_LOCALES` is not reachable from this session. It is inferred to be unset: the card pending counts did not move after the engine switch. |

## Findings that shape the plan

1. **Translation quality gate (runbook: 90% or more valid per locale).** English, 50 sampled units, `translate probe --engine llm`:
   - `llama-3.3-70b`: 5 valid, 10%. A raw call returns `{"units": []}`, so the model answers with an empty list.
   - `llama-4-scout-17b-16e-instruct`: 28 valid, 56%.
   - `mistral-small-3.1-24b-instruct`: 45 valid, 90%. About 515 neurons for 50 units, roughly 10 per unit. This is exactly at the threshold, so the other locales must be measured too.
   - `gemma-4-26b-a4b-it` and `qwen3.8-27b`: the probe timed out. A single raw call returns an answer envelope the adapter cannot read.
   - `eurollm-9b-it`: the account reports no config for the model.
   - `gpt-oss-120b`: result not recorded when this plan was written.
2. **One model variable drives two jobs.** `DISCOVERY_LLM_MODEL` sets the model for categorisation and for card and page translation. Changing it re-keys future extractions and mixes two models in the knowledge base. See D1.
3. **Tail routing is set on Render.** `TRANSLATION_TAIL_LOCALES` lives on the Render API service and is set in the dashboard, never in `render.yaml`. The user has set it to `en tr ru uk pl ro` (D7). The first confirmation run shows whether the `llm` engine claims tail work.
4. **Priority is inside the default tail band.** The four pending locales are at priority 1000, and the default `TRANSLATION_TAIL_PRIORITY_MIN` is 600. The band runs to `FIRST_CEILING`, which is 1000, inclusive.
5. **tr and uk are in the tail.** Their snapshot pages (301 and 299) were translated by Azure before. With the tail set to all six locales (D3), they are claimed by the `llm` engine, once the gate in C3 passes for them (D4).
6. **Failed fetches and renders are mostly permanent.** The errors are robots disallows, HTTP 401, 403 and 404, and redirect loops. `requeue-transient` has no kind filter. It would requeue any transient failure of any kind, including `llm_extract`, so C1 adds one. Render failures with no class (390) cannot be requeued through the API. Only 34 ("execution context destroyed") look retryable (D6).
7. **Categorisation failures come from the retired model.** 736 of the 743 failures are the deprecated Qwen model. The 552 target rows have no completed extraction under any key and no task under the llama key. The 153 rows that never had a task are outside this request (D5).
8. **Azure.** The ledger shows 1,898,775 of 1,900,000 characters used in period 2026-12. The `AZURE_WINDOW_ANCHOR` (2026-11-13) implies a window reset on 13 December, but the ledger uses calendar months. Azure is not needed once the tail moves to `llm`.
9. **Local gate.** `./ci.sh` takes no stage argument. The git-model default `./ci.sh all` does not apply. Use `./ci.sh`. It starts Docker Compose for the database, so Docker must be available.
10. **Deployment.** `render.yaml` sets no auto-deploy branch. Which branch deploys the API must be checked before R1 is called done (D11).
11. **Snapshot translation job.** The snapshot job in `discovery-translate.yml` has a fixed 18,000-second budget and a 330-minute cap, and it runs on every translate dispatch while `SNAPSHOT_TRANSLATE_SCHEDULE` is enabled. That breaks the one-hour rule for this job. The user chose to keep the configured budget (D12, option i).
12. **Run 46843206570 was cancelled.** Its llm job capped at 20 minutes, so GitHub cancelled it at 08:59:12 UTC, before its report printed. Its claimed tasks return to pending when their 15-minute leases expire. C0 records the cancellation, and C4 reads the stale-claim count before it dispatches again.

## Decisions

Each decision uses the same ID in every file of the package. The user answered every one on 2026-12-02. The full table is in `gaps-and-decisions.md`.

- **D1.** A repository variable `TRANSLATION_LLM_MODEL` is read by the translate workflow, with `DISCOVERY_LLM_MODEL` as the fallback. Translation has its own model.
- **D2.** Translation model: `@cf/mistralai/mistral-small-3.1-24b-instruct`. The C3 gate still measures each locale.
- **D3.** Tail locales: all six, `en tr ru uk pl ro`. `TRANSLATION_TAIL_PRIORITY_MIN` is 0 on Render (amended 2026-12-03; the first version kept it at 600).
- **D4.** Whatever is still pending is translated with the means available, so that 100% of candidate pages are translated. The `llm` tail is the means now. Azure is used only when its allowance is available.
- **D5.** The 153 snapshot rows that never had an `llm_extract` task are queued under the llama key.
- **D6.** The 34 "execution context destroyed" render failures stay failed.
- **D7.** `TRANSLATION_TAIL_LOCALES` is already set on Render to `en tr ru uk pl ro`, by the user. The chapters check it, and do not set it again.
- **D8.** The release pull request (R1) is opened and merged into `main`.
- **D9.** Spend stop at $30 of Cloudflare billing.
- **D10.** No release tag.
- **D11.** Render deploys the API from `main`.
- **D12.** The snapshot translation job keeps its configured budget: 18,000 seconds and 1,000 batches, inside a 330-minute cap. Its neuron budget is the dispatch's `neuron_budget` input (20,000 for each full loop, 2,000 for the confirmation run). The one-hour rule does not apply to this job. The user asked for the cap that completes all snapshots most reliably, and this one needs no workflow change.

Process rules that this package follows. Each is in `gaps-and-decisions.md`.

- **P1.** Early release. The C1 and C2 changes reach `main` in one pull request (R1), before any translation drain runs.
- **P2.** The chief of staff runs every drain itself, in the session, as dispatch and wait steps. No background loop outlives the session.
- **P3.** The plan folder is pushed to `main` through a worktree. It holds documents only.

## Sequence

| Batch | Chapters | Why this order |
| --- | --- | --- |
| 0 | C0 | Baseline and run 46843206570 checked first. |
| 1 | C1, C2, C3, C4 | C1 and C2 touch disjoint paths. C3 and C4 touch no repository paths. |
| 2 | R1 | Early release of C1 and C2 to `main`, after the user confirms the merge. |
| 3 | C5, C6 | C5 needs C3 and R1. C6 needs C4 and R1, because its requeue names `kinds`, which exists only after R1. |
| 4 | C7 | Embeddings follow translations. |
| 5 | C8 | Final verification and ledger. |

Critical path: C1 → R1 → C5 → C7 → C8. The user also has two manual steps: setting `TRANSLATION_TAIL_LOCALES` on Render, and confirming the R1 merge.

## Operational parameters

These are the dispatch values the chief of staff uses. They are starting points, and each run's report decides whether to change them.

| Workflow | Kinds or unit | Inputs |
| --- | --- | --- |
| `discovery-llm.yml` | `llm_extract` | `llm_model=@cf/meta/llama-3.3-70b-instruct-fp8-fast`, `max_tasks=5`, `max_batches=120`, `time_budget_seconds=720`, `neuron_budget=120000`, `concurrency=8` |
| `discovery-translate.yml` | card and snapshot translation | `max_tasks=10`, `max_batches=200`, `time_budget_seconds=720` for the card job, `neuron_budget=20000`. The snapshot job keeps its configured budget (D12). Dispatch only after C2 is on `main` and `TRANSLATION_LLM_MODEL` is set. |
| `discovery-screenshot.yml` | `capture_screenshot` | defaults (`browser_budget_seconds=570`, `time_budget_seconds=900`) |
| `discovery-embed.yml` | embeddings | `max_tasks=20`, `max_batches=60`, `time_budget_seconds=600`, `neuron_budget=3000` |

Every run must end inside its job's `timeout-minutes`, or GitHub cancels the job before the drain report prints. The llm workflow and the translate card job cap at 20 minutes, so `time_budget_seconds` is 720 for both. The embed, screenshot and render workflows also cap at 20 minutes. The drain workflow caps at 30. Every run stays under the one-hour stale-run window as well. A run that ends on a limit is not a failure. Stop the loop when the kind shows 0 ready and 0 claimed.

## Risks

- **The gate passes by one unit.** Mistral Small scored 45 of 50 on English, which is exactly 90%. C3 measures all six locales before translations are claimed. A locale below 0.90 is reported to the user, and the chief of staff does not change the Render setting.
- **The scheduled translate run at 17:10 UTC.** The tail is set, so the scheduled run would claim tail work with the llama model, unless `TRANSLATION_LLM_MODEL` is set first. C5 sets it immediately after R1 is on `main`.
- **Probe and drain may differ.** The probe translates 5 units per prompt, and the drain uses `max_tasks` per prompt. The first drain run's valid share is checked against the probe.
- **Shared budget.** The 300,000-neuron daily ledger is shared by categorisation, translation and embeddings. Runs are sequenced, not parallel, except C4 and C5, which may overlap if the ledger shows room.
- **Checkout sharing.** The memory note says another agent once worked in `/mnt/projects/redtape`. Create the loop branch in a worktree if that checkout is busy.
- **Job cancellation.** Run 46843206570 was dispatched with a 2,700-second budget. Its llm job caps at 20 minutes, so GitHub cancels it at about 08:59 UTC, before its report prints. Its claimed tasks return to pending when their 15-minute leases expire. C4 reads the `claimed_stale` count before it dispatches again, and records the cancelled run in the ledger.
- **Plan folder on main.** The git model says plan docs must exist on the release branch. The user approved pushing this folder to `main` through a worktree (P3). It is pushed after the chapter updates land.
- **Untracked files.** `.claude/` and `.vscode/` are untracked and stay out of commits.
- **Public registries only.** Install from `pypi.org` and `registry.npmjs.org`. The lock files point at a corporate mirror and must not change.
