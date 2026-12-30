---
name: Chapter S14 - Contract code, drop columns and fallback readers
overview: "Contract revisions drop the moved columns, and every reader that held a fallback now reads only the pointer, so the R2 release can ship the drop after the S12 gate passes."
id: S14
depends_on: [S12]
touches:
  - apps/api/alembic/versions/
  - apps/api/app/models/discovery/catalogue_service.py
  - apps/api/app/models/discovery/discovery_claim.py
  - apps/api/app/models/discovery/discovery_candidate_mention.py
  - apps/api/app/models/discovery/discovery_candidate_edge.py
  - apps/api/app/models/resolution.py
  - apps/api/app/models/search.py
  - apps/api/app/models/document.py
  - apps/api/app/features/discovery/services/machine.py
  - apps/api/app/features/discovery/services/emit.py
  - apps/api/app/features/candidates/repositories/descriptions.py
  - apps/api/app/features/candidates/domain/card_builder.py
  - apps/api/app/features/candidates/domain/links.py
  - apps/api/app/features/documents/services/document_cards.py
  - apps/api/app/features/documents/services/document_links.py
  - apps/api/app/features/resolution/services/apply.py
  - apps/api/app/features/search/repositories/embedding.py
  - apps/api/tests/test_static_contract.py
  - apps/api/scripts/static_content_sources.py
  - apps/api/app/features/translation/domain/translation_payload.py
  - apps/api/app/features/discovery/services/catalogue_upsert.py
  - apps/api/app/features/discovery/services/
  - apps/api/app/features/documents/
  - apps/api/app/features/translation/repositories/document_source.py
  - apps/api/app/features/translation/services/document_completion.py
  - apps/api/app/features/search/repositories/search.py
  - apps/api/app/features/resolution/services/documents.py
  - apps/api/tests/test_static_writer_guard.py
execution: chapter-implementer
isProject: false
---

# S14 - Contract code, drop columns and fallback readers

**Depends on:** S12 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S14, one contract revision per moved table drops the moved columns. The readers that held a fallback read only the pointer. No reader names a dropped column. The change is ready for R2. It is integrated only after the S12 gate passes, because the drop must not run before the backfill counts match.

Alembic runs `upgrade head` on every API boot (`apps/api/scripts/start.sh`). The revisions therefore run on the first boot after R2 deploys. This is why the gate order matters.

## Read first

- `00-architecture.md`: Decided (expand, backfill, verify, contract), Invariants INV-6, INV-7, INV-10.
- `01-rollout.md`: Integration order (S14 after R1), Per-chapter gate.
- `scripts/check_migrations.sh`: the single-head check and the downgrade and upgrade round trip that `./ci.sh` runs.

## Coordination scope

**Add:**

- Contract revisions under `apps/api/alembic/versions/`, one per moved table. Each drops only the columns listed in the architecture. Rebase each `down_revision` onto the loop branch head.
- `apps/api/tests/test_static_contract.py`.

**Edit:**

- The model files listed in the frontmatter. Remove the dropped columns. Keep the pointer columns.
- The reader files listed in the frontmatter. Remove the fallback branch. Each reader now reads only the pointer.

**Do not edit:**

- `apps/api/scripts/`, except `static_content_sources.py` for the four flags in D-36 below. S9 owns the scripts. A backfill script that names a dropped column fails its test, so update it only where a test requires it. `apps/api/scripts/pvog_category_store.py` reads `raw_payload`: change it only if a test requires it, and report it otherwise.

## Decisions applied

