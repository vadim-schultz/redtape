---
name: Chapter C1 - AppCard stretched link
overview: "A linked AppCard becomes a div with one empty overlay link, so links and buttons inside the card keep their own targets."
id: C1
depends_on: []
touches: [apps/web/src/components/data-display/AppCard.tsx, apps/web/src/components/data-display/AppCard.test.tsx, apps/web/src/components/data-display/CardOverlayLink.tsx, apps/web/src/features/candidates/components/CandidateDetailView/NeighbourCard.tsx, apps/web/src/features/candidates/components/CandidateDetailView/NeighbourCard.test.tsx, apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.test.tsx]
execution: chapter-implementer
isProject: false
---

# C1 - AppCard stretched link

**Depends on:** none · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

A linked `AppCard` is a `div` card root with one empty overlay link as its first child. The overlay covers the card. It is named by an optional `label` prop, or by the card content when `label` is missing. Links and buttons inside the card keep their own targets. `NeighbourCard` looks and behaves as before.

## Read first

- `00-architecture.md`: Target structure, Invariants I1 to I10, and Out of scope. If this chapter and the architecture disagree, the architecture wins.
- `01-rollout.md`: the per-chapter gate and the gate command.
- `gaps-and-decisions.md`: D1, D2, D9 and D11.
- `apps/web/CLAUDE.md`: layer rules and size limits.
- The skill files `/home/porco/.claude/skills/chakra-ui/SKILL.md` and `/home/porco/.claude/skills/vite-react/SKILL.md`. Read the Chakra v3 notes before you write component code.
- The code, in full, before any edit:
  - `apps/web/src/components/data-display/AppCard.tsx` and `AppCard.test.tsx`
  - `apps/web/src/theme/transitions.ts` (`hoverMotion`)
  - `apps/web/src/features/candidates/components/CandidateDetailView/NeighbourCard.tsx` and its test
  - `apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.test.tsx`, lines 40 to 60

## Coordination scope

**Add:**

- `apps/web/src/components/data-display/CardOverlayLink.tsx`. Add it only when the size audit of the refactor pass needs it.

**Edit:**

- `apps/web/src/components/data-display/AppCard.tsx`
- `apps/web/src/components/data-display/AppCard.test.tsx`
- `apps/web/src/features/candidates/components/CandidateDetailView/NeighbourCard.tsx`
- `apps/web/src/features/candidates/components/CandidateDetailView/NeighbourCard.test.tsx`
- `apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.test.tsx`. Edit only the assertion that expects the link to be the card root (lines 55 and 56).

**Do not edit:**

- `apps/web/src/features/documents/components/DocumentsListView/` (owned by C2).
- The source of `SuggestionCard`, `RequirementItem` and `NewRequirementPayloadView`. They inherit the new DOM (D2).
- `apps/web/package-lock.json` and `package.json` (D11).
- Anything outside `apps/web/`, including `.plans/`, `apps/api/`, `.github/` and `docs/`.

If another test fails because it asserts the old anchor-root DOM, do not edit it. Report the file and the assertion to the chief of staff as an integration conflict.

## Work items

Set up first. A fresh worktree has no `node_modules`. Run `scripts/npm.sh install --foreground-scripts --no-audit --no-fund` in `apps/web`. Use the public registry only. Run `git checkout -- apps/web/package-lock.json` if the install changes it. Name the install in your report. Run the narrow command once to see the baseline pass.

Commit the red tests of each slice first, then the green change, then the refactor. Run the narrow command after each step.

### 1. Linked card is one overlay link

- **Red.** Add `label?: string` to `AppCardProps` with no behavior, so that `npm run typecheck` passes. Then write two tests and confirm that both fail for the right reason:
  - Happy: `AppCard · a linked card exposes one overlay link named by its label`. Render `<AppCard to="/x" label="Open X">Hello</AppCard>`. Expect one link with the name "Open X" and `href="/x"`. Expect the link to be empty (`toBeEmptyDOMElement`). Expect `position: absolute` on the link and `position: relative` on its `.chakra-card__root` ancestor. Expect the link to cover the card: `inset` is `0px`, or each of `top`, `right`, `bottom` and `left` is `0px`, whichever jsdom exposes. Expect the link to be the first child of the card root.
  - Negative: `AppCard · a control inside a linked card keeps its own target`. Render a linked card that holds a router link to `/chip` and a button. Click the chip link. Expect the `/chip` route and not `/x`. Expect `closest("a")` of the button to be `null`. Expect the chip link to have computed `position: relative` and `z-index: 1`.
  - Also write `AppCard · the overlay link is the first tab stop`. Press Tab once in a linked card that holds a chip link. Expect focus on the overlay link. Press Tab again and expect focus on the chip.
  - Retarget the existing tests: "a linked card animates on hover with theme tokens" checks the card root, not the link. "with a destination the whole card is a link" becomes the happy test above. Keep the two state hand-off tests and the static-card test unchanged.
