---
name: Chapter L5d - Headers carry the text's language
overview: "Sets the lang attribute on the candidate and document headers and cards from the served text_locale, so each title reads in its own language. Waits for V5, which adds the document fields."
id: L5d
depends_on: ["L5b", "V5"]
touches: ["apps/web/src/components/data-display/EntityHeader.tsx", "apps/web/src/features/candidates/components/CandidateDetailView/CandidateHeader.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentHeader.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentSummaryCard.tsx", "apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx", "apps/web/src/features/documents/types/index.ts", "apps/web/src/features/documents/services/documentMapper.ts", "apps/web/src/features/documents/components/RatingBadgeView/index.ts", "apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.test.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentSummaryCard.test.tsx"]
execution: chapter-implementer
isProject: false
---

# L5d - Headers carry the text's language

**Depends on:** L5b, V5 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

L5b left the headers without the language of their served text. After L5d, each header and card title sets `lang` to the response's `text_locale`. A response with no `text_locale` sets no `lang` attribute, so the page never guesses a language.

## Why it waits for V5

The document types and the mapper (`features/documents/types/index.ts`, `services/documentMapper.ts`) are V5 touches. The document detail response does not carry `text_locale` until V5 adds it. Do not change those two files before V5 is integrated.

## Read first

- `apps/web/src/features/candidates/types/index.ts`: `CandidateCard` already has `text_locale?: string` (L2).
- `apps/web/src/components/data-display/EntityHeader.tsx`: its `title` is a string with no language attribute today.
- [00-architecture.md](../00-architecture.md): I3.

## Coordination scope

**Edit:** the seven files in the touches. Each header reads `text_locale` from its response and passes it to `EntityHeader`.

**Do not edit:** the i18n bundles (L5e), the API, or the document detail content (V6).

## Work items

1. **Loop 1: the header title carries its language.**
   - Red, happy: `test_header_title_carries_the_text_locale` asserts that when the response has `text_locale` `en`, the title element has `lang="en"`.
   - Red, negative: `test_header_without_text_locale_sets_no_lang` asserts that when `text_locale` is absent, the title element has no `lang` attribute.
   - Green: add an optional `lang` prop to `EntityHeader`, and pass `text_locale` from each header and card.
   - Refactor: one helper, `localizedText(served)`, returns the text and its language attribute. Walk the audit over each header component.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Header language | `test_header_title_carries_the_text_locale` | `test_header_without_text_locale_sets_no_lang` |

## Review gate

- Each red test failed for the stated reason before the green change.
- No header guesses a language when the response has none.

## Verification

```bash
cd apps/web && npx vitest run src/features/candidates src/features/documents src/components/data-display
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l5d` on branch `feat/document-view-l5d` from the loop head, after V5 is integrated.
- Commit the red tests first, then the green change.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
