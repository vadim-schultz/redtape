---
name: Chapter W1 - rating band, similarity words and strings
overview: "Adds the pure rating band and similarity-word lookups, and the new strings in all seven locales."
id: W1
depends_on: []
touches:
  - apps/web/src/features/documents/utils/ratingBand.ts
  - apps/web/src/features/documents/utils/ratingBand.test.ts
  - apps/web/src/features/documents/utils/similarityWord.ts
  - apps/web/src/features/documents/utils/similarityWord.test.ts
  - apps/web/src/features/documents/utils/bandLookup.ts
  - apps/web/src/features/documents/utils/bandLookup.test.ts
  - apps/web/src/i18n/fallback/de.json
  - apps/web/src/i18n/fallback/en.json
  - apps/web/src/i18n/fallback/pl.json
  - apps/web/src/i18n/fallback/ro.json
  - apps/web/src/i18n/fallback/ru.json
  - apps/web/src/i18n/fallback/tr.json
  - apps/web/src/i18n/fallback/uk.json
execution: chapter-implementer
isProject: false
---

# W1 - rating band, similarity words and strings

**Depends on:** none · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After W1, the web has a pure function that maps a rating to a band and a color. It also has a pure function that maps a similarity to a word. All seven locales hold the new strings. No component uses them yet.

## Read first

- 00-architecture.md: invariants I5 and I7, and decisions D5 and D6.
- 01-rollout.md: Local gates, the web chapter gate.

## Coordination scope

**Add:**

- apps/web/src/features/documents/utils/ratingBand.ts and ratingBand.test.ts
- apps/web/src/features/documents/utils/similarityWord.ts and similarityWord.test.ts
- apps/web/src/features/documents/utils/bandLookup.ts and bandLookup.test.ts. Add these only when the refactor step extracts the shared helper. See slice 2.

**Edit:**

- The seven locale files under apps/web/src/i18n/fallback/. Add the new keys only. Do not remove keys. W3 removes them.

**Do not edit:**

- apps/web/src/features/documents/utils/confidenceBand.ts and its test. W3 deletes them. Do not import from them.
- Any component. W2 and W3 own the components.

## Work items

Each slice runs red, then green, then refactor.

### Slice 1: rating band

1. Red, happy path: `ratingBand · 0.1 is poor/red, 0.3 weak/orange, 0.6 fair/yellow, 0.9 good/green`. Also `ratingBand · the edges 0.25, 0.5 and 0.75 go up a band`. Use a table-driven test with `it.each`. The first run fails on the missing module.
2. Red, negative path: `ratingBand · non-finite and out-of-range input is clamped`. `NaN` gives poor. `Infinity` gives poor, because non-finite input counts as 0. `1.7` gives good. `-1` gives poor.
3. Green: add the type `RatingBand` with the values `poor`, `weak`, `fair` and `good`. Add `RATING_PALETTE`, a `Record<RatingBand, "red" | "orange" | "yellow" | "green">`. Add `ratingBand(rating: number): RatingBand`. In this slice, use plain `if` arms.
4. Refactor: four bands is over the rule of three. Replace the arms with an ordered table of cut-offs that the function walks. Share no clamp with `confidenceBand.ts`, because W3 deletes that file.

### Slice 2: similarity words

1. Red, happy path: `similarityWord · 0.1 is weak, 0.5 is fair, 0.9 is strong`. Also `similarityWord · the edges 0.4 and 0.7 are fair and strong`. These edges match the old `LOW_MAX` and `HIGH_MIN` values in `confidenceBand.ts`. A value below 0.4 is weak. A value from 0.4 to below 0.7 is fair. A value of 0.7 or more is strong.
2. Red, negative path: `similarityWord · a null similarity has no word`. `similarityWord(null)` returns `null`.
3. Green: add `similarityWord(similarity: number | null): "weak" | "fair" | "strong" | null`.
4. Refactor: the lookup shape repeats `ratingBand`. When both reduce to one helper that returns the first band whose limit is above the value, extract that helper into `bandLookup.ts`, with its own test. Otherwise leave the code as it is, and write down why in the refactor report.

### Slice 3: strings

The keys and the English text are the defaults. The implementer may improve the English text. Keep the placeholder names.

| Key | English |
| --- | --- |
| `documents.rating_aria` | `Rating: {band}` |
| `documents.rating_poor` | `poor` |
| `documents.rating_weak` | `weak` |
| `documents.rating_fair` | `fair` |
| `documents.rating_good` | `good` |
| `documents.match_weak` | `Weak match` |
| `documents.match_fair` | `Fair match` |
| `documents.match_strong` | `Strong match` |
| `documents.match_label` | `Match` |
| `documents.steps_label` | `Steps` |

