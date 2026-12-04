---
name: Chapter C2 - DocumentCard on the linked AppCard
overview: "The document card on /documents uses the linked AppCard, so it raises on hover and the whole card opens the item page."
id: C2
depends_on: [C1]
touches: [apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx, apps/web/src/features/documents/components/DocumentsListView/DocumentCard.test.tsx, apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx]
execution: chapter-implementer
isProject: false
---

# C2 - DocumentCard on the linked AppCard

**Depends on:** C1 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

`DocumentCard` passes `to`, `state` and `label` to `AppCard`. The card raises on hover, and a click anywhere on the card body opens `/candidates/<id>` with `state={{ fromList: true }}`. The category chips and the translation trigger keep their own targets. The title is plain heading text.

## Read first

- `00-architecture.md`: Target structure, Invariants I1 to I3, and Out of scope. If this chapter and the architecture disagree, the architecture wins.
- `01-rollout.md`: the per-chapter gate and the gate command.
- `gaps-and-decisions.md`: D2, D3 and D4.
- `apps/web/CLAUDE.md`: layer rules and size limits.
- The skill files `/home/porco/.claude/skills/chakra-ui/SKILL.md` and `/home/porco/.claude/skills/vite-react/SKILL.md`.
- The C1 result in the loop branch: `apps/web/src/components/data-display/AppCard.tsx` and its test. Confirm that `label` exists and that the overlay contract still matches `00-architecture.md`. Stop and report to the chief of staff if it does not.
- The code, in full, before any edit:
  - `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx` and `DocumentCard.test.tsx`
  - `CardScores.tsx`, `DocumentTagBadges.tsx` and `apps/web/src/components/data-display/TranslationPopover/` (trigger and portal)

## Coordination scope

**Add:**

- `apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx`. Add it only when the size audit of the refactor pass needs it.

**Edit:**

- `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx`
- `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.test.tsx`

**Do not edit:**

- `apps/web/src/components/data-display/AppCard.tsx` and its test (owned by C1). If a C2 test fails because of the lift rule, report a C1 gap to the chief of staff. Do not patch `AppCard` here.
- `DocumentsListSkeleton.tsx`, `CardScores.tsx`, `DocumentTagBadges.tsx` and the translation components.
- `apps/web/package-lock.json` and `package.json` (D11).
- Anything outside `apps/web/`, including `.plans/`, `apps/api/`, `.github/` and `docs/`.

## Work items

Set up first. A fresh worktree has no `node_modules`. Run `scripts/npm.sh install --foreground-scripts --no-audit --no-fund` in `apps/web`. Use the public registry only. Run `git checkout -- apps/web/package-lock.json` if the install changes it. Name the install in your report. Run the narrow command once to see the baseline pass.

Commit the red tests of each slice first, then the green change, then the refactor. Run the narrow command after each step.

### 1. The whole document card is the click target

- **Red.** Write two tests and confirm that both fail for the right reason, which is that no overlay link exists yet:
  - Happy: `DocumentCard · the whole card is one link to the item page`. Expect one link named by the document title, with `href="/candidates/doc-1"`. Expect the link to sit outside the heading. Expect the card root (`.chakra-card__root`) to carry the `hoverMotion` transition tokens. Keep the `fromList` state test unchanged.
  - Negative: `DocumentCard · the title is plain heading text`. Expect the heading "Residency Registration" to contain no `a`.
  - These existing tests stay green and act as the other negative paths: "chip click does not navigate to the document detail page", "card · the translation trigger is not inside the card link", and "card · opening the translation does not navigate".
  - Rewrite the old test "renders title inside a card". It expected the link inside the heading. The new happy test replaces it.
- **Green.** In `DocumentCard.tsx`, pass `to={`/candidates/${document.id}`}`, `state={{ fromList: true }}` and `label={document.title}` to `AppCard`. Remove the `Link` and `RouterLink` wrapper from `Card.Title`. Remove the unused imports.
- **Refactor candidates.** Audit the whole of `DocumentCard`. Expect to extract `DocumentCardHeader` (title, translation trigger and scores) if the JSX stays over about 15 lines. `DocumentCard` has one conditional (the description), so the rule of three does not trigger. Check that `DocumentCardProps` still has one prop, and that each unit has one concern.

### 2. Chips and the translation trigger stay separate targets

- **Red.** Write two tests. Both may pass on the first run if C1 is correct. In that case, prove that each fails when the lift rule is removed: remove the rule in a scratch edit, see the failure, then restore it, and report the proof.
  - Happy: `DocumentCard · a chip links to its category and stays outside the overlay`. Render a tagged document. Expect the chip `href` to be `/documents?category=moving-house`. Expect `closest("a")` of the chip to be the chip itself. Expect the chip to have computed `position: relative` and `z-index: 1`.
  - Negative: `DocumentCard · an untagged card without a translation has one link and no button`. Expect `getAllByRole("link")` to have length 1 and no button.
- **Green.** No production change is expected. If a test fails, report a C1 gap (see Do not edit).
- **Refactor candidates.** None expected. Report the audit result.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Whole-card link | `DocumentCard · the whole card is one link to the item page` | `DocumentCard · the title is plain heading text` |
| Chip target | `DocumentCard · a chip links to its category and stays outside the overlay` | `document card · chip click does not navigate to the document detail page` (existing) |
| Translation target | `card · the translation trigger is not inside the card link` (existing) | `card · opening the translation does not navigate` (existing) |
| One interactive target on a plain card | `DocumentCard · the circle adds no second interactive element` (existing) | `DocumentCard · an untagged card without a translation has one link and no button` |

## Review gate

- Both tests of each slice were committed red before the green change, or the proof of failure for slice 2 is in the report.
- Every existing `DocumentCard` test that this chapter did not name still passes without edits.
- `DocumentsListSkeleton.test.tsx`, `DocumentsListQueryStatus.test.tsx` and `TranslationPopover.test.tsx` pass without edits.
- The diff stays inside `touches`, and `package-lock.json` is unchanged.
- The refactor report names the audit result for each checklist item.

## Out of scope

- Any change to `AppCard`. C1 owns it.
- The native tooltip on the score rings (D3) and text selection (D4).
- The real-browser check of hover and click. R1 owns it.

## Verification

```bash
# Run from the repository root.
(cd apps/web && npm test -- src/features/documents/components/DocumentsListView/DocumentCard.test.tsx src/components/data-display/AppCard.test.tsx)
(cd apps/web && npm run lint && npm run format:check && npm run typecheck && npm test -- --maxWorkers=8 && npm run build)
```

Expected: the narrow command passes with both paths of every slice. The gate command exits 0. Report it as `local gate: <command> @ <sha>`.

## Refactor report

_Not yet filled in. The implementer states what the refactor pass changed, or "no refactor needed" with the reason, for each item of the refactor checklist._

## Git workflow

- Check out the loop branch with `git checkout feat/plans-card-unification`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/card-unification-c2-document-card`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch. It passes when it exits 0. The chief-of-staff git model defines it.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
