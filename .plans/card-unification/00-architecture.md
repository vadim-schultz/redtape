# Card unification - architecture

One stretched-link mechanism in `AppCard` gives every linked card in the web app the same hover raise and the same whole-card click target.

## Purpose

Two cards in the web app behave differently today.

| Card | Where | Hover | Click target |
| --- | --- | --- | --- |
| Dependency card (`NeighbourCard`) | Candidate view, for example `/candidates/<id>` | Raises 2 px and gains a shadow | The whole card |
| Document card (`DocumentCard`) | Front page `/documents` | None | The title text only |

After this work package, both cards raise on hover, and the card body is the click target.

### Why the cards differ

`AppCard` (`apps/web/src/components/data-display/AppCard.tsx`) has the wanted behavior. When it gets `to`, the card root is an `<a>`. `NeighbourCard` uses that.

`DocumentCard` renders `AppCard` without `to`. It cannot pass `to`, because it holds other interactive controls:

- The category chips are links to `/documents?category=<code>`.
- The translation trigger is a button.

Interactive content inside an `<a>` is invalid HTML. A click on the button would also navigate.

### Target structure

The linked variant of `AppCard` becomes a stretched link:

```text
Card.Root         div, position: relative, shadow, hover raise
  overlay link    a, position: absolute, inset 0, first child, empty, named by label
  Card.Body       id, holds the children
    links, buttons  position: relative, z-index: 1, so each keeps its own target
```

1. The card root keeps the shadow, the hover raise and the `hoverMotion` tokens.
2. The overlay link is the first child, so it is the first tab stop. It covers the whole card.
3. One CSS rule on the root lifts every other link and button above the overlay.
4. `AppCard` gets an optional `label` prop that names the overlay link. Without it, `aria-labelledby` points at the card body. That is the accessible name that linked cards have today.

`DocumentCard` then passes `to`, `state` and `label` to `AppCard`. Its title becomes plain heading text.

### Out of scope

- Loading skeletons (`DocumentsListSkeleton` uses `Card.Root` directly).
- Adding `label` to `SuggestionCard`, `RequirementItem` and `NewRequirementPayloadView`. They inherit the new DOM and keep their current accessible names.
- Tooltips, text selection inside cards, and any API change.
- Any path under `apps/api/`, `.github/workflows/` or `docs/`. The work package `queue-drain-2026-12` owns those paths.

## Invariants

| ID | Invariant |
| --- | --- |
| I1 | A linked `AppCard` has exactly one overlay link. It is the first child of the card root and it covers the card. Enforced by the `AppCard` tests in C1. |
| I2 | No `a` or `button` sits inside the overlay link. The overlay link is empty. Enforced by the `AppCard` negative test in C1 and the `DocumentCard` tests in C2. |
| I3 | Every link and button inside a linked card keeps its own destination or action. A click on it never opens the card destination. Enforced by the nested-link test in C1 and the chip and translation tests in C2. |
| I4 | Hover motion uses `hoverMotion` from `apps/web/src/theme/transitions.ts`, the `elevated` shadow and `translateY(-2px)`. No literal durations. Enforced by the `AppCard` transition test. |
| I5 | An `AppCard` without `to` is not a link and has no hover motion. Enforced by the existing static-card test. |
| I6 | `AppCard` stays in `components/data-display/` and imports nothing from `features/`. Enforced by `apps/web/src/architecture.test.ts`. |
| I7 | Every touched unit follows the size limits of `apps/web/CLAUDE.md`: about 100 lines per file, about 3 props per component, about 5 lines per function, one nesting level. D9 records the one accepted exception. Enforced by the refactor report of each chapter. |
| I8 | Chapters change only paths under `apps/web/`. Enforced by the diff review of the chief of staff. |
| I9 | Every loop commits both tests red for the right reason before the green change. A red test compiles first. Enforced by the review gate of each chapter. |
| I10 | The chapter gate in `01-rollout.md` passes on every chapter branch and on the loop branch after each merge. |

## Decided

Each decision and its reason is in `gaps-and-decisions.md`. The ones that shape every chapter:

- One mechanism for every linked card (D1). Two mechanisms behind one component would be a mode switch in disguise.
- `label` is optional (D2). It avoids edits in three files that this work package does not own.
- The overlay covers the rings and the text, so the native `title` tooltip on the score rings no longer shows (D3). The label stays in `aria-label`.
- The chapter gate is the web stage of `ci.sh`. The full `./ci.sh` runs once, as the final gate (D5).

## Open

Each open item and its default is in `gaps-and-decisions.md`.

- O1: whether a browser tool is available for the live check in R1. Default: hand the checklist to the user.
- O2: how `apps/web` reaches `redtape.cc` after the merge. No workflow in this repository deploys it. Default: assume nothing, and ask the user to confirm the deployed pages.
