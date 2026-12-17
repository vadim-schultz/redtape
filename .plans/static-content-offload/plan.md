# Plan: move static content from Supabase Postgres to Cloudflare R2

## Context

Postgres on Supabase (Nano compute) must stay small and transactional. It will carry the social layer, which writes often. Static content must live in R2, as the screenshots, snapshots and translated text already do.

The repo knows its limits. `DB_SOFT_LIMIT_BYTES` is 475 MB, because Supabase goes read-only at 500 MB (`docs/operations/deployment-checklist.md:98`). The last measurement is 264.7 MB with 4,918 candidates (2026-12-07, `.plans/document-resolution/probes/out/baseline-2026-12-07.json`). The target is about ten times more documents.

**Result to reach:** every static payload has its bytes in R2 and a pointer row in Postgres. Every drain and route that writes such a payload writes R2 first. The columns that held the bytes are dropped, and the disk space is returned.

**Four findings that change the scope**

1. **The blob move alone does not reach 10x.** `candidate_embedding` held 20,804 rows at baseline (`halfvec(1024)`, about 2 KB each, plus an HNSW index that stores the vectors again). At ten times the documents and seven locales this is more than one GB. It must stay in Postgres (pgvector search), so it needs its own decision (D-2). This is an estimate. Chapter S0 measures it.
2. **Translations, snapshots and screenshots are already in R2.** `candidate_translation`, `snapshot_translation` and `discovery_artifact` hold pointers only (`apps/api/app/models/translation.py`, `snapshot_translation.py`, `discovery/discovery_artifact.py`). The static text that is still in Postgres is listed below.
3. **There is no "summary" column.** The summary-like texts are `kurztext` (up to 5,000 characters, in `discovery_claim.payload`), `catalogue_service.description_i18n` and the mention excerpts. D-1 asks you to confirm.
4. **Deleting data does not shrink the disk.** Supabase documents that disks do not shrink after deletes. Postgres reuses the freed space, but the files stay large until `VACUUM FULL` or a rewrite. Supabase's own docs also disagree on what triggers read-only mode (500 MB of data, or 95% of disk). S0 and S12 handle both.

## Inventory: static content still in Postgres

| # | Content | Column | Writer (route and drain) | Readers | Target |
|---|---------|--------|--------------------------|---------|--------|
| 1 | Source record per catalogue row | `catalogue_service.raw_payload` (JSONB) | `POST /catalogue/batch`: `catalogue refresh`, `pvog run`, `govdata run`, `enrich_metadata` | `fanout.py` (steckbrief key), `services/machine.py:101` | Blob. Keep a `steckbrief_key` column. |
| 2 | Source description | `catalogue_service.description_i18n` | same | `emit`, cards | Blob. Keep `title_i18n` (listing, slugs). |
| 3 | Summary text | `discovery_claim.payload` for `metadata` claims (`kurztext`, `description_i18n`) | `POST /claims`: `fim enrich`, `leika enrich` | emit and promotion | Blob. Keep kind, entity, confidence, pointer. |
| 4 | Page excerpts and conditions | `discovery_candidate_mention.excerpt`, `discovery_candidate_edge.excerpt`, `condition` | `POST /mentions`, `/edges`: `llm_extract` | card description, search-text build, links, neighbours | One blob bundle per candidate (D-3). |
| 5 | Search text | `candidate_search_text.text` | `complete` on `/search`, `backfill_search*` | embed claim (`search/repositories/embedding.py:32`) | Blob. Keep `tsv_native`, `tsv_simple`, `content_hash` (keyword search reads only these). |
| 6 | Resolution evidence and LLM verdict | `resolution_decision.evidence`, `.adjudication` (JSONB) | `POST /resolution/complete`: `resolve drain` | `resolution/services/apply.py:38` | Blob per decision. Keep scores and ids. |
| 7 | Document description and requirement notes | `document.description_i18n`, `document_requirement.notes_i18n` | promotion, suggestion handlers | `document_cards.py:96`, `document_links.py:48` | Blob (D-4). Keep `title_i18n` and `slug`. |
| 8 | Interface strings, taxonomy labels | `ui_translation.value`, `category.name_i18n`, `.description_i18n` | `scripts/seed_i18n.py`, taxonomy contract loader (from git) | web, taxonomy service | No change by default (D-6). Small, re-seeded from git. |

