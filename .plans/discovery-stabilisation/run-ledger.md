# Discovery stabilisation - run ledger

Every chapter starts as `pending`. The chief of staff updates each row after the chapter gate runs.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C1 - Remove the `extract_page` stage | done and merged into main (merge 23eb1244; branch commit c920d7eb) | 2ec347cb, c920d7eb | ingest 2710 passed; API discovery subset 900 passed (REQUIRE_DB=1); web discovery-admin and i18n 214 passed | passed on c920d7eb: API Lint and Test, Discovery ingest CI, Web CI | [#454](https://github.com/vadim-schultz/redtape/pull/454) |
| C2 - Embedding batch size of 20 | done and merged into main (merge 8e7c47f6) | 2dd863de | ingest 2710 passed; workflow and docs tests 29 passed | merged through the pull request | [#453](https://github.com/vadim-schultz/redtape/pull/453) |
| C3 - Enable all translation locales | in progress. Azure run 46615400513 (15-minute budget) used the allowance: 1,898,775 of 1,900,000 characters. Render TRANSLATION_TARGET_LOCALES is set to `en tr ru uk pl ro` by the owner. Card and page translation for the new locales wait for the llm path (C8) | none | not run | not run | none |
| C4 - Cookie banner robustness | not started. Baseline measured: 5 of 15 canary pages show a leftover banner (33 percent) | none | not run | not run | none |
| C5 - Hybrid search | local tests pass (45 of 45, REQUIRE_DB=1). The Render switch (SEARCH_HYBRID_ENABLED) is the owner's, and it is still false | none | existing hybrid tests pass | not run | none |
| C6 - Release | pending (waits for C3, C4 and C5) | none | not run | not verified | none |
| Final gate | pending | none | not run | not verified | none |

## Added chapters

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C7 - Robots check before queueing screenshots | done and merged into main (merge 582107fb; branch commit 7fea7de1) | 500334b8, 7fea7de1 | ingest 2683 passed; ruff check and ruff format clean; API artifact tests 37 passed (REQUIRE_DB=1) | passed: API Lint and Test, Discovery ingest CI | [#455](https://github.com/vadim-schultz/redtape/pull/455) |
| C8 - Page translations use the engine named by TRANSLATION_ENGINE | merged into main (merge 37da418b). The llm path does not work yet. Bounded run 46631726173 on llm: the card job claimed 0 tasks (queue_empty); the snapshot job claimed 15 pages, failed all 15, made 0 llm calls and charged 1,844 neurons. TRANSLATION_ENGINE was deleted after the run, so it is unset as before. Open: find why the snapshot path fails with no llm calls | f17f182e, ea85ec79 | ingest 2682 passed; ruff check and ruff format clean | passed: Discovery ingest CI | [#456](https://github.com/vadim-schultz/redtape/pull/456) |
