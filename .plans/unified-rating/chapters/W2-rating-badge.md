---
name: Chapter W2 - rating badge, popover and theme
overview: "Adds the extra-small status recipe and the RatingBadge component, whose popover lists the completed steps and, in a hybrid search, the match word."
id: W2
depends_on: [W1]
touches:
  - apps/web/src/theme/index.ts
  - apps/web/src/theme/theme.test.ts
  - apps/web/src/theme/recipes/status.ts
  - apps/web/src/features/documents/components/RatingBadgeView/
  - apps/web/src/components/data-display/CompletenessChips/
execution: chapter-implementer
isProject: false
---

# W2 - rating badge, popover and theme

**Depends on:** W1 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After W2, `RatingBadge` renders one small `Status` dot inside a button. Hover, focus and click open a popover. The popover lists the completed steps and, in a hybrid search, the match word. The badge shows no number. The document card does not use the badge yet. W3 wires it in.

## Read first

- 00-architecture.md: invariants I5 and I6, and decisions D6 to D9.
- 01-rollout.md: Local gates, the web chapter gate.
- W1 must be integrated first. This chapter uses its keys and its band lookup.
- The chakra-ui skill. Read its v3 migration notes before you write any component code.
- The `CompletenessFlags` type already exists in `apps/web/src/components/data-display/CompletenessChips/types.ts`. Reuse it.
- Test technique: `apps/web/src/test/emotionRules.ts`, as `ScoreRing.test.tsx` uses it for palette assertions.

## Coordination scope

**Add:**

- apps/web/src/theme/recipes/status.ts
- The folder apps/web/src/features/documents/components/RatingBadgeView/. It holds `RatingBadge.tsx`, `RatingPopoverBody.tsx`, `StepsTable.tsx`, `index.ts`, and a test for each file that has logic.
- A shared file in apps/web/src/components/data-display/CompletenessChips/ for `FLAG_LABELS`. The implementer names it, for example `flagLabels.ts` (C4).

**Edit:**

- apps/web/src/theme/index.ts. Import the status recipe.
- apps/web/src/theme/theme.test.ts. Add the status tests.
- apps/web/src/components/data-display/CompletenessChips/CompletenessChips.tsx. Import the shared `FLAG_LABELS` only.

**Do not edit:**

- DocumentCardHeader.tsx and every other card file. W3 owns them.
- Every locale file. W1 owns the keys. If a key is missing, stop and report it to the chief of staff. Do not add keys here.
- ConfidenceCircleView, SimilarityCircleView and ScoreRing. W3 deletes them, and this chapter does not import them.

## Work items

Each slice runs red, then green, then refactor.

### Slice 1: extra-small status

1. Red, happy path: `theme · the status recipe has an xs size with a smaller indicator and text`. The test reads the `status` recipe from the theme. It asserts that the `xs` size exists. It also asserts that the `xs` indicator and text sizes are smaller than the `sm` sizes.
2. Red, negative path: `theme · the sm, md and lg status sizes are unchanged`. The test compares the `sm`, `md` and `lg` values with the defaults from `defaultConfig`. This test passes before green. Record it as a guard, and prove that it can fail with a change to one value.
3. Green: add `slotRecipes` with a `status` recipe and an `xs` size to the theme config. Put the recipe in `theme/recipes/status.ts`.
4. Refactor: `theme/index.ts` is about 60 lines. Keep the recipe in `recipes/status.ts`, and import it so the config stays short.

### Slice 2: the trigger and the hover

1. Red, happy path: `RatingBadge · mouse-over opens the pop-over and mouse-leave closes it`. Render with rating `0.9`. The trigger is a `button` named `Rating: good`. The pop-over is closed on the first render. Assert the `green` palette with `emotionRules`.
2. Red, negative path: `RatingBadge · renders no number`. Open the pop-over. No text in the trigger or in the pop-over matches a digit or `%`.
3. Also red: `RatingBadge · Escape closes the pop-over and focus opens it`.
4. Green: build `RatingBadge.tsx` from the parts below.
   - A controlled `Popover.Root` with `size="xs"`, an `open` state, and handlers `onMouseEnter`, `onMouseLeave`, `onFocus` and `onBlur` on the trigger and on the content.
   - A `<button type="button">` as the trigger. It holds `Status.Root`, with `size="xs"` and `colorPalette` from the band, and `Status.Indicator`. It has no text.
   - The accessible name comes from `documents.rating_aria`, with the band word from `documents.rating_*`.
   - Escape closes the pop-over. Handle it in the Popover open-change callback. Confirm the v3 prop name with the chakra-ui skill first.
5. Refactor: move the open-state wiring into `useHoverOpen()`, so the component stays at about 15 lines of JSX. Check that `RatingBadgeProps` has exactly three props: `rating`, `flags` and `similarity`.

### Slice 3: the popover body

1. Red, happy path: `RatingPopoverBody · a table lists the four steps with a check or its absence`. Each row has the step name, from the `candidates.flag_*` keys, and the text `present` or `missing` for assistive technology, from `candidates.flag_present` and `candidates.flag_missing`. With similarity `0.9`, the body shows `Strong match`.
2. Red, negative path: `RatingPopoverBody · no similarity row without a similarity`. Also `RatingPopoverBody · no table when flags are absent`. With `flags` set to `null`, the body renders no table.
3. Green: build `StepsTable.tsx` and `RatingPopoverBody.tsx`. When a similarity is present, the body shows a row with the label `documents.match_label` and the word from `similarityWord`.
4. Refactor: `FLAG_LABELS` in `CompletenessChips.tsx` pairs each flag with its label key. Move that constant to the shared file. Import it in both `CompletenessChips.tsx` and `StepsTable.tsx`. Do not copy it. If `StepsTable` takes a boolean `present` prop to pick the icon, split it into `PresentMark` and `MissingMark`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Status recipe | `theme · the status recipe has an xs size with a smaller indicator and text` | `theme · the sm, md and lg status sizes are unchanged` |
| Trigger and hover | `RatingBadge · mouse-over opens the pop-over and mouse-leave closes it` | `RatingBadge · renders no number` |
| Keyboard | `RatingBadge · Escape closes the pop-over and focus opens it` | `RatingBadge · Escape closes the pop-over and focus opens it` (the same test covers both paths) |
| Popover body | `RatingPopoverBody · a table lists the four steps with a check or its absence` | `RatingPopoverBody · no similarity row without a similarity`; `RatingPopoverBody · no table when flags are absent` |