**Stays in Postgres on purpose:** queues (`*_task`), `suggestion`, `suggestion_vote`, `suggestion_event`, `document`, `document_alias`, `document_group`, `document_member`, `discovery_entity`, `discovery_event`, fetch log, budget ledger, index and pointer rows, `candidate_embedding`, and the two `tsvector` columns.

**Already in R2, no change:** translated card text, translated snapshot blocks, page snapshots, screenshots.

## Writer map: every drain and route, target after the change

| Drain or script | Route or file | Writes today | Target after |
|-----------------|---------------|--------------|--------------|
| `catalogue refresh`, `pvog run`, `govdata run` | `POST /catalogue/batch` | rows 1, 2 in PG | R2 blob and pointer |
| `fim enrich`, `leika enrich`, `enrich_metadata` | `POST /claims` | row 3 in PG | R2 blob and pointer |
| `harvest_payload` | confirm in S2 | catalogue payload or claim (unconfirmed) | follows rows 1 and 3 |
| `fetch_url` | fetch log, artifacts | log row in PG, artifact in R2 | no change |
| `render_page`, `capture_screenshot` | `POST /tasks/{id}` artifact upload | R2, pointer row | no change |
| `llm_extract` | `POST /mentions`, `/edges` | row 4 in PG | R2 bundle and pointer |
| `candidates emit`, `page`, `curate` | `POST /emit` | candidate title (small) | no change |
| `embed drain` | `/search` claim, complete | vectors in PG, reads row 5 | vectors stay; text read from R2 |
| `translate drain`, snapshot translate | `/translation`, `/snapshot` complete | R2 and index | no change |
| `resolve drain` | `/resolution` claim, complete | row 6 and documents in PG | row 6 to R2; documents stay |
| `translate-ui` | repo JSON, then seed | git, then PG | no change (D-6) |
| Suggestions and votes | `POST /suggestions`, `PUT` vote | PG | stays (social layer) |
| `backfill_search*`, `resolve_*`, `seed_i18n` | `apps/api/scripts/` | PG | same targets as their drain |

Existing rule kept: only the API writes R2. Workers hold no storage credentials (`snapshot_store.py` docstring). Every retarget therefore happens inside an API route.

## Design (applies to every chapter)

- **One contract.** A `StaticContentStore` over the existing `ObjectStore` port (`app/shared/object_store/port.py`). Key: `{kind}/v1/{entity}/{sha256}.json`. Content-addressed, so an unchanged payload skips the put. Pointer: `storage_key`, `content_sha256`, `size_bytes`, as in `CandidateTranslation`.
- **Reuse.** `TranslationStore` and `SnapshotStore` already do hash, key, put and typed errors. Extract their shared part; do not copy it a third time.
- **Write order.** Validate, put the blob, then commit the pointer row in the same request. A failed commit leaves an orphan blob. A failed put leaves the row unchanged.
- **Cap behaviour.** `MeteredObjectStore` raises when the R2 monthly cap binds. The route must answer a typed 503 and change nothing. It must not write the pointer without the blob.
- **Cutover in four steps.** (1) New writes go to R2 and to a pointer column; the old column stays. (2) Backfill old rows. (3) Readers prefer the pointer and fall back to the column. (4) After counts match, an Alembic revision drops the old column.

## Required measures you did not ask for

