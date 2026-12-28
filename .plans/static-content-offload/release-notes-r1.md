# Static content offload: release R1, expand step

## What this release does

It moves static payloads from Supabase Postgres to Cloudflare R2. Each payload is stored once as a content-addressed blob, and the row keeps a pointer: `storage_key`, `content_sha256` and `size_bytes`. The payloads are catalogue payloads, claim payloads, resolution decision evidence, search text, document description and notes, and candidate excerpts.

This is the expand step. The old inline columns stay, and they are still written, so rollback and old readers keep working. Readers prefer the pointer and fall back to the column. No upgrade drops a column. The production backfill (S12), the contract step (R2) and the disk reclaim (S15) come later.

## Behaviour changes

- **R2 not configured:** these routes answer 503 and write nothing: resolution claim and complete, the embedding completion route, candidate mention recording, and the catalogue batch.
- **Database above `DB_SOFT_LIMIT_BYTES`:** the machine write routes answer 507. This existed before this release.
- **Search refresh with R2 down:** the refresh fails, the search row keeps its previous text, and the write answers 503 (D-22).
- **Mention recording with R2 down:** answers 503 and writes nothing (D-23).
- **Translation completion with R2 down:** hands the task back on any object-store error, including a missing bundle object (D-24). Snapshot completion does the same.
- **Translation-stored subscribers:** an object-store error propagates, so the request fails and the stored translation is rolled back (S6d). Other subscriber errors are logged, as before.
- **Replaced translation objects:** deleted only after the outermost commit. A savepoint release does not delete them (S6d).
- **Card list, GET translation, document pages and the resolution summary packet with R2 down:** the excerpt reads as empty, a warning is logged, and the page still answers 200 (D-21). The warning text is `excerpt bundle unreadable`. Watch for it.
- **Card list with the discovery budget exhausted:** answers 200 with blank descriptions (D-19).

## Migrations

Six revisions. Each upgrade adds columns. No upgrade drops a column; the drops are all in `downgrade()`.

- `20261217_static_catalogue`
- `20261217_static_claim`
- `20261217_static_resolution`
- `20261217_static_search_text`
- `20261217_static_document_text`
- `20261218_static_excerpt_bundle`

`alembic upgrade head` runs on every API boot. A downgrade drops the pointer columns. For `discovery_claim.payload_pointer`, a downgrade loses the pointer to the claim payload. The owner accepted this (D-31).

## Commands and jobs

- `python -m scripts.backfill_static_{catalogue,claims,resolution,search,excerpts,documents}`: flags `--dry-run`, `--after`, `--limit`, `--batch-size`. Exit 0 when the run finishes, 2 when it stops early.
- `python -m scripts.backfill_search`, `backfill_translations`, `backfill_search_locale`, `backfill_snapshot_translations`, `upgrade_tail_translations`: exit 2 on any stop.
- `python -m scripts.verify_static_content`: exit 1 on failure. It has no options.
- `scripts/sweep_static_content.py`: needs `--listing` and `--grace-days`. `--apply` is off by default, so the default run deletes nothing. The sweep plans deletions only under the static-kind prefixes (S11b).
- `scripts/static_content_backup.py`: needs the `STATIC_BACKUP_*` environment variables.
- `.github/workflows/static-content-maintenance.yml`: no schedule (D-30). Both jobs run on demand. The backup needs the `STATIC_BACKUP_*` secrets.

The operator runbook is `docs/operations/static-content-runbook.md`. The deployment checklist is `docs/operations/deployment-checklist.md`.

## Settings

Nothing needs to be set before merging. The five object store values, the database URL and the database size limit already exist in production, because the discovery artifact store and the existing workflows use them. Static content uses the same bucket under its own key prefixes.

