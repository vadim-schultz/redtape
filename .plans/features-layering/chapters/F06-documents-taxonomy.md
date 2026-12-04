---
name: Chapter F06 - documents and taxonomy
overview: "Moves the documents and taxonomy features into the target layout. The two features import each other, and this chapter keeps that cycle unchanged."
id: F06
depends_on: [F04, F05]
touches:
  - apps/api/app/features/documents/
  - apps/api/app/features/taxonomy/
  - apps/api/tests/feature_layout/documents.txt
  - apps/api/tests/feature_layout/taxonomy.txt
  - apps/api/app/features/candidates/dependencies.py
  - apps/api/app/features/candidates/service.py
  - apps/api/app/features/discovery/candidate_admin_service.py
  - apps/api/app/features/discovery/candidate_codes.py
  - apps/api/app/features/discovery/candidate_list_items.py
  - apps/api/app/features/discovery/candidate_service.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/discovery/taxonomy_machine_controller.py
  - apps/api/app/features/suggestions/dependencies.py
  - apps/api/app/features/suggestions/handlers.py
  - apps/api/app/features/suggestions/service.py
  - apps/api/scripts/export_machine_contract.py
  - apps/api/tests/suggestion_support.py
  - apps/api/tests/test_c4_category_contract.py
  - apps/api/tests/test_discovery_candidate_emit.py
  - apps/api/tests/test_discovery_emit_service.py
  - apps/api/tests/test_document_category_repository.py
  - apps/api/tests/test_document_conflict_query.py
  - apps/api/tests/test_document_jurisdiction_path.py
  - apps/api/tests/test_document_promotion_port.py
  - apps/api/tests/test_document_repository.py
  - apps/api/tests/test_document_service.py
  - apps/api/tests/test_promote_new_document.py
  - apps/api/tests/test_promote_requirement_edge.py
  - apps/api/tests/test_shared_paging_locale.py
  - apps/api/tests/test_suggestion_duplicates.py
  - apps/api/tests/test_suggestion_list_filters.py
  - apps/api/tests/test_suggestion_service.py
  - apps/api/tests/test_suggestion_transitions.py
  - apps/api/tests/test_taxonomy_repository.py
  - apps/api/tests/test_taxonomy_service.py
  - apps/api/tests/test_vote_service.py
execution: chapter-implementer
isProject: false
---

# F06 - documents and taxonomy

**Depends on:** F04, F05 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Both feature folders follow the target layout. The two features import each other (cycle K2). This chapter keeps that cycle, and it adds no new import between the two features (D10). After F06, no module in either folder remains at a legacy path, the allow-list entries that F06 owns are gone, and behavior is unchanged.

F04 and F05 run first. Their import rewrites are part of the base that this chapter starts from.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for both folders, their importers, their allow-list entries and their test files.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The modules under `apps/api/app/features/documents/` and `apps/api/app/features/taxonomy/`.
- The import lines and patch strings that point at a moved module, in the importer files that `inventory.md` lists for F06. Change only those lines.
- `apps/api/tests/feature_layout/documents.txt` and `apps/api/tests/feature_layout/taxonomy.txt`. Remove the entries that F06 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any other line in the importer files.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F06 owns from both allow-list files. For F06 that is every entry in each file. Commit the change as `test(layout): empty the documents and taxonomy allow-lists`. Run `uv run pytest tests/test_feature_layout.py -k "documents or taxonomy" -q`. Confirm that both `test_no_unlisted_layout_violations[documents]` and `test_no_unlisted_layout_violations[taxonomy]` fail and name each violating module.
2. **Green.** Move each module to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Rewrite each import and string-literal patch target that names a moved module (D19). Make no import that the code lacks today (D10). Run `uv run ruff check --fix --select I` on the touched files. Run the guard tests and both feature test sets. Commit the change as `refactor(documents): ...` or `refactor(taxonomy): ...`.
3. **Happy path.** Both guard tests pass, and the feature test files for both folders pass.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in both folders against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the feature tests after each extraction.

Refactor candidates:

- `documents/repository.py` (210 lines). It is a repository. If it holds two or more independent sets of queries, turn it into a `repositories/` package (D2). Otherwise keep it as one module, and split any function that mixes SQL with mapping.
- `documents/promotion.py` (151 lines). Decide its layer by what it does. Split it if it mixes a service rule with a repository call.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guards | `test_no_unlisted_layout_violations[documents]` and `test_no_unlisted_layout_violations[taxonomy]` pass | Red step: both tests fail and name each violating module |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Feature behavior | The test files for both folders pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Cycle unchanged | The import graph between the two features has no new edge | A new cross-feature import fails review (D10) |

## Review gate

- Both guard tests and both feature test sets pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F06.
- No new import appears between `documents` and `taxonomy` (D10).
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Breaking the K2 cycle. This chapter keeps it.
- Suggestions and voting. F07 owns them.
- Removing the allow-list files. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <documents and taxonomy test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f06 .worktrees/features-f06 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(documents): ...` or `refactor(taxonomy): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f06`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f06`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
