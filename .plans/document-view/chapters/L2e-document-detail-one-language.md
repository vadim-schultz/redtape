---
name: Chapter L2e - One language in the document detail and card
overview: "Makes the document card and the document detail choose one language together, from every translated text in the response, so the card and the detail agree. Moves the group label out of the request locale."
id: L2e
depends_on: ["L2d"]
touches: ["apps/api/app/features/documents/services/document_cards.py", "apps/api/app/features/documents/domain/card.py", "apps/api/app/features/documents/services/documents.py", "apps/api/app/features/documents/services/document_read.py", "apps/api/app/features/documents/services/document_links.py", "apps/api/app/schema/document/read.py", "apps/api/tests/features/documents/test_document_one_language.py"]
execution: chapter-implementer
isProject: false
---

# L2e - One language in the document detail and card

**Depends on:** L2d · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Why this chapter exists

L2d applied the rule to the document neighbours. The detail's Loop 2 needs three more files. The card builds its title in the request locale before the detail mapper runs, so a detail can say German while its card stays English. The card and the detail must decide together.

The rule, from the owner on 2026-12-11: a response is English only when every translated text in it has an English value. Otherwise the whole response is German. German is the fallback.

## Goal

After L2e, the document card and the document detail of one document serve the same language. Each response carries the matching `text_locale`. The group label in the detail follows the same decision, not the request locale.

## Read first

- `apps/api/app/features/documents/services/documents.py`: `get_document_detail` builds the card in the request locale, before the detail mapper runs.
- `apps/api/app/features/documents/services/document_cards.py`: `_group_read` calls `DocumentGroupRead.from_group(group, page.locale)`. `_card` and `_facts` set the card's title, description and `text_locale`.
- `apps/api/app/features/documents/domain/card.py`: `DocumentCardBuilder._summary_of` decides the card's language.
- `apps/api/app/features/candidates/domain/card_builder.py`: `served_pair`, `is_complete` and `served_label`. Reuse them. Do not copy them, and do not import candidates code into the documents domain (I7).

## Coordination scope

**Edit:** the six files in the touches. The card builder and the candidate domain are read-only.

**Do not edit:** the document neighbours (L2d), the web, the API routes, migrations, lock files, or the OpenAPI snapshot. The chief regenerates the snapshot after integration.

## Work items

1. **Loop 1: the card and the detail agree.**
   - Red, happy: `test_card_and_detail_serve_english_when_every_translated_text_is_english` asserts that a document whose card and detail texts all have English values serves English on both, with `text_locale` `en` on both.
   - Red, negative: `test_card_and_detail_serve_german_when_one_detail_text_lacks_english` asserts that one note without an English value makes the card and the detail German, with `text_locale` `de` on both.
   - Green: decide the language once per document response, from the card's and the detail's translated texts. Pass that decision to the card builder and to the detail mapper.
   - Refactor: one function decides the language for a document response. The card and the detail both call it. Walk the audit over `document_cards.py` and `documents.py`.
2. **Loop 2: the group label follows the decision.**
   - Red, happy: `test_group_label_follows_the_response_language` asserts that in an English response the group label is English, whatever the request locale.
   - Red, negative: `test_group_label_is_german_in_a_german_response` asserts that in a German response the group label is German, even when the request asks for English.
   - Green: pass the response's language to `DocumentGroupRead.from_group`, not the request locale.
   - Refactor: remove the request-locale argument from the group path, if nothing else uses it.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Card and detail | `test_card_and_detail_serve_english_when_every_translated_text_is_english` | `test_card_and_detail_serve_german_when_one_detail_text_lacks_english` |
| Group label | `test_group_label_follows_the_response_language` | `test_group_label_is_german_in_a_german_response` |

## Review gate

- Each red test failed for the stated reason before the green change.
- The card and the detail of one document never disagree on `text_locale`.
- The documents domain does not import candidates code.

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents tests/features/translation --no-cov
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow run passes. The full gate may fail only in `tests/test_openapi_snapshot.py`, because the new fields change the schema. Report that failure by name. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l2e` on branch `feat/document-view-l2e` from the loop head, after L2d is integrated.
- Commit the red tests first, then the green change.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff regenerates the OpenAPI snapshot on the branch, then merges the branch with `git merge --no-ff`.
