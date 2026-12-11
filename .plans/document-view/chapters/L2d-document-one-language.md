---
name: Chapter L2d - One language in the document detail and neighbours
overview: "Applies the L2c rule to the parts of the document detail and the document neighbours that still choose a language per field: the group label, jurisdiction paths, requirement titles and notes, member titles, and the neighbour title, description and procedure title."
id: L2d
depends_on: ["L2c"]
touches: ["apps/api/app/features/documents/services/document_read.py", "apps/api/app/features/documents/services/document_links.py", "apps/api/app/features/documents/domain/neighbours.py", "apps/api/app/schema/document/read.py", "apps/api/app/schema/document/neighbours.py", "apps/api/tests/features/documents/test_document_one_language.py"]
execution: chapter-implementer
isProject: false
---

# L2d - One language in the document detail and neighbours

**Depends on:** L2c · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

L2c applied the owner's language rule to the candidate neighbour, the candidate source and the document card. Three areas still choose a language per field:

- the document neighbours (ingress and egress): title, description and procedure title
- the document detail: group label, jurisdiction path names, requirement titles and notes, and member titles

The rule, from the owner on 2026-12-11: a response is English only when every translated text in it has an English value. Otherwise the whole response is German. German is the fallback.

After L2d, each of these two areas serves one language. Each response carries `text_locale` for that language.

## Read first

- `apps/api/app/features/candidates/domain/card_builder.py`: `served_pair`, `is_complete` and `served_label`. This is the rule to reuse. Do not copy it.
- `apps/api/app/features/documents/services/document_read.py` and `document_links.py`: the `pick_i18n` calls per field. These are the choices to replace.
- `apps/api/app/features/documents/domain/neighbours.py` and `apps/api/app/schema/document/neighbours.py`: the document neighbour type and schema. They have no `text_locale` yet.
- `apps/api/app/schema/document/read.py`: the detail schema.

## Coordination scope

**Edit:** the six files in the touches.

**Do not edit:** the candidate domain (L2c), the card builder, the web, the API routes, migrations, lock files, the OpenAPI snapshot (the chief regenerates it after integration).

**Import rule (I7):** the documents domain must not import candidates code. Use the shared rule through the service layer, as L2c did.

## Work items

1. **Loop 1: a document neighbour serves one language.**
   - Red, happy: `test_neighbour_serves_english_when_title_description_and_procedure_title_are_english` asserts that a neighbour whose three texts all have English values serves English, with `text_locale` `en`.
   - Red, negative: `test_neighbour_serves_german_for_all_three_when_any_text_lacks_english` asserts that a neighbour whose procedure title has no English value serves German for all three, with `text_locale` `de`.
   - Green: decide the neighbour's language once, from its three texts, and serve all three in that language.
   - Refactor: remove the per-field `pick_i18n` calls in `document_links.py` for the neighbour. Walk the audit.
2. **Loop 2: the document detail serves one language.**
   - Red, happy: `test_detail_serves_english_when_every_translated_text_is_english` asserts that a detail whose group label, jurisdiction names, requirement titles and notes, and member titles all have English values serves English, with `text_locale` `en`.
   - Red, negative: `test_detail_serves_german_throughout_when_one_text_lacks_english` asserts that one requirement note without an English value makes the whole detail German, with `text_locale` `de`.
   - Green: decide the detail's language once, from every translated text in it, and serve every part in that language.
   - Refactor: one function decides the language for a response. The detail and the neighbour both call it. Walk the audit over `document_read.py`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Neighbour | `test_neighbour_serves_english_when_title_description_and_procedure_title_are_english` | `test_neighbour_serves_german_for_all_three_when_any_text_lacks_english` |
| Detail | `test_detail_serves_english_when_every_translated_text_is_english` | `test_detail_serves_german_throughout_when_one_text_lacks_english` |

## Review gate

- Each red test failed for the stated reason before the green change.
- No `pick_i18n` call remains in `document_read.py` or `document_links.py` for a translated field.
- The documents domain does not import candidates code.
- The new `text_locale` field is additive in the schema.

## Out of scope

- Catalogue procedure titles that lack an English value. Most do not. The owner decides how they are filled. This chapter does not translate them.
- Splitting `document_read.py`: S1e.

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents tests/features/translation --no-cov
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow run passes. The full gate may fail only in `tests/test_openapi_snapshot.py`, because the new `text_locale` field changes the schema. Report that failure with its test name and the stages that did run. The chief regenerates the snapshot on the branch. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l2d` on branch `feat/document-view-l2d` from the loop head, after L2c is integrated.
- Commit the red tests first, then the green change.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff regenerates the OpenAPI snapshot on the branch, then merges the branch into the loop branch with `git merge --no-ff`.
