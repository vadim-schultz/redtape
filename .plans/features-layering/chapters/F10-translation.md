---
name: Chapter F10 - translation
overview: "Moves the translation feature into the target layout. It updates the pinned path in the snapshot enqueue layering test, and it splits the largest translation modules at their layer seams."
id: F10
depends_on: [F09]
touches:
  - apps/api/app/features/translation/
  - apps/api/tests/feature_layout/translation.txt
  - apps/api/tests/test_snapshot_enqueue_layering.py
  - apps/api/app/features/candidates/domain/card_builder.py
  - apps/api/app/features/candidates/controller.py
  - apps/api/app/features/candidates/dependencies.py
  - apps/api/app/features/candidates/router.py
  - apps/api/app/features/candidates/domain/translation_summary.py
  - apps/api/app/features/discovery/candidate_service.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/discovery/flow/queues.py
  - apps/api/app/features/discovery/flow/translation.py
  - apps/api/app/features/discovery/router.py
  - apps/api/app/features/search/services/search.py
  - apps/api/app/features/search/services/translation_subscriber.py
  - apps/api/scripts/backfill_search_locale.py
  - apps/api/scripts/backfill_snapshot_translations.py
  - apps/api/scripts/backfill_translations.py
  - apps/api/scripts/upgrade_tail_translations.py
  - apps/api/tests/features/translation/test_fair_selection_priority.py
  - apps/api/tests/features/translation/test_priority_bands.py
  - apps/api/tests/search_locale_support.py
  - apps/api/tests/snapshot_machine_support.py
  - apps/api/tests/test_document_translation_api.py
  - apps/api/tests/test_search_locale_text.py
  - apps/api/tests/test_snapshot_enqueue_mentions.py
  - apps/api/tests/test_snapshot_machine_api.py
  - apps/api/tests/test_snapshot_machine_store.py
  - apps/api/tests/test_snapshot_phase_priority.py
  - apps/api/tests/test_snapshot_priority.py
  - apps/api/tests/test_snapshot_upsert.py
  - apps/api/tests/test_translation_complete.py
  - apps/api/tests/test_translation_enqueue.py
  - apps/api/tests/test_translation_queue.py
  - apps/api/tests/test_translation_source_hash.py
  - apps/api/tests/test_translation_store.py
  - apps/api/tests/translation_support.py
execution: chapter-implementer
isProject: false
---

# F10 - translation

**Depends on:** F09 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The translation feature follows the target layout. The feature belongs to cycle K1. This chapter keeps that cycle, and it adds no new import between features (D10). The test `tests/test_snapshot_enqueue_layering.py` pins `features/translation/snapshot_enqueue.py`. After F10, that pin names the new path, and its assertions are unchanged. After F10, no translation module remains at a legacy path, and behavior is unchanged.

## Read first

- 00-architecture.md: Layout, and invariants I1 to I6.
- 01-rollout.md: Per-chapter gate, and the batch note for K1.
- gaps-and-decisions.md: D2, D4, D5, D10, D18 and D19.
- inventory.md: the rows for translation, its importers, its allow-list entries and its test files.
- `apps/api/tests/test_snapshot_enqueue_layering.py`. C1 widened its helpers. Read the file before you move `snapshot_enqueue.py`.

## Coordination scope

**Add:** the target paths in `inventory.md` for each moved module, and any package that `inventory.md` names.

**Edit:**

- The translation modules under `apps/api/app/features/translation/`.
- The import lines and patch strings that point at a moved translation module, in the importer files that `inventory.md` lists for F10. Change only those lines.
- `apps/api/tests/test_snapshot_enqueue_layering.py`. Change the pinned path to the new location of `snapshot_enqueue.py`. Do not weaken an assertion. Do not remove a check.
- `apps/api/tests/feature_layout/translation.txt`. Remove the entries that F10 owns.

**Do not edit:**

- `apps/api/app/main.py` (D5), and any route path.
- Any other line in the importer files.
- Allow-list entries that another chapter owns.
- Any file under `.plans/features-layering/`.

## Work items

