# Discovery stabilisation - run ledger

Every chapter starts as `pending`. The chief of staff updates each row after the chapter gate runs.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C1 - Remove the `extract_page` stage | done and merged into main (merge 23eb1244; branch commit c920d7eb) | 2ec347cb, c920d7eb | ingest 2710 passed; API discovery subset 900 passed (REQUIRE_DB=1); web discovery-admin and i18n 214 passed | passed on c920d7eb: API Lint and Test, Discovery ingest CI, Web CI | [#454](https://github.com/vadim-schultz/redtape/pull/454) |
| C2 - Embedding batch size of 20 | done and merged into main (merge 8e7c47f6) | 2dd863de | ingest 2710 passed; workflow and docs tests 29 passed | merged through the pull request | [#453](https://github.com/vadim-schultz/redtape/pull/453) |
| C3 - Enable all translation locales | configured. Production read on 1 December 2026 (11:30 UTC): the translation summary lists six locales. Azure ledger for December: 1,898,775 of 1,900,000 characters. `en`, `ru`, `pl` and `ro` each have about 1,050 pending cards and wait for the Workers AI path (C8). Production record committed on `docs/discovery-enable-locales` (8d59d59e). Integration waits for C4 in the declared order | 8d59d59e | `en tr ru uk pl ro` checked against the production summary; document check | not run | none |
| C4 - Cookie banner robustness | in progress. The first implementer stopped at the worktree preflight. It was resumed with the baseline and the design decisions: the live count reads the production consent path (one extra browser call per URL), and OPEN-3 sets no hard target. Baseline: 5 of 15 canary pages show a leftover banner (33 percent) | none | not run (the chapter gate is the discovery-ingest checks; the API, web and DB stages are not run in the worktree) | not run | none |
| C5 - Hybrid search | local tests pass (45 of 45, REQUIRE_DB=1). Runbook committed on `docs/discovery-hybrid-search` (6410d53a). The owner set `SEARCH_HYBRID_ENABLED=true` and redeployed. Live check on 1 December 2026: `search_mode` is `hybrid`, and the vector hits have a similarity. Integration waits for C4 in the declared order | 6410d53a | existing hybrid tests pass (45 of 45); live `search_mode` is `hybrid` | not run | none |
| C6 - Release | pending (waits for C3, C4 and C5) | none | not run | not verified | none |
| Final gate | pending | none | not run | not verified | none |

## Added chapters

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C7 - Robots check before queueing screenshots | done and merged into main (merge 582107fb; branch commit 7fea7de1) | 500334b8, 7fea7de1 | ingest 2683 passed; ruff check and ruff format clean; API artifact tests 37 passed (REQUIRE_DB=1) | passed: API Lint and Test, Discovery ingest CI | [#455](https://github.com/vadim-schultz/redtape/pull/455) |
| C8 - Page translations use the engine named by TRANSLATION_ENGINE | merged into main (merge 37da418b). Bounded run 46631726173 on llm: the card job claimed 0 tasks (queue_empty), because the llm lane takes only `TRANSLATION_TAIL_LOCALES`, which is unset. The snapshot job claimed 15 pages, failed all 15, made 0 llm calls and charged 1,844 neurons. Likely cause: the 60 s llm client read timeout. A replayed 43-unit page took 59.5 s, and the failed run took about 55 s per page, in sequence. A 20 s timeout reproduces the same `TransientError` (`ReadTimeout`). The per-task error text is in the database and was not read (the read was denied). Fix: `LLM_REQUEST_TIMEOUT_SECONDS` is 240 in both translate jobs (commits 8277e365 red, c5ae5cd6 green, merged as 2aea251a). `TRANSLATION_ENGINE` is unset in the GitHub variables, so pages fall back to Azure and its precheck skips them. Open: set `TRANSLATION_ENGINE=llm` once the fix is on `main`, then verify one bounded snapshot run | f17f182e, ea85ec79, 8277e365, c5ae5cd6, 2aea251a | workflow tests 27 passed; ingest workflow group 66 passed; scripts tests 60 passed; ruff clean on changed tests | passed: Discovery ingest CI | [#456](https://github.com/vadim-schultz/redtape/pull/456) |