| Measure | Why | Chapter |
|---------|-----|---------|
| Measure per-table size before any code | The baseline is 10 days old and has no per-table figures. | S0 |
| Decide the vector store | Embeddings are the largest consumer and stay in Postgres. Options: fewer locales (`scripts/prune_embeddings.py`), lower dimension (needs a quality check), or an external vector index. | D-2, S0 |
| Reclaim disk, not just rows | Plan `VACUUM FULL` or `pg_repack` per table. It locks the table and needs free disk about equal to the table. Check pg_repack availability on your plan. | S12 |
| Confirm the Supabase trigger and plan | Docs disagree (500 MB data or 95% disk). `DB_SOFT_LIMIT_BYTES` measures data size only. Nano can launch only on the Free plan, and Supabase recommends Micro on paid plans. Docs list Nano at 250 IOPS, which matters for the social layer. | S0, D-8 |
| Cache R2 reads | The caps are 950,000 Class A and 9,500,000 Class B a month (`scheduled-jobs.md`). R2's free tier is 10 GB, 1M Class A and 10M Class B; overage is $0.015 per GB-month, $4.50 per million Class A and $0.36 per million Class B ([Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/)). Each cache miss on a card read is one Class B read. | S11 |
| Sweep orphan blobs | Cascade deletes and failed commits leave blobs that no row points to. | S11 |
| Back up the bucket | Supabase backups no longer cover these bytes. Raw payloads can be re-fetched; translations and evidence cannot. | D-7, S11 |
| Retention for claims, mentions, edges | The prune job removes only fetch logs and events (180 days). Claims, mentions and edges grow without bound. | D-10, S11 |
| Connection pooling and IO for the social layer | Many short transactions fit the transaction pooler. Measure IO on Nano before launch. | S0 |
| Re-embed risk | The Workers AI extraction model is deprecated (memory, 2026-11-30). A change of embedding model recomputes every vector. | D-2 |
| Translation cost binds before storage | Azure F0 was spent for November. At 10x, engine characters are the limit. Out of scope here; noted. | none |

## Decisions (recommended default in bold)

| ID | Decision | Default |
|----|----------|---------|
| D-1 | What "summaries" means | **`kurztext`, `description_i18n`, excerpts.** Confirm. |
| D-2 | Vector store at 10x | **Keep pgvector. Decide after S0 measures. Out of this suite.** |
| D-3 | Excerpts: per-candidate bundle or keep in Postgres | **Bundle in R2** (one object per candidate keeps Class A low). |
| D-4 | Documents: which fields move | **Description and notes move. Title and slug stay.** |
| D-5 | Read path | **API reads R2 and sets `Cache-Control`, as `translation/services/read.py` does. No public bucket.** |
| D-6 | Interface strings and taxonomy labels | **Keep in Postgres.** Revisit if S0 shows size. |
| D-7 | Bucket backup | **Second-bucket copy of non-re-fetchable kinds.** |
| D-8 | Supabase plan and compute | **Confirm in S0; move Nano to Micro before social launch.** |
| D-9 | `candidate_search_text.text` | **Move to R2.** The embed claim reads it. |
| D-10 | Retention windows for claims, mentions, edges | **Owner sets values in S11.** |

## Chapters (TDD: both tests are red first, then green, then the refactor audit)

Loop branch `feat/static-content-offload`. Chapters integrate locally. The release pull request goes to `main`. Local gate: `./ci.sh`.

