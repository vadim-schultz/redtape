---
name: Chapter V6 - Related documents and aliases UI
overview: "Shows up to six related document cards with a link to the whole group, and an Also called line for the aliases."
id: V6
depends_on: ["V3", "V5"]
touches: ["apps/web/src/features/documents/components/DocumentDetailView/RelatedDocumentsSection.tsx", "apps/web/src/features/documents/components/DocumentDetailView/AliasChips.tsx", "apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailContent.tsx", "apps/web/src/features/documents/hooks/useDocumentRelatedQuery.ts", "apps/web/src/features/documents/services/documentsApi.ts", "apps/web/src/i18n/fallback/", "apps/api/scripts/seed_data/translations/", "apps/web/src/features/documents/types/index.ts", "apps/web/src/features/documents/services/documentMapper.ts"]
execution: chapter-implementer
isProject: false
---

# V6 - Related documents and aliases UI

**Depends on:** V3, V5 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After V6, the document page shows up to six related document cards and a "see all N in this group" link. The link opens the documents list filtered to the group. The page also shows "Also called" chips for the aliases. Both sections hide when they have no data.

## Read first

- [00-architecture.md](../00-architecture.md): I1 and I3.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- V3 defines the `related` response. Read its schema.

## Coordination scope

**Add:**

- `apps/web/src/features/documents/components/DocumentDetailView/RelatedDocumentsSection.tsx`
- `apps/web/src/features/documents/components/DocumentDetailView/AliasChips.tsx`
- `apps/web/src/features/documents/hooks/useDocumentRelatedQuery.ts`

**Edit:**

- `apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailContent.tsx` (mounts both sections; this chapter owns the file, C-7)
- `apps/web/src/features/documents/services/documentsApi.ts` (the related call)
- `apps/web/src/i18n/fallback/` (labels in all seven bundles; shared merge file, C-6)

**Do not edit:**

- `DocumentHeader.tsx`, `DocumentSummaryCard.tsx` and the translation files. L5b owns them in this batch.
- The API. It is V3's.

## Work items

1. **Loop 1: related cards.**
   - Red, happy: `test_related_section_shows_cards_and_group_link` renders up to six cards and the group link.
   - Red, negative: `test_no_group_means_no_related_section` renders a document without a group and finds no related heading.
   - Green: add the hook and the API call. Build `RelatedDocumentsSection` on `SectionAccordion` and `EntityCard` from V4.
   - Refactor: keep the link target in one function, `groupListHref(groupId)`, which uses the existing `buildDocumentsHref`.
2. **Loop 2: aliases.**
   - Red, happy: `test_alias_chips_show_other_names` renders one chip per alias that differs from the title.
   - Red, negative: `test_alias_equal_to_title_is_not_shown` renders no chip for an alias equal to the title.
   - Green: `AliasChips` filters the aliases. Mount it in `DocumentDetailContent`.
   - Refactor: move the title filter into a pure function, `visibleAliases(title, aliases)`. `DocumentDetailContent` gains no branch.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Related | `test_related_section_shows_cards_and_group_link` | `test_no_group_means_no_related_section` |
| Aliases | `test_alias_chips_show_other_names` | `test_alias_equal_to_title_is_not_shown` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The sections hide when there is no data.
- The i18n parity tests stay green.

## Out of scope

- The API: V3.
- The page layout: V5.
- The header and the translation button: L5b.

## Verification

```bash
cd apps/web && npx vitest run src/features/documents
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-v6` on branch `feat/document-view-v6` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
