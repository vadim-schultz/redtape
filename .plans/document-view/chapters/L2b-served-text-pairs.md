---
name: Chapter L2b - One language per served pair
overview: "Serves a card's title and description in one language, the request locale when one translation row supplies both, otherwise German for both, and names that language in text_locale."
id: L2b
depends_on: ["L2", "S1b"]
touches: ["apps/api/app/features/candidates/domain/card_builder.py", "apps/api/app/features/candidates/domain/links.py", "apps/api/app/features/candidates/services/card_context.py", "apps/api/app/features/candidates/repositories/translations.py", "apps/api/app/features/documents/domain/card.py", "apps/api/app/features/documents/services/document_cards.py", "apps/api/app/features/documents/services/document_read.py", "apps/api/app/schema/candidate/", "apps/api/app/schema/document/read.py", "apps/api/tests/features/translation/test_card_localized_text.py", "apps/api/tests/test_candidates_public_api.py"]
execution: chapter-implementer
isProject: false
---

# L2b - One language per served pair

**Depends on:** L2, S1b · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

A card shows its title and its description in one language. The request locale is used only when a single translation row supplies both the title and the description in that locale. Otherwise the card serves German for both, and `text_locale` is `de`. The owner's rule is that the title, the description and the translations all follow the language the user chose, so a mixed pair is never served.

This changes L2's behaviour in one place. L2 took the title from the title order when no row existed, so a card could show a title in another language next to a German description. Under this chapter, that title is German.

## Read first

- L2's chapter and its test file, `apps/api/tests/features/translation/test_card_localized_text.py`.
- `apps/api/tests/test_candidates_public_api.py`, `test_candidate_card_resolves_the_title_for_the_requested_locale`. This test asserts the title order without a row. It encodes the mixed-pair behaviour that this chapter removes. Change its expectation to the pair rule, and name the change in your report.
- S1b's rung-1 wiring in `documents/domain/card.py`. A rung-1 card's description is a composed German excerpt, so its pair is German.

## Coordination scope

**Edit:** the files in the touches. Each one contributes to the served pair, or to its label.

**Do not edit:** the web app, lock files, migrations, or the translation seed files. Do not add a documents-domain import of candidates code (I7). Resolve the pair in the service layer and pass it in, as L2 does.

## Red: paired tests per loop

Loop 1, candidate card.
- Happy: an English reader with an English row that supplies both title and description gets both in English, and `text_locale` is `en`. This is the existing L2 test.
- Negative: an English reader with an English row that supplies the title but a NULL description gets the German title and the German description, and `text_locale` is `de`. This is new. It fails on L2's current code, which serves the English title.

Loop 2, document card, composed excerpt.
- Happy: an English reader, a representative whose English row supplies both title and description, so the description is the translated text. Both are English, and `text_locale` is `en`.
- Negative: an English reader, a representative with an English title row, and a rung-1 composed German excerpt as the description. The card serves the German title and the German excerpt, and `text_locale` is `de`.

Loop 3, memberless document card.
- Happy: an English document whose own row supplies both title and description gets both in English.
- Negative: an English document whose row supplies only the title gets the German title and the German description.

Loop 4, document detail.
- Happy: an English detail with a complete English pair shows the English title and description, and `text_locale` is `en`.
- Negative: an English detail whose row supplies only the title shows German for both, and `text_locale` is `de`. The existing guard, `test_a_translation_row_does_not_change_the_detail_source_title`, still holds, because it has no row.

Loop 5, candidate neighbour.
- Add `text_locale` to `CandidateNeighbour` in `candidates/domain/links.py`.
- Happy: an English neighbour with a complete English pair gets both in English, and `text_locale` is `en`.
- Negative: a neighbour with a partial pair gets the German pair, and `text_locale` is `de`.

Every loop follows the rules: Red fails on the missing behaviour, Green is the smallest change, and the refactor audit covers the containing module. The changed expectation in `test_candidate_card_resolves_the_title_for_the_requested_locale` is part of Loop 1's Green.

## Refactor

The served-pair rule is one predicate. Put it in one place, not in each card builder. Check `card.py` and `document_cards.py` for the size guideline. Splitting them into directory modules is a separate chapter, S1e, so only avoid growing them.

## Gate

Narrow: the L2 test file, the public API test, and the candidate tests that use the title. Full: `flock ... ./ci.sh`, EXIT=0. The OpenAPI snapshot changes because `CandidateNeighbour` gains a field. Do not regenerate the snapshot. Report the failure and the diff, and the chief regenerates it on the branch.