| ID | Chapter | Red: happy test | Red: negative test | Refactor candidates |
|----|---------|-----------------|--------------------|---------------------|
| S0 | Measure. Read-only named probe. `execution: chief-of-staff`. No TDD (probe). | Probe writes per-table, TOAST and disk figures to `.plans/static-content-offload/probes/out/`. | Probe refuses to run without the probe env and prints no secret. | none |
| S1 | `StaticContentStore` and pointer type | Put then get returns the payload under the content-addressed key. | A stored object whose hash differs from the pointer raises the typed invalid error. An unconfigured store raises `ObjectStoreUnavailableError` and writes nothing. | Extract shared hash, key and error code from `TranslationStore` and `SnapshotStore`. |
| S2 | Catalogue payload and description to R2 | Upsert stores blob, pointer and `steckbrief_key`. An unchanged payload makes no put. | Store unavailable answers 503 and leaves the row unchanged. | `catalogue_upsert.py` repeats field assignment in create and update. |
| S3 | Metadata claim payload to R2 | A metadata claim stores its blob. Emit reads it back. | Invalid payload answers 422 and makes no put. | `claim_ingest.py` branches by claim kind (three kinds). Extract per kind. |
| S4 | Resolution evidence and verdict to R2 | A decision stores a blob. Apply reads it. | Missing blob for a decision raises a typed error and applies nothing. | `decisions.py`, `apply.py` thread evidence and adjudication together (data clump). |
| S5 | Search text to R2 | Refresh writes blob and `tsv`. The embed claim reads the text. | Unchanged `content_hash` makes no put. A failed put leaves the search row unchanged. | `search/repositories/embedding.py` has two read paths for the same text. |
| S6 | Excerpt bundle per candidate (after D-3) | Best-mention excerpt for a card reads from the bundle. | Missing bundle returns an empty description, not a 500. No partial write on a failed put. | `descriptions.py`, `card_builder.py`, `links.py` each read excerpts separately. |
| S7 | Document description and notes to R2 (after D-4) | Promotion stores a description blob. Card reads it. | Store unavailable rejects promotion and creates no document. | `promotion.py` and `resolution/services/documents.py` build documents twice. |
| S8 | Interface strings and labels (only if D-6 changes) | n/a by default | n/a by default | none |
| S9 | Backfill scripts, one per moved column | Dry run counts rows. A real run writes blob and pointer and is resumable with `--after`. | Re-run changes nothing. A run stops cleanly at the soft limit or an R2 cap. | Shared batch walker across scripts (rule of three). |
| S10 | Writer guard | A test lists every write route and passes only when each static column is written through the store. | A route that writes a listed column inline fails the test. | none |
| S11 | Orphan sweep, read cache, retention, bucket backup | Sweep deletes an unreferenced blob older than the grace period. | Sweep keeps a referenced blob and a young orphan. | none |
| S12 | Cutover. `execution: chief-of-staff`. Live. | Counts match, readers use pointers, columns dropped, disk figure falls. | A pointer without a blob stops the cutover before any drop. | none |
| S13 | Docs: checklist, limits, runbook | n/a (docs only) | n/a | none |

**Dependencies and batches**

- Batch 1: S0 (live, no code) and S1.
- Batch 2, after S1: S2, S3, S4, S5, S7, S11. They touch different feature folders. **Alembic revisions share one head.** Integrate in the order S2, S3, S4, S5, S7 and rebase each `down_revision`. Record this in the rollout.
- Batch 3, after D-3: S6.
- Batch 4: S9 scripts (one per moved column, disjoint files) and S10.
- Batch 5: S12 (live), then S13.
- Critical path: S1, S2 or S4, S9, S12, S13.

**Live gates for the chief of staff:** S0, the production backfill runs in S9, and S12. Production reads follow the probe-env rule (named probes only, no values printed).

## Verification

- Per chapter: the narrow pytest for its two tests, then `./ci.sh`.
- Tests use the in-memory store (`app/shared/object_store/memory.py`) and the metered wrapper. No R2 call in unit tests.
- End to end, before S12: run `discovery-storage-probe.yml` against R2, then one backfill with `--dry-run`, then a small real batch.
- Done when: S0 re-run shows the listed columns dropped, disk usage lower after rewrite, R2 Class A and B within cap, and S10 passes.

## After you accept

1. Write this plan as `.plans/static-content-offload/plan.md`. Touch no other file. Do not touch the modified `.plans/document-resolution` files. No commit, because you did not ask for one.
2. Stop. You then run `/chief-of-staff @.plans/static-content-offload/plan.md` for the work package. That step converts the plan, shows a summary and waits for your confirmation.
