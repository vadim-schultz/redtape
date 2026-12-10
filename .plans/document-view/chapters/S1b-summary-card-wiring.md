---
name: Chapter S1b - Summary card wiring
overview: "Wires the summary composer into the document card, so that a member excerpt replaces a failing representative description, with the fragment check passed in through a provider."
id: S1b
depends_on: ["S1"]
touches: ["apps/api/app/features/documents/domain/card.py", "apps/api/app/features/documents/services/document_cards.py", "apps/api/app/features/documents/repository.py", "apps/api/app/features/documents/dependencies.py", "apps/api/tests/features/documents/test_document_summary_wiring.py", "apps/api/tests/features/documents/test_document_card.py"]
execution: chapter-implementer
isProject: false
---

# S1b - Summary card wiring

**Depends on:** S1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The document card's description comes from the S1 composer. Rung 0 keeps the representative's description. Rung 1 uses the best member excerpt. When no member excerpt passes, the card keeps today's description; rung 2 belongs to S2. The card description keeps the 300-character trim (D-5). The fragment check comes from resolution through a Litestar provider in `dependencies.py` (I7).

Chief decision, 2026-12-10: the wiring was split out of S1. It needs `document_cards.py`, `repository.py` and `dependencies.py`, which are outside S1's declared touches.

## Read first

- [S1](S1-summary-composer.md) and the composer in `domain/summary.py`.
- `_document_card` in `domain/card.py`, and `DocumentCardAssembler` in `services/document_cards.py`.
- `apps/api/app/features/resolution/domain/fragments.py` (`is_document_name`). Read it. Do not import it into the documents domain or services.
- The provider pattern in `dependencies.py`, as used for the member reader in V2.

## Coordination scope

**Edit:**

- `apps/api/app/features/documents/domain/card.py`: the description branch of `_document_card` calls the composer. Card.py already imports `discount_confidence` from resolution. That import is pre-existing, so leave it alone.
- `apps/api/app/features/documents/services/document_cards.py`: `DocumentCardAssembler` passes the member mention excerpts and their roles into the card.
- `apps/api/app/features/documents/repository.py`: one new read. It returns the mention excerpts and roles of the document's members.
- `apps/api/app/features/documents/dependencies.py`: a provider builds the fragment check from `is_document_name` and gives it to the assembler.

**Add:**

- `apps/api/tests/features/documents/test_document_summary_wiring.py`.

**Do not edit:**

- `apps/api/app/features/candidates/` (reuse only).
- `apps/api/app/features/resolution/` (reuse only, through the provider).
- The candidate card text (D-5).
- `apps/web/`.
- `apps/web/src/test/contract/openapi.schemas.json`. The composer adds no API field, so the chief does not expect a snapshot change.

## Work items

1. **Loop 1: rung 1 in the document card.**
   - Red, happy: `test_document_card_uses_a_member_excerpt_when_the_representative_fails`. The representative's description is a fragment, and a member mention passes. The card description is the composed excerpt, trimmed to 300 characters.
   - Red, negative: `test_document_card_keeps_its_description_when_no_member_excerpt_passes`. The representative fails and no member passes. The card description is unchanged from today.
   - Green: read the member mention excerpts in the repository, pass them to the composer through the assembler, and use the composed text in the card.
   - Refactor: walk the audit over `DocumentCardAssembler` and `_document_card`. The assembler now builds one composer input for each card. Report the outcome.
2. **Loop 2: the fragment check comes from a provider.**
   - Red, happy: `test_fragment_check_is_injected_by_the_provider`. The provider builds the assembler with the fragment check. A fragment title is rejected by the composer through that check.
   - Red, negative: `test_assembler_without_a_fragment_check_is_rejected`. Constructing the assembler without the check raises `TypeError`. It is not silently defaulted.
   - Green: add the provider in `dependencies.py` and the required argument on the assembler.
   - Refactor: no new branch in the assembler. Walk the audit over `dependencies.py`'s document providers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Rung 1 in the card | `test_document_card_uses_a_member_excerpt_when_the_representative_fails` | `test_document_card_keeps_its_description_when_no_member_excerpt_passes` |
| Fragment check | `test_fragment_check_is_injected_by_the_provider` | `test_assembler_without_a_fragment_check_is_rejected` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The candidate card text is unchanged. The layout test passes.
- The new read in `repository.py` runs once per card batch, not once per member.

## Out of scope

- LLM synthesis at rung 2: S2.
- Translation of the summary: L3.
- The `excerpt[:300]` trim of candidate cards (D-5).

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents/test_document_summary_wiring.py tests/features/documents/test_document_summary.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-s1b` on branch `feat/document-view-s1b` from the loop head, after S1 is integrated.
- Commit the red tests first, then the green change, then the refactor.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
