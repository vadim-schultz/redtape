---
name: Chapter S1c - Rung 1 provenance
overview: "When the card shows a rung 1 excerpt, it names the procedure the excerpt came from and drops the representative's translation."
id: S1c
depends_on: ["S1b"]
touches: ["apps/api/app/features/documents/domain/card.py", "apps/api/app/features/documents/domain/summary.py", "apps/api/app/features/documents/repository.py", "apps/api/tests/features/documents/test_document_card.py", "apps/api/tests/features/documents/test_document_summary.py"]
execution: chapter-implementer
isProject: false
---

# S1c - Rung 1 provenance

**Depends on:** S1b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After S1c, a document card at rung 1 (`SummaryRung.EXCERPT`) describes the text it shows. Its `description_source` names the procedure that the excerpt came from. Its `translation` is empty, because no translation row stands behind a German excerpt. Rung 0 and rung 2 cards keep the representative's source and translation, as they do today.

## Read first

- [00-architecture.md](../00-architecture.md): D-4 (the summary ladder) and I2 (the singleton detail parity).
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): D-4 and D-5. L3 translates rung 2 only (owner decision, 2026-12-12), so a rung 1 text has no translation.
- The run ledger, S1b row and its open item (1): at rung 1, `description_source` and `translation` still belong to the representative.
- `apps/api/app/features/documents/domain/card.py`: `_document_card` and `DocumentCardBuilder._summary_of`.
- `apps/api/app/features/documents/repository.py`: `member_excerpts` returns `MemberExcerpt(text, role_rank, source)`. Its `source` is the catalogue service id, not a title.
- `apps/api/app/features/candidates/domain/card_builder.py`: how a candidate card sets `description_source`. Use the same form of text.

## Coordination scope

**Add:**

- None.

**Edit:**

- `apps/api/app/features/documents/domain/summary.py` (`MemberExcerpt` gains the source title, with a default, so existing callers still build)
- `apps/api/app/features/documents/domain/card.py` (rung 1 provenance in `_standing` and `_document_card`)
- `apps/api/app/features/documents/repository.py` (`member_excerpts` reads the source title in the same query)
- `apps/api/tests/features/documents/test_document_card.py` (the two new tests)
- `apps/api/tests/features/documents/test_document_summary.py` (only the `MemberExcerpt` constructor, if it needs the new field)

**Do not edit:**

- `apps/api/app/features/documents/domain/summary.py` splits and `card.py` splits belong to S1d, which runs after this chapter.
- `apps/api/app/features/resolution/` (S2 owns it).
- `apps/api/app/features/documents/dependencies.py` (S1e owns the fragment wiring).
- `apps/web/` (the card contract does not change).

## Work items

1. **Loop 1: rung 1 provenance.**
   - Red, happy: `test_rung_1_card_names_the_excerpt_procedure`. The representative's description is too short to pass the quality check, and a second member's excerpt from another procedure is usable. The card's `description_source` equals that procedure's title, not the representative's.
   - Red, negative: `test_rung_1_card_drops_the_representative_translation`. The representative carries a translation. At rung 1 the card's `translation` is `None`.
   - Both tests fail on the current code, because `_document_card` copies the representative's `description_source` and `translation` for every rung.
   - Green: `MemberExcerpt` carries the source title. `member_excerpts` reads it in the same query, so no extra round trip is added. `_document_card` takes the source and the translation from the standing. At rung 1 the standing gives the excerpt's source and no translation. Rung 0 and rung 2 keep the representative's values.
   - Refactor: walk the audit over `card.py` and `summary.py`. The split of the over-size modules is S1d. Here, state only the branch count on the rung decision. If `_document_card` takes more than one branch on the rung, move the rung choice into `_standing` and keep `_document_card` a plain constructor. Report the outcome.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Rung 1 provenance | `test_rung_1_card_names_the_excerpt_procedure` | `test_rung_1_card_drops_the_representative_translation` |

## Review gate

- Both red tests failed for the stated reason before the green change. A failure from a missing module is not a red for this chapter. The test fails on the value.
- Rung 0 and rung 2 cards are unchanged. `test_document_card.py` keeps its existing rung 0 expectations.
- `translation` is `None` at rung 1 and on no other rung change.
- The German-only text rule holds: a rung 1 card still reports `text_locale` as German.

## Out of scope

- The fragment rule for sentences: S1e.
- Splitting `card.py` and `summary.py` into smaller modules: S1d.
- Translating rung 1 text: not planned (L3 translates rung 2 only).
- The rung 2 synthesis: S2 and S2c, already integrated.

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents/test_document_card.py tests/features/documents/test_document_summary.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-s1c` on branch `feat/document-view-s1c` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
