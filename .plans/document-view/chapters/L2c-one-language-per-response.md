---
name: Chapter L2c - One language per response
overview: "Serves every translated text in one response in one language: English only when every translated text the response shows has an English value, otherwise German throughout, with text_locale naming it."
id: L2c
depends_on: ["L2b"]
touches: ["apps/api/app/features/candidates/domain/card_builder.py", "apps/api/app/features/candidates/domain/links.py", "apps/api/app/features/candidates/services/card_context.py", "apps/api/app/features/documents/domain/card.py", "apps/api/app/features/documents/services/document_cards.py", "apps/api/app/features/documents/services/document_read.py", "apps/api/app/schema/candidate/", "apps/api/app/schema/document/read.py", "apps/api/tests/features/translation/test_card_localized_text.py", "apps/api/tests/test_candidates_public_api.py"]
execution: chapter-implementer
isProject: false
---

# L2c - One language per response

**Depends on:** L2b · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The owner's rule: one language everywhere as much as possible. A response, meaning one card, one detail, or one neighbour, is served in one language. English is used only when every translated text in that response has an English value. If any text in it lacks an English value, the whole response is German, and `text_locale` is `de`. The German original is the fallback, so the reader never sees a mixed response.

This extends L2b. L2b made the card pair consistent. L2c covers the other texts in the same response: the document detail's own title, and the `procedure_title` on `CandidateNeighbour` and `CandidateSource`.

## Read first

- L2b's chapter and its `served_pair()` predicate in `candidates/domain/card_builder.py`. Extend that predicate. Do not add a second one.
- `documents/services/document_read.py`, `_own_title`. The detail title currently takes the document's own title in the card's `text_locale`, and falls back to German when absent. This produces the mixed response the owner rejected.
- `candidates/domain/links.py`. `CandidateNeighbour` and `CandidateSource` serve `procedure_title` in the request locale, with no `text_locale`.
- The procedure title's source is the catalogue service's `title_i18n`. Check whether every catalogue title has an English value. Report what you find. Where it does not, the response falls back to German, by the rule above.

## Coordination scope

**Edit:** the files in the touches. Each one contributes to a response's language.

**Do not edit:** the web app, lock files, migrations, the translation seed files, or `.plans/`. Do not add a documents-domain import of candidates code (I7). Pass the resolved language in from the service layer, as L2 and L2b do.

## Red: paired tests per loop

Loop 1, the detail title follows the response.
- Happy: an English detail whose document has an English own title, an English description, and an English card pair. The detail shows English for title and description, and `text_locale` is `en`.
- Negative: an English detail whose card pair is complete in English, but whose document has no English own title. The detail shows German for title and description, and `text_locale` is `de`. This is new. It fails on L2b, which serves the English description with a German title.

Loop 2, the procedure title follows the response.
- Happy: an English neighbour whose pair is complete in English, and whose procedure title has an English value. Title, description and `procedure_title` are English, and `text_locale` is `en`.
- Negative: an English neighbour whose pair is complete in English, but whose procedure title has no English value. Title, description and `procedure_title` are German, and `text_locale` is `de`.

Loop 3, the same for `CandidateSource.procedure_title`.
- Happy and negative, with the same shape as Loop 2, on the candidate source. If the source has no `text_locale` field, add one, so the language is named where the text is shown.

Loop 4, the card and detail agree.
- Happy: an English candidate card and its detail, with a complete English set, report the same `text_locale`.
- Negative: an English card whose detail lacks an English title reports `de` on both.

Every loop follows the rules: Red fails on the missing behaviour, Green is the smallest change, and the refactor audit covers the containing module. Loop 1's Red must fail on L2b's code, not on a missing field.

## Changed expectations

Change an existing expectation only when it encodes the mixed response, and name each change in your report. Do not delete a test. The title-order test in `test_candidates_public_api.py` is already changed by L2b. Check it still matches the rule.

## Refactor

The response-language rule is one predicate, reused by the card, the detail, the neighbour and the source. No second copy. Keep the predicate pure, and free of I/O.

## Gate

Narrow: the L2 and L2b test files, the public API test, and the candidate and document tests that use the detail and neighbour. Full: `flock ... ./ci.sh`, EXIT=0. The OpenAPI snapshot changes if `CandidateSource` or the detail gains a field. Do not regenerate the snapshot. Report the failure and the diff, and the chief regenerates it on the branch.
