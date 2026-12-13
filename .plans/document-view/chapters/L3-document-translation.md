---
name: Chapter L3 - Document-level translation
overview: "Translates a document summary that is not the representative's text, as a document unit in the translation queue, and writes the result to description_i18n."
id: L3
depends_on: ["L1", "S2"]
touches: ["apps/api/app/features/translation/", "apps/api/app/models/translation.py", "apps/api/alembic/versions/", "apps/discovery-ingest/discovery_ingest/translation/", "apps/api/tests/features/translation/test_document_translation_units.py", "apps/discovery-ingest/tests/test_translation_document_unit.py", ".plans/features-layering/inventory.md", "apps/api/app/schema/translation/machine.py", "apps/discovery-ingest/discovery_ingest/translation_models.py", "apps/api/tests/fixtures/discovery_machine_contract.json", "apps/api/app/features/resolution/services/queue.py", "apps/api/app/features/resolution/services/documents.py", "apps/discovery-ingest/discovery_ingest/worker/translate_group.py", "apps/discovery-ingest/discovery_ingest/worker/translate_settle.py", "apps/api/app/features/search/repositories/leased_queue.py", "apps/api/app/features/fair_selection/domain/pipelines.py", "apps/api/tests/test_translation_migration.py", "apps/api/app/features/metrics/repository.py"]
execution: chapter-implementer
isProject: false
---

# L3 - Document-level translation

**Depends on:** L1, S2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After L3, a document summary at rung 1 or rung 2 enters the translation queue as a document unit for each target locale. The worker writes the result to `description_i18n[locale]`. A document at rung 0 reuses its representative's candidate translation, so it adds no unit. An unchanged summary enqueues nothing.

## Read first

- [00-architecture.md](../00-architecture.md): D-4 and D-6.
- [01-rollout.md](../01-rollout.md): the per-chapter gate and C-3, the alembic order.
- `TranslationTask` is keyed by `candidate_id` and `locale`, with a unique open index on that pair. A document unit needs a second subject. The migration must keep existing candidate rows and their index.
- The plan allows a touches expansion for this chapter, the riskiest API chapter. Report any extra path first. The chief updates the matrix and the frontmatter together.

## Coordination scope

**Edit:**

- `apps/api/app/features/translation/` (a `TranslationTask` subject, a value object with a `candidate` or `document` kind)
- `apps/api/app/models/translation.py` (the subject column and its index)
- `apps/discovery-ingest/discovery_ingest/translation/` (the worker writes the document unit)

**Add:**

- A migration in `apps/api/alembic/versions/`. Its `down_revision` is the head that S2 left (C-3).
- `apps/api/tests/features/translation/test_document_translation_units.py` (new)
- `apps/discovery-ingest/tests/test_translation_document_unit.py` (new)
- The inventory row for any new module under `apps/api/app/features/`

**Do not edit:**

- `apps/web/`.
- The candidate translation rows, except through the migration.

## Work items

1. **Loop 1: enqueue.**
   - Red, happy: `test_changed_summary_enqueues_a_document_unit_per_target_locale` asserts one unit per target locale.
   - Red, negative: `test_rung_0_document_reuses_the_candidate_translation` asserts that no document unit is created for a rung 0 document.
   - Green: the subject value object. The migration adds the subject column with a default of `candidate` for existing rows. The unique index covers the subject.
   - Refactor: one `subject` value object replaces a second queue. Walk the audit over `TranslationTask` and the enqueue service.
2. **Loop 2: write and no-op.**
   - Red, happy partner (added at conversion): `test_drain_writes_description_i18n_for_the_locale` asserts that a drained unit writes `description_i18n[locale]`. This partner is not in the plan.
   - Red, negative: `test_unchanged_summary_enqueues_nothing` asserts that an unchanged summary hash adds no unit.
   - Green: the worker writes to `description_i18n[locale]`. The enqueue checks the stored hash first.
   - Refactor: the worker's write uses the subject, with no branch on the kind outside the value object.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Enqueue | `test_changed_summary_enqueues_a_document_unit_per_target_locale` | `test_rung_0_document_reuses_the_candidate_translation` |
| Write and no-op | `test_drain_writes_description_i18n_for_the_locale` (partner, added at conversion) | `test_unchanged_summary_enqueues_nothing` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The migration keeps every existing candidate row and its index. The migration test asserts one head.
- The layer guard passes. The translation service reaches no other feature's module directly (I7).

## Out of scope

- Evidence text: L4.
- The queue drain in production: P1.

## Verification

```bash
cd apps/api && uv run pytest tests/features/translation/test_document_translation_units.py tests/test_feature_layout.py -q
cd apps/discovery-ingest && uv run pytest tests/test_translation_document_unit.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: both pytest selections pass. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l3` on branch `feat/document-view-l3` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow commands, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.

## Chief decisions (2026-12-12)

- Rung 1 is not translated. The owner chose rung 2 only: a stored summary triggers the document translation, and rung 1 stays German for now.
- The source hash is stored in a new index table, `document_translation`, keyed by (document_id, locale). It holds the source hash and the translation outcome, and mirrors `candidate_translation`. The owner chose this option.
- The task table takes a document subject. `candidate_id` becomes nullable, and a check constraint requires exactly one subject, a candidate or a document. The candidate open index stays as it is. A new partial open index covers document tasks.
- The wire gains a document subject on the claimed task, and the worker mirror follows it. The contract fixture `apps/api/tests/fixtures/discovery_machine_contract.json` is a chief step. Do not hand-edit it. The chief regenerates it after your Green change.
- The enqueue hook is on a rung-2 write, in `resolution/services/queue.py` `_apply_summary`, which calls `resolution/services/documents.py` `write_summary`. It enqueues only when the source hash changes.
- Touches added: the wire schema, the worker mirror, the fixture, the two resolution service files for the hook, and the two worker drain modules, if they need a document subject.