| Setting | Where | Status |
|---|---|---|
| `OBJECT_STORE_ENDPOINT_URL`, `OBJECT_STORE_REGION`, `OBJECT_STORE_BUCKET`, `OBJECT_STORE_ACCESS_KEY_ID`, `OBJECT_STORE_SECRET_ACCESS_KEY` | Render API environment | Already in place. The discovery artifact store reads them, and `docs/operations/deployment-checklist.md` documents them. |
| The same five | GitHub Actions secrets | Already in place. `discovery-storage-probe.yml` reads them. |
| `DATABASE_URL` | Render and GitHub Actions | Already in place. |
| `DB_SOFT_LIMIT_BYTES` | Render API environment | Already in place (default 475,000,000). |
| `STATIC_BACKUP_*` | GitHub Actions secrets | Not set, by decision (D-7). The backup job runs on demand only. |

These are key names only. No values appear in this document. If the four route groups in the behaviour list answer 503 after the deploy, check the five Render values first.

## Decisions

Full record: `.plans/static-content-offload/gaps-and-decisions.md`. The decisions that change behaviour in this release are D-5 to D-9, D-14, D-15 to D-24, D-26, D-27 and D-30 to D-31.

- **D-7:** the backup bucket is deferred to a paid plan.
- **D-30:** the weekly backup schedule is off. The backup runs on demand only.
- **D-31:** the S3 migration downgrade loss is accepted.

## Chapters in this release

| Chapter | Merge | Summary |
|---|---|---|
| S1 | d909cac1 | Store, pointer type, content keys |
| S2 | 9e77c043 | Catalogue payload to R2 |
| S3 | d9aa0605 | Claim payload to R2 |
| S4a | 1fe25517 | Resolution object store wiring |
| S4 | 75b058aa | Decision evidence blobs |
| S5a | d2e9eaba | Search text object store wiring |
| S5 | 58350eaf | Search text to R2 |
| S6 | d1a48f23 | Excerpt bundle write side |
| S6b | 03aeb61b | Excerpt readers, two rounds |
| S6c | 0d93e119 | Fail closed on an R2 outage |
| S6d | 0e0e9810 | Deferred deletes and subscriber failures |
| S7 | c3a90f07 | Document description and notes to R2 |
| S9 | d54c1b9e | Backfill and verify scripts |
| S9b | 3d5bff4d | Backfill row limit and exit codes |
| S10 | 65a36bb8 | Writer guard |
| S11 | 91222eff | Sweep, read cache, backup |
| S11b | 979c32ed | Sweep prefixes for the six static kinds; `discovery/` stays |
| S13 | e726c887 | Runbook and checklists |
| backfill fix | e4ee72d0 | Backfill exits 2 on an early stop |

S8 is deferred (D-6). S12, S14, S15 and R2 come after this release.

Also in this PR: the weekly backup schedule removed (D-30), the runbook exit status correction (`e94d20a4`), and the decision answers in the plan documents.

## Verification

Each chapter passed its own gate, and each merged head passed a gate in a clean worktree. The ledger records every gate line, with the exit code read from the log. The loop head that this PR pushes passed `./ci.sh` before the push.

## Not in this release, and follow-ups

- **Production backfill:** S12. It needs this release deployed, the owner's database credentials, and the owner's decisions on the first backfill batch.
- **Contract and reclaim:** S14, R2 and S15.
- **Lenient readers (D-29):** still open. Card list, GET translation, document pages and the summary packet show empty excerpts when R2 is down. The owner has not decided whether they should fail.
- **Requeue after an outage:** a requeue read that fails after `complete_task` fails the request. No partial state remains.
- **Orphan blobs:** a rolled-back subscriber savepoint can leave a replaced object in R2. The sweep reclaims it after the grace period.
- **Missing bundle object:** the task is handed back without counting an attempt, so it can loop with no cap. Alert on task age.
- **Plain object-store errors from subscribers:** answer HTTP 500, not 503.
- **Backfill on a missing bundle:** `backfill_search` stops with a traceback, and its batch rolls back.
- **Backfill `--limit` equal to the pending count:** exits 2 with `stopped=limit`, though nothing remains.
- **Backup kinds:** resolved in S11b. The backup reads the same pointer sources as the sweep. The backup stays off until a paid plan (D-7, D-30).
