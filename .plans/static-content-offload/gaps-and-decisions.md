# Static content offload - gaps and decisions

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| D-5 | The API reads R2 and sets `Cache-Control`. The bucket is not public. | Matches `translation/services/read.py`. Keeps the bucket private. | S1, S2, S3, S4, S5, S6, S7 |
| D-6 | Interface strings and taxonomy labels stay in Postgres. | Small, re-seeded from git. Plan default. | S8 (deferred) |
| D-9 | `candidate_search_text.text` moves to R2. | The embed claim reads it. Keyword search keeps its tsvector columns. | S5, S9 |
| P-1 | The production backfill runs move to S12, after R1 deploys. | The pointer columns exist in production only after R1 deploys. | S9, S12, R1 |
| P-2 | S13 documentation ships before R1. | Docs ship with the code they describe. The runbook covers the cutover steps before they run. | S13, R1 |
| P-3 | Plan S12 splits. S12 is the live cutover. S14 is the contract code. R2 is the contract release. S15 is the live disk reclaim. | Column drops run on every API boot (`apps/api/scripts/start.sh`). The drop must wait for the backfill counts to match. | S12, S14, R2, S15 |
| D-8 | The compute is Nano. Move to Micro only if reducing the database size is unavoidable. | Owner answer, 2026-12-17. Reduction comes first. The limits are in `probes/out/result-note.md`. | S0, S12, S15 |
| D-13 | The organization is on the Free plan. The binding limits are the 500 MB organization quota and the 2 GB disk. | Owner answer, 2026-12-17. The owner runs everything on free plans. | S12, S13, S15 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| D-1 | Does "summaries" mean `kurztext`, `description_i18n` and the excerpts? | Product owner | S3, S6 | Yes, that reading holds. |
| D-2 | Which vector store is used at ten times the documents? | Owner, after S0 measures | none (outside this suite) | Keep pgvector. |
| D-3 | Excerpts: one bundle per candidate in R2, or keep them in Postgres? | Owner | S6 | Bundle in R2. |
| D-4 | Which document fields move? | Owner | S7 | Description and notes move. Title and slug stay. |
| D-7 | How is the bucket backed up? | Owner | S11, R1 | Second-bucket copy of kinds that cannot be re-fetched. The owner creates the second bucket. |
| D-10 | Retention windows for claims, mentions and edges. | Owner | S11 | The owner sets the values in S11. S11 ships the mechanism with no window set. |
| D-11 | Do the column drops ship in the first release or in a second release? | Owner | S14, R2 | Second release (R2), after the S12 gate passes. |
| D-12 | Which version tag does the release use? The repository has no `v*` tags. | Owner | R1, R2 | The chief of staff asks at the R1 gate. |
| D-14 | On the Free plan, embeddings in Postgres cannot reach ten times the current size. Which path: move embeddings out of Postgres, shrink them in Postgres, or move to a paid plan? | Owner | D-2, S12, S15 | none. The suite runs the reduction steps, and the ten-times target is recorded as out of reach on Free. |
| D-15 | The card list reads one excerpt bundle per card from R2, so a page costs N reads. Does the list keep a constant query count, or accept one read per card under a bounded read budget? | Owner, 2026-12-19 | S6b | Accept one read per card, and change the list contract to a bounded read budget. The metered ledger rows count toward the budget. The S6b test asserts the bound, not a constant count. |
| D-16 | Does the S9 backfill run for real by default, with `--dry-run` as opt-in? | Owner, 2026-12-19 | S9, S12 | Real run by default. `--dry-run` is opt-in. |
| D-17 | Does `verify_static_content` also fail on rows with no pointer, or only on a pointer whose blob is missing? | Owner, 2026-12-19 | S9, S12 | Both. It fails on unpointed rows as well as on broken pointers. |
| D-18 | When do the expand-step dual writes (inline column and pointer) end? | Owner, 2026-12-19 | R1, S10, S12, S14 | After the cutover, there are no dual writes. Dual writes stay for as long as the expand, backfill and cutover need. The contract code (S14) removes them and their expected failures in the S10 guard. The R1 gate checks each dual write against S10's expected failures, not for none. |
| D-19 | When the discovery budget is exhausted on the card list, does the page answer 503 or 200 with blank cards? | Owner, 2026-12-19 | S6b | 200 with blank descriptions. Blank cards are not an error. |
| D-20 | Do the residual readers (translation source, documents member excerpts, resolution summary packet, search refresh) move in S6b, or in a follow-up chapter? | Owner, 2026-12-19 | S6b, R1 | Widen S6b. Its touches cover the residual readers, and the search refresh attaches the pointer first. |
| D-21 | On a store failure, does a reader return a silent empty excerpt or fail the request? | Owner, 2026-12-19 | S6b, S12 | Silent empty excerpt. Operations watch the warning log for store failures. |