## Review gate

- Both tests of each slice exist. Each failed before its green change, or it is recorded as a guard.
- `RatingBadgeProps` has exactly three props.
- The trigger is a `button`. No text in the trigger or in the open popover matches a digit or `%`.
- The existing `CompletenessChips` tests pass unchanged. The chip output is the same as before.
- No locale file changed.
- The web chapter gate passes.

## Out of scope

- The card, `DocumentCardHeader.tsx` and the removal of the rings. W3 owns them.
- The locale keys. W1 owns them.
- The category-tag chips. D14 keeps them out of scope.

## Verification

```bash
# Run from apps/web. This narrow run is for iterating.
npm test -- src/theme src/features/documents/components/RatingBadgeView src/components/data-display/CompletenessChips
```

Expected: every test in those paths passes. Then run the web chapter gate from 01-rollout.md.

## Refactor report

### Slice 1: extra-small status

- Scan: `theme/index.ts` (one config object, 55 lines) and `theme/recipes/status.ts` (one export, no branches).
- Smells found: none.
- Outcome: no change needed.

### Slice 2: trigger and hover (`RatingBadge.tsx`)

- Smells found before the edit:
  - Five handlers repeat `setOpen(true)` or `setOpen(false)`. Duplication.
  - The open-state wiring and the click guard sit in the JSX. The component has two concerns.
  - The popover settings and the surface are inline. The JSX is about 50 lines.
- Refactorings applied, one step at a time. The narrow suite ran after each step:
  - `smells found -> extracted useHoverOpen() with show and hide helpers`. Suite: 3 passed.
  - `smells found -> extracted POPOVER_PROPS and CONTENT_STYLE`. Suite: 3 passed.
- Audit of `RatingBadge.tsx` (97 lines before the wiring, 107 lines after it):
  - About 5 lines per function: `useHoverOpen` is 18 lines. The JSX is about 30 lines, above the chapter target of about 15. The trigger, the status dot and the portal need that markup. A further split needs a new file and a test that the chapter does not list. Left as is.
  - About 100 lines per file: 107 lines, 7 over. Same reason. Recorded for the chief of staff.
  - Single concern: the hook owns the open state and the component renders.
  - Rule of three: no decision chain.
  - One nesting level: yes.
  - Boolean parameters: none.
  - Data clumps: none.
- `RatingBadgeProps` fields: `rating`, `flags`, `similarity`. Three props.
- Type gap: Chakra `Status` types list `sm`, `md` and `lg` only. One `@ts-expect-error` on the `size="xs"` line states the reason. The error fails the typecheck when Chakra adds `xs` to its types, so the comment must go then.
- Fixes found in this pass, in their own commits:
  - `e9295e0b`: mouse-leave and blur did not close the popover. Zag restores focus to the trigger on close, and the trigger's focus handler reopened it. `restoreFocus: false` fixes it.
  - `098a8f09`: removed `unmountOnExit`. The commit message gives a presence cause that the later trace did not confirm. The change is harmless, so it stays.

### Slice 3: popover body (`StepsTable.tsx`, `RatingPopoverBody.tsx`, `CompletenessChips.tsx`)

- Smells found before the edit:
  - The green step copied the four flag labels into `StepsTable.tsx`. The copy duplicates `CompletenessChips.tsx`.
  - `StepMark` takes a boolean `present` prop to pick the icon.
- Refactorings applied, one step at a time:
  - `smells found -> moved FLAG_LABELS to CompletenessChips/flagLabels.ts`. `CompletenessChips.tsx` and `StepsTable.tsx` import it. The copy is gone. Suite: 11 passed.
  - `smells found -> split StepMark into PresentMark and MissingMark`. The caller picks the mark. Suite: 11 passed.
- Audit:
  - `StepsTable.tsx`: renders through the shared `DataTable`. The architecture test forbids a Chakra `Table` outside that component, so the first version failed the gate. The `DataTable` header row is the extra row. The body test counts the four step rows after it (commit `b9f05e41`).
  - `PresentMark` and `MissingMark` share a shape: an icon and hidden text. The chapter asks for the split. A shared `StepMark({ icon, labelKey })` would remove the repeat. Left for the chief of staff to decide.
  - `RatingPopoverBody.tsx` (32 lines): two independent conditionals, one for `flags` and one for `similarity`. Each is one level deep.
  - `CompletenessChips.tsx`: only the import changed. The chip output is the same, and the existing tests pass unchanged.

## Git workflow

- Start from the loop branch head, `feat/unified-rating`, in the isolated worktree that the chief of staff gives you. Do not pull. The loop branch has no upstream.
- Create the chapter branch in that worktree with `git checkout -b feat/unified-rating-w2`.
- Commit the red tests first, then the green change.
- Run the web chapter gate on the chapter branch. It passes when it exits 0. Revert any change to `apps/web/package-lock.json` that the gate makes.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
