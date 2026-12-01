# Discovery stabilisation - run ledger

Every chapter starts as `pending`. The chief of staff updates each row after the chapter gate runs.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C1 - Remove the `extract_page` stage | done on branch `chore/discovery-remove-extract-page` (2ec347cb), not pushed | 2ec347cb | ingest 2710 passed; API discovery subset 900 passed (REQUIRE_DB=1); web discovery-admin and i18n 214 passed | not run (policy) | none |
| C2 - Embedding batch size of 20 | done on branch `fix/discovery-embed-batch-20` (2dd863de), not pushed | 2dd863de | ingest 2710 passed; workflow and docs tests 29 passed | not run (policy) | none |
| C3 - Enable all translation locales | in progress: Azure run 46615400513 (15-minute budget); Render variable not yet changed | none | not run | not run (policy) | none |
| C4 - Cookie banner robustness | not started. Baseline measured: 5 of 15 canary pages show a leftover banner (33 percent) | none | not run | not run (policy) | none |
| C5 - Hybrid search | local tests pass (45 of 45, REQUIRE_DB=1); the Render switch is owner's | none | existing hybrid tests pass | not run (policy) | none |
| C7 - Robots check before queueing screenshots (added) | done on branch `fix/discovery-sweep-robots` (500334b8), not pushed | 500334b8 | ingest 2710 passed; API artifact and contract tests pass | not run (policy) | none |
| C6 - Release | pending (waits for C1 to C5) | none | not run | not verified | none |
| Final gate | pending | none | not run | not verified | none |
