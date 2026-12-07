# Unified rating: plan

Date: 2026-12-07. Repository `/mnt/projects/redtape`, branch `main` at `acf87b68` (the features-layering release is merged). Owner: Vadim Schultz.
Written for: the chief of staff, and the implementers it launches.

## Context

Each document card in the web list shows two rings, each with a caption and a percent number:

| Ring | Source today | Shown |
| --- | --- | --- |
| Confidence | `CandidateCard.confidence`: the best category score among the selected categories, else overall (`CardRelations._confidence`) | Always |
| Similarity | `CandidateCard.similarity`: the vector cosine, rescaled to the cut-off | Only in a hybrid search |

The two rings are large, repeat the same traffic-light logic, and give a reader two numbers to compare. The numbers do not help a reader choose a document. The goal is one small colour dot per card. Its colour carries the verdict. A pop-over on mouse-over carries the detail, in words and check marks, with no numbers.

### What the user asked for

- One unified score that results in one number.
- That number maps to the colour of the Chakra `Status` component: red is worst, green is best.
- On mouse-over, a small Chakra `Popover` shows:
  - a small table of the steps that are complete (category, dependencies, snapshot, screenshot) as `step | check mark`, with no number;
  - the similarity in words, with no number.
- `Status` and `Popover` are extra small. The component is a geek-oriented detail, not a headline.

### Facts that shape the plan

- **Confidence is not the share of completed steps.** `confidence` is the category score. The four completed-step flags (`has_category`, `has_edges`, `has_snapshot`, `has_screenshot`) are a separate read model, `completeness_subquery()`. The card query already joins it (`CardRelations.join`), but `CandidateCard` does not carry the flags. The popover table needs them, so the API must expose them.
- The user chose: the unified number combines the completed-step share, the category score and, in a hybrid search, the similarity.
- The user chose: the number is display only. List order stays as it is today.
- `CandidateCard` already has a `score` (the combined ranking score). It stays. It orders the list and it is not the new number.
- The API is layered now. The files this plan edits sit at:
  - `apps/api/app/features/candidates/domain/card_builder.py` (`CardContext`, `card_for`)
  - `apps/api/app/features/candidates/repositories/cards.py` (`CardRow`, `CardRelations.cards`)
  - `apps/api/app/features/candidates/services/candidates.py` (`CandidateReadService._context`)
  - `apps/api/app/features/search/domain/scoring.py` and `similarity.py`
  - `apps/api/app/schema/candidate/read.py` (`CandidateCard`, `CandidateFlags`)
  - `apps/api/app/config.py` (`search_confidence_weight` is the model for the new weights)
- `CandidateFlags` already exists in `schema/candidate/read.py`. The card reuses it as `flags`. Do not create a second model.
- `CandidateDetail` extends `CandidateCard`, so the detail response gets `rating` and `flags` with no extra work.
- The web contract test reads `apps/web/src/test/contract/openapi.schemas.json`. The API chapter regenerates it with `uv run python scripts/export_openapi.py` from `apps/api`.
- Chakra `Status` (v3.37, installed) has sizes `sm`, `md` and `lg` only. There is no `xs`. The theme (`apps/web/src/theme/index.ts`) uses `createSystem(defaultConfig, config)` with no `slotRecipes` yet, so W2 adds an `xs` size there. Chakra `Popover` already has an `xs` size.
- Chakra `Popover` has no hover trigger. It opens on click. W2 drives it with a controlled `open` state.
- `AppCard` lifts every `a:not([data-card-overlay])` and `button` above the stretched overlay link (`CHILD_CONTROLS_ABOVE_OVERLAY`). The trigger must be a `<button>`, or the overlay link covers it and the hover never reaches it.
- The locale files `apps/web/src/i18n/fallback/{de,en,pl,ro,ru,tr,uk}.json` must share keys and placeholders (`parity.test.ts`). Every new or removed key changes all seven files.
- `ScoreRing` is used only by `ConfidenceCircle` and `SimilarityCircle`. `bandFor` and `BAND_PALETTE` are used only by `useBandedRing`. All of these go away in W3.
- The category-tag confidence chips (`CategoryChip`, `DocumentTags`) and the detail page are separate and stay.

## Approach

### The number

Computed on the server, in one pure function, so the formula and its weights live in one place.

