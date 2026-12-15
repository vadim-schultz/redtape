---
name: Chapter V5b - Document header parity
overview: "Brings the document header to parity with the candidate header: the rating badge and the completeness steps, the breadcrumb in the candidate position, and no requirement cards in the loading outline."
id: V5b
depends_on: ["V5"]
touches: ["apps/web/src/features/documents/components/DocumentDetailView/DocumentHeader.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentSummaryCard.tsx", "apps/web/src/features/documents/types/index.ts", "apps/web/src/features/documents/services/documentMapper.ts", "apps/web/src/features/documents/components/DocumentDetailView/DocumentHeader.test.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailView.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentBreadcrumb.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailSkeleton.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailSkeleton.test.tsx", "apps/web/src/features/documents/containers/DocumentDetailPage.tsx", "apps/web/src/i18n/fallback/"]
execution: chapter-implementer
isProject: false
---

# V5b - Document header parity

**Depends on:** V5 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After V5b, the document header shows the rating badge and the four completeness steps, as the V5 goal sets them. It uses the shared `EntityHeader` and the shared rating components in `components/data-display/`. The breadcrumb stays where V5 put it. The loading outline shows the summary card and the section headings, and no requirement cards (D-11). The description stays plain text. This chapter finishes what V5 deferred.

## Read first

- [00-architecture.md](../00-architecture.md): I1 (shared card kit, no feature builds its own card) and I4 (one disclaimer).
- [gaps-and-decisions.md](../gaps-and-decisions.md): D-2 (one visual language) and D-11 (requirements leave the page).
- The run ledger, V5 row and the 2026-12-12 entry: the header rating, steps and breadcrumb were deferred to V5b. The skeleton still outlines three requirement cards, which is a follow-up of V5.
- `apps/web/src/features/candidates/components/CandidateDetailView/CandidateHeader.tsx`: the candidate header, built on `EntityHeader`. It is the parity reference.
- `apps/web/src/components/data-display/RatingBadge/`: the shared badge and `StepsTable`. Features may import them. Features may not import each other.
- `apps/web/src/features/documents/components/DocumentDetailView/DocumentHeader.tsx`: the current header, which renders the title, the description and the tags only.
- `apps/web/src/features/documents/types/index.ts`: `rating` and the four steps are on the detail type.

## Coordination scope

**Add:**

- None.

**Edit:**

- `DocumentHeader.tsx` (on `EntityHeader`; the rating badge and the steps in its meta; the props gain `rating` and `steps`)
- `DocumentHeader.test.tsx` (the new tests)
- `DocumentDetailView.tsx` and `DocumentBreadcrumb.tsx` (the breadcrumb position, only as the candidate page sets it)
- `DocumentDetailSkeleton.tsx` and its test (the outline without requirement cards)
- `containers/DocumentDetailPage.tsx` (passes `rating` and `steps` from the detail)
- `apps/web/src/i18n/fallback/` (only if a new key is needed; every key goes into all seven bundles, and the parity test enforces it)

**Do not edit:**

- `apps/web/src/components/data-display/RatingBadge/` and `StepsTable.tsx`, unless a prop is missing. If one is, add the prop with a default, in a separate commit, and say so in the report.
- `apps/web/src/features/candidates/` (the candidate header is the reference, not a target).
- `DocumentDetailContent.tsx` and the V6 sections, which V6 owns after V5.
- The API. The fields already exist in V1 and V2.

## Work items

1. **Loop 1: rating badge and steps in the header.**
   - Red, happy: `test_document_header_shows_the_rating_badge_and_the_steps`. It renders the header with a rating of 0.6 and four steps, and finds the badge with its rating and the steps table.
   - Red, negative: `test_document_header_without_a_rating_shows_no_badge`. It renders the header with no rating, and finds no badge and no steps table, and still shows the title.
   - Both tests fail on the current header, which renders no badge and no steps.
   - Green: move the header onto `EntityHeader`. The tags and the badge go in `meta`. The steps are passed through `StepsTable`, with the same props the candidate header uses.
   - Refactor: walk the audit over `DocumentHeader.tsx`. If the header takes more than one prop shape for the rating, use one view type for it.
2. **Loop 2: breadcrumb position. Dropped on 2026-12-14.** The candidate page has no breadcrumb, so it gives no position to copy. The breadcrumb stays where V5 put it. No test is written for it.
3. **Loop 3: loading outline without requirements.**
   - Red, happy: `test_document_skeleton_outlines_the_summary_card_and_section_headings`. It fails now, because the skeleton outlines requirement cards.
   - Red, negative: `test_document_skeleton_outlines_no_requirement_cards`. It fails now for the same reason.
   - The existing test name "outlines title, description and requirements" pins the old outline. Rename it in the same commit, and say so in the report.
   - Green: the skeleton outlines the summary card and the section headings. It outlines no requirement card.
   - Refactor: walk the audit over `DocumentDetailSkeleton.tsx`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Header rating and steps | `test_document_header_shows_the_rating_badge_and_the_steps` | `test_document_header_without_a_rating_shows_no_badge` |
| Breadcrumb position | `test_document_breadcrumb_sits_before_the_title_as_on_the_candidate_page` | `test_document_breadcrumb_is_absent_while_the_detail_loads` |
| Loading outline | `test_document_skeleton_outlines_the_summary_card_and_section_headings` | `test_document_skeleton_outlines_no_requirement_cards` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- No component reads `requirements` (D-11). `rg "requirements" apps/web/src/features/documents` shows no reader outside the API types.
- The i18n parity tests stay green for all seven bundles.
- The architecture test passes: no feature imports another feature's component.
- The owner checks the candidate header and the document header in a browser before release. This chapter does not replace that check (O-4 and the browser check at R1).

## Out of scope

- The related documents and aliases: V6.
- The machine-translation disclaimer and the translation button: L5a and L5b, already integrated.
- The locale attribute on titles: L5d, already integrated.
- The native check of the seven new labels: the owner (the ledger, open items).

## Verification

```bash
cd apps/web && npx vitest run src/features/documents src/i18n
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-v5b` on branch `feat/document-view-v5b` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.

## Chief decisions (2026-12-14)

- Loop 1 stays. The candidate header is not the reference for the rating and the steps. The V5 goal sets them for the document header, so the chapter follows V5.
- Added touches, because Loop 1 cannot run without them: `DocumentSummaryCard.tsx` (the only caller of `DocumentHeader`, so it passes the rating and the steps), `types/index.ts` and `services/documentMapper.ts`. `DocumentDetail` gains `rating` and `flags`, mirroring `apps/api/app/schema/document/read.py`. The change is additive.
- The Loop 1 negative test must keep a positive anchor. It also asserts that the title still renders, so it cannot pass on an empty header.
- Loop 2 is dropped (see above).
- Loop 3 is done on this branch (`d6920130` red, `04ac116a` green). Its commits stay.
- The description stays plain text. The earlier "quoted summary" wording is dropped.
