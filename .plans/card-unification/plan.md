# Card unification: plan

Date: 2026-12-04. Repository `/mnt/projects/redtape`, branch `main`. Owner: Vadim Schultz.
Written for: the chief of staff, and the implementers it launches.

## Context

Two cards in the web app behave differently.

| Card | Where | Hover | Click target |
| --- | --- | --- | --- |
| Dependency card (`NeighbourCard`) | Candidate view, for example `/candidates/<id>` | Raises 2 px and gains a shadow | The whole card |
| Document card (`DocumentCard`) | Front page `/documents` | None | The title text only |

The goal is one linked-card behaviour everywhere: the card raises on hover, and the card body is the click target.

### Cause

`AppCard` (`apps/web/src/components/data-display/AppCard.tsx`) already has the wanted behaviour. When it gets `to`, the card root is an `<a>`. `NeighbourCard` uses that.

`DocumentCard` renders `AppCard` without `to`. It cannot pass `to`, because the card holds other interactive controls:

- category chips, which are links to `/documents?category=<code>`
- the translation trigger, which is a button

Interactive content inside an `<a>` is invalid HTML. A click on the button would also navigate.

## Approach

Change the linked variant of `AppCard` from "the anchor is the card root" to a stretched link.

1. The card root is a `div` with `position: relative`. It keeps the shadow, the hover raise and the hover motion tokens.
2. The first child of the root is an overlay `<a>` with `position: absolute` and `inset: 0`. It is the click target for the whole card.
3. One CSS rule on the root lifts every other link and button above the overlay with `position: relative` and `z-index: 1`. Chips and the translation trigger keep their own targets.
4. `AppCard` gets an optional `label` prop. It names the overlay link. Without it, the overlay link is named by the card content through `aria-labelledby`, which is the name that cards have today.

`DocumentCard` then passes `to`, `state` and `label` to `AppCard`, and its title becomes plain heading text.

### Why not the alternatives

- A click handler on the card root loses real anchor behaviour: Ctrl-click, "open in new tab", and the URL in the status bar.
- Moving the chips outside the anchor splits one card into two visual blocks.

### What the other linked cards get

`SuggestionCard`, `RequirementItem` and `NewRequirementPayloadView` also use `AppCard to`. They get the new DOM with no source change. Their accessible name stays the card content, because `label` is optional. Their tests prove it.

## Facts that shape the plan

- `AppCard.tsx` has three units: `LinkedCard`, `StaticCard` and `AppCard`, which selects between them. The file has 55 lines.
- `NeighbourCard.tsx` wraps the card in a fixed-height `Box` with `css={{ "& > a": { height: "100%" } }}`. After the change the root is a `div`, so the selector must change. Without that, the neighbour cards stop filling their fixed height.
- Two existing tests assert the old DOM and change in C1:
  - `AppCard.test.tsx`: "the whole card is a link" expects the link class to contain `chakra-card__root`.
  - `RequirementItem.test.tsx`: lines 55-56 expect the same class and the card shadow on the link.
- `DocumentCard.test.tsx` already holds the negative tests that C2 must keep green: chip click does not open the detail page, the translation trigger is not inside the card link, and opening the translation does not navigate.
- `ScoreRing` sets `title={label}`, a native tooltip. The overlay covers the rings, so that tooltip no longer shows on document cards. The label stays in `aria-label`, and the percentage stays visible.
- The other work package, `.plans/queue-drain-2026-12/`, touches only `apps/api/`, `.github/workflows/` and `docs/`. The user confirmed no interference. No chapter here touches those paths.

## Steps

Each chapter is one TDD loop. Test names below are the intent. The implementer may adjust wording but must keep both paths.

### C1: AppCard stretched link

Branch: `feat/card-unification-c1-app-card-overlay`. `depends_on: []`.
`touches`: `apps/web/src/components/data-display/AppCard.tsx`, `AppCard.test.tsx`, `apps/web/src/features/candidates/components/CandidateDetailView/NeighbourCard.tsx`, `NeighbourCard.test.tsx`, `apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.test.tsx`.

**Slice 1: linked card is one overlay link.**

- Red, happy: `AppCard · a linked card exposes one overlay link named by its label`. Render `<AppCard to="/x" label="Open X">`. Expect one link with name "Open X" and `href="/x"`. Expect computed `position: absolute` on the link and `position: relative` on the card root. Expect the root to keep the shadow and hover motion tokens. Keep the existing state hand-off tests.
- Red, negative: `AppCard · a control inside a linked card keeps its own target`. Render a linked card that holds a link to `/chip` and a button. Click the link. Expect the `/chip` route, not `/x`. Expect `closest("a")` of the button and of the chip to be `null` or the chip itself, never the overlay. The existing "a static card is not a link and has no hover motion" test stays as the second negative guard.
- Green: replace `LinkedCard` with the root `div` plus the overlay anchor, add the lift rule, and update the two stale class assertions.
- Refactor candidates: extract `CardOverlayLink` from `LinkedCard`. Move the lift rule to a named constant. Check the file against ~100 LOC. If `AppCard.tsx` goes over, split the overlay into its own file. `AppCard` has two arms (`to` or not), so the rule of three does not trigger. `label` must not become a second mode switch.

**Slice 2: accessible name fallback.**