```text
completed = (number of true flags among the four) / 4
evidence  = (1 - c) * completed + c * confidence
rating    = evidence                                  when similarity is None
rating    = (1 - s) * evidence + s * similarity       when similarity is a number
```

- `c` is `rating_confidence_weight`, default `0.5`.
- `s` is `rating_similarity_weight`, default `0.3`.
- The result is clamped to `0..1` and rounded to four decimals, like `displayed_score`.
- `similarity is None` (browse, keyword mode, a candidate with no vector hit) means the number is the evidence alone. It is never treated as `0`. A real similarity of `0.0` does pull the number down. A test pins this difference.

New module: `apps/api/app/features/candidates/domain/rating.py`. It holds `RatingWeights` (frozen Pydantic model, `Field(ge=0, le=1)` on both weights), `RatingInputs` (flags, confidence, similarity) and `rating_of(inputs, weights) -> float`. Two parameters, so the rule of three parameters holds.

### The colour

`apps/web/src/features/documents/utils/ratingBand.ts` maps the number to one of four bands and to a Chakra palette through a lookup record, not an `if` chain:

| Band | Range | `colorPalette` |
| --- | --- | --- |
| poor | below 0.25 | `red` |
| weak | 0.25 to below 0.5 | `orange` |
| fair | 0.5 to below 0.75 | `yellow` |
| good | 0.75 and above | `green` |

Non-finite input counts as `0`. Other input is clamped to `0..1`. This repeats the rule of `confidenceBand.ts`, which W3 deletes.

### The badge and the pop-over

`RatingBadge` (new, `apps/web/src/features/documents/components/RatingBadgeView/`) has three props: `rating`, `flags`, `similarity`.

- The trigger is a `<button type="button">` that holds `Status.Root` (size `xs`, `colorPalette` from the band) and `Status.Indicator`. It has no text and no number. Its accessible name is the band word, for example "Rating: good".
- The `Popover` (size `xs`) opens on mouse-over and on keyboard focus, and it toggles on click (touch). It closes on mouse-leave, blur and Escape.
- The body holds a small table `step | check mark` with four rows (category, dependencies, snapshot, screenshot). A present step shows a check icon with the visually hidden text "present". A missing step shows an empty mark with "missing". The existing keys `candidates.flag_category`, `flag_edges`, `flag_snapshot`, `flag_screenshot`, `flag_present` and `flag_missing` give the text.
- In a hybrid search the body also shows the match in words: "Weak match", "Fair match" or "Strong match". The cut-offs are `0.4` and `0.7`, the values of the old `LOW_MAX` and `HIGH_MIN`. Without a similarity, the row is not rendered.
- Same pop-over shell as `TranslationPopover`: `Portal`, `Positioner`, and the `surface.overlay`, `border` and `shadow="dropdown"` tokens.

## Decisions to record

| ID | Decision | Default |
| --- | --- | --- |
| D1 | One number, `rating` in `0..1`, computed on the server. | Settled |
| D2 | Inputs: completed-step share, category score, and similarity in a hybrid search. | Settled (user) |
| D3 | Weights `0.5` (category score) and `0.3` (similarity), as settings. Tuned later, like `search_confidence_weight`. | Default. The user may overturn it. |
| D4 | Display only. List order, `score`, `confidence` and the sort keys do not change. | Settled (user) |
| D5 | Four colour bands, red, orange, yellow, green, cut at `0.25`, `0.5` and `0.75`. | Default |
| D6 | No number in the badge or the pop-over. The accessible name is a band word, so colour is not the only signal. | Settled (user) |
| D7 | Controlled `Popover` opened by hover, focus and click. Not `HoverCard`. | Default. The user named `Popover`. |
| D8 | `xs` size for `Status` is added in the theme. `Popover` uses its built-in `xs`. | Default |
| D9 | The trigger is a `<button>`, so the `AppCard` lift rule keeps it above the overlay link. | Settled by the DOM |
| D10 | The API keeps `confidence`, `score` and `similarity`. The web `DocumentSummary` drops `confidence`. | Default |
| D11 | The web accepts an older API: `rating` and `flags` are optional in the web type. Without `rating`, the mapper falls back to `score`, then `confidence`. Without `flags`, the pop-over omits the table. | Default. The API and web deploy separately. |
| D12 | Base `main` at `acf87b68`. Loop branch `feat/unified-rating`. Plan folder `.plans/unified-rating/`. | Settled (user pulled main) |
| D13 | The implementer writes the new strings in all seven locales. The ledger flags them for native review. | Default |
| D14 | Out of scope: category-tag chips, the detail page, list sort, the admin flow, `apps/mobile`, any SQL ordering change. | Settled |
| D15 | The work package reaches `main` through a docs-only pull request, opened on the user's request before A1 starts. | Settled |