- **Green.** Replace `LinkedCard` with a `Card.Root` `div` that has `position: relative`, the shadow, `transitionProperty`, `hoverMotion` and the `_hover` raise. Render the overlay `<RouterLink to state aria-label={label}>` as the first child, with `position: absolute`, a full inset and `data-card-overlay`. Add `_focusVisible` with `outline: 2px solid`, `outlineColor: focus.ring` and `outlineOffset: 2px`, as `CategoryChip` does. Put one rule on the root: `"& a:not([data-card-overlay]), & button": { position: "relative", zIndex: 1 }`. Use simple selectors. Update the stale class assertions in `AppCard.test.tsx` and `RequirementItem.test.tsx`: check the shadow on `link.closest(".chakra-card__root")`.
- **Refactor candidates.** Audit the whole of `AppCard.tsx`. Expect to extract `CardOverlayLink` from `LinkedCard`, and to name the lift rule as a constant. `AppCard` has two arms (`to` or not), so the rule of three does not trigger. Check the file against about 100 lines, and split `CardOverlayLink` into its own file if the file goes over. Check that `label` is not a second mode switch.

### 2. Accessible name fallback

- **Red.** Write two tests and confirm that both fail:
  - Happy: `AppCard · without a label the link is named by the card content`. Render `<AppCard to="/x">Hello</AppCard>`. Expect the link name "Hello".
  - Negative: `AppCard · a label without a destination creates no link`. Render `<AppCard label="Open X">Hello</AppCard>`. Expect no link and no element with `aria-labelledby`.
- **Green.** Give `Card.Body` an `id` from `useId`. Compute the name attributes in one expression: `aria-label` when `label` is set, otherwise `aria-labelledby` with the body id.
- **Refactor candidates.** Keep the name logic as one expression, not an `if` chain. Note the fourth prop in your report (D9).

### 3. Neighbour card keeps its fixed height

- **Red.** Write two tests and confirm that both fail:
  - Happy: `neighbour card · the card fills its fixed-height wrapper`. Expect computed `height: 100%` on the `.chakra-card__root` inside the wrapper.
  - Negative: `neighbour card · has one link and no nested anchor`. Expect `getAllByRole("link")` to have length 1, and that link to contain no `a`.
- **Green.** In `NeighbourCard.tsx`, change the selector `"& > a"` to `"& > .chakra-card__root"`.
- **Refactor candidates.** `NeighbourCard` has about 15 lines, and `EdgeLine` has one early return and two conditionals. Report "no refactor needed" if the audit confirms it.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Overlay link | `AppCard · a linked card exposes one overlay link named by its label` | `AppCard · a control inside a linked card keeps its own target` |
| Keyboard order | `AppCard · the overlay link is the first tab stop` | `AppCard · a static card is not a link and has no hover motion` (existing) |
| Accessible name | `AppCard · without a label the link is named by the card content` | `AppCard · a label without a destination creates no link` |
| Neighbour height | `neighbour card · the card fills its fixed-height wrapper` | `neighbour card · has one link and no nested anchor` |

## Review gate

- Both tests of each slice were committed red before the green change, and the red `AppCard` tests compile and typecheck.
- `NeighbourSection.test.tsx`, `SuggestionCard.test.tsx`, `RequirementItem.test.tsx`, `RequirementsList.test.tsx` and `SuggestionPayloadSection.test.tsx` pass without edits, except the two assertions named in this chapter.
- The diff stays inside `touches`, and `package-lock.json` is unchanged.
- The refactor report names the audit result for each checklist item.

## Out of scope

- The `DocumentCard` change. C2 owns it.
- Adding `label` to the other linked cards (D8).
- The real-browser check of hover, focus ring and click. R1 owns it. jsdom cannot evaluate `:hover` or `:focus-visible`.

## Verification

```bash
# Run from the repository root.
(cd apps/web && npm test -- src/components/data-display/AppCard.test.tsx src/features/candidates/components/CandidateDetailView/NeighbourCard.test.tsx src/features/documents/components/DocumentDetailView/requirements/RequirementItem.test.tsx)
(cd apps/web && npm run lint && npm run format:check && npm run typecheck && npm test -- --maxWorkers=8 && npm run build)
```

Expected: the narrow command passes with both paths of every slice. The gate command exits 0. Report it as `local gate: <command> @ <sha>`.

## Refactor report

_Not yet filled in. The implementer states what the refactor pass changed, or "no refactor needed" with the reason, for each item of the refactor checklist._

## Git workflow

- Check out the loop branch with `git checkout feat/plans-card-unification`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/card-unification-c1-app-card-overlay`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch. It passes when it exits 0. The chief-of-staff git model defines it.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
