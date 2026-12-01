# Discovery stabilisation - run ledger

Every chapter starts as `pending`. The chief of staff updates each row after the chapter gate runs.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C1 - Remove the `extract_page` stage | pending | none | not run | not run (policy) | none (integrated locally) |
| C2 - Embedding batch size of 20 | pending | none | not run | not run (policy) | none (integrated locally) |
| C3 - Enable all translation locales | pending (waits for OPEN-1 and OPEN-2) | none | not run | not run (policy) | none (integrated locally) |
| C4 - Cookie banner robustness | pending | none | not run | not run (policy) | none (integrated locally) |
| C5 - Hybrid search | pending | none | not run | not run (policy) | none (integrated locally) |
| C6 - Release | pending (waits for C1 to C5) | none | not run | not verified | none |
| Final gate | pending | none | not run | not verified | none |
