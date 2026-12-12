---
name: Chapter V5 - Document page rebuild
overview: "Rebuilds the document page in candidate order, with the document's own sections and the member accordion, and removes the requirements section."
id: V5
depends_on: ["V1", "V2", "V4"]
touches: ["apps/web/src/features/documents/components/DocumentDetailView/", "apps/web/src/features/documents/containers/DocumentDetailPage.tsx", "apps/web/src/features/documents/types/index.ts", "apps/web/src/features/documents/services/documentMapper.ts", "apps/web/src/components/data-display/DocumentTranslationSection/", "apps/web/src/i18n/fallback/", "apps/web/src/features/documents/containers/DocumentDetailPage.sections.test.tsx", "apps/api/scripts/seed_data/translations/"]
execution: chapter-implementer
isProject: false
---

# V5 - Document page rebuild

**Depends on:** V1, V2, V4 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After V5, the document page shows these sections in candidate order: header (title, summary, tags, rating badge, steps), Prerequisites (`ingress`), Leads to (`egress`), Flow, Evidence (captures and sources), Contents (the representative's translated page), Made up of N candidates (an accordion of cards that link to `/candidates/:id`), Official source, and the breadcrumb. The requirements section is removed (D-11). Sections with no data are hidden.

## Read first

- [00-architecture.md](../00-architecture.md): I2 and I4.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- V1 and V2 show which fields the detail now carries. The web type must match them.

## Coordination scope

**Add:**

- `apps/web/src/features/documents/containers/DocumentDetailPage.sections.test.tsx` (new: the three Loop 1 tests)

**Edit:**

- `apps/web/src/features/documents/components/DocumentDetailView/` (the page sections and the view model)
- `apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailContent.tsx` (composes the sections and takes `DocumentDetailViewModel`; chief decision 2026-12-11, see C-7)
- `apps/web/src/features/documents/containers/DocumentDetailPage.tsx` (wires the hooks, passes one view model)
- `apps/web/src/features/documents/types/index.ts` (the detail type keeps `ingress` and `egress`)
- `apps/web/src/features/documents/services/documentMapper.ts` (maps the new fields)
- `apps/web/src/components/data-display/DocumentTranslationSection/` (the contents section, moved in V4)
- `apps/web/src/i18n/fallback/` (section labels in all seven bundles; shared merge file, C-6)

**Do not edit:**

- V6 adds its sections to `DocumentDetailContent.tsx` after this chapter integrates. This chapter changes the file for its own sections only, and it adds no related or alias code.
- The API. The API changes are in V1 and V2.

## Work items

1. **Loop 1: the sections.**
   - Red, happy: `test_document_page_renders_every_section_for_a_full_detail` renders a full detail and finds each section heading in candidate order.
   - Red, negative: `test_document_page_hides_sections_with_no_data` renders a detail with no members, no sources and no captures, and finds none of their headings. It first asserts the Prerequisites heading is present, so the test cannot pass on an empty page.
   - Not a Red slice: the not-found state (`DocumentNotFound`) already renders on current code, so a test for it cannot fail first. The page keeps it unchanged. Do not add a test for it in this chapter.
   - Green: compose the page from the V4 components. The container wires the hooks and passes one view model.
   - Refactor: replace the prop list of `DocumentDetailContent` with one view model type, `DocumentDetailViewModel`. Give each section its own component. Walk the audit over the view model builder.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Page sections | `test_document_page_renders_every_section_for_a_full_detail` | `test_document_page_hides_sections_with_no_data` |

## Review gate

- The red tests failed for the stated reason before the green change.
- The requirements section is gone and no component reads `requirements`.
- The i18n parity tests stay green for all seven bundles.

## Out of scope

- Related documents and aliases: V6.
- Machine notes and the translation button: L5a and L5b.

## Verification

```bash
cd apps/web && npx vitest run src/features/documents
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-v5` on branch `feat/document-view-v5` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.

## Chief decisions (2026-12-12)

- The seed mirror is in the touches. Copy the seven web bundles (de, en, pl, ro, ru, tr, uk) into `apps/api/scripts/seed_data/translations/`, byte for byte, so the fallback tests pass. The API code is not touched.
- The header rating badge, the steps, and the breadcrumb placement are not in Loop 1, so they are not part of this pass. They become a follow-up chapter, V5b. Do not implement them here.
- The seven new label translations are unreviewed by a native speaker. The owner is told in the ledger.
