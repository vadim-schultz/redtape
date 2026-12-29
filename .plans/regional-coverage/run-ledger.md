# Regional coverage - run ledger

No chapter has run.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| N1 | pending | none | not run | not run (policy) | none (integrated locally) |
| N5 | pending | none | not run | not run (policy) | none (integrated locally) |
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

- Supabase is upgraded. The spend cap is **on** (the default). L1 requires it off, so L1 is not done.
- Cloudflare is already on Workers Paid.
- Billing alerts are set. The amounts are not stated.
- Azure Translator is retired (N-29), so step 7 of L1 no longer applies.

Baseline, read-only, 2026-12-29 11:09Z (`~/redtape-probes/regional-coverage/L1/baseline.txt`):

- Database 450,022,547 bytes. The soft limit of the code is 475,000,000 bytes.
- `catalogue_service`: govdata 920, pvog 1295. Candidates: 5,017.
- `discovery_task` completed / failed: fetch_url 2150 / 1101, enrich_metadata 2211 / 0, harvest_payload 1303 / 0,
  capture_screenshot 1152 / 129, render_page 1446 / 566, llm_extract 1984 / 754.
- `translation_task`: 52 candidate tasks pending and ready, all re-translations (priority 10000 to 11000). No upgrade
  task is pending. Snapshot tasks: 3108 completed, 36 failed.
- `https://redtape-api.onrender.com/health`: `{"status":"ok"}`, HTTP 200. Repository variables: `TRANSLATION_ENGINE`
  is `llm`; every schedule variable is `enabled`.

## Notes

- 2026-12-29: preflight passed. Batch 1 is N1 and D0, in worktrees under `/mnt/projects/redtape-wt/`.
- 2026-12-29: added chapter N4 (N-29, N-30). `TRANSLATION_ENGINE` is `llm`, but the `llm` claim takes only the tail
  lane. The scheduled run 52421834915 found ready card tasks, claimed none and reported 52 remaining.
- R1 also waits for S12 of `static-content-offload` (O-4), which failed on 2026-12-28.
- 2026-12-29: added chapter N5, the translation claim fix (owner request). N4 keeps the Azure removal.
