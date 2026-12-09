---
name: Chapter L1 - Card translation text in the database
overview: "Stores the translated title and description of a candidate in columns of candidate_translation, and backfills them once from object storage."
id: L1
depends_on: []
touches: ["apps/api/app/models/translation.py", "apps/api/alembic/versions/", "apps/api/app/features/translation/", "apps/api/scripts/", "apps/api/tests/features/translation/test_card_translation_columns.py", "apps/api/tests/scripts/test_backfill_translation_text.py", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# L1 - Card translation text in the database

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After L1, `candidate_translation` has `title` and `description` columns. The write path fills them. A backfill script copies the text of existing objects from object storage into the columns, once. The script is idempotent. This reverses D17 for these two fields only (D-6). The new columns are nullable. Existing rows keep working.

## Read first

- [00-architecture.md](../00-architecture.md): I3 and I6, and D-6.
- [01-rollout.md](../01-rollout.md): the per-chapter gate and the database size check.
- `apps/api/app/models/translation.py` holds the translation models and the `TranslationTask` queue model. The task is keyed by `(candidate_id, locale)`.

## Coordination scope

**Edit:**

- `apps/api/app/models/translation.py` (two nullable columns on `candidate_translation`)
- `apps/api/app/features/translation/` (`TranslationService` write method)
- `apps/api/scripts/` (new backfill script `backfill_candidate_translation_text.py`)

**Add:**

- A migration in `apps/api/alembic/versions/`. It is the first link of the migration chain (C-3).
- `apps/api/tests/features/translation/test_card_translation_columns.py` (new)
- `apps/api/tests/scripts/test_backfill_translation_text.py` (new)
- The inventory row for any new module under `apps/api/app/features/`

**Do not edit:**

- `apps/api/app/features/candidates/` and `apps/api/app/features/documents/` (L2 owns the read side).
- The object storage content of any object. The backfill only reads.

## Work items

1. **Loop 1: the write path.**
   - Red, happy: `test_translation_write_stores_title_and_description_columns` asserts that a machine write fills both columns.
   - Red, negative: `test_human_row_is_not_overwritten_by_a_machine_write` asserts that a row with human provenance keeps its text.
   - Green: the migration adds the columns. The write method fills them.
   - Refactor: one method in `TranslationService` writes the index row and the text. Walk the audit over `TranslationService`.
2. **Loop 2: the backfill.**
   - Red, happy: `test_backfill_copies_text_from_storage` copies the text of one object into the columns.
   - Red, negative: `test_backfill_is_idempotent_and_skips_missing_objects` asserts that a second run changes nothing, and that a missing object leaves the row without a partial write.
   - Green: the script reads each object once, in batches, and writes through the write method from loop 1.
   - Refactor: the script's main is a short sequence. Move the per-object step into one function that the write method's batch path also uses.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Write path | `test_translation_write_stores_title_and_description_columns` | `test_human_row_is_not_overwritten_by_a_machine_write` |
| Backfill | `test_backfill_copies_text_from_storage` | `test_backfill_is_idempotent_and_skips_missing_objects` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The migration has a single head after the merge (C-3).
- The backfill has no dry run flag in this chapter. It writes only through the write method, and a rerun is a no-op.

## Out of scope

- Reading the columns in the API: L2.
- Running the backfill against production: P1, under the chief of staff, with the probe environment sourced inside the one command.

## Verification

```bash
cd apps/api && uv run pytest tests/features/translation/test_card_translation_columns.py tests/scripts/test_backfill_translation_text.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l1` on branch `feat/document-view-l1` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
