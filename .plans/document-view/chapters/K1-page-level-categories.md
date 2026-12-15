---
name: Chapter K1 - Page-level categories
overview: "Keeps a procedure page's category codes even when no document is grounded, stores them per procedure, and lets each candidate inherit the codes of its procedures."
id: K1
depends_on: ["K0", "L1"]
touches: ["apps/discovery-ingest/discovery_ingest/extract/llm/", "apps/api/app/features/discovery/", "apps/api/app/models/discovery/", "apps/api/app/schema/discovery/candidates.py", "apps/api/alembic/versions/", "apps/discovery-ingest/discovery_ingest/worker/llm_steps.py", "apps/discovery-ingest/discovery_ingest/worker/llm_extract.py", "apps/discovery-ingest/discovery_ingest/client/candidates_api.py", "apps/discovery-ingest/tests/llm_worker_fakes.py", "apps/discovery-ingest/discovery_ingest/mentions.py", "apps/api/tests/features/discovery/test_page_level_categories.py", "apps/discovery-ingest/tests/test_page_level_categories.py", "apps/api/tests/fixtures/discovery_machine_contract.json", "apps/discovery-ingest/tests/test_api_contract.py", "apps/api/scripts/export_machine_contract.py", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# K1 - Page-level categories

**Depends on:** K0, L1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After K1, when a page is a procedure, its category codes are kept even when no grounded document exists. The codes are stored per procedure. A candidate inherits the codes of every procedure it appears in, with the existing consensus score. Existing page codes are backfilled once from the current LLM mentions. The extraction gold gate (I5) runs before the chapter is integrated.

## Read first

- [00-architecture.md](../00-architecture.md): I5, and D-10.
- [01-rollout.md](../01-rollout.md): the per-chapter gate and C-3, the alembic order.
- K0's measurements, in the run ledger. They set the backfill size.
- `apps/discovery-ingest/discovery_ingest/extract/llm/ground.py`, function `_categories`. This is where codes drop when no document survives grounding.

## Coordination scope

**Edit:**

- `apps/discovery-ingest/discovery_ingest/extract/llm/` (`ground.py` `_categories` and the page-kind guard)
- `apps/api/app/features/discovery/` (per-procedure storage and the inheritance rule)
- `apps/api/alembic/versions/` (the per-procedure table or columns; its `down_revision` is L1's head, C-3)
- `apps/api/app/models/discovery/` (ORM model for the per-procedure table, exported from `__init__.py`). The test database is built from `Base.metadata`, and `alembic check` reads it, so a table with no model is drift.
- `apps/api/app/schema/discovery/candidates.py` (the request DTO for the route that stores procedure codes)
- `apps/discovery-ingest/discovery_ingest/worker/llm_steps.py`, `worker/llm_extract.py`, `client/candidates_api.py` (the candidates client; `client` is a package) and `mentions.py`. They carry page codes to the API. `require_documents` must not complete a no-document page before its codes are posted.
- `apps/discovery-ingest/tests/llm_worker_fakes.py`. Its fake answers the new route and keeps that post out of `posts`. The assertions in `test_llm_extract_worker.py` do not change, and that file is not touched (chief decision, 2026-12-10).
- Inheritance rule (chief decision, 2026-12-10): a candidate inherits a procedure's codes only for codes that its own mentions in that procedure do not already carry. Inherited rows use the extractor `procedure_page`, so the manual branch never sees them. Existing direct and LLM counts stay unchanged.
- The backfill of existing mentions is a data step inside the migration. It is not a separate script (chief decision, 2026-12-10).
- `apps/discovery-ingest/tests/test_mapping_code_guard.py` is NOT edited. Its two tests stay green: a candidate's mention codes stay empty when no document survives. Page codes go to the per-procedure table, and candidates inherit them from there (chief decision, 2026-12-10).

**Add:**

- `apps/api/tests/features/discovery/test_page_level_categories.py` (new)
- `apps/discovery-ingest/tests/test_page_level_categories.py` (new)
- The inventory row for any new module under `apps/api/app/features/`

**Do not edit:**

- `apps/api/app/features/documents/` and `apps/web/`.
- `apps/discovery-ingest/discovery_ingest/extract/llm/evaluation/` (K3 owns it).

## Work items

1. **Loop 1: keep the codes.**
   - Red, happy: `test_page_without_documents_keeps_its_categories` asserts that a procedure page with codes and no document stores the codes.
   - Red, negative: `test_non_procedure_page_kind_carries_no_codes` asserts that a list, a login or an "other" page stores no codes.
   - Green: keep the codes in `_categories` when the page is a procedure. Store them per procedure.
   - Refactor: `_categories` has one guard clause, not two conditions. Walk the audit over `ground.py`.
2. **Loop 2: inheritance.**
   - Red, happy: `test_pvog_candidate_inherits_its_procedure_page_codes`.
   - Red, negative: `test_candidate_of_an_unextracted_procedure_inherits_nothing`.
   - Green: the candidate reads the codes of its procedures through one `exploded_categories` CTE. The existing consensus score is unchanged.
   - Refactor: name the CTE. Extract the consensus score call so the score sees one input list.
3. **Loop 3: vocabulary.**
   - Red, happy partner (added at conversion): `test_codes_inside_the_vocabulary_are_kept`. This partner is not in the plan.
   - Red, negative: `test_codes_outside_the_vocabulary_are_dropped`.
   - Green: filter the codes against the category vocabulary at the store step.
   - Refactor: one vocabulary predicate, used by both the store step and the backfill.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Keep codes | `test_page_without_documents_keeps_its_categories` | `test_non_procedure_page_kind_carries_no_codes` |
| Inheritance | `test_pvog_candidate_inherits_its_procedure_page_codes` | `test_candidate_of_an_unextracted_procedure_inherits_nothing` |
| Vocabulary | `test_codes_inside_the_vocabulary_are_kept` (partner, added at conversion) | `test_codes_outside_the_vocabulary_are_dropped` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The extraction gold gate (I5) passes: the grounded rate and the tag precision on the 20 gold pages do not drop. Record both numbers before and after in the ledger.
- The migration has one head after the merge (C-3).

## Out of scope

- The calibrated confidence: K4.
- The PVOG crosswalk: K2.
- The model or the prompt: K5.

## Verification

```bash
cd apps/api && uv run pytest tests/features/discovery/test_page_level_categories.py tests/test_feature_layout.py -q
cd apps/discovery-ingest && uv run pytest tests/test_page_level_categories.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: both pytest selections pass. The gate exits 0. The gold gate numbers are in the ledger. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-k1` on branch `feat/document-view-k1` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow commands, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
