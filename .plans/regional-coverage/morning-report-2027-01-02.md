# Morning report, 2027-01-02: regional coverage

## Short version

- E3, the source survey, is merged into `main`. PR #494 merged as `cc6973eb`.
- L2, the load of the federal level and all 16 states, has not started. Nothing was written to production.
- L2 waits for three things from you: the Supabase backup, the dashboard figures, and a decision on the govdata
  catalogue step. The first two are facts only you can read. The third is a decision.

## What was done overnight

| Item | Result |
| --- | --- |
| E3 merged into the loop | `1896244d`, `--no-ff`. Full gate `./ci.sh` exit 0 on that head. |
| Loop pushed | `d2cc3fe0` on `origin/feat/regional-coverage`. |
| PR #494, loop into `main` | Merged with `--merge` as `cc6973eb`. Its only check, Workers Builds, passed. |
| Run ledger | E3 row set to done. L2 row set to blocked. Notes added. Committed on `main`. |

The gate log is in `~/redtape-probes/regional-coverage/E3/gate-loop-merge.log`. It records API 3015 passed, 29
skipped and 2 xfailed. Discovery-ingest reports 2769 passed. The web checks passed.

## L2 preflight, read-only, 2027-01-01 22:33Z

| Check | Result |
| --- | --- |
| Production Alembic head equals the code head | Yes. Both are `20261231_item_search`. |
| Static offload S12, S14, R2 and S15 | Done. The static ledger records R2 released on 2026-12-30 (PR #490). |
| Backfill unit `redtape-s12-backfill` | Inactive. |
| Catalogue workflow on `main` | Reads `CATALOGUE_STATES` and `STATE_JURISDICTION_IDS`. The batch item holds `entries` and `source_paths`. |
| State region rows | 16 rows present. |
| Render `DOCUMENTS_SOURCE` is not `registry` | Not verified. Owner check. |
| Supabase backup from the last 24 hours | Not verified. Owner check. L2 stops here without it. |
| Cloudflare and Supabase dashboard figures | Not read. Owner check. |

Baseline figures:

- Database: 402,386,067 bytes.
- Discovery task counts per kind match the L1 baseline, so no task has run since L1.
- Catalogue rows: govdata 920, pvog 1295 (federal only). No state rows yet.
- `service_requirement`: 0 rows.
- `discovery_document_candidate`: 5,017 rows.

## Decisions for you

1. **Backup.** Confirm that the Supabase dashboard shows a backup from the last 24 hours. Without it, L2 does not
   write.
2. **Dashboard figures.** Send the Cloudflare figures (R2 storage and operations, Browser Run, Workers AI) and the
   Supabase figures (disk, compute, egress). The chapter asks for these at the start and after each drain kind.
3. **Render.** Confirm that `DOCUMENTS_SOURCE` is not `registry`, and that the deployed commit is `cd22e4cd` or later.
4. **govdata catalogue step.** The catalogue workflow runs `govdata fetch` against `ckan.govdata.de`. E3 records that
   this host's `robots.txt` disallows every path, and its verdict is `reject`. Default: hold the step. Holding it
   needs a change to the workflow, which is code and goes through a pull request. I have not made that change.
5. **Monthly spend stop.** Default: billing alerts only, with no dollar figure set. If you want a figure, send it.
6. **Defaults to confirm.** Probe environment: read for the three chapter variables, for L2 only, with no value
   printed. Database stop: 4,000,000,000 bytes. `enrich_metadata` drain: no.

Reply with the backup confirmation and the govdata decision. L2 then starts at step 4, which pauses the schedules.
I report after each drain.

## Risks

- The code has no spend cap. The billing alerts are the only stop on spend.
- Enabling the catalogue workflow starts a weekly crawl of all 17 scopes. The govdata step in it is the one E3
  rejects (decision 4).

## Open items before L3

From the run ledger:

- The staleness budget and the refresh numbers.
- The D2 owner steps.
- The write-under-lock decision.
- The job-summary line.
- The size check in `store.py`.
- The `items embed` time budget.
- The describe guard rejection. One sample was seen, and the rule was not captured.

## Files

- `.plans/regional-coverage/run-ledger.md` on `main`: the E3 row, the L2 row and the notes above.
- `docs/discovery/source-survey.md` on `main`: the survey.
- `~/redtape-probes/regional-coverage/E3/gate-loop-merge.log`: the gate log.