- Red, happy: `AppCard · without a label the link is named by the card content`. Render `<AppCard to="/x">Hello</AppCard>`. Expect the link name "Hello".
- Red, negative: `AppCard · a label without a destination creates no link`. Render `<AppCard label="Open X">Hello</AppCard>`. Expect no link and no `aria-labelledby` on the card.
- Green: add the `label` prop and one computed name attribute object. Give the card body an `id` from `useId`.
- Refactor candidates: keep `AppCardProps` at three props plus `label`, and note the fourth prop in the report. Check that the name logic is one expression, not an `if`.

**Slice 3: neighbour card keeps its fixed height.**

- Red, happy: `neighbour card · the card fills its fixed-height wrapper`. Expect computed `height: 100%` on `.chakra-card__root` inside the wrapper.
- Red, negative: `neighbour card · has one link and no nested anchor`. Expect `getAllByRole("link")` to have length 1 and the link to contain no `a`.
- Green: retarget the selector from `& > a` to `& > .chakra-card__root`.
- Refactor candidates: `NeighbourCard` and `EdgeLine` are short. Report "no refactor needed" if the audit confirms it.

### C2: DocumentCard on the linked AppCard

Branch: `feat/card-unification-c2-document-card`. `depends_on: [C1]`.
`touches`: `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx`, `DocumentCard.test.tsx`.

**Slice 1: the whole document card is the click target.**

- Red, happy: `DocumentCard · the whole card is one link to the item page`. Expect one link named by the document title, with `href="/candidates/doc-1"`. Expect the link not to sit inside the heading. Expect the card root to carry the hover motion tokens. Keep the `fromList` state test.
- Red, negative: `DocumentCard · the title is plain heading text`. Expect no link inside the heading. Keep these existing tests green: chip click does not open the detail page, the translation trigger is not inside the card link, and opening the translation does not navigate.
- Green: pass `to`, `state={{ fromList: true }}` and `label={document.title}` to `AppCard`. Remove the `Link` and `RouterLink` from the title.
- Refactor candidates: extract `DocumentCardHeader` (title, translation trigger and scores) if `DocumentCard` stays over ~15 lines of JSX. `DocumentCard` has one conditional (the description), so the rule of three does not trigger. Check that `DocumentCardProps` still has one prop.

**Slice 2: chips and the translation trigger stay separate targets.**

- Red, happy: `DocumentCard · a chip links to its category and stays clickable`. Expect `href="/documents?category=moving-house"` and the chip to be outside the overlay link.
- Red, negative: `DocumentCard · an untagged card with no translation has exactly one link and no button`. Expect `getAllByRole("link")` length 1 and no button.
- Green: no production change is expected. If a test fails, fix the lift rule in `AppCard` and report it as a C1 gap.
- Refactor candidates: none expected. Report the outcome.

### R1: release and live check

`depends_on: [C1, C2]`. `execution: chief-of-staff`.

1. Run the release gate on the loop branch head: `./ci.sh`.
2. Check in a real browser. Run `VITE_DEV_API_PROXY=https://redtape-api.onrender.com npm run dev` in `apps/web`. The proxy reads the public API only. Open `/documents` and a candidate page. On each: hover a card and see it raise, click blank card space and see navigation, click a chip and see the category list, and click the translation button and see no navigation. If no browser tool is available, hand this checklist to the user.
3. Push the loop branch, open one pull request into `main`, and watch `gh pr checks`.

## Dependency graph and batches

```text
C1 -> C2 -> R1
```

No parallel batch exists. C2 needs the overlay contract and the `label` prop from C1. The critical path is C1, C2, R1.

## Local gate

Chapter gate, run from `apps/web`. It uses the same commands in the same order as the Web Checks of `ci.sh`:

```bash
npm run lint && npm run format:check && npm run typecheck && npm test -- --maxWorkers=8 && npm run build
```

Release gate, on the loop branch head: `./ci.sh` from the repository root. Docker is present on this machine.

Reasons: the change is web-only, and the API and ingest stages of `ci.sh` cannot be affected by it. The workstation is shared, so `--maxWorkers=8` caps the test workers.

Narrow command while iterating: `npm test -- <file>` in `apps/web`.

## Decisions to record

| ID | Decision | Default |
| --- | --- | --- |
| D1 | One mechanism: stretched link in `AppCard` for every linked card. | Settled |
| D2 | `label` is optional. Without it the link name is the card content. | Settled. It avoids edits in three unrelated files. |
| D3 | Rings and text under the overlay are part of the click target. The native `title` tooltip on the rings no longer shows. | Accepted. The user may overturn it. |
| D4 | Text in a linked card cannot be selected by dragging. The candidate cards already behave this way. | Accepted |
| D5 | Chapter gate is the web stage of `ci.sh`. The full `./ci.sh` runs once, as the release gate. | Settled |
| D6 | Loop branch `feat/plans-card-unification`. Plan folder `.plans/card-unification/`. | Settled |
| D7 | The work package reaches `main` through a docs-only pull request, opened and merged on the user's request before C1 starts. | Settled |
| D8 | Out of scope: skeletons, the Suggestion and Requirement cards' labels, tooltips, any API change. | Settled |

## Verification

- Unit: both paths of every slice, the full web suite, and `npm run build`.
- Behaviour in a real browser: the R1 step 2 checklist.
- Regression: `RequirementItem.test.tsx`, `SuggestionCard.test.tsx`, `NeighbourSection.test.tsx` and `DocumentDetailView.test.tsx` stay green. They cover the cards that inherit the new DOM.