## Chapters

Each chapter is one or more TDD slices. Test names are the intent. The implementer may reword them but keeps both paths of every slice. Python code follows the docstring, type-hint and code-structure rules: no `Any`, public names have docstrings, about 5 lines per function.

### A1: rating formula and weights (API domain)

`depends_on: []`. `execution: chapter-implementer`.
`touches`: `apps/api/app/features/candidates/domain/rating.py` (new), `apps/api/app/config.py`, `apps/api/tests/test_candidate_rating.py` (new), `apps/api/tests/test_config_search.py`.

**Slice 1: steps and category score.**

- Red, happy: `rating · steps and category score blend by the confidence weight`. Four true flags, confidence `0.6`, `c = 0.5` give `0.8`. Two true flags, confidence `0.5` give `0.5`.
- Red, negative: `rating · a weight outside 0..1 is rejected`. `RatingWeights(confidence=1.5, similarity=0.3)` raises `ValidationError`.
- Green: `RatingWeights`, `RatingInputs`, `rating_of` for the no-similarity case.
- Refactor candidates: do not copy `_checked` from `features/search/domain/scoring.py`. The `Field` constraints do the check. Keep `rating_of` at about 5 lines. Report "no change needed" if the audit confirms it.

**Slice 2: similarity.**

- Red, happy: `rating · a similarity blends in by the similarity weight`. Evidence `0.8`, similarity `0.9`, `s = 0.3` give `0.83`.
- Red, negative: `rating · no similarity is not zero similarity`. `None` returns the evidence. `0.0` returns `0.56` for the same evidence and `s = 0.3`.
- Green: the similarity branch in `rating_of`, written as one expression with a guard clause.
- Refactor candidates: `rating_of` has two arms (similarity or not), so the rule of three does not trigger. Check that the clamp and the rounding sit in one named helper.

**Slice 3: settings.**

- Red, happy: `config · the rating weights default to 0.5 and 0.3`. `settings.rating_confidence_weight` and `settings.rating_similarity_weight` exist. `RatingWeights.from_settings()` reads them.
- Red, negative: `config · a rating weight above 1 fails settings validation`. Follow the pattern in `test_config_search.py`.
- Green: two `Field(ge=0, le=1)` settings with descriptions, next to `search_confidence_weight`.
- Refactor candidates: `Settings` is long and the file is outside this chapter's scope. Add only the two fields. Report the outcome.

### A2: rating and flags on the card (API)

`depends_on: [A1]`. `execution: chapter-implementer`.
`touches`: `apps/api/app/schema/candidate/read.py`, `apps/api/app/features/candidates/repositories/cards.py`, `apps/api/app/features/candidates/domain/card_builder.py`, `apps/api/app/features/candidates/services/candidates.py`, `apps/api/tests/test_candidates_public_api.py`, `apps/api/tests/test_candidates_ranking_api.py`, `apps/api/tests/test_candidates_browse.py` (new tests may sit in a new file `apps/api/tests/test_candidates_rating_api.py`), `apps/web/src/test/contract/openapi.schemas.json`, `apps/web/src/test/contract/contract.test.ts`.

**Slice 1: flags on the card.**

- Red, happy: `candidates API · a card carries the four completeness flags`. `GET /api/v1/candidates` items have `flags` with `has_category`, `has_edges`, `has_snapshot` and `has_screenshot` equal to the candidate's completeness.
- Red, negative: `candidates API · the list order does not depend on the rating`. Use a pool where the rating order would differ from the `score` order. The items stay in `score` order.
- Green: select the four flag columns in `CardRelations.cards()`, add `flags` to `CardRow`, and build `CandidateFlags` in `card_for`. `CardRow(*row)` is positional and a search appends `relevance` and `cosine` last, so place the new columns before the search columns, or build the row by name.
- Refactor candidates: `CardRow` grows to eight fields. Group the four flags into one value (`CandidateFlags` or a small named tuple), not four loose fields. Check `CardRelations` for the same clump.

**Slice 2: rating on the card.**

