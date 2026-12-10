---
name: Chapter V4 - Shared card kit
overview: "Moves the card, accordion and header components into the shared components folder, and adopts them in the candidate view with no visual change."
id: V4
depends_on: []
touches: ["apps/web/src/components/data-display/", "apps/web/src/features/candidates/components/CandidateDetailView/", "apps/web/src/features/candidates/components/DocumentTranslationSection/", "apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.tsx", "apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx", "apps/web/src/features/documents/components/RatingBadgeView/", "apps/web/src/features/documents/utils/", "apps/web/src/utils/", "apps/web/src/architecture.test.ts"]
execution: chapter-implementer
isProject: false
---

# V4 - Shared card kit

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After V4, the shared components folder holds `EntityCard` (an `AppCard` with title, description, a meta slot, an optional link and an optional rating), `SectionAccordion`, `EntityHeader`, and `RatingBadge`. `CaptureView`, `SourceList` and `CategoryChips` are not part of this package: no chapter uses them (owner decision, 2026-12-10). The candidate view uses them with no visual change. `DocumentTranslationSection` moves to `apps/web/src/components/data-display/DocumentTranslationSection/` (C-1). Logic does not change in this chapter; the move comes first, then the adoption.

## Read first

- [00-architecture.md](../00-architecture.md): I1 and I7, and the web import direction.
- `apps/web/CLAUDE.md`: the layer tree. Components never import a feature's services. Features do not import each other's components.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.

## Coordination scope

**Add:**

- `apps/web/src/components/data-display/` (new kit files: `EntityCard`, `SectionAccordion`, `EntityHeader`)

**Edit:**

- `apps/web/src/components/data-display/` (the moved `RatingBadge` and `DocumentTranslationSection`)
- `apps/web/src/features/candidates/components/CandidateDetailView/` (adopt the kit in `CandidateDetailContent` and `NeighbourCard`)
- `apps/web/src/features/candidates/components/DocumentTranslationSection/` (source of the move, then removed)
- `apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.tsx`
- `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx`
- `apps/web/src/features/documents/utils/` (`ratingBand.ts` and `similarityWord.ts` move to `apps/web/src/utils/`, because the kit cannot import a feature)
- `apps/web/src/features/documents/components/RatingBadgeView/` (move `RatingBadge`)
- `apps/web/src/architecture.test.ts`

**Do not edit:**

- `apps/web/src/features/documents/components/DocumentDetailView/` other than `RequirementItem.tsx`. V5 owns the page.
- `apps/api/`. This chapter is web only.
- `apps/web/src/features/documents/components/DocumentTagsView/` and the candidate tag badge duplicate. Their deletion is deferred to the chapters that own their importers (owner decision, 2026-12-10). See the run ledger.

## Work items

1. **Loop 1: the card.**
   - Red, happy: `test_entity_card_renders_title_description_and_link`.
   - Red, negative: `test_entity_card_without_href_is_not_a_link` asserts that no anchor element renders when `href` is absent.
   - Green: build `EntityCard` on `AppCard`. Move the file. Adopt it in `DocumentCard` and `NeighbourCard`.
   - Refactor: keep the component to about three props. Remove any prop that only passes through. Walk the audit over `EntityCard`.
2. **Loop 2: the accordion and the boundary.**
   - Red, happy: `test_section_accordion_opens_default_sections`.
   - Red, negative: `test_section_accordion_keeps_unlisted_sections_collapsed`. A section outside the default list stays collapsed. The architecture test `test_features_import_no_sibling_feature_components` is a regression guard, not a red for this chapter (owner decision, 2026-12-10): no feature imports a sibling's component until V5, so it passes before and after this chapter.
   - Green: move `DocumentTranslationSection` and `RatingBadge` to the shared folder. Move `ratingBand.ts` and `similarityWord.ts` to `apps/web/src/utils/`, with their tests. Adopt `SectionAccordion` in `CandidateDetailContent`. Adopt `RequirementItem` in the kit.
   - Refactor: confirm that the candidate view renders the same markup (existing snapshot or unit tests stay green). The duplicate tag deletions are deferred, not done in this chapter.
3. **Loop 3: the header.**
   - Red, happy: `test_entity_header_renders_title_and_meta`.
   - Red, negative: `test_entity_header_without_meta_omits_the_meta_row` asserts that no meta row renders when `meta` is absent.
   - Green: build `EntityHeader` in `apps/web/src/components/data-display/` from the header markup the candidate view already renders. Adopt it there with no visual change.
   - Refactor: walk the audit over `EntityHeader`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Card | `test_entity_card_renders_title_description_and_link` | `test_entity_card_without_href_is_not_a_link` |
| Accordion | `test_section_accordion_opens_default_sections` | `test_section_accordion_keeps_unlisted_sections_collapsed` |
| Header | `test_entity_header_renders_title_and_meta` | `test_entity_header_without_meta_omits_the_meta_row` |

## Review gate

- The candidate view has no visual change. Its tests stay green.
- No feature imports another feature's component (I1). The architecture test passes.
- The web lint, typecheck and vitest stages of `ci.sh` pass.

## Out of scope

- The document page layout: V5.
- The disclaimer and the translation button: L5a and L5b.

## Verification

```bash
cd apps/web && npx vitest run src/components/data-display src/architecture.test.ts
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-v4` on branch `feat/document-view-v4` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files. Revert any `apps/web/package-lock.json` change that `npm install` makes.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
