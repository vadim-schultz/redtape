---
name: Chapter V4 - Shared card kit
overview: "Moves the card, accordion and header components into the shared components folder, and adopts them in the candidate view with no visual change."
id: V4
depends_on: []
touches: ["apps/web/src/components/data-display/", "apps/web/src/features/candidates/components/CandidateDetailView/", "apps/web/src/features/candidates/components/DocumentTranslationSection/", "apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.tsx", "apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx", "apps/web/src/features/documents/components/DocumentTagsView/", "apps/web/src/features/documents/components/RatingBadgeView/", "apps/web/src/architecture.test.ts"]
execution: chapter-implementer
isProject: false
---

# V4 - Shared card kit

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After V4, the shared components folder holds `EntityCard` (an `AppCard` with title, description, a meta slot, an optional link and an optional rating), `SectionAccordion`, `EntityHeader`, `CaptureView`, `SourceList`, one `CategoryChips`, and `RatingBadge`. The candidate view uses them with no visual change. `DocumentTranslationSection` moves to `apps/web/src/components/data-display/DocumentTranslationSection/` (C-1). Logic does not change in this chapter; the move comes first, then the adoption.

## Read first

- [00-architecture.md](../00-architecture.md): I1 and I7, and the web import direction.
- `apps/web/CLAUDE.md`: the layer tree. Components never import a feature's services. Features do not import each other's components.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.

## Coordination scope

**Add:**

- `apps/web/src/components/data-display/` (new kit files: `EntityCard`, `SectionAccordion`, `EntityHeader`, `CaptureView`, `SourceList`, `CategoryChips`)

**Edit:**

- `apps/web/src/components/data-display/` (the moved `RatingBadge` and `DocumentTranslationSection`)
- `apps/web/src/features/candidates/components/CandidateDetailView/` (adopt the kit in `CandidateDetailContent` and `NeighbourCard`)
- `apps/web/src/features/candidates/components/DocumentTranslationSection/` (source of the move, then removed)
- `apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.tsx`
- `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx`
- `apps/web/src/features/documents/components/DocumentTagsView/` (delete the duplicate `DocumentTags`)
- `apps/web/src/features/documents/components/RatingBadgeView/` (move `RatingBadge`)
- `apps/web/src/architecture.test.ts`

**Do not edit:**

- `apps/web/src/features/documents/components/DocumentDetailView/` other than `RequirementItem.tsx`. V5 owns the page.
- `apps/api/`. This chapter is web only.

## Work items

1. **Loop 1: the card.**
   - Red, happy: `test_entity_card_renders_title_description_and_link`.
   - Red, negative: `test_entity_card_without_href_is_not_a_link` asserts that no anchor element renders when `href` is absent.
   - Green: build `EntityCard` on `AppCard`. Move the file. Adopt it in `DocumentCard` and `NeighbourCard`.
   - Refactor: keep the component to about three props. Remove any prop that only passes through. Walk the audit over `EntityCard`.
2. **Loop 2: the accordion and the boundary.**
   - Red, happy: `test_section_accordion_opens_default_sections`.
   - Red, negative: `test_features_import_no_sibling_feature_components`. It fails until the move of `DocumentTranslationSection` and `RatingBadge` is complete.
   - Green: move `DocumentTranslationSection` and `RatingBadge` to the shared folder. Adopt `SectionAccordion` in `CandidateDetailContent`. Adopt `RequirementItem` in the kit.
   - Refactor: delete the duplicate `DocumentTags` and the candidate tag badge duplicate. Confirm that the candidate view renders the same markup (existing snapshot or unit tests stay green).

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Card | `test_entity_card_renders_title_description_and_link` | `test_entity_card_without_href_is_not_a_link` |
| Accordion and boundary | `test_section_accordion_opens_default_sections` | `test_features_import_no_sibling_feature_components` |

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