- Red, happy: `candidates API · a browse card rating equals the formula of its flags and confidence`, and `candidates API · a hybrid card rating includes its similarity`.
- Red, negative: `candidates API · a keyword-mode card has no similarity and the rating is the evidence alone`. `similarity` is `null`. Also: `candidates API · the detail response carries the same rating and flags`.
- Green: add `rating_weights: RatingWeights` to `CardContext`. `CandidateReadService._context` fills it from settings. `card_for` calls `rating_of`. Add `rating: float` and `flags: CandidateFlags` to `CandidateCard`.
- Refactor candidates: `CardContext` has six fields and gains one. `_context` builds it. Check the data clump with `min_similarity`. If `CardContext` crosses about 100 lines with its methods, split it. Keep `card_for` at one expression per field.

**Slice 3: contract.**

- Red, happy: `contract · CandidateCard requires rating and flags`. Regenerate the fixture first, then expect both names in the required list.
- Red, negative: `contract · confidence, score and similarity are unchanged`. No field is removed, and `similarity` stays optional.
- Green: run `uv run python scripts/export_openapi.py` from `apps/api`. Update the contract test.
- Refactor candidates: none expected. Record the new OpenAPI sha256 in the ledger. It is a deliberate change from the baseline hash.

### W1: band, similarity words and strings (web helpers)

`depends_on: []`. `execution: chapter-implementer`.
`touches`: `apps/web/src/features/documents/utils/ratingBand.ts` (new), `ratingBand.test.ts` (new), `apps/web/src/features/documents/utils/similarityWord.ts` (new), `similarityWord.test.ts` (new), `apps/web/src/i18n/fallback/{de,en,pl,ro,ru,tr,uk}.json`.

**Slice 1: rating band.**

- Red, happy: `ratingBand · 0.1 is poor/red, 0.3 weak/orange, 0.6 fair/yellow, 0.9 good/green`, and the edges `0.25`, `0.5` and `0.75` go up a band.
- Red, negative: `ratingBand · non-finite and out-of-range input is clamped`. `NaN` is poor. `1.7` is good. `-1` is poor.
- Green: `RatingBand`, `RATING_PALETTE` as a `Record<RatingBand, "red" | "orange" | "yellow" | "green">`, and `ratingBand(rating)`.
- Refactor candidates: four bands is over the rule of three, so the cut-offs are an ordered table that the function walks, not four `if` arms. Share the clamp with nothing else, since `confidenceBand.ts` is deleted in W3.

**Slice 2: similarity words.**

- Red, happy: `similarityWord · 0.1 is weak, 0.5 is fair, 0.9 is strong`.
- Red, negative: `similarityWord · a null similarity has no word`.
- Green: `similarityWord(similarity: number | null): "weak" | "fair" | "strong" | null`.
- Refactor candidates: the band lookup shape repeats `ratingBand`. If both reduce to one "first band whose limit is above the value" helper, extract it. Otherwise leave it and say why.

**Slice 3: strings.**

- Red, happy: the new keys exist in `en` and in the six other locales with the same placeholders. `parityProblems` returns `[]`. New keys: `documents.rating_aria` ("Rating: {band}"), `documents.rating_poor`, `rating_weak`, `rating_fair`, `rating_good`, `documents.match_weak`, `match_fair`, `match_strong`, `documents.match_label`, `documents.steps_label`.
- Red, negative: write `en.json` first and run the parity test. It must fail while the other six lack the keys. Then add the six.
- Green: all seven files. Do not remove old keys yet (W3 does).
- Refactor candidates: none. This is data. Report that.

### W2: the rating badge (web component and theme)

`depends_on: [W1]`. `execution: chapter-implementer`.
`touches`: `apps/web/src/theme/index.ts`, `apps/web/src/theme/theme.test.ts`, `apps/web/src/features/documents/components/RatingBadgeView/` (new folder: `RatingBadge.tsx`, `RatingPopoverBody.tsx`, `StepsTable.tsx`, `index.ts`, and a test for each that has logic).

**Slice 1: extra-small status.**

- Red, happy: `theme · the status recipe has an xs size with a smaller indicator and text`.
- Red, negative: `theme · the sm, md and lg status sizes are unchanged`.
- Green: add `slotRecipes: { status: { variants: { size: { xs: ... } } } }` to the theme config.
- Refactor candidates: `theme/index.ts` is about 60 lines. Put the recipe in `theme/recipes/status.ts` and import it, so the config stays short.