1. Red, happy path: `i18n · the rating keys exist in every locale with the same placeholders`. `parityProblems` returns no problems. The key `documents.rating_aria` keeps the placeholder `{band}` in all seven locales.
2. Red, negative path: `i18n · parity fails while a locale lacks a rating key`. Write `en.json` first and run the parity test. It must fail while the other six locales lack the keys. Then add the six.
3. Green: add the keys to all seven files. The implementer writes the six non-English translations. The ledger flags them for native review (O3).
4. Refactor: none. This is data. Report that.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Rating band | `ratingBand · 0.1 is poor/red, 0.3 weak/orange, 0.6 fair/yellow, 0.9 good/green`, and the edges | `ratingBand · non-finite and out-of-range input is clamped` |
| Similarity word | `similarityWord · 0.1 is weak, 0.5 is fair, 0.9 is strong`, and the edges | `similarityWord · a null similarity has no word` |
| Strings | `i18n · the rating keys exist in every locale with the same placeholders` | `i18n · parity fails while a locale lacks a rating key` |

## Review gate

- Both tests of each slice exist. Each failed for the stated reason before its green change.
- `ratingBand.ts` and `similarityWord.ts` import nothing from `confidenceBand.ts`.
- The seven locale files have the same keys and placeholders. `parity.test.ts` passes.
- No old key is removed. No component changes.
- The web chapter gate passes.

## Out of scope

- The badge and the popover. W2 owns them.
- Removing the old keys and the rings. W3 owns them.

## Verification

```bash
# Run from apps/web. This narrow run is for iterating.
npm test -- src/features/documents/utils/ratingBand.test.ts src/features/documents/utils/similarityWord.test.ts src/i18n/fallback/parity.test.ts
```

Expected: every test in the three files passes. Then run the web chapter gate from 01-rollout.md.

## Refactor report

### Slice 1: rating band

- Containing entity: `apps/web/src/features/documents/utils/ratingBand.ts`, function `ratingBand`.
- Smells found: a chain of three `if` arms and a final return for one decision. The cut-off literals 0.25, 0.5 and 0.75 sat inline.
- Refactoring applied: an ordered cut-off table that the function walks. Each limit is a table row.
- Audit: about 5 lines per function, one nesting level, one concern, no boolean parameter, no data clump. The table walk is the only branch.
- Narrow suite: green after the step, 12 of 12.
- Commit: `c6f9208e refactor(web): walk an ordered cut-off table for rating bands`.

### Slice 2: similarity words

- Containing entities: `apps/web/src/features/documents/utils/similarityWord.ts` and its sibling `ratingBand.ts`.
- Smells found: `clampUnit` duplicated in both modules. Both modules made the same first-limit-above decision in different shapes. The cut-off literals 0.4 and 0.7 sat inline.
- Refactorings applied: `bandAt` and `clampUnit` moved to `bandLookup.ts`, with their own test. Both modules call them. The limits are table rows.
- Audit: each function holds one decision. `similarityWord` keeps only its null guard. No nesting, no boolean parameter.
- The extraction test in `bandLookup.test.ts` describes behavior that the two modules already cover. Its cases pass on arrival, as expected for an extraction.
- Narrow suite: green after each step, 36 of 36 across the three utility tests.
- Commit: `5a7cb383 refactor(web): share the band lookup and clamp between rating and similarity`.

### Slice 3: strings

Done after the scope decision. The API seed files under `apps/api/scripts/seed_data/translations/` take the same ten keys, and each web locale file is byte-identical to its seed file. Refactor for this slice: none, because it is data.

- Red commit: `b729434a test(i18n): add English rating strings so parity fails until every locale has them`. The parity test failed with 60 problems, which is 10 keys across six locales.
- Green commit: `15051bab feat(i18n): add rating and match strings to all seven locales`. The parity and fallback tests pass, 48 of 48.
- `review.json` is unchanged. The five generated locales keep `machine_accepted`. The German and English strings are hand-written, and all six non-English strings need native review.

## Git workflow

- Start from the loop branch head, `feat/unified-rating`, in the isolated worktree that the chief of staff gives you. Do not pull. The loop branch has no upstream.
- Create the chapter branch in that worktree with `git checkout -b feat/unified-rating-w1`.
- Commit the red tests first, then the green change.
- Run the web chapter gate on the chapter branch. It passes when it exits 0. Revert any change to `apps/web/package-lock.json` that the gate makes.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
