---
name: Chapter S1 - Summary composer and quality check
overview: "Adds a pure function that picks and composes a document summary, and reports which rung of the summary ladder it used."
id: S1
depends_on: ["V1"]
touches: ["apps/api/app/features/documents/domain/", "apps/api/app/shared/card/", "apps/api/tests/features/documents/test_document_summary.py", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# S1 - Summary composer and quality check

**Depends on:** V1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After S1, a pure function picks and composes the summary of a document and reports its rung (0, 1 or "needs rung 2"). Rung 0 keeps the representative's description when it passes the quality check. The quality check needs at least 40 characters, a sentence boundary at the end, and no list or fragment. Rung 1 picks the best excerpt across all members' mentions (role order, dedupe at token overlap 0.8) and trims it at a sentence boundary. The function is used by the document card and the document detail only (D-5).

## Read first

- [00-architecture.md](../00-architecture.md): I2, and the summary ladder.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- `apps/api/app/features/resolution/domain/fragments.py` has `is_document_name`. The fragment rule lives in resolution. Do not import resolution into the documents domain (I7).

## Coordination scope

**Add:**

- `apps/api/app/features/documents/domain/summary.py` (new feature module; add its inventory row)
- `apps/api/tests/features/documents/test_document_summary.py` (new)

**Edit:**

- `apps/api/app/features/documents/domain/card.py` (the description branch of `_document_card` calls the composer)
- `apps/api/app/shared/card/` (only if the trim rule is shared; otherwise leave it)
- `.plans/features-layering/inventory.md` (one row)

**Do not edit:**

- `apps/api/app/features/resolution/` (S2 owns it).
- The candidate card text (D-5).
- `apps/web/`.

## Work items

1. **Loop 1: rung 0 and rung 2.**
   - Red, happy: `test_good_representative_description_is_kept_as_rung_0` returns the representative's text and rung 0.
   - Red, negative: `test_no_acceptable_excerpt_returns_rung_2_needed` returns rung "needs rung 2" when no excerpt passes.
   - Green: the quality check as a pure function. It returns the rung and the text.
   - Refactor: extract `_passes_quality(text)` as a pure function. Walk the audit over the composer module.
2. **Loop 2: rung 1 and trimming.**
   - Red, happy: `test_weak_description_is_replaced_by_a_better_member_excerpt`.
   - Red, negative: `test_trim_never_cuts_inside_a_word`.
   - Green: pick the best excerpt across members in role order. Dedupe at token overlap 0.8. Trim at a sentence boundary, or at a word boundary when there is none.
   - Refactor: `_document_card`'s description branch becomes one call to the composer. The fragment check is a callable parameter that the service passes in, so the domain imports nothing from resolution (I7).

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Rung 0 and rung 2 | `test_good_representative_description_is_kept_as_rung_0` | `test_no_acceptable_excerpt_returns_rung_2_needed` |
| Rung 1 and trimming | `test_weak_description_is_replaced_by_a_better_member_excerpt` | `test_trim_never_cuts_inside_a_word` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The composer is pure. It does no I/O.
- The inventory row names the layer `domain`, the owner `S1`, and the line count.

## Out of scope

- LLM synthesis at rung 2: S2.
- Translation of the summary: L3.

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents/test_document_summary.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

After the merge, the chief of staff runs the quality check over the production descriptions in one read-only command, with the probe environment sourced only inside it. The chief records the share of documents that fail. The count goes to the ledger.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-s1` on branch `feat/document-view-s1` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