**Slice 2: the trigger and the hover.**

- Red, happy: `RatingBadge · mouse-over opens the pop-over and mouse-leave closes it`. The trigger is a `button` named "Rating: good". The pop-over is closed on first render. Use the assertion technique of `ScoreRing.test.tsx` (`emotionRules`) for the palette.
- Red, negative: `RatingBadge · renders no number`. No text in the trigger or the pop-over matches a digit or `%`. Also: `RatingBadge · Escape closes the pop-over and focus opens it`.
- Green: controlled `Popover.Root` with `size="xs"`, `open` state, and `onMouseEnter`, `onMouseLeave`, `onFocus` and `onBlur` on the trigger and the content.
- Refactor candidates: put the open-state wiring in `useHoverOpen()` so the component stays at about 15 lines of JSX. Check that `RatingBadgeProps` has exactly three props.

**Slice 3: the pop-over body.**

- Red, happy: `RatingPopoverBody · a table lists the four steps with a check or its absence`. Each row has the step name and the text "present" or "missing" for assistive technology. With a similarity of `0.9`, the body shows "Strong match".
- Red, negative: `RatingPopoverBody · no similarity row without a similarity` and `RatingPopoverBody · no table when flags are absent`.
- Green: `StepsTable` and `RatingPopoverBody`.
- Refactor candidates: the flag-to-label pairs exist in `CompletenessChips.tsx` (`FLAG_LABELS`). Extract that constant to a shared file and import it in both. Do not copy it. Check `StepsTable` for a boolean "present" prop that picks the icon: if it does, split into `PresentMark` and `MissingMark`.

### W3: wire the card and remove the rings (web)

`depends_on: [A2, W2]`. `execution: chapter-implementer`.
`touches`: `apps/web/src/features/candidates/types/index.ts`, `apps/web/src/features/documents/types/index.ts`, `apps/web/src/features/documents/services/documentMapper.ts`, `documentMapper.test.ts`, `apps/web/src/test/candidateFixtures.ts`, `apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx`, `DocumentCard.test.tsx`, `DocumentsListQueryStatus.test.tsx`, `apps/web/src/features/documents/containers/DocumentsListPage.test.tsx`, `apps/web/src/features/documents/services/documentsApi.test.ts`, `apps/web/src/i18n/fallback/{de,en,pl,ro,ru,tr,uk}.json`, and the files to delete: `ConfidenceCircleView/`, `SimilarityCircleView/`, `DocumentsListView/CardScores.tsx`, `DocumentsListView/ScoreWithCaption.tsx`, `hooks/useBandedRing.ts`, `utils/confidenceBand.ts` and its test, `components/data-display/ScoreRing.tsx` and its test.

**Slice 1: types and mapper.**

- Red, happy: `documentMapper · a card maps its rating and flags`.
- Red, negative: `documentMapper · an older API payload keeps working`. No `rating` falls back to `score`, then `confidence`. No `flags` gives `null`, never four `false` values.
- Green: `rating?` and `flags?` on `CandidateCard`. `rating: number` and `flags: CompletenessFlags | null` on `DocumentSummary`. Remove `confidence` from `DocumentSummary` if no consumer is left.
- Refactor candidates: `documentMapper.ts` has `categoryTags`, `similarityIn` and the two mappers. Add `ratingIn(card)` as a named helper, not an inline `??` chain. Check the file stays under about 100 lines.

**Slice 2: the card shows one badge.**

- Red, happy: `DocumentCard · one rating badge replaces the two rings`. No `progressbar` role, no "Confidence" or "Similarity" caption. In a hybrid search, hovering the badge shows the match word.
- Red, negative: `DocumentCard · hovering or clicking the badge does not navigate`. The card still has one overlay link. Clicking the trigger does not change the route. Keep the existing chip and translation tests green.
- Green: `DocumentCardHeader` renders `RatingBadge` in place of `CardScores`.
- Refactor candidates: `DocumentCardHeader` has one child swap. Check that it stays a plain sequence of three parts.

**Slice 3: remove the dead code.**

