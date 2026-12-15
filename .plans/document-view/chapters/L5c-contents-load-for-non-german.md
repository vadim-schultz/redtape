---
name: Chapter L5c - Contents load by default for non-German readers
overview: "Opens the document contents item by default for non-German readers, so the contents load without a click. A German reader makes no translation request."
id: L5c
depends_on: ["L5b"]
touches: ["apps/web/src/features/candidates/components/CandidateDetailView/CandidateDetailContent.tsx", "apps/web/src/features/candidates/components/CandidateDetailView/CandidateDetailContent.test.tsx", "apps/web/src/features/candidates/containers/CandidateDetailPage.test.tsx", "apps/web/src/components/data-display/DocumentTranslationSection/"]
execution: chapter-implementer
isProject: false
---

# L5c - Contents load by default for non-German readers

**Depends on:** L5b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

L5b removed the translation popover. Its Loop 2 was blocked, because the contents section only loads when its accordion item is open. After L5c, a non-German reader sees the document contents without a click. A German reader makes no translation request.

## Read first

- `apps/web/src/features/candidates/components/CandidateDetailView/CandidateDetailContent.tsx`: the document section's query is gated by `enabled={openItems.includes("document")}`.
- `apps/web/src/components/data-display/DocumentTranslationSection/`: the section that renders the contents. L5b already changed its note handling.
- [00-architecture.md](../00-architecture.md): I3 and I4, and D-6.

## Coordination scope

**Edit:** `CandidateDetailContent.tsx`, its colocated test file (create it if none exists), and `DocumentTranslationSection/` where the section needs the locale.

**Do not edit:** the document detail pages, the document types and mapper (V5 and L5d), the i18n bundles (L5e), or the API.

## Work items

1. **Loop 2: contents and German readers.**
   - Red, happy: `test_contents_load_without_opening_a_panel_for_non_german` asserts that for a non-German locale the document contents request runs without a click, because the accordion item is open by default.
   - Red, negative: `test_german_reader_triggers_no_translation_request` asserts that for `de` no request to the translation endpoints is made, whether the item is open or closed.
   - Green: open the `document` item by default when the locale is not `de`, and let the contents query run on that state.
   - Refactor: one predicate, `loadsContentsByDefault(locale)`. The section has no branch on the popover state, because the popover is gone. Walk the audit over `CandidateDetailContent.tsx`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Contents | `test_contents_load_without_opening_a_panel_for_non_german` | `test_german_reader_triggers_no_translation_request` |

## Review gate

- Each red test failed for the stated reason before the green change.
- `loadsContentsByDefault` is the only place that decides the default.
- No translation endpoint is requested for `de`.

## Out of scope

- The header `lang` attribute: L5d.
- The i18n keys: L5e.

## Verification

```bash
cd apps/web && npx vitest run src/features/candidates src/components/data-display
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l5c` on branch `feat/document-view-l5c` from the loop head.
- Commit the red tests first, then the green change.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
