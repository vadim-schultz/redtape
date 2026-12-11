---
name: Chapter L2 - Inline localized text in the API
overview: "Serves the translated title and description of candidate and document cards for the request locale, with a text_locale field that names the language served."
id: L2
depends_on: ["L1", "V2"]
touches: ["apps/api/app/features/candidates/domain/card_builder.py", "apps/api/app/features/candidates/services/card_context.py", "apps/api/app/features/documents/services/document_cards.py", "apps/api/app/features/documents/domain/card.py", "apps/api/app/schema/document/read.py", "apps/api/app/schema/candidate/", "apps/api/tests/features/translation/test_card_localized_text.py", "apps/api/app/features/candidates/repositories/translations.py", "apps/api/app/features/documents/services/document_read.py", "apps/api/tests/test_candidates_translation_api.py", "apps/web/src/features/candidates/types/index.ts", "apps/web/src/test/contract/contract.test.ts"]
execution: chapter-implementer
isProject: false
---

# L2 - Inline localized text in the API

**Depends on:** L1, V2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After L2, candidate and document cards and details return the `title` and `description` for the request locale, and a `text_locale` field that names the language served. A reader without a translation gets the German source, and `text_locale` is `de`. The `translation` summary stays in the response, marked deprecated. The API changes are additive.

## Read first

- [00-architecture.md](../00-architecture.md): I3, the rule that every localized field says its language.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- L1 defines the columns this chapter reads.

## Coordination scope

**Edit:**

- `apps/api/app/features/candidates/services/card_context.py` (read the columns in the existing batch query)
- `apps/api/app/features/candidates/domain/card_builder.py` (`CardContext.translation_of` and `describe`)
- `apps/api/app/features/documents/services/document_cards.py` and `apps/api/app/features/documents/domain/card.py` (document cards read the representative's text)
- `apps/api/app/schema/document/read.py` (`text_locale`, and the deprecation note on `translation`)
- `apps/api/app/schema/candidate/` (`text_locale`)

**Add:**

- `apps/api/tests/features/translation/test_card_localized_text.py` (new)

**Do not edit:**

- `apps/api/app/features/documents/services/document_related.py` (V3).
- `apps/api/app/features/resolution/` (S2).
- `apps/web/`.

## Work items

1. **Loop 1: the request locale.**
   - Red, happy: `test_card_serves_translated_text_for_the_request_locale` asserts that a card for `en` returns the English title and description and `text_locale` `en`.
   - Red, negative: `test_card_falls_back_to_german_without_a_translation` asserts `text_locale` `de` and the German text.
   - Green: read the columns in the batch query that `CardContextBuilder` already runs. Add no new query per card.
   - Refactor: `CardContext.translation_of` returns the served text and its locale as one value. Extract `describe` as a pure function. Walk the audit over `CardContext` and `CardContextBuilder`.
2. **Loop 2: stale and German readers.**
   - Red, happy: `test_german_reader_sees_source_text` asserts that a `de` request returns the source and `text_locale` `de`.
   - Red, negative: `test_stale_translation_is_still_served` asserts that a stale row is still served, with its locale.
   - Green: the stale check does not change the served text. It changes only the internal marker, which the response no longer carries.
   - Refactor: no branch for the stale case in the card builder. Walk the audit over the document card domain module.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Request locale | `test_card_serves_translated_text_for_the_request_locale` | `test_card_falls_back_to_german_without_a_translation` |
| German and stale | `test_german_reader_sees_source_text` | `test_stale_translation_is_still_served` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- Every localized field has a `text_locale` (I3).
- The response adds fields only. The OpenAPI change is additive, checked at integration.

## Out of scope

- The evidence text (sources and edge conditions): L4.
- The document summary translation: L3.
- The web: L5b.

## Verification

```bash
cd apps/api && uv run pytest tests/features/translation/test_card_localized_text.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l2` on branch `feat/document-view-l2` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
