---
name: Chapter D3b - Web pages
overview: "The web app shows the item page with its level and source link on every line, and the documents describe it."
id: D3b
depends_on: [D3a]
touches: [apps/web/, apps/api/scripts/seed_data/translations/, docs/]
execution: chapter-implementer
isProject: false
---

# D3b - Web pages

**Depends on:** D3a · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`/documents/:id` shows the page of a registry item: name, description, what you need, what it is used for, and the
services behind it. Each line shows its German source text, its level and its source link. The documents under
`docs/` describe the page, the description step and the two new settings.

## Read first

- [00-architecture.md](../00-architecture.md): Invariant I3 and Cutover. If this chapter and the architecture
  disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- [D3a-page-api.md](D3a-page-api.md): the Level and Page contracts. The types `ItemPage`, `ItemLine`, `ItemEvidence`
  and `ItemService` are in `apps/web/src/test/contract/openapi.schemas.json` after D3a.
- `apps/web/src/features/documents/`: `containers/DocumentDetailPage.tsx`,
  `components/DocumentDetailView/documentDetailViewModel.ts`, `DocumentDetailSections.tsx` and
  `DocumentDetailContent.tsx`. The page reuses them: header, breadcrumb, accordion and cards.

## Coordination scope

**Add:**

- `apps/web/src/features/documents/utils/levelName.ts` and `levelName.test.ts`
- `apps/web/src/features/documents/components/DocumentDetailView/ItemLineCards.tsx`, `ItemServiceList.tsx`,
  `EvidenceLine.tsx`
- `apps/web/src/features/documents/containers/DocumentDetailPage.item.test.tsx`

**Edit:**

- `apps/web/src/features/documents/`: `types/index.ts`, `documentDetailViewModel.ts`, `DocumentDetailSections.tsx`,
  `DocumentDetailContent.tsx`, `services/documentsApi.ts`
- `apps/web/src/app/queryKeys.ts`
- `apps/web/src/i18n/fallback/`: the seven JSON files and `fallback.test.ts`
- `apps/api/scripts/seed_data/translations/{de,en,pl,ro,ru,tr,uk}.json`
- `apps/web/src/test/contract/contract.test.ts`
- `docs/document-journey/README.md`, `docs/operations/document-resolution.md`

**Do not edit:**

- `apps/web/src/test/contract/openapi.schemas.json` and the API code, owned by D3a.
- `apps/web/.env.production` and `documentSource.ts`. The web build already sets `VITE_DOCUMENTS_SOURCE=resolved`
  and needs no new value. The API setting `DOCUMENTS_SOURCE` selects the items.

## Work items

Work in order. For each step, write the tests, see them fail, make them pass, then refactor. The step numbers follow
those of D3a.

### 8. Web page

- **Red, happy:**
  - `shows needs, uses and services with a level and a source link on each line`
  - `levelName gives the official state name` (`"09"` gives `Bayern`)
  - `loads used-for lines page by page up to a total above 150`
  - `resolves every item page key for %s` (in `fallback.test.ts`)
  - the field maps of `ItemPage`, `ItemLine`, `ItemEvidence` and `ItemService` in `contract.test.ts`
- **Red, negative:**
  - `shows no item sections for a document without an item`. Also assert the sections of an item, so that the test
    fails before the change.
  - `shows no link for a line without a source_url`
  - `shows no "show all" button when the page holds every used-for line`
  - `levelName shows an unknown code as it is`
- **Green:**
  - Add the four types and `item?: ItemPage | null` on `DocumentDetail`.
  - Add the section keys `needs`, `used_for` and `services` to the view model and to `SECTION_BODIES`. A section with
    no data does not show. Open `needs` and `used_for` by default.
  - A line links to `/documents/{item_id}` when it has one. It shows level badges and `service_count`. For each
    evidence it shows the German text with `lang="de"`, the condition, the level, the source link and the form link.
  - When `used_for_total` is larger than the number of lines, a button loads the next page from the used-for route
    (at most 100 lines). It stays until every line shows (N-27).
  - `levelName` holds the 16 official German state names. They are not translated. `"DE"` uses a string.
  - Add `documents.needs`, `documents.used_for`, `documents.services`, `documents.level_federal`, `documents.form`,
    `documents.source_link`, `documents.service_count` and `documents.show_all` to all seven seed files. Copy each seed file to the
    fallback file of the same locale.
  - The existing header shows the name and the description.
