# Queue drain to full coverage - run ledger

No chapter has run yet. The new session updates this table, and each chapter records its runs below it.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C0 Preflight and baseline | pending | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| C1 Kind filter for the transient requeue | integrated (merge 050a2706) | 0cb88162 | `./ci.sh` @ cf657424, exit 0 | not run (policy) | none (integrated locally) |
| C2 Separate model variable for translation | integrated (merge 65bbea52) | cee79f32 | `./ci.sh` @ cf657424, exit 0 | not run (policy) | none (integrated locally) |
| C3 Translation quality gate per locale | done with user decision D3: tr 0.88 and uk 0.86 below 0.90, all six kept in the tail | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| C4 Categorisation drain under the llama model | in progress: step 6 enqueue of 153 rows done (run 47088469135). Drains 1 and 2 done. One task ready, not yet dispatched. | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| R1 Early release of C1 and C2 | done: merged to main as 0bc3828a (PR #465) | cf657424 | `./ci.sh` @ cf657424, exit 0 | pass (all checks green, 2026-12-02 about 11:00 UTC) | #465, merged 11:02:05 UTC. Tag: none (D10). |
| C5 Translation drain through the llm tail | stopped at full loop 3 by the failure and valid-share rules (rules 2 and 4). Waiting for the user's decision. Confirmation run and loops 1 and 2 done. | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| C6 Screenshot drain for new mentions | pending | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| C7 Embedding drain | pending | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| C8 Coverage verification and final ledger | pending | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| Final gate | pending | none | `./ci.sh` @ not run | not verified | not opened |

## Runs

Every dispatch, probe and variable change is one row. The chief of staff adds the row when the run ends.

| Run | Chapter | Workflow | Conclusion | stop_reason | Notes |
| --- | --- | --- | --- | --- | --- |
| 46843206570 | C4 (baseline) | discovery-llm.yml, llama, kinds llm_extract, time_budget 2700 | cancelled at 08:59:12 UTC | none (no report printed) | Cancelled by the 20-minute job cap. Its claimed tasks return to pending when their 15-minute leases expire. C0 confirms the stale-claim count. |
| R1 live checks | R1 | none (read and one 422 check) | 2026-12-02 11:05 UTC | none | Empty kinds: HTTP 422, so the new build is live. render_page kinds: HTTP 200, requeued 0. |
| Variable | R1 step 11 | `gh variable set TRANSLATION_LLM_MODEL` to @cf/mistralai/mistral-small-3.1-24b-instruct | set 2026-12-02 11:02 UTC | none | Set before the 17:10 UTC scheduled translate run. |
| Decision | D3 | User decision after the tr and uk gate failure: keep all six locales in the tail. No drain was dispatched. The chief-of-staff session was not started. | 2026-12-02 | none | The package waits for the user to start the session. |
| 47056633994 | C5 (unplanned, not the confirmation run) | discovery-translate.yml, time_budget 2400, neuron_budget 100000 | card job cancelled at its 20-minute cap; snapshot job cancelled by the chief at about 07:44 UTC | none (no report printed) | Dispatched before C4, with values outside C5: the confirmation run is 300 s and 2,000 neurons, and the full loop is 720 s and 20,000. The snapshot job ran about 7 minutes at up to 100,000 neurons. Claimed tasks return to pending when their 15-minute leases expire. |
| 47057792357 | none (unplanned) | discovery-drain.yml, seed kinds | cancelled before it started | none | Queued behind 47056633994, then cancelled. The seed queue had no pending work in the baseline. |
| Background driver | none | discovery-drain, render, screenshot, llm and embed in turn | not running at 07:45 UTC; stopped under P2 | none | P2 forbids a background loop. No driver run completed. Its journals are in the session scratchpad. |
| Status probe | C4 step 2, C5 step 2.1 | GET machine/tasks/summary, translations/summary, snapshots/summary, budgets | read 2026-12-03 07:44 UTC | none | llm_extract: ready 0, claimed 0, delayed 0, stale 0, so open 0. Neurons used today 16,993 of 300,000. Browser seconds 0 of 3,600. Azure characters 1,898,775 of 1,900,000. Cards pending: en 1,049, ru 1,048, pl 1,050, ro 1,048, tr 64, uk 64. Snapshots pending: 331 for en, ru, pl and ro, and 298 for tr and uk. |
| Billing read | C4 step 6, C5 step 4 | GET accounts/{id}/billing/usage/paygo with the probe token | HTTP 403, authentication error | not applicable | The probe token cannot read billing, so D9 cannot be checked. The plan's stop rule applies until a billing figure is supplied. |
| Decision | D3 priority | User, 2026-12-03: `TRANSLATION_TAIL_PRIORITY_MIN` is 0 on Render, and the plan aligns to it | 2026-12-03 | none | D3 amended in gaps-and-decisions.md, plan.md, C3 and C5. The first version said 600. |
| Decision | D9 spend | User, 2026-12-03: Cloudflare spend today is 0 (basic allowance). The user has alerts at 10, 20 and 30 USD and will report any that fire. The user asked not to be asked again today. | 2026-12-03 | none | The probe token still cannot read billing (HTTP 403). The user's report stands in for the billing reading. A reported alert stops the loop. |
| Decision | Merge | User, 2026-12-03: merge PR 467 | 2026-12-03 | none | PR 467 merged as e187f269. |
| Code | PR 466 | Merged to main at 07:39 UTC as 303f0ad3 | merged | none | Card stage on the llm engine, and the embedding stage capped at 20 texts. Four new tests. |
| Code | PR 467 | Branch fix/daily-translation-model. Sets TRANSLATION_MODEL from TRANSLATION_LLM_MODEL in discovery-daily.yml | open | none | The merge was denied by the auto-mode permission check. Until it merges, the daily pipeline translates with the categorisation model. |
| enqueue-153 | C4 | none (API enqueue, key llm:9b658cbd), run on Actions as 47088469135 from PR 468 (merged as 298e4520), approved by the user on 2026-12-03 | completed | not applicable | rows_without_llm_extract 153, pages 153, queued 153, already_queued 0, failed 0. The select used a read-only transaction. The run printed counts only. Next: the open count, then the C4 drain loop. |
| Code | PR 468 | Temporary one-shot enqueue files: `.github/oneshot/enqueue_153.py` and `.github/workflows/oneshot-enqueue-153.yml` | merged, to be removed | none | The removal PR is not opened yet. The files stay on main until it merges. |
| 47098717071, C4 drain 1 (llama, kinds llm_extract, 5 per claim, 120 batches, 720 s, 120,000 neurons, concurrency 8), dispatched 11:43 UTC, completed 11:50 UTC | llm_extract open 153 (ready 153). | ready 0, claimed 0, delayed 2, stale 0 (open 2) | 153 | 2 | 7,266.1 (llm_calls 41) | queue_empty | Conclusion success. 151 completed, 2 failed, 0 remaining ready. The failure notes are on the admin page, not on the machine API, so they could not be read. The same run completed 151 tasks on the llama model, so rule 3 (model deprecated) does not apply. Rule 6 applies: ready 0, claimed 0, delayed 2. The loop stops and reports. Delayed retries wait up to 3 hours. The loop resumes after the delayed tasks become ready or fail. |
| 47128108033, C4 drain 2 (same inputs as drain 1), dispatched 14:33 UTC, completed 14:35 UTC | llm_extract ready 2, delayed 0 | ready 0, claimed 0, delayed 1, stale 0 (open 1) | 2 | 1 | 963.7 (llm_calls 2) | queue_empty | Conclusion success. One completed, one failed. Rule 3 does not apply: the same run completed a task on the llama model. Rule 6 applies again: ready 0, claimed 0, delayed 1. The loop stops until the delayed task resolves. |

## Failures

| Run | Chapter | Error or note |
| --- | --- | --- |
| Local gate, attempt 1 @ 65bbea52 | none, the gate stopped at the API stage: no apps/api/.venv in the loop worktree | Created the venv from `uv export --frozen` on pypi.org. No lock file changed. |
| Local gate, attempt 2 @ 65bbea52 | 1 failed: `test_openapi_snapshot.py::test_matches_the_committed_file` (the committed OpenAPI snapshot lacked `kinds`) | Regenerated the snapshot with `apps/api/scripts/export_openapi.py`. The diff adds only `kinds`. Committed as cf657424. |
| Local gate, attempt 3 @ cf657424 | Discovery ingest stage failed: `uv run` synced from `uv.lock`, which names `pypi.packages.rsint.net`, unreachable here | Built `apps/discovery-ingest/.venv` from `uv export --frozen` on pypi.org. No lock file changed. |
| Local gate, attempt 4 @ cf657424 | exit 0 | The web stage changed `apps/web/package-lock.json` (npm normalisation, `libc` fields). Reverted before the commit. |

## C3 gate results

| Model | Locale | Sample size | validated_ok | pass_rate | usage_total | stopped | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| @cf/mistralai/mistral-small-3.1-24b-instruct | en | 50 | 45 | 0.90 | 514.97 neurons | none | pass (baseline, recorded before this package) |
| @cf/mistralai/mistral-small-3.1-24b-instruct | ru | 50 | 49 | 0.98 | 695.48 neurons | none | pass |
| @cf/mistralai/mistral-small-3.1-24b-instruct | pl | 50 | 48 | 0.96 | 700.55 neurons | none | pass |
| @cf/mistralai/mistral-small-3.1-24b-instruct | ro | 50 | 50 | 1.00 | 705.55 neurons | none | pass |
| @cf/mistralai/mistral-small-3.1-24b-instruct | tr | 50 | 44 | 0.88 | 636.92 neurons | none | FAIL (below 0.90). The tail includes tr (D3). Reported to the user; the Render setting is not changed. |
| @cf/mistralai/mistral-small-3.1-24b-instruct | uk | 50 | 43 | 0.86 | 659.88 neurons | none | FAIL (below 0.90). The tail includes uk (D3). Reported to the user; the Render setting is not changed. |

## C5 translation drain runs

D12 option (i), recorded before the first dispatch on 2026-12-03: the snapshot job keeps its configured budget of 18,000 seconds, 1,000 batches and a 330-minute job cap. The one-hour rule does not apply to the snapshot job. The snapshot job is dispatched with the card job. On a dispatch its neuron budget is the dispatch's `neuron_budget` value.

Preconditions, checked 2026-12-03 about 08:00 UTC:
- a. C3 gate: passed for en, ru, pl and ro. Failed for tr (0.88) and uk (0.86). The user chose D3 on 2026-12-02 to keep all six in the tail, so the failed locales are in the tail on the user's decision.
- b. R1 on `main`: `origin/main` has 2 `TRANSLATION_LLM_MODEL` lines in `discovery-translate.yml`.
- Variables: `SNAPSHOT_TRANSLATE_SCHEDULE` enabled, `TRANSLATION_ENGINE` llm, `TRANSLATION_LLM_MODEL` Mistral Small 3.1.
- Render: `TRANSLATION_TAIL_LOCALES` `en tr ru uk pl ro`, `TRANSLATION_TAIL_PRIORITY_MIN` 0 (user statement, 2026-12-03).

| Run | Locale counts before | Locale counts after | Claimed | Failed | Neurons | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 47063157833, confirmation (300 s, 2,000 neurons, 10 per claim) | Status probe 2026-12-03 07:44 UTC. Cards pending: en 1,049, ru 1,048, pl 1,050, ro 1,048, tr 64, uk 64. Snapshots pending: 331 for en, ru, pl and ro, 298 for tr and uk. | Read after the full loop's first run (2.5). | Cards 50, snapshots 30. | Cards 2, snapshots 0. | Cards 837.2, snapshots 2,006.3, total 2,843.4. | Cards: stop `batch_limit`, 48 completed, remaining 4,276. Snapshots: stop `llm_budget`, 10 completed, 18 skipped, remaining 1,852. Conclusion success. Stop rule 4 passed: valid share 0.96 for cards (48 of 50) and 1.0 for snapshots (10 of 10, skipped excluded). Claims above 0 for both jobs, so the tail routes. |
| 47065441337, full loop 1 (720 s, 20,000 neurons, 10 per claim, 200 batches) | Cards: en 1,037, ru 1,039, pl 1,037, ro 1,037, tr 64, uk 64. Snapshots: en 319, ru 319, pl 319, ro 319, tr 289, uk 287. | Cards: en 987, ru 987, pl 988, ro 988, tr 64, uk 64 (status probe 09:20 UTC). Snapshots: read after the job ends. | Cards 200. Snapshots: read after the job ends. | Cards 1. Snapshots: read after the job ends. | Cards 3,343.3. Snapshots: read after the job ends. | Cards: 200 claimed, 199 completed, 1 failed, 1 invalid, 5 repaired, stop `time_budget`, 4,078 remaining. Per-locale 24-hour failure shares at 09:20 UTC, all under 10%: ru 4 of 169 (2.4%), ro 1 of 172, others 0. Snapshot job still running at 09:20 UTC, about one hour after its start. Polled for completion in the background. |
| 47065441337, snapshot job of full loop 1 | Snapshots: en 319, ru 319, pl 319, ro 319, tr 289, uk 287. | Snapshots: en 286, ru 286, pl 286, ro 286, tr 266, uk 268 (status probe 10:00 UTC). | 180 | 2 | 20,045.3 (snapshot job) | Stop `llm_budget`, 154 completed, 20 skipped, 1,678 remaining, 4 released. Conclusion success. Valid share 154 of 156 (98.7%). Failure share 2 of 180 (1.1%). Run total with the card job: 23,388.4 neurons. |
| 47081764761, full loop 2 (720 s, 20,000 neurons, 10 per claim, 200 batches), dispatched 10:00 UTC, completed 11:43 UTC | Cards pending: en 987, ru 987, pl 988, ro 988, tr 64, uk 64. Snapshots pending: en 286, ru 286, pl 286, ro 286, tr 266, uk 268. | Cards pending: en 944, ru 942, pl 943, ro 943, tr 64, uk 64. Snapshots pending: en 249, ru 249, pl 250, ro 250, tr 248, uk 248 (status probe 11:43 UTC). | Cards 180. Snapshots 190. | Cards 3. Snapshots 3. | Cards 3,020.3. Snapshots 20,061.6. Run total 23,082. | Cards: stop `time_budget`, 177 completed, 4 repaired, 3,898 remaining. Snapshots: stop `llm_budget`, 133 completed, 50 skipped, 3 failed, 1,494 remaining. Conclusion success. Valid share: cards 177 of 180 (98.3%), snapshots 133 of 136 (97.8%). 24-hour failure shares at 11:43 UTC: ru 4 of 214 (1.9%), ro 2 of 217 (0.9%), others 0. |
| 47099852927, full loop 3 (720 s, 20,000 neurons, 10 per claim, 200 batches), dispatched 11:51 UTC | Cards pending: en 944, ru 942, pl 943, ro 943, tr 64, uk 64 (after loop 2). Snapshots pending: 1,542 in total, before the run. The cards and snapshots rose from 3,900 and 1,494 because categorisation results add translation tasks. | Cards pending: en 904, ru 907, pl 903, ro 903, tr 68, uk 68 (status probe 13:52 UTC). Snapshots: read after the job ends. | Cards 190. Snapshots: read after the job ends. | Cards 7. Snapshots: read after the job ends. | Cards 3,079.1. Snapshots: read after the job ends. | Cards: 190 claimed, 183 completed, 7 failed, stop `time_budget`, 3,749 remaining. Valid share 183 of 190 (96.3%). 24-hour failure shares at 13:52 UTC: ru 4 of 257 (1.6%), ro 2 of 263 (0.8%), others 0. Snapshot job still running at 13:52 UTC. |
| 47099852927, snapshot job of full loop 3 | Snapshots pending before the run: 1,542 in total (en 257, tr 256, ru 257, uk 256, pl 259, ro 258, from the job's summary). | Snapshots pending: en 239, tr 239, ru 241, uk 240, pl 240, ro 241 (status probe 14:33 UTC), 1,440 in total. | 115 | 13 | 20,332.4 (snapshot job) | Stop `llm_budget`, 90 completed, 8 skipped, 4 released, 1,440 remaining. Conclusion success. Valid share 90 of 103 (87.4%, completed over completed plus failed). Failure share 13 of 115 (11.3%), above the 10% stop rule (rule 4). The job report does not name a locale. The cumulative failed counts changed by at most one per locale between the two probes (tr 0 to 1, pl 5 to 6, others unchanged), so the locale cannot be identified from these figures. Translation loop STOPPED and reported to the user, who decides. |

Valid share, for the stop rules: completed divided by completed plus failed, per job. Skipped units are excluded.

**Precondition a, recorded.** tr and uk failed the gate (0.88 and 0.86). The user decided on 2026-12-02 to keep all six in the tail (D3), so the chapter proceeds on that decision.

**Force-cancel, 2026-12-03 08:03 UTC.** Run 47056633994 still showed its snapshot job in progress after two cancel requests. I force-cancelled it through the Actions API. It completed as `cancelled`.

**C4 step 6 blocked, 2026-12-03.** The 153-row enqueue needs a read of `DATABASE_URL`, which the session does not have. The plan is to run it on Actions from a temporary pull request, `#468`, and remove the files afterwards. The merge of `#468` was denied by the auto-mode permission check. The branch `chore/oneshot-enqueue-153` is still there.

## C6 screenshot drain runs

| Run | Open before | Open after | Completed | Failed | Browser seconds | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| none yet | | | | | | |

## C7 embedding drain runs

| Run | Pending before | Pending after | Completed | Failed | Neurons | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| none yet | | | | | | |

## C8 final state

Written by C8 at the end of the package. Empty until then.
