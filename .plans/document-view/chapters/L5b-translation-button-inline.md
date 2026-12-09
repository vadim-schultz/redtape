---
name: Chapter L5b - Translation button out, inline text in
overview: "Removes the translation popover and its hook and service, shows the served text in the headers and cards with its language, and loads the contents section by default for non-German locales."
id: L5b
depends_on: ["L2", "V4", "L5a"]
touches: ["apps/web/src/components/data-display/TranslationPopover/", "apps/web/src/hooks/useTranslations.ts", "apps/web/src/services/translationsApi.ts", "apps/web/src/features/candidates/components/CandidateDetailView/CandidateHeader.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentHeader.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentSummaryCard.tsx", "apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx", "apps/web/src/components/data-display/DocumentTranslationSection/", "apps/web/src/i18n/fallback/"]
execution: chapter-implementer
isProject: false
---

# L5b - Translation button out, inline text in

**Depends on:** L2, V4, L5a · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After L5b, the `TranslationPopover` folder is deleted, with its hook and its service. Headers, summaries and cards render the served text with `lang` set to `text_locale`. For a non-German reader, the contents section loads without an extra click. A German reader causes no translation request.

## Read first

- [00-architecture.md](../00-architecture.md): I3 and I4, and D-6.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- The popover hook and service are `apps/web/src/hooks/useTranslations.ts` and `apps/web/src/services/translationsApi.ts`. Grep for other callers before you delete either one. Delete a file only when no other caller remains.

## Coordination scope

**Delete:**

- `apps/web/src/components/data-display/TranslationPopover/` (the popover, the trigger and the body)
- `apps/web/src/hooks/useTranslations.ts` and `apps/web/src/services/translationsApi.ts`, when no caller remains

**Edit:**

- `apps/web/src/features/candidates/components/CandidateDetailView/CandidateHeader.tsx`
- `apps/web/src/features/documents/components/DocumentDetailView/DocumentHeader.tsx`
- `apps/web/src/features/documents/components/DocumentDetailView/DocumentSummaryCard.tsx`
- `apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx`
- `apps/web/src/components/data-display/DocumentTranslationSection/` (loads by default for non-German)
- `apps/web/src/i18n/fallback/` (removes the popover's button labels; shared merge file, C-6)

**Do not edit:**

- `apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailContent.tsx`. V6 owns it (C-7). If this chapter needs it, stop and report.
- The API.

## Work items

1. **Loop 1: the header in the interface language.**
   - Red, happy: `test_header_renders_the_served_title_in_the_interface_language` asserts that the header shows the served title and `lang` equal to `text_locale`.
   - Red, negative: `test_no_translation_button_exists` asserts that no element with the popover's trigger label renders.
   - Green: the headers read `title`, `description` and `text_locale` from the response. Delete the popover and its trigger from the headers.
   - Refactor: one helper, `localizedText(served)`, returns the text and its language attribute. Walk the audit over each header component.
2. **Loop 2: contents and German readers.**
   - Red, happy: `test_contents_load_without_opening_a_panel_for_non_german` asserts that a non-German reader sees the contents without a click.
   - Red, negative: `test_german_reader_triggers_no_translation_request` asserts that a German reader makes no request to the translation endpoints.
   - Green: the contents section's query runs by default when the locale is not `de`. Delete the popover's request.
   - Refactor: one predicate, `loadsContentsByDefault(locale)`. The section has no branch on the popover state.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Header | `test_header_renders_the_served_title_in_the_interface_language` | `test_no_translation_button_exists` |
| Contents | `test_contents_load_without_opening_a_panel_for_non_german` | `test_german_reader_triggers_no_translation_request` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- `grep -rn "TranslationPopover\|useTranslations\|translationsApi" apps/web/src` returns no hits in production code.
- The i18n parity tests stay green.

## Out of scope

- The document page sections and the related section: V5 and V6.
- The disclaimer: L5a.

## Verification

```bash
cd apps/web && npx vitest run src/features/candidates src/features/documents src/components/data-display src/i18n
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l5b` on branch `feat/document-view-l5b` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
