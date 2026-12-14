---
name: Chapter S1d - Split the size-heavy document modules
overview: "Splits the three document modules over the size guideline into named units, with no change in behaviour."
id: S1d
depends_on: ["S1c", "S1e"]
touches: ["apps/api/app/features/documents/domain/", "apps/api/app/features/documents/services/document_cards.py", "apps/api/app/features/documents/dependencies.py", "apps/api/tests/features/documents/", "apps/api/tests/test_feature_layout.py", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# S1d - Split the size-heavy document modules

**Depends on:** S1c, S1e · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After S1d, no module in the document domain or its card service is far over the 100-line guideline. Each module has one concern. The behaviour of every document read is unchanged. The three modules named in the S1 and S1b reports are split: `domain/summary.py`, `domain/card.py` and `services/document_cards.py`.

## Read first

- [gaps-and-decisions.md](../gaps-and-decisions.md): the run ledger S1 review (item 3) and S1b report (item 3). Both defer this split to a chapter.
- The code-structure rules: about 100 lines per module, one concern per unit, no pointless wrappers.
- The refactor-step rules: the audit checklist is run over each containing entity.

## Coordination scope

**Add:**

- New modules under `apps/api/app/features/documents/domain/` and `apps/api/app/features/documents/services/`, one per concern (the implementer names them).
- Inventory rows for each new module in `.plans/features-layering/inventory.md`.

**Edit:**

- `apps/api/app/features/documents/domain/summary.py`, `domain/card.py`, `services/document_cards.py`: the split.
- Importers of the moved names, in `apps/api/app/features/documents/dependencies.py` and in the tests under `apps/api/tests/features/documents/`. Only import paths change.
- `apps/api/tests/test_feature_layout.py` only if the inventory check needs a new row to pass.

**Do not edit:**

- Any behaviour. This chapter adds no test and changes no expected value.
- `apps/api/app/features/documents/repository.py` (the root repository split is a later residual; the ledger records it).
- `apps/web/`.

## Work items

This is a refactor chapter. The TDD rule allows no new test in the refactor step, so it has no red loop. The existing test suite is the guard. Each step is one move, and the suite runs after each move.

1. **Measure.** Record the line count of each of the three modules at the loop head, before any move. Record the same counts after the split.
2. **Split `domain/summary.py`.** Separate the composition (`compose_summary`, the rung choice) from the text helpers (trimming and the sentence and word breaks) and from the source de-duplication (token overlap). Each unit has one concern. Run the document tests after each move.
3. **Split `domain/card.py`.** Separate the card model (`DocumentCard`, `DocumentText`, `DocumentFacts`) from the card builder (`DocumentCardBuilder` and its standing) and from the free functions (`union_categories`, `document_only_card`). Keep the public names importable from one module for the callers, or update each import in the same step.
4. **Split `services/document_cards.py`.** Separate the assembler's read calls from its build calls. The assembler keeps one entry point per read.
5. **Audit.** Walk the audit over each split module and over `dependencies.py`, which was 155 lines at the S1b report. Report the outcome for each.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Existing suites | `tests/features/documents/` passes unchanged in behaviour | Not a TDD loop. A refactor adds no test (refactor-step rule). |

## Review gate

- No test expects a different value. The diff of `tests/features/documents/` changes import paths only.
- Each module that the split touches is at or under about 100 lines, or the refactor report names the reason for the remaining lines.
- The inventory lists every new module, with its real line count and its owner `S1d`.
- The layout tests pass, including `test_feature_layout.py`.

## Out of scope

- The root `repository.py` split (656 lines): a later residual, recorded in the ledger.
- `dependencies.py` split: a later residual, unless the audit requires it.
- Behaviour changes of any kind: S1c, S1e.

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes with the same count as before the split. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. Give the line counts before and after for each module, and the audit outcome for each. State "no refactor needed" with the reason, if that is the outcome._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-s1d` on branch `feat/document-view-s1d` from the loop head, after S1c and S1e are integrated.
- Commit each move as its own commit, with the suite green after each one.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
