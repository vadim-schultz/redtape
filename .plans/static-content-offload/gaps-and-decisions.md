# Static content offload - gaps and decisions

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| D-5 | The API reads R2 and sets `Cache-Control`. The bucket is not public. | Matches `translation/services/read.py`. Keeps the bucket private. | S1, S2, S3, S4, S5, S6, S7 |
| D-6 | Interface strings and taxonomy labels stay in Postgres. | Small, re-seeded from git. Plan default. | S8 (deferred) |
| D-7 | No backup bucket for now. Automatic backups come with a paid plan. The S11 backup script stays unused until then. | Owner answer, 2026-12-21. The owner will not create a second bucket. | S11, R1 |
| D-9 | `candidate_search_text.text` moves to R2. | The embed claim reads it. Keyword search keeps its tsvector columns. | S5, S9 |
| D-10 | No retention windows are set. The mechanism ships with no window, and nothing sets one. | Owner answer, 2026-12-21: "do not set any retention limits for now". | S11 |
| D-12 | No version tag. The repository has no `v*` tags, and the R1 gate does not require one. | Owner answer, 2026-12-21: "we don't use any tags afaik". | R1, R2 |
| D-13 | The organization is on the Free plan. The binding limits are the 500 MB organization quota and the 2 GB disk. | Owner answer, 2026-12-17. The owner runs everything on free plans. | S12, S13, S15 |
| D-14 | Stay on the Free plan. Run the reduction steps now. If the target cannot be met, move to a paid plan. | Owner answer, 2026-12-21. | D-2, S12, S15 |
| D-8 | The compute is Nano. Move to Micro only if reducing the database size is unavoidable. | Owner answer, 2026-12-17. Reduction comes first. The limits are in `probes/out/result-note.md`. | S0, S12, S15 |
| D-22 | On an R2 outage, the search refresh fails and leaves the search row untouched, so the row is correct once R2 is back. | Owner answer, 2026-12-21: fail rather than write a degraded row. The owner expects R2 to be available. | S5, S6b |
| D-23 | On an R2 outage, a mention POST answers 503 and writes nothing. | Owner answer, 2026-12-21: an outage is an outage, so the write fails. The S6b round-2 test already pins this. | S6b |
| D-24 | On an R2 outage, translation completion hands the task back on any `ObjectStoreError`, including a missing bundle object. | Owner answer, 2026-12-21: fail transparently, as with an unreachable database. | S6b, S6c |
| D-25 | The "500 MB read-only" wording is accepted. Read-only on the free tier is acceptable. Production does not run yet, so this may change. | Owner answer, 2026-12-21. The wording check is closed. | S12, S13 |
| D-26 | The S9 backfill takes a total row limit (`--limit`). Batch size stays the per-commit control. | Chief of staff default, accepted by the owner, 2026-12-21. S12 starts with a small limit. | S9, S12 |
| D-27 | `verify_static_content --report` is not added. S12 uses the verify command's exit status and the documented count queries. | Chief of staff default, accepted by the owner, 2026-12-21. | S12, S13 |
| D-28 | Backup and sweep do not reserve from the R2 budget ledger. | Owner answer, 2026-12-21: "ignore the ledger". | S11, S12 |
| D-30 | The weekly backup schedule is off. Static content maintenance runs on demand only, and the backup needs the `STATIC_BACKUP_*` secrets. | Owner answer, 2026-12-21: disable the schedule; backups come with a paid plan. | S11, R1 |
| D-31 | The S3 migration downgrade loss is accepted: a downgrade drops the claim payload pointers. | Owner answer, 2026-12-21. | S3, R1 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| D-1 | Does "summaries" mean `kurztext`, `description_i18n` and the excerpts? | Product owner | S3, S6 | Yes, that reading holds. |
| D-2 | Which vector store is used at ten times the documents? | Owner, after S0 measures | none (outside this suite) | Keep pgvector. |
| D-3 | Excerpts: one bundle per candidate in R2, or keep them in Postgres? | Owner | S6 | Bundle in R2. |
| D-4 | Which document fields move? | Owner | S7 | Description and notes move. Title and slug stay. |
| D-11 | Do the column drops ship in the first release or in a second release? | Owner | S14, R2 | Second release (R2), after the S12 gate passes. |
| D-15 | The card list reads one excerpt bundle per card from R2, so a page costs N reads. Does the list keep a constant query count, or accept one read per card under a bounded read budget? | Owner, 2026-12-19 | S6b | Accept one read per card, and change the list contract to a bounded read budget. The metered ledger rows count toward the budget. The S6b test asserts the bound, not a constant count. |
| D-16 | Does the S9 backfill run for real by default, with `--dry-run` as opt-in? | Owner, 2026-12-19 | S9, S12 | Real run by default. `--dry-run` is opt-in. |
| D-17 | Does `verify_static_content` also fail on rows with no pointer, or only on a pointer whose blob is missing? | Owner, 2026-12-19 | S9, S12 | Both. It fails on unpointed rows as well as on broken pointers. |
| D-18 | When do the expand-step dual writes (inline column and pointer) end? | Owner, 2026-12-19 | R1, S10, S12, S14 | After the cutover, there are no dual writes. Dual writes stay for as long as the expand, backfill and cutover need. The contract code (S14) removes them and their expected failures in the S10 guard. The R1 gate checks each dual write against S10's expected failures, not for none. |
| D-19 | When the discovery budget is exhausted on the card list, does the page answer 503 or 200 with blank cards? | Owner, 2026-12-19 | S6b | 200 with blank descriptions. Blank cards are not an error. |
| D-20 | Do the residual readers (translation source, documents member excerpts, resolution summary packet, search refresh) move in S6b, or in a follow-up chapter? | Owner, 2026-12-19 | S6b, R1 | Widen S6b. Its touches cover the residual readers, and the search refresh attaches the pointer first. |
| D-21 | On a store failure, does a reader return a silent empty excerpt or fail the request? | Owner, 2026-12-19 | S6b, S12 | Silent empty excerpt. Operations watch the warning log for store failures. |
| D-29 | Your 2026-12-21 rule ("fail when R2 is unavailable, do not simulate correctness") covers the search refresh, the mention POST and completion (D-22 to D-24). Does it also reverse D-19 and D-21 for the card list, GET translation, documents and the summary packet? | Owner | S6b, S12 | No. Keep D-19 and D-21: a silent empty excerpt on read, and 200 with blank cards. |