- **Refactor:** `ItemLineCards` serves both line lists, with no mode flag between `needs` and `used_for`.
  `EvidenceLine` shows one evidence. Do not import from another feature (`architecture.test.ts`).

### 9. Documents

- **Red:** none; prose only.
- **Green:** add to the journey README the description step, the page contract and one worked page. State that an
  item of the second list is described from the entry texts that link to it. Add `DOCUMENTS_SOURCE`,
  `ITEM_DESCRIBE_MODEL` and `items describe` to `document-resolution.md`.
- **Refactor:** none.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Item page | `shows needs, uses and services with a level and a source link on each line` | `shows no item sections for a document without an item` |
| Source link | `shows needs, uses and services with a level and a source link on each line` | `shows no link for a line without a source_url` |
| Long list | `loads used-for lines page by page up to a total above 150` | `shows no "show all" button when the page holds every used-for line` |
| Level name | `levelName gives the official state name` | `levelName shows an unknown code as it is` |
| Strings | `resolves every item page key for %s` | `parity.test.ts`: a key that one locale lacks fails |
| Contract | the four field maps match the API schemas | the existing matcher tests in `schemaMatch.test.ts` |
| Documents | The README shows a worked page | A setting name that D3a does not define: the reviewer rejects it |

## Review gate

- [ ] Each evidence shows its level and its German text.
- [ ] The seed files and the web fallback files are identical.
- [ ] The five non-German, non-English strings are read for sense.
- [ ] In a browser, an item page with a long entry and 17 levels clips nothing.
- [ ] The setting names in `docs/` match the code of D3a.
- [ ] The refactor report is filled in.

## Out of scope

- The API, the description worker and `DOCUMENTS_SOURCE` (D3a).
- Translation of page texts, search and life-situation browsing (D4).
- Setting `DOCUMENTS_SOURCE` in production (L3).
- Filtering a page by state.

## Verification

```bash
# Run from the repository root. Follow the registry rule in CLAUDE.md first.
(cd apps/web && { [ -x node_modules/.bin/vitest ] || ../../scripts/npm.sh install --no-audit --no-fund; })
(cd apps/web && npm test -- src/features/documents src/i18n src/test/contract src/architecture.test.ts \
  && npm run typecheck && npm run lint && npm run format:check)
git status --short
# Run the gate alone: it drops and recreates redtape_pytest and redtape_migrations.
./ci.sh
```

Expected: every command exits 0. `git status --short` shows no lock file. `./ci.sh` ends with
"All CI checks passed!".

## Refactor report

Written by the implementer (chapter branch `feat/regional-coverage-d3b`, head 280f57c2 before this report).

- Level name (`utils/levelName.ts`): one step. Made the federal code constant module-private. Narrow suite green.
  Otherwise two functions and one map, one concern each. No change needed beyond that step.
- Item page rules (`documentDetailViewModel.ts`): the three rules for needs, uses and services had one shape. Extracted
  `itemListRule(list, labelKey)`, which the three rules call. Narrow suite green after the step.
- Evidence (`EvidenceLine.tsx`): the source link and the form link repeated one link element. Extracted the local
  `OutboundLink`. Narrow suite green after the step.
- `ItemLineCards` serves both line lists. It has no mode flag between needs and used_for. The used-for list adds its
  paging in `ItemUsedForSection`, which wraps `ItemLineCards` and does not change it.
- Paging (`hooks/useItemUsedForLines.ts`): one hook and one offset helper. The helper stops when a window is empty or
  when no line is left. No change needed.
- Arm counts: no decision chain above two arms in the touched components. The only conditional expressions are one
  `condition ?` in `EvidenceLine`, two `source_url ?` and `form_url ?` checks, one `item_id ?` in `ItemLineCards`, and
  one `document.item ?` in the section bodies. Each is one decision.
- Observed, not changed: the `ItemLineCard` JSX is about 35 lines. It has no branch and no logic. Splitting it would add
  a wrapper with one caller.
- Generated and data files (`openapi.schemas.json`, the seed and fallback JSON): no refactor. The fallback files are
  copies of the seed files.
- Data-design gate: not applicable. The chapter adds web pages, strings and documents only. It adds no collection,
  schema, migration, worker, cache, realtime event or retry. The paging reads an existing route.

Files beyond the chapter's Add list: `hooks/useItemUsedForLines.ts` and `components/DocumentDetailView/ItemUsedForSection.tsx`.
The paging needs a query hook outside `components/`, because `architecture.test.ts` bars components from importing
services. `UsedForPage` and its field map are also added. The route returns that shape.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d3b`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
