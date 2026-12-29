# Regional coverage - run ledger

No chapter has run.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| N1 | pending | none | not run | not run (policy) | none (integrated locally) |
| D0 | pending | none | not run | not run (policy) | none (integrated locally) |
| L1 | pending (live) | none | not run | not run (policy) | none |
| N2 | pending | none | not run | not run (policy) | none (integrated locally) |
| N3 | pending | none | not run | not run (policy) | none (integrated locally) |
| C2 | pending | none | not run | not run (policy) | none (integrated locally) |
| N4 | pending | none | not run | not run (policy) | none (integrated locally) |
| R1 | pending | none | not run | not run | none |
| D1 | pending | none | not run | not run (policy) | none (integrated locally) |
| D2 | pending | none | not run | not run (policy) | none (integrated locally) |
| D3a | pending | none | not run | not run (policy) | none (integrated locally) |
| D3b | pending | none | not run | not run (policy) | none (integrated locally) |
| D4a | pending | none | not run | not run (policy) | none (integrated locally) |
| D4b | pending | none | not run | not run (policy) | none (integrated locally) |
| R2 | pending | none | not run | not run | none |
| L2 | pending (live) | none | not run | not run (policy) | none |
| L3 | pending (live) | none | not run | not run (policy) | none |
| E1 | pending (provisional) | none | not run | not run (policy) | none |
| E3 | pending (provisional) | none | not run | not run (policy) | none (integrated locally) |
| E2 | pending (provisional) | none | not run | not run (policy) | none (integrated locally) |
| X1 | pending (provisional) | none | not run | not run (policy) | none (integrated locally) |
| R3 | pending | none | not run | not run | none |
| L4 | pending (provisional) | none | not run | not run (policy) | none |
| Final gate | pending | none | not run | not verified | none |

## L1 record

Owner, 2026-12-29:

- Supabase is upgraded. Whether the spend cap is off is not yet confirmed.
- Cloudflare is already on Workers Paid.
- Billing alerts are set. The amounts are not stated.
- Azure Translator is retired (N-29), so step 7 of L1 no longer applies.

Open: the production baseline. The chief of staff has no go-ahead to read production.

## Notes

- 2026-12-29: preflight passed. Batch 1 is N1 and D0, in worktrees under `/mnt/projects/redtape-wt/`.
- 2026-12-29: added chapter N4 (N-29, N-30). `TRANSLATION_ENGINE` is `llm`, but the `llm` claim takes only the tail
  lane. The scheduled run 52421834915 found ready card tasks, claimed none and reported 52 remaining.
- R1 also waits for S12 of `static-content-offload` (O-4), which failed on 2026-12-28.