1. **Red.** Remove the entries that F10 owns from `apps/api/tests/feature_layout/translation.txt`. For F10 that is every entry. Commit the change as `test(layout): empty the translation allow-list`. Run `uv run pytest tests/test_feature_layout.py -k translation -q`. Confirm that `test_no_unlisted_layout_violations[translation]` fails and names each module that violates I1 or I2.
2. **Green.** Move each translation module to its target path in `inventory.md`. Split a module only when `inventory.md` marks it for a split. Update the pinned path in `test_snapshot_enqueue_layering.py`, and keep its assertions. Rewrite each import and string-literal patch target that names a moved module (D19). Make no import that the code lacks today (D10). Run `uv run ruff check --fix --select I` on the touched files. Run the guard test, the translation test files and `test_snapshot_enqueue_layering.py`. Commit the change as `refactor(translation): ...`.
3. **Happy path.** `test_no_unlisted_layout_violations[translation]` passes. The translation test files pass. `test_snapshot_enqueue_layering.py` passes with the new path.
4. **Negative path.** The four synthetic-violation tests from C1 still pass. The collected test count has not dropped.
5. **Refactor.** Audit every module in `features/translation/` against the refactor-step checklist. Report each module over 100 lines with its outcome: split, or kept with the reason. Re-run the translation tests after each extraction.

Refactor candidates. The scan counts eleven translation modules over 100 lines. The plan names these five:

- `translation/snapshot_repository.py` (183 lines). It is a repository. Split it into a `repositories/` package when it holds two or more independent sets of queries.
- `translation/repository.py` (160 lines). Decide its layer by what it does. Split it when it mixes SQL with mapping.
- `translation/snapshot_enqueue.py` (156 lines). Keep the pinned path in mind. Split the enqueue rule from the queue call, and keep the enqueue entry point at its pinned path, or update the pin as described above.
- `translation/source.py` (131 lines). Split it when it mixes a source adapter with a domain value.
- `translation/document_read_service.py` (131 lines). It is a service. Split it when it holds more than one independent read.

`inventory.md` names the other six translation modules over 100 lines. Audit each one.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Feature layout guard | `test_no_unlisted_layout_violations[translation]` passes | Red step: the test fails and names each violating module |
| Pinned path | `test_snapshot_enqueue_layering.py` passes with the new path, and its assertions are unchanged | The old path fails the pin test (I6) |
| Synthetic violations (C1) | Still pass after the move | `test_extra_root_module_is_flagged`, `test_controller_importing_repository_is_flagged`, `test_service_importing_controller_is_flagged`, `test_repository_importing_service_is_flagged` |
| Translation behavior | The translation test files pass, as listed in `inventory.md` | Collected test count is at or above the C0 baseline |
| Repository guard (C1) | `test_translation_check_matches_plural_package` passes for the new `repositories/` package | The repository guard still matches the plural package after the move |

## Review gate

- The guard, the translation test files and `test_snapshot_enqueue_layering.py` pass.
- Every moved module matches its target in `inventory.md`. No module remains at its legacy path (I6).
- The diff of `test_snapshot_enqueue_layering.py` changes only the pinned path.
- `git diff --name-only` lists only the files in the touches list and the importer files that `inventory.md` names for F10.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
- The return includes the pull request URL, the remote CI result (pass, fail or not verified), the merge state, the refactor outcome, the test evidence, a diff summary, any integration conflict, the `editorial gate` field and the `language gate` field (D16).

## Out of scope

- Search, which F09 owns. Candidates, which F08 owns.
- Discovery. F11 to F14 own it.
- Breaking the K1 cycle. This chapter keeps it.
- Removing the allow-list file. Z1 owns that.

## Verification

```bash
# Run from the chapter worktree root.
cd apps/api
PYTHONPATH=. DATABASE_URL=sqlite:///test.db uv run ruff format --check . && uv run ruff check . && uv run mypy app scripts
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest tests/test_architecture.py tests/test_feature_layout.py tests/test_snapshot_enqueue_layering.py <translation test files from inventory.md> -q
cd ../.. && ./ci.sh
```

Expected: ruff and mypy exit 0. pytest passes. `./ci.sh` exits 0. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.

## Refactor report

_Filled in by the implementer. List each module over 100 lines with its outcome, or write "no refactor needed" with the reason._

## Git workflow

- Run `cd apps/api && uv sync --frozen` in the new worktree before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Create the chapter worktree from the loop branch: `git fetch origin && git worktree add -b refactor/features-f10 .worktrees/features-f10 origin/refactor/features-layering`.
- Commit the red change first, as `test(layout): ...`. Then commit the green change, as `refactor(translation): ...`.
- Before you push, run the narrow verification and `./ci.sh` from the worktree root on the final commit. Push only after both pass: `git push -u origin refactor/features-f10`.
- Open a pull request into the loop branch: `gh pr create --base refactor/features-layering --head refactor/features-f10`. Link this chapter file in the description. End the description with the attribution line that the session specifies.
- Do not merge the pull request. The chief merges it with `gh pr merge` after the required checks pass.
