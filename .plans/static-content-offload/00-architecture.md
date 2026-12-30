# Static content offload - architecture

Move the bytes of every static payload from Supabase Postgres to Cloudflare R2. Keep a pointer row in Postgres, so the database grows by pointers and not by payloads.

## Purpose

Postgres on Supabase (Nano compute) must stay small and transactional. It carries the social layer, which writes often. Static content moves to R2, as screenshots, page snapshots and translated text already do.

The database limit is `DB_SOFT_LIMIT_BYTES`, 475 MB. Supabase goes read-only at 500 MB (`docs/operations/deployment-checklist.md`). The last measurement is 264.7 MB with 4,918 candidates (2026-12-07, `.plans/document-resolution/probes/out/baseline-2026-12-07.json`). The target is about ten times more documents across seven locales.

The blob move alone does not reach ten times. `candidate_embedding` holds `halfvec(1024)` vectors with an HNSW index. It stays in Postgres for pgvector search. Its size is decided outside this suite (D-2). Chapter S0 measures it.

Deleting rows does not shrink the disk. Postgres reuses freed space, but the files stay large until `VACUUM FULL` or a rewrite. Chapter S15 reclaims the space.

Translation engine cost binds before storage at ten times. The Azure F0 quota was spent for November. That cost is out of scope here, and this document only notes it.

### Static content still in Postgres at baseline

| Content | Column | Target | Chapter |
| --- | --- | --- | --- |
| Source record per catalogue row | `catalogue_service.raw_payload` | Blob. Keep `steckbrief_key` | S2 |
| Source description | `catalogue_service.description_i18n` | Blob. Keep `title_i18n` | S2 |
| Summary text (`kurztext`, `description_i18n`) | `discovery_claim.payload`, metadata claims | Blob. Keep kind, entity, confidence. The column stays for `new_document` and `new_requirement`, which S3 keeps inline (D-41) | S3 |
| Resolution evidence and LLM verdict | `resolution_decision.evidence`, `.adjudication` | Blob per decision. Keep scores and ids | S4 |
| Search text | `candidate_search_text.text` | Blob. Keep `tsv_native`, `tsv_simple`, `content_hash` | S5 |
| Excerpts and conditions | `discovery_candidate_mention.excerpt`, `discovery_candidate_edge.excerpt`, `condition` | One bundle per candidate | S6 |
| Document description and requirement notes | `document.description_i18n`, `document_requirement.notes_i18n` | Blob. Keep `title_i18n` and `slug` | S7 |

Stays in Postgres: queues (`*_task`), suggestion and vote tables, `document`, `document_alias`, `document_group`, `document_member`, discovery entities and events, the fetch log, the budget ledger, index and pointer rows, `candidate_embedding`, and the two `tsvector` columns.

Stays unchanged by default: `ui_translation.value`, `category.name_i18n`, `category.description_i18n` (D-6).

Already in R2, no change: translated card text, translated snapshot blocks, page snapshots, screenshots.

## Invariants

| ID | Invariant, and the check that enforces it |
| --- | --- |
| INV-1 | Every static payload has its bytes in R2 and a pointer row in Postgres. Enforced by the writer guard (S10) and the count check before cutover (S12). |
| INV-2 | Only the API writes R2. Workers hold no storage credentials. Enforced by the writer guard (S10) and review at each chapter gate. |
| INV-3 | A write runs in this order: validate, put the blob, commit the pointer in the same request. A failed put leaves the row unchanged. Enforced by the negative test of each writer chapter (S2 to S7). |
| INV-4 | No pointer row exists without a blob. Enforced by the verify command (S9), which S12 runs before any contract step. |
| INV-5 | Keys are content-addressed. An unchanged payload makes no put. Enforced by the tests of S1, S2 and S5. |
| INV-6 | A column that holds bytes is dropped only after: readers prefer the pointer (R1), backfill counts match (S12), and the contract release is in production (R2). Enforced by the release order and the S12 gate. |
| INV-7 | No reader names a dropped column after R2. Enforced by the test in S14. |
| INV-8 | Unit tests make no R2 call. They use the in-memory store and the metered wrapper. Enforced by the test fixtures. |
| INV-9 | The probe env is read only by named probes. It is never sourced by `ci.sh` or pytest, and its values are never printed. Enforced by the negative test of S0. |
| INV-10 | The Alembic history keeps one head after each integration. Enforced by `scripts/check_migrations.sh`, which `./ci.sh` runs. |

