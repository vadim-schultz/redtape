---
name: Chapter W3 - wire the card and remove the rings
overview: "Maps the rating and flags into the web documents list, shows one rating badge on each card, and deletes the two rings and their dead code and keys."
id: W3
depends_on: [A2, W2]
touches:
  - apps/web/src/features/candidates/types/index.ts
  - apps/web/src/features/documents/types/index.ts
  - apps/web/src/features/documents/services/documentMapper.ts
  - apps/web/src/features/documents/services/documentMapper.test.ts
  - apps/web/src/features/documents/services/documentsApi.test.ts
  - apps/web/src/test/candidateFixtures.ts
  - apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx
  - apps/web/src/features/documents/components/DocumentsListView/DocumentCard.test.tsx
  - apps/web/src/features/documents/components/DocumentsListView/DocumentsListQueryStatus.test.tsx
  - apps/web/src/features/documents/containers/DocumentsListPage.test.tsx
  - apps/web/src/i18n/fallback/de.json
  - apps/web/src/i18n/fallback/en.json
  - apps/web/src/i18n/fallback/pl.json
  - apps/web/src/i18n/fallback/ro.json
  - apps/web/src/i18n/fallback/ru.json
  - apps/web/src/i18n/fallback/tr.json
  - apps/web/src/i18n/fallback/uk.json
  - apps/web/src/features/documents/components/ConfidenceCircleView/
  - apps/web/src/features/documents/components/SimilarityCircleView/
  - apps/web/src/features/documents/components/DocumentsListView/CardScores.tsx
  - apps/web/src/features/documents/components/DocumentsListView/ScoreWithCaption.tsx
  - apps/web/src/features/documents/hooks/useBandedRing.ts
  - apps/web/src/features/documents/utils/confidenceBand.ts
  - apps/web/src/features/documents/utils/confidenceBand.test.ts
  - apps/web/src/components/data-display/ScoreRing.tsx
  - apps/web/src/components/data-display/ScoreRing.test.tsx
execution: chapter-implementer
isProject: false
---

# W3 - wire the card and remove the rings

**Depends on:** A2, W2 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After W3, each card in the documents list shows one `RatingBadge`. The web maps `rating` and `flags` from the API. It still accepts a payload from an older API. The two rings, their helpers and their keys are gone.

## Read first

- 00-architecture.md: invariants I1, I2, I7 and I8, and decisions D10 and D11.
- 01-rollout.md: Local gates, the web chapter gate.
- A2 and W2 must be integrated first. A2 gives the API fields. W2 gives the `RatingBadge` props.

## Coordination scope

**Add:** None. A helper may live in `documentMapper.ts`.

**Edit:**

- apps/web/src/features/candidates/types/index.ts. `rating?` and `flags?` on `CandidateCard`.
- apps/web/src/features/documents/types/index.ts. `rating` and `flags` on `DocumentSummary`. Remove `confidence` when no consumer is left.
- apps/web/src/features/documents/services/documentMapper.ts and its test.
- apps/web/src/test/candidateFixtures.ts.
- apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx.
- The tests `DocumentCard.test.tsx`, `DocumentsListQueryStatus.test.tsx`, `DocumentsListPage.test.tsx` and `documentsApi.test.ts`. Change each only where it needs the change.
- The seven locale files under apps/web/src/i18n/fallback/. Remove the ring keys (slice 3).

**Delete:**

- apps/web/src/features/documents/components/ConfidenceCircleView/ (folder)
- apps/web/src/features/documents/components/SimilarityCircleView/ (folder)
- apps/web/src/features/documents/components/DocumentsListView/CardScores.tsx
- apps/web/src/features/documents/components/DocumentsListView/ScoreWithCaption.tsx
- apps/web/src/features/documents/hooks/useBandedRing.ts, and its test if one exists
- apps/web/src/features/documents/utils/confidenceBand.ts and confidenceBand.test.ts
- apps/web/src/components/data-display/ScoreRing.tsx and ScoreRing.test.tsx

**Do not edit:**

- The folder apps/web/src/features/documents/components/RatingBadgeView/. W2 owns it.
- ratingBand.ts and similarityWord.ts. W1 owns them.
- The API and the contract fixture. A2 owns them.
- CategoryChip, DocumentTags and the document detail page. D14 keeps them out of scope.

## Work items

Each slice runs red, then green, then refactor.

### Slice 1: types and mapper

1. Red, happy path: `documentMapper · a card maps its rating and flags`. An API card with `rating` `0.83` and a flags object maps to a `DocumentSummary` with `rating` `0.83` and the same flags.
2. Red, negative path: `documentMapper · an older API payload keeps working`. A card with no `rating` maps to `score` when `score` is present, and to `confidence` otherwise. A card with no `flags` maps to `flags: null`. It never maps to four `false` values.
3. Green: add `rating?: number` and `flags?: CompletenessFlags` to `CandidateCard`. Add `rating: number` and `flags: CompletenessFlags | null` to `DocumentSummary`. Remove `confidence` from `DocumentSummary` when no consumer is left. Search with grep first.
4. Refactor: add `ratingIn(card)` as a named helper, not an inline `??` chain. Check that `documentMapper.ts` stays under about 100 lines.

### Slice 2: the card shows one badge

1. Red, happy path: `DocumentCard · one rating badge replaces the two rings`. The card has no `progressbar` role. It has no text `Confidence` or `Similarity` as a caption. In a hybrid search, hovering the badge shows the match word.
2. Red, negative path: `DocumentCard · hovering or clicking the badge does not navigate`. The card still has one overlay link. Clicking the trigger does not change the route. The existing chip and translation tests stay green.
3. Green: `DocumentCardHeader` renders `RatingBadge` in place of `CardScores`. Pass `rating`, `flags` and `similarity` from the summary.
4. Refactor: `DocumentCardHeader` swaps one child. Check that it still reads as three parts in sequence.