- **D-18 (applies to S14, except the claim writer).** S14 removes the expand dual writes, and the strict expected failures that mark them in `apps/api/tests/test_static_writer_guard.py`. After S14, no writer names a dropped column. The writers in scope are the catalogue upsert (`raw_payload`, `description_i18n`), the mention and edge row writers (excerpt, condition), the search repository (`text`) and promotion (`description_i18n`, `notes_i18n`). The claim writer (`payload`) is not in scope: D-41 keeps `discovery_claim.payload`, so its strict xfail mark stays.
- **D-41 (chief of staff default, 2026-12-30).** `discovery_claim` is not in the S14 revision set. Remove it from `DROPPED_COLUMNS` and from the expected-kept-columns table in `test_static_contract.py`, in a commit whose message gives this reason. The column stays for `new_document` and `new_requirement`, which S3 keeps inline. `claim_drafts.py`, `emit.py`, `repositories/claims.py`, `stage_sync.py` and `pipeline.py` do not change in S14.
- **Search text upsert (chief of staff default).** After S14, `candidate_search_text.text` has no inline column, so the search writer always writes with a pointer. The writer that calls `upsert_search_text(pointer=None)` must put the blob first and then write the pointer. Find every caller first. If a caller cannot reach the store without a new wiring, add the store through a Litestar DI provider and report it.
- **Search text length metric (chief of staff default).** `text_length_stats` reports `text_size_bytes` instead of character length, because the inline text no longer exists to measure. Check every consumer of that metric. Name the unit in the docstring and in the test. If a consumer expects characters, report it and do not guess.
- **Fanout raw payload (chief of staff default).** `fanout` reads the catalogue raw payload through the pointer, with the static store injected through a Litestar DI provider, the same pattern as D-40. `_enrich_key` drops its `raw_payload` fallback.
- **Readers outside the frontmatter (chief of staff default, under D-18).** The readers that held a fallback on a dropped column also change to read only the pointer. Those are the fanout raw-payload fallback, the excerpt readers (mention and edge excerpt and condition), the document read and repository (`notes_i18n`), document language, the translation document source (`description_i18n`), document completion, and the resolution documents reader. Each reader change has its own happy and negative test.
- **NULL pointer and missing blob (D-39, refined 2026-12-30).** A NULL pointer means the source has no text, and the reader returns empty, as it does for a row with no excerpt today. This keeps `test_missing_bundle_returns_empty_description_not_500`. A pointer that is set but whose blob is missing fails closed: the reader raises the missing-blob error it already uses. If no such error exists, add a typed error whose message names the pointer column. Never return a placeholder. The S12 verify found zero unpointed rows in every column, so a row with text has a pointer.
- **document_links.py (D-40, chief of staff default).** `_in_locale` and `_in_german` read the document description and notes through the pointer. The service receives the static reader through a Litestar DI provider, not a direct import (cross-feature collaborators go through DI). Add a happy-path test (a stored description reads back) and a negative-path test (a missing pointer fails closed).
- **D-36.** Set `refetchable=False` on the four sources whose inline columns this chapter drops: document description, document notes, search text and excerpt bundle, in `apps/api/scripts/static_content_sources.py`. Accepted default: one copy in R2 until a paid plan.
- **D-38.** Delete `object_key()` and `KEY_PREFIX` from `apps/api/app/features/translation/domain/translation_payload.py`. A grep on 2026-12-30 found no caller outside that module. Confirm again before you delete.
- **D-37, deferred (not in S14).** Production read-only count on 2026-12-30: `candidate_translation` has 29,800 rows, and `title` and `description` are non-null on every row. Those inline columns are not dropped here. Modules that name `CandidateTranslation` read the table in several places, including the translation repository's backlog query on `title IS NULL`. Dropping the two columns needs a read-path design first, so a later contract revision owns it. Do not touch `candidate_translation.title` or `candidate_translation.description` in S14.

## Work items

1. **Red.** Write the tests in `test_static_contract.py`:
   - Happy: `test_contract_revision_drops_only_listed_columns`. After the upgrade, the listed columns are absent and the pointer columns and the ids are present.
   - Negative: `test_reader_naming_dropped_column_fails_contract_test`. A fixture module that reads a dropped column fails the walk, with a message that names the column.
   - Run the file and confirm both fail for the missing behaviour.
2. **Green.** Add the revisions. Remove the dropped columns from the models. Remove the fallback branch from each reader. Make the tests pass.
3. **Refactor.** Each reader that had a fallback now has one path. Check that no module keeps a two-arm branch on the same decision. Extract a helper where one remains. Re-run the tests after each change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Contract revisions | `test_contract_revision_drops_only_listed_columns` | `test_reader_naming_dropped_column_fails_contract_test` |
| Migration round trip | The existing round trip in `scripts/check_migrations.sh` passes. | A downgrade re-creates each column empty. The runbook states this. |

## Review gate

- The S12 gate is recorded as passed in `run-ledger.md` before this chapter integrates.
- No reader and no model names a dropped column.
- `./ci.sh` passes, including the single-head check and the round trip.
- The runbook states that a downgrade past R2 re-creates empty columns, and that the bytes stay in R2.

## Out of scope

- The release. R2 owns it.
- The disk reclaim. S15 owns it.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. REQUIRE_DB=0 uv run pytest tests/test_static_contract.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports 2 tests passed. `./ci.sh` exits 0, including the migration check.

## Refactor report

_Filled in by the implementer: the readers whose fallback branch was removed, and the branch count of each before and after._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`, after R1 is merged and `main` is merged into the loop branch. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s14`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
