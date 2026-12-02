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
| R1 Early release of C1 and C2 | running | cf657424 | `./ci.sh` @ cf657424, exit 0 | not verified (see the pull request) | not opened yet (step 5) |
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
