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
| D-15 | Each card reads one excerpt bundle, so a page costs one read per card. The list contract is a bounded read budget, and the metered rows count toward it. The test asserts the bound, not a constant query count. | Owner, 2026-12-19. Implemented in S6b round 1. | S6b |
| D-19 | When the discovery budget runs out on the card list, the page answers 200 with blank descriptions, not 503. | Owner, 2026-12-19. Implemented in S6b. | S6b |
| D-20 | The residual readers (translation source, documents member excerpts, resolution summary packet, search refresh) move into S6b. The search refresh attaches the pointer first. | Owner, 2026-12-19. Integrated at 03aeb61b. | S6b, R1 |
| D-21 | A store failure on a read returns a silent empty excerpt, and the warning log records it. Operations watch the log. | Owner, 2026-12-19. Implemented in S6b. | S6b, S12 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| D-1 | Does "summaries" mean `kurztext`, `description_i18n` and the excerpts? | Product owner | S3, S6 | Yes, that reading holds. |
| D-2 | Which vector store is used at ten times the documents? | Owner, after S0 measures | none (outside this suite) | Keep pgvector. |
| D-3 | Excerpts: one bundle per candidate in R2, or keep them in Postgres? | Owner | S6 | Bundle in R2. |
| D-4 | Which document fields move? | Owner | S7 | Description and notes move. Title and slug stay. |
| D-11 | Do the column drops ship in the first release or in a second release? | Owner | S14, R2 | Second release (R2), after the S12 gate passes. |
| D-16 | Does the S9 backfill run for real by default, with `--dry-run` as opt-in? | Owner, 2026-12-19 | S9, S12 | Real run by default. `--dry-run` is opt-in. |
| D-17 | Does `verify_static_content` also fail on rows with no pointer, or only on a pointer whose blob is missing? | Owner, 2026-12-19 | S9, S12 | Both. It fails on unpointed rows as well as on broken pointers. |
| D-18 | When do the expand-step dual writes (inline column and pointer) end? | Owner, 2026-12-19 | R1, S10, S12, S14 | After the cutover, there are no dual writes. Dual writes stay for as long as the expand, backfill and cutover need. The contract code (S14) removes them and their expected failures in the S10 guard. The R1 gate checks each dual write against S10's expected failures, not for none. |
| D-29 | Your 2026-12-21 rule ("fail when R2 is unavailable, do not simulate correctness") covers the search refresh, the mention POST and completion (D-22 to D-24). Does it also reverse D-19 and D-21 for the card list, GET translation, documents and the summary packet? | Owner | S6b, S12 | No. Keep D-19 and D-21: a silent empty excerpt on read, and 200 with blank cards. |
| D-32 | Ship R1 now: push `feat/static-content-offload`, open the pull request into `main`, and merge it. The merge ships the expand code, and `alembic upgrade head` runs on every API boot, so the six expand revisions reach production. | Answered by the owner, 2026-12-28: "merge now". Shipped as PR #484, merged at 8eef2864. | R1, S12 |
| D-33 | Production Render has the five `OBJECT_STORE_*` values (R1 precondition 1). Without them, four route groups answer 503. The release notes say they are set, because the discovery artifact store already reads them. | Owner checks Render | R1, S12 | Set. The owner checks the names on Render before the merge. |
| D-34 | Re-run the read-only S0 probe before R1 merges. The last figure is 418.0 MB on 2026-12-17, against the 475.0 MB soft limit. Growth was about 15 MB a day in December, while the drain ran. Above the soft limit, machine writes answer 507. | Answered by the owner, 2026-12-28: run the measurement after the merge. Ran 11 seconds after the merge: 423.6 MB, headroom 51.4 MB. See the ledger. | R1, S12 |
| D-35 | Grace period for `sweep_static_content.py --apply`. The floor is one day, and the sweep runs on demand only. | Owner | S11 apply (not R1) | 14 days. |
| D-36 | After S14 drops the inline columns, document description and notes, search text and excerpt bundles exist only in R2. No backup is configured (D-7, D-30), so they have no second copy. S14 sets these four to `refetchable=False` (S11b). | Owner | S14, R2 | Accept one copy in R2 until a paid plan. S14 sets the four flags. |
| D-37 | `candidate_translation` has a `title` column (300 characters) and a `description` text column in Postgres. The inventory does not list them, and the plan says translated text is already in R2. | Owner go-ahead for a read-only count | S12, R2 scope | Run a read-only count of non-null rows before R2. If any are populated, add them to the plan. |
| D-38 | `object_key()` and `KEY_PREFIX` in `app/features/translation/domain/translation_payload.py` have no callers (S1 follow-up). | Chief of staff default | none | Delete them in S14. |
| D-39 | After S14 drops a column, a NULL pointer means the source has no text, and the reader returns empty. A pointer that is set but whose blob is missing fails closed with the reader's missing-blob error. | Chief of staff default (2026-12-30; refined the same day, first version: fail closed on any NULL pointer) | S14, R2 | The S12 verify found zero unpointed rows in every column, so a row with text has a pointer. Keeps `test_missing_bundle_returns_empty_description_not_500`. |
| D-41 | `discovery_claim.payload` is not dropped in S14. S3 keeps the payload of `new_document` and `new_requirement` inline, with no pointer, and their payloads are live data (stage derivation and emit read them). Metadata claims keep the dual write until an owner decision moves the two inline kinds to blobs. | Chief of staff default (2026-12-30) | S14, R2 | Remove `discovery_claim` from the S14 revision set and from `DROPPED_COLUMNS`. The claim writer keeps its strict xfail mark. A later contract revision drops the column after option A (move the two kinds to blobs; widens S3 and S14). |
| D-42 | After S14 drops a source column, every S9 backfill that reads that source refuses to run. It raises a typed error that names the source, exits non-zero, and writes nothing. Its walk tests exclude that source, and each refusal has a negative test. | Chief of staff default (2026-12-30) | S14, R2 | Fail closed. The backfills are done (S12), so after R2 they are retired by refusal, not deleted. The excerpt refusal from slice 2 is the first case. |
| D-43 | A set pointer whose blob is missing maps to HTTP 503 on the static read paths, the same response as an R2 outage (S6c). The body names no internal detail, and the error is logged. | Chief of staff default (2026-12-30) | S14 | Keeps one fail-closed response for unreadable static content. |
| D-44 | Each PVOG upsert reads its record back through the pointer (one R2 GET per PVOG row). Accepted for now. | Chief of staff default (2026-12-30) | S14, R2 | The R2 release notes report the GET count per run, so the cost can be checked against the D-15 read budget. |
| D-45 | `fanout` keeps the steckbrief fallback, but it reads the record through the pointer, not the dropped column: `steckbrief_key or steckbrief_key(record)`. This preserves enrich behaviour for rows whose stored key is NULL. | Chief of staff default (2026-12-30) | S14 | Behaviour-preserving. A fallback that reads the pointer is allowed. Restores the two-arm branch that slice 3 had removed. |
| D-40 | `documents/services/document_links.py` reads `description_i18n` and notes directly, with no pointer read. S14 adds the pointer read through a Litestar DI provider for the static reader. | Chief of staff default (2026-12-30) | S14 | Add the pointer read and the DI provider in S14, with a happy and a negative test. |
