# Queue drain to full coverage - run ledger

No chapter has run yet. The new session updates this table, and each chapter records its runs below it.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C0 Preflight and baseline | pending | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| C1 Kind filter for the transient requeue | integrated (merge 050a2706) | 0cb88162 | `./ci.sh` @ cf657424, exit 0 | not run (policy) | none (integrated locally) |
| C2 Separate model variable for translation | integrated (merge 65bbea52) | cee79f32 | `./ci.sh` @ cf657424, exit 0 | not run (policy) | none (integrated locally) |
| C3 Translation quality gate per locale | pending | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| C4 Categorisation drain under the llama model | pending | none | not applicable (no code) | not run (policy) | none (integrated locally) |
| R1 Early release of C1 and C2 | done: merged to main as 0bc3828a (PR #465) | cf657424 | `./ci.sh` @ cf657424, exit 0 | pass (all checks green, 2026-12-02 about 11:00 UTC) | #465, merged 11:02:05 UTC. Tag: none (D10). |
| C5 Translation drain through the llm tail | pending | none | not applicable (no code) | not run (policy) | none (integrated locally) |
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

| Run | Locale counts before | Locale counts after | Claimed | Failed | Neurons | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| none yet | | | | | | |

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
