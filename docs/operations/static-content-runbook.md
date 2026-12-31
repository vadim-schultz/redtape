# Static content runbook

This runbook covers the move of static content from Supabase Postgres to Cloudflare R2. An operator runs the move in
five steps: expand, backfill and verify, contract, reclaim, and the cutover record. The sweep, the retention windows and
the bucket backup run beside them. Each step names its command and its expected output. Stop at any stop condition in
the last section.

Status: this runbook ships before the release that it describes. Steps that are not yet shipped are marked
**Not yet shipped**. Read the mark before you run a step.

## Purpose

Postgres on Supabase must stay small and transactional. Static payloads move to R2. Postgres keeps one pointer row for
each payload. The pointer holds the storage key, the content hash and the size.

This runbook covers:

- the storage limits that bind the move (Limits);
- the expand release, the live backfill and verify, the contract release and the disk reclaim;
- the orphan sweep, the retention windows and the bucket backup;
- the stop conditions.

Run the commands from `apps/api` with `uv run`, unless a step says otherwise. The backfill and verify commands use the
module form, `python -m scripts.<name>`. The sweep and the backup use the script form, `python scripts/<name>.py`, as
the workflow runs them. Never print an environment value. Never write one into a file in this repository.

## Limits

These limits were read on 2026-12-19. Vendor pages change. Check them again before each cutover step that relies on
them.

### Vendor limits