## Decided

- **Key layout.** The key is `{kind}/v1/{entity}/{sha256}.json`. The pointer holds `storage_key`, `content_sha256` and `size_bytes`, as `CandidateTranslation` does. Reason: a content-addressed key lets an unchanged payload skip the put.
- **One store contract.** `StaticContentStore` wraps the existing `ObjectStore` port (`apps/api/app/shared/object_store/port.py`). `TranslationStore` and `SnapshotStore` share its hash, key and error code. Reason: three stores with the same logic are past the rule of three.
- **Write order.** Validate, put the blob, commit the pointer in one request. Reason: a failed commit leaves an orphan blob, which the sweep (S11) removes. A failed put leaves no pointer.
- **Cap behaviour.** `MeteredObjectStore` raises when the R2 monthly cap binds. The route answers a typed 503 and writes nothing. Reason: a pointer without a blob breaks INV-1.
- **Only the API writes R2.** Every retarget happens inside an API route or an API-owned backfill. Reason: workers hold no storage credentials (`apps/api/app/features/translation/adapters/snapshot_store.py`).
- **Expand, backfill, verify, contract, reclaim.** The cutover runs in five steps. Reason: `apps/api/scripts/start.sh` runs `alembic upgrade head` on every boot. A column-drop revision in the same release as the code would drop the column before the backfill runs.
- **Read path.** The API reads R2 and sets `Cache-Control`, as `apps/api/app/features/translation/services/read.py` does. The bucket is not public (D-5).
- **Search text moves to R2** (D-9). The embed claim reads the text from R2. The tsvector columns stay in Postgres, because keyword search reads only them.
- **Excerpts move as one bundle per candidate** (D-3). Reason: one object per candidate keeps Class A operations low.
- **Document description and notes move.** Title and slug stay (D-4).
- **Interface strings and taxonomy labels stay in Postgres** (D-6).
- **Plan order changes (P-1, P-2, P-3).** These changes are required by the expand and contract order above. Each one needs the owner's confirmation. See `gaps-and-decisions.md`.
  - P-1. The production backfill runs (plan S9 live gate) move to S12, after R1 deploys.
  - P-2. Documentation (plan S13) ships before R1, not after the cutover.
  - P-3. Plan S12 splits into four parts. S12 is the live cutover. S14 holds the contract code. R2 is the contract release. S15 is the live disk reclaim.
- **Local gate.** `./ci.sh`. The script takes no arguments, so `./ci.sh all` runs the same gate.

## Open

Each item lists its default. The table in `gaps-and-decisions.md` holds the owners and the blocked chapters.

- **D-1.** "Summaries" means `kurztext`, `description_i18n` and the excerpts. Default: confirm this reading.
- **D-2.** Vector store at ten times. Default: keep pgvector. Decided outside this suite. A change of embedding model recomputes every vector. The Workers AI extraction model is deprecated from 2026-11-30, so a model change is likely.
- **D-3.** Excerpt bundle per candidate. Default: bundle in R2. Gates S6.
- **D-4.** Document fields that move. Default: description and notes move. Gates S7.
- **D-7.** Bucket backup. Answered 2026-12-21: deferred. Automatic backups come with a paid plan.
- **D-8.** Supabase plan and compute. Default: confirm in S0. Move Nano to Micro before the social layer launches.
- **D-10.** Retention windows for claims, mentions and edges. Answered 2026-12-21: no windows are set.
- **D-11.** Contract release split. Default: a second release (R2) carries the column drops after the cutover.
- **D-12.** Release version tag. Answered 2026-12-21: no tag. No workflow runs on a tag.