### Slice 3: remove the dead code

1. Red, happy path: `i18n · the confidence and similarity ring keys are gone from every locale`. Follow the "removed sort keys" test in `parity.test.ts`. The keys are `documents.confidence_aria`, `documents.confidence_low`, `documents.confidence_mid`, `documents.confidence_high`, `documents.similarity_aria`, `documents.confidence_caption` and `documents.similarity_caption`. They are present today, so the test fails first.
2. Red, negative path: `typecheck · no module imports a deleted file`. Delete the files first and leave one import in place. `npm run typecheck` must fail on that import. Remove the import. Then `npm run typecheck`, `npm run lint` and `src/architecture.test.ts` pass.
3. Green: delete the files in the Delete list, and remove the seven keys from all seven locales.
4. Refactor: none. Run the search for the old names, record the command and its empty result, and report "no change needed". The search command is `grep -rn "ConfidenceCircle\|SimilarityCircle\|CardScores\|ScoreWithCaption\|useBandedRing\|confidenceBand\|ScoreRing\|bandFor\|BAND_PALETTE\|confidence_aria\|similarity_aria\|confidence_caption\|similarity_caption\|confidence_low\|confidence_mid\|confidence_high" apps/web/src`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Mapper | `documentMapper · a card maps its rating and flags` | `documentMapper · an older API payload keeps working` |
| Card badge | `DocumentCard · one rating badge replaces the two rings` | `DocumentCard · hovering or clicking the badge does not navigate` |
| Dead code | `i18n · the confidence and similarity ring keys are gone from every locale` | `typecheck · no module imports a deleted file` |

## Review gate

- Both tests of each slice exist. Each failed for the stated reason before its green change.
- The search for the old names in the refactor step returns no match in `apps/web/src`.
- No file in the Delete list remains. No file imports a deleted file.
- The seven locale files have the same keys and placeholders. `parity.test.ts` passes.
- The card still has one overlay link.
- The web chapter gate passes, and `npm run build` passes.

## Out of scope

- The API, the contract fixture and `ranking`. A2 owns them. D4 keeps the order unchanged.
- The category-tag chips and the document detail page. D14 keeps them out of scope.
- The admin flow and `apps/mobile`. D14 keeps them out of scope.

## Verification

```bash
# Run from apps/web. This narrow run is for iterating.
npm test -- src/features/documents/services/documentMapper.test.ts src/features/documents/components/DocumentsListView src/i18n/fallback/parity.test.ts
```

Expected: every test in those paths passes. Then run the web chapter gate from 01-rollout.md. Then run the search command from slice 3, and expect no match.

## Refactor report

### Slice 1: types and mapper

- Containing entity: `documentMapper.ts`, a module of four functions. It is 56 lines.
- Smell: the rating fallback was an inline `??` chain inside `toDocumentSummary`. Evidence: `rating: card.rating ?? card.score ?? card.confidence` in the object literal.
- Refactoring: extracted `ratingIn(card)`, a named helper with a one-line body.
- Audit: each function has one concern. The `??` chain is one fallback, not a decision with three or more arms. There is no nesting, no boolean parameter and no duplicated shape.
- Narrow suite after the step: 10 mapper tests pass. Lint and format check pass.
- Outcome: smell found, one inline fallback chain -> refactoring applied, `ratingIn` extracted.

### Slice 2: the card shows one badge

- Containing entity: `DocumentCardHeader.tsx`. It is 27 lines after the swap.
- Smells: none. The component has one prop and one concern, the title row. It has no branch. The three children read in order: the title, the translation trigger and the rating badge.
- Audit: each unit is short. There is no duplicated shape and no data clump.
- Outcome: no change needed.
- Deviation: the chapter says to drop `confidence` from `DocumentSummary` once no consumer reads it. The card header no longer reads it. Dropping the field still failed `contract · an API response without the new fields still parses` in `apps/web/src/test/contract/contract.test.ts`. That file is off limits for this chapter, so the field stays and the mapper still fills it. The chief of staff decides whether a later chapter removes the field together with that contract test.

### Slice 3: remove the dead code

- Containing entity: `parity.test.ts`, the test that names the seven ring keys.
- Smell: the test listed the seven key names as literals. The dead-code search then matched the test file, so the search was not empty. The chapter expected no refactor in this slice.
- Refactoring: replaced the literal list with one anchored pattern, `RING_KEY_PATTERN`. Before the change, the pattern selected the same seven keys in each of the seven pre-removal locale files. The parity test still passes.
- Dead-code search, run from the worktree root: `grep -rn "ConfidenceCircle\|SimilarityCircle\|CardScores\|ScoreWithCaption\|useBandedRing\|confidenceBand\|ScoreRing\|bandFor\|BAND_PALETTE\|confidence_aria\|similarity_aria\|confidence_caption\|similarity_caption\|confidence_low\|confidence_mid\|confidence_high" apps/web/src`. Result: no match, grep exit 1.
- Outcome: smell found, one literal key list -> refactoring applied, pattern match.

## Git workflow

- Start from the loop branch head, `feat/unified-rating`, in the isolated worktree that the chief of staff gives you. Do not pull. The loop branch has no upstream.
- Create the chapter branch in that worktree with `git checkout -b feat/unified-rating-w3`.
- Commit the red tests first, then the green change.
- Run the web chapter gate on the chapter branch. It passes when it exits 0. Revert any change to `apps/web/package-lock.json` that the gate makes.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