| Service and plan | Vendor statement | Source, read 2026-12-19 |
| --- | --- | --- |
| Supabase, Free plan | The disk is a fixed 2 GB. | [Database size](https://supabase.com/docs/guides/platform/database-size) |
| Supabase, Free plan | At 95 percent disk usage, Supabase puts the database into read-only mode. If the disk becomes full, Postgres shuts down until the project upgrades. | Same page |
| Supabase, all plans | The page states that the 500 MB database size quota does not trigger read-only mode. The quota is an organization billing quota. Requests over the plan quota get HTTP 402 under a Fair Use restriction. The page was read through a summary. The owner checks the wording against the page. | Same page |
| Cloudflare R2, Free tier, Standard storage only | 10 GB-month of storage a month. 1 million Class A operations a month. 10 million Class B operations a month. Egress is free. | [R2 pricing](https://developers.cloudflare.com/r2/pricing/), page dated 2026-12-15 |
| R2 operation classes | Class A includes PutObject, CopyObject and ListObjects. Class B includes GetObject and HeadObject. | Same page |
| R2 above the free tier | Class A costs $4.50 per million operations. Class B costs $0.36 per million operations. Standard storage changes from $0.015 to $0.0185 per GB-month for new pay-as-you-go subscriptions from 2027-01-01. | Same page |
| R2 object limits | A single-part upload is limited to 5 GiB. An object key is limited to 1,024 bytes. Object metadata is limited to 8,192 bytes. | [R2 limits](https://developers.cloudflare.com/r2/platform/limits/), page dated 2026-12-15 |
| R2 writes to one key | One write a second to the same key. A higher rate returns HTTP 429. | Same page |

### Owner decisions

- **D-13 (owner answer, 2026-12-17).** The organization is on the Free plan. The binding limits are the 500 MB
  organization quota and the 2 GB disk.
- **D-14 (open).** On the Free plan, embeddings in Postgres cannot reach ten times the current size. The owner chooses a
  path. The move does not decide it.

### Open for the owner

- The 500 MB read-only figure in earlier notes. The deployment checklist says that Supabase goes read-only at 500 MB.
  The vendor statement above does not confirm that. The owner confirms which limit applies before a step relies on it.

### Repository caps

The API sets no cap on R2 operations or stored bytes. Spend stops are the provider quotas and billing alerts; see the [deployment checklist](deployment-checklist.md).

## Expand step (R1)

**Not yet shipped.** Release R1 adds the pointer columns, the writers that put a blob and then commit its pointer, and
the readers that prefer the pointer. R1 drops no column. The API runs `alembic upgrade head` on every boot
([start.sh](../../apps/api/scripts/start.sh)). A column drop in the same release would run before the backfill.

1. The chief of staff deploys R1.
2. Check the Alembic head on production. Run the commands with the production `DATABASE_URL` in the environment.

   ```bash
   cd apps/api && uv run alembic heads
   cd apps/api && uv run alembic current
   ```

   Expected: `alembic heads` prints one line that ends in `(head)`. `alembic current` prints one line with the same
   revision and `(head)`.

3. Run the [discovery storage probe](../../.github/workflows/discovery-storage-probe.yml) against R2. Expected: the run
   ends with success. Record the run id.

Stop when `alembic heads` prints more than one head, when `alembic current` shows a revision other than the R1 head, or
when the storage probe fails.

## Backfill and verify (S12)

The backfill writes a blob and a pointer for each existing row. The verify command checks that every pointer resolves to
a blob with the same hash, and that no moved row lacks a pointer. Run one column at a time, in the order below.

| Script (module under `apps/api`) | Moved column |
| --- | --- |
| `scripts.backfill_static_catalogue` | Catalogue source record and source description |
| `scripts.backfill_static_claims` | Metadata claim payloads |
| `scripts.backfill_static_resolution` | Resolution evidence and verdict |
| `scripts.backfill_static_search` | Search text |
| `scripts.backfill_static_excerpts` | Excerpt bundle of each candidate |
| `scripts.backfill_static_documents` | Document descriptions and requirement notes |

Each script takes `--dry-run`, `--after <row id>` and `--batch-size <n>`. The default batch size is 200 rows per commit.
The existing search backfills, `scripts.backfill_search` and `scripts.backfill_search_locale`, take their own options.
Run `--help` on each before you use it.

1. Verify before the backfill, and record the starting counts.

   ```bash
   cd apps/api && uv run python -m scripts.verify_static_content
   ```

   Expected: one line for each moved column, in the form `<column> pointers=<n> missing_blob=<n> hash_mismatch=<n>
   unpointed=<n> ok|FAIL`. Before the backfill, `unpointed` is above zero and the line ends in `FAIL`. The exit status is
   `1`. This result is expected at this step.

2. Dry run each script. A dry run writes nothing.

   ```bash
   cd apps/api && uv run python -m scripts.backfill_static_catalogue --dry-run
   ```

   Expected: one line for each source, in the form `<source> pending=<n>`. Record the counts. Stop when `pending=0`
   for a column that held data at the baseline measure.

3. Run the first real batch of one column with a small commit size.

   ```bash
   cd apps/api && uv run python -m scripts.backfill_static_catalogue --batch-size 10
   ```

   Expected: one line for each source, in the form `<source> processed=<n> stopped=finished last_id=<row id>; resume
   with --after <row id>`. The script has no option for a total row limit. `--batch-size` sets the size of each commit,
   not the size of the run.

4. Verify the column that you just ran. Its `missing_blob` and `hash_mismatch` counts must be `0`. The other columns
   still show `unpointed` counts above zero.

5. Run the full backfill for each remaining column, one column at a time.

   ```bash
   cd apps/api && uv run python -m scripts.backfill_static_claims
   ```

   The exit status is `0` when a run finishes and `2` when it stops early. Read the `stopped=` field of each line to see
   why it stopped. `stopped=finished` means that the column is done. Any other value is a stop. Record the `last_id`.
   Resume with `--after <last_id>` only after the cause is cleared. See the stop conditions.

6. Dry run each script again. Expected: `pending=0` for every source.

7. Verify all columns.

   ```bash
   cd apps/api && uv run python -m scripts.verify_static_content
   ```

   Expected: every line ends in `ok`, with `missing_blob=0 hash_mismatch=0 unpointed=0`. The exit status is `0`.

8. Check the readers. The chief of staff compares the text that readers return for a sample of candidates and documents,
   before and after the backfill. Record the sample and the result.

9. Record the cutover record: the counts, the last ids, and the output of the verify command in step 7.

## Contract step (R2)

**Not yet shipped.** Release R2 carries the code that drops the columns that hold bytes. The drops run only after step 7
of the backfill exits `0` and the reader check of step 8 passes.

1. Confirm that the cutover record holds the verify output of step 7, with exit status `0`.
2. The chief of staff deploys R2.
3. Check the head on production.

   ```bash
   cd apps/api && uv run alembic current
   ```

   Expected: one line with the R2 head and `(head)`.

Stop when the verify output differs from the recorded output of step 7. Run the backfill and the verify again before you
deploy R2.

After R2 deploys, the backfill scripts for the dropped columns exit `3` and write nothing. Each names the dropped
column on stderr. Until S17 deploys, `scripts.backfill_static_claims` still walks rows, because its column is kept. S17
drops that column too, and the claim backfill then exits `3` as well (see Claim payloads (S17)).

**Downgrade.** A downgrade past the contract revision re-creates each dropped column empty. The bytes stay in R2, and
the pointer columns keep their values. The inline columns do not refill from R2, so an older release reads empty
columns until someone restores them. Take a downgrade past R2 only with that in mind.

## Translated description (S16)

The translated card description is read from its object. The title stays in `candidate_translation`. The contract
revision `20261230_contract_translation` drops `candidate_translation.description`. Its downgrade re-creates the column
empty, and the bytes stay in R2.

Before R2, the chief of staff runs the read-only verifier against production. The implementer does not run it.

```bash
cd apps/api && uv run python -m scripts.verify_translation_description
```

The verifier selects the index rows in pages, reads each object once, and prints counts only:

```text
rows=<n> mismatches=<n> missing=<n>
```

| Exit | Meaning | Action |
| --- | --- | --- |
| `0` | Both counts are zero. | Record the counts in the run ledger. Continue to R2. |
| `1` | A mismatch or a missing object. | Stop. Do not release R2. |
| `2` | The database or the object store could not be read. No counts. | Stop. Fix the access, then run the verifier again. |

An object that is absent or is not a payload counts as missing. The verifier runs only `SELECT` statements in a read-only
transaction.

After R2 deploys, check the head and the column. Both checks are read-only.

```bash
cd apps/api && uv run alembic current
```

Expected: one line with `20261230_contract_translation (head)`.

```sql
SELECT column_name FROM information_schema.columns
WHERE table_name = 'candidate_translation' AND column_name = 'description';
```

Expected: no rows.

**Public response change (D-54, D-55).** `GET /candidates/{id}/translation` answers `503` for a missing object and for an
object that is not a payload. It answered `404` before. The body is the generic 503 body, and the key appears only in the
server log. The list and detail readers of candidates and documents answer the same `503` for a translated card whose
object cannot be read.

**Downgrade.** A downgrade past `20261230_contract_translation` re-creates `candidate_translation.description` empty. The
title and the pointer columns keep their values. The bytes stay in R2. The older release reads empty descriptions until
the text is restored.

## Claim payloads (S17)

**Not yet shipped.** The contract revision `20261231_contract_claim_payload` drops `discovery_claim.payload`. Every claim
keeps its payload in R2, behind `payload_pointer`. Run steps 1 to 4 before the S17 release deploys, while the column still
exists. The backfill and the verifier refuse after the drop, with exit `3`.

1. Count the claims with no pointer. This query is read-only. Record the counts in the run ledger.

   ```sql
   SELECT kind, count(*) FROM discovery_claim
   WHERE coalesce(jsonb_typeof(payload_pointer), 'null') = 'null' GROUP BY kind;
   ```

2. Dry-run the backfill. It counts the pending rows and writes nothing. The count matches step 1.

   ```bash
   cd apps/api && uv run python -m scripts.backfill_static_claims --dry-run
   ```

3. Run the backfill. Each row writes its blob, then its pointer, in one batch commit. A run that stops at a limit or at
   the R2 cap prints the id to resume after. Pass it with `--after`.

   ```bash
   cd apps/api && uv run python -m scripts.backfill_static_claims --limit 1000
   ```

   | Exit | Meaning | Action |
   | --- | --- | --- |
   | `0` | Every pending row has a pointer. | Continue to step 4. |
   | `2` | A limit or the R2 cap stopped the run. The line names the resume id. | Run again with `--after <id>`. |
   | `3` | The inline column is gone. Nothing was written. | Stop. Check the release state. |

4. Run the verifier. It is read-only, and it prints counts only.

   ```bash
   cd apps/api && uv run python -m scripts.verify_claim_payloads
   ```

   The line reads `claims=<n> pointed=<n> null_pointer=<n> missing_blob=<n> hash_mismatch=<n> inline_mismatch=<n>
   stage_mismatch=<n> verdict=<ok|FAIL>`.

   | Exit | Meaning | Action |
   | --- | --- | --- |
   | `0` | Every count that must be zero is zero (D-51, D-52). | Record the counts. Continue to the release. |
   | `1` | A row has no pointer, a blob is missing or differs, or a blob does not match its inline payload. | Stop. Do not release S17. |
   | `3` | The inline column is gone. | Stop. Check the release state. |

5. Release S17 through the release flow. The start script runs the migrations, so the drop runs when the new instance starts.
   The drop refuses while any claim has no pointer. A claim that an older instance wrote after step 4 is one such claim.
   The migration then fails, the column stays, and the release does not complete. Run steps 3 and 4 again, then release
   again. After it deploys, check the head and the column. Both checks are read-only.

   ```bash
   cd apps/api && uv run alembic current
   ```

   Expected: one line with `20261231_contract_claim_payload (head)`.

   ```sql
   SELECT column_name FROM information_schema.columns
   WHERE table_name = 'discovery_claim' AND column_name = 'payload';
   ```

   Expected: no rows.

**Downgrade.** A downgrade past `20261231_contract_claim_payload` re-creates `discovery_claim.payload` empty. The blobs stay
in R2 and the pointers keep their values. An older release reads an empty inline payload for every claim kind, so take a
downgrade past this revision only with that in mind.

## Reclaim (S15)

**Not yet shipped.** Deleting rows does not shrink the disk. Postgres keeps the freed space in the table files until the
table is rewritten. Run the reclaim after R2 deploys.

1. Check that free disk covers the size of the table before you start. The Free plan disk is 2 GB. See Limits.
2. Rewrite one table at a time with `VACUUM FULL` or `pg_repack`.
3. After each table, record its size.
4. The chief of staff runs the measure probe again and records the new figures.

Stop when free disk does not cover the size of the table.

## Sweep

The sweep deletes orphan blobs. An orphan is a blob that no pointer references, and that is older than the grace period.
The sweep runs from the job `sweep` of [static-content-maintenance.yml](../../.github/workflows/static-content-maintenance.yml).
That job runs on demand only.

The sweep never lists the bucket itself. The API object store port has no list operation. An operator writes a listing
file first, with the object store credentials in the environment:

```bash
aws s3api list-objects-v2 --endpoint-url "$OBJECT_STORE_ENDPOINT_URL" --bucket "$OBJECT_STORE_BUCKET" \
  --query 'Contents[].{key: Key, size: Size, last_modified: LastModified}' --output json \
  | jq -c '(. // [])[]' > listing.jsonl
```

Run the sweep with the same file:

```bash
cd apps/api && python scripts/sweep_static_content.py --grace-days 7 --listing listing.jsonl
```

Expected: the run prints the plan and deletes nothing. Add `--apply` only when the plan matches the orphans that you
expect.

Rules:

- `--grace-days` must be at least 1.
- Do not run `--apply` until the pointer coverage check of the cutover passes. A pointer column that the sweep does not
  list lets the sweep delete a blob that a row still references.
- A backup copy of a deleted orphan stays in the backup bucket. The owner decides whether the sweep deletes backup
  copies too (D-7). This is open.

## Retention windows

Claims, mentions and edges each have a retention window, the age after which a row is pruned. The service default is
unset for all three. With no window set, the retention run deletes no row from these tables.

No setting or command sets a window yet. Setting a window is an owner decision (D-10). Fetch logs and events keep their own
retention, set by `event_retention_days` in `apps/api/app/config.py`.

## Backup

The backup copies the blobs that cannot be fetched again to a second bucket. These are the pointer sources that the
sweep's source list marks as not refetchable in `apps/api/scripts/sweep_static_content.py`. Discovery artifacts and the
catalogue source record are examples.

- Reads go to the primary bucket. Writes go only to the backup bucket. The run refuses to start when the backup bucket
  is the primary bucket.
- The backup reads these environment values: `STATIC_BACKUP_ENDPOINT_URL`, `STATIC_BACKUP_BUCKET`,
  `STATIC_BACKUP_ACCESS_KEY_ID` and `STATIC_BACKUP_SECRET_ACCESS_KEY`. Set them in the environment. Never write them into a
  file in the repository.

  ```bash
  cd apps/api && python scripts/static_content_backup.py
  ```

  Expected: the run copies each blob that the primary holds. The exit status is `1` when a pointer has no blob on the
  primary bucket.

- [static-content-maintenance.yml](../../.github/workflows/static-content-maintenance.yml) runs the backup weekly, on
  Sunday at 02:00 UTC. The schedule runs from the default branch only. The job also runs on demand.
- The backup and the sweep hold no budget. The R2 free-tier allowances in Limits apply to their
  operations.
- The owner creates the second bucket (D-7).

## Stop conditions

Stop at any of these conditions. Record the step, the output and the last id. Do not continue until the cause is cleared.

| Condition | Where you see it | Action |
| --- | --- | --- |
| More than one Alembic head, or a head that is not the R1 head | `alembic heads` or `alembic current` | Stop before the backfill. |
| The storage probe fails | The `discovery-storage-probe.yml` run | Stop before the backfill. |
| A dry run shows `pending=0` for a column that held data at the baseline | Dry run output | Stop. Find out why before you continue. |
| `stopped=object_store_unavailable` at an R2 cap | Backfill output | Stop. At an R2 cap, the API answers `503` and writes nothing. The owner decides on any cap change. Resume with `--after <last_id>` when the cap or the period changes. |
| Verify exits `1` | Verify output | Stop. Do not run the contract step. |
| Verify shows a non-zero `hash_mismatch` | Verify output | Stop. Do not run the contract step. |
| Readers return different text for the sample | Reader check | Stop. Do not run the contract step. |
| Translated description verify exits `1` or `2` | Verifier output | Stop. Do not release R2. |
| The sweep plan lists a key that a pointer references | Sweep plan | Stop. Do not run `--apply`. |
| A retention window is set without an owner decision | Configuration | Stop. The owner decides the window (D-10). |