- Red, happy: `i18n · the confidence and similarity ring keys are gone from every locale`. Follow the "removed sort keys" test in `parity.test.ts`. Removed keys: `documents.confidence_aria`, `confidence_low`, `confidence_mid`, `confidence_high`, `similarity_aria`, `confidence_caption`, `similarity_caption`.
- Red, negative: `typecheck · no module imports a deleted file`. `npm run typecheck`, `npm run lint` and `src/architecture.test.ts` pass.
- Green: delete the files and the keys.
- Refactor candidates: none. The deleted units leave no shared helper behind. Report "no change needed" after a search for the old names.

### R1: release and live check

`depends_on: [W3]`. `execution: chief-of-staff`.

1. Run the release gate on the loop branch head under the shared `flock`: `./ci.sh`. If a stage fails on the unreachable registry host in `apps/discovery-ingest/uv.lock`, use the CLAUDE.md fallback, name it, and do not commit a lock change.
2. Push `feat/unified-rating`. Open one pull request into `main`. Watch `gh pr checks`.
3. After the merge and the Render deploy, check `redtape.cc/documents` in a browser: each card shows one small dot. Mouse-over shows the steps table. In a search, the pop-over also shows the match word. Hovering and clicking the dot does not open the document. If no browser tool is available, hand this checklist to the user.
4. Check `GET /api/v1/candidates?limit=1`: the item has `rating` and `flags`. Record the new OpenAPI sha256.

## Dependency graph and batches

```text
A1 -> A2 --\
            +-> W3 -> R1
W1 -> W2 --/
```

- Batch 1: A1 and W1. A1 touches `apps/api/`. W1 touches `apps/web/src/features/documents/utils/` and `apps/web/src/i18n/`. The sets are disjoint.
- Batch 2: A2 and W2. A2 touches `apps/api/` and two `apps/web/src/test/contract/` files. W2 touches `apps/web/src/theme/` and the new `RatingBadgeView/` folder. The sets are disjoint.
- Batch 3: W3. It needs A2 (the contract) and W2 (the component). It edits the locale files that W1 also edited, so it runs after W1.
- Batch 4: R1.

Critical path: A1, A2, W3, R1 (or W1, W2, W3, R1, which is the same length). Integration order: A1, W1, A2, W2, W3, R1.

## Local gate

API chapter gate, from `apps/api`, using a database that belongs to the chapter (`redtape_pytest_<id>`):

```bash
PYTHONPATH=. DATABASE_URL="sqlite:///test.db" uv run ruff format --check . \
  && PYTHONPATH=. DATABASE_URL="sqlite:///test.db" uv run ruff check . \
  && PYTHONPATH=. DATABASE_URL="sqlite:///test.db" uv run mypy app scripts \
  && PYTHONPATH=. DATABASE_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest_<id>" REQUIRE_DB=1 uv run pytest
```

Web chapter gate, from `apps/web`. It repeats the Web Checks of `ci.sh` and caps the workers because the workstation is shared:

```bash
npm run lint && npm run format:check && npm run typecheck && npm test -- --maxWorkers=8 && npm run build
```

Release gate: `./ci.sh` from the repository root, under one shared `flock` (`ci.sh` recreates `redtape_pytest` and `redtape_migrations`, so two runs at once corrupt each other). Check the package registry variables before the first install, as `CLAUDE.md` says.

Narrow commands while iterating: `uv run pytest tests/test_candidate_rating.py` in `apps/api`, and `npm test -- <file>` in `apps/web`.

## Verification

- Unit: both paths of every slice, the full API suite, the full web suite and `npm run build`.
- Regression: `test_candidates_ranking_api.py`, `test_candidates_default_order.py` and `test_search_scoring.py` stay green and unedited, which proves D4. `DocumentCard.test.tsx` keeps the chip and translation negative tests.
- Contract: the regenerated `openapi.schemas.json` differs from the baseline only by `rating` and `flags` on `CandidateCard` and `CandidateDetail`.
- Behaviour in a real browser: the R1 step 3 checklist.

## After this plan is accepted

1. Save this file as `.plans/unified-rating/plan.md` on `main`. The change is docs-only (D15).
2. Run `/chief-of-staff @.plans/unified-rating/plan.md`. It runs `work-package-create`, writes `00-architecture.md`, `01-rollout.md`, `gaps-and-decisions.md`, `run-ledger.md` and `chapters/` (A1, A2, W1, W2, W3, R1), and stops for confirmation. No chapter runs before that.
3. Run `/chief-of-staff @.plans/unified-rating`. It checks the package and starts batch 1.
