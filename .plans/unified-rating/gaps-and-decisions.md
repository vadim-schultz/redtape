# Unified rating - gaps and decisions

The D rows come from the accepted plan. The C rows were added when the plan became this work package. The chapters name the decisions by ID. Do not re-litigate a decided row during implementation.

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| D1 | One number, `rating` in 0 to 1, computed on the server. | The user asked for one number. One formula lives in one place. | A1, A2, W2, W3 |
| D2 | Inputs: the completed-step share, the category score, and the similarity in a hybrid search. | The user chose this blend. | A1, A2 |
| D4 | The number is for display only. List order, `score`, `confidence` and the sort keys do not change. | The user chose this. The ranking tests stay unedited. | A2, W3 |
| D6 | No number in the badge or the popover. The accessible name is a band word. | The user chose this. Color is not the only signal. | W2 |
| D7 | A controlled Chakra `Popover`, opened by hover, focus and click. Not `HoverCard`. | The user named `Popover`. A controlled `open` state gives the hover behavior. | W2 |
| D8 | An `xs` size is added to the `Status` theme. `Popover` uses its built-in `xs`. | Chakra `Status` v3.37 has the sizes `sm`, `md` and `lg` only. | W2 |
| D9 | The trigger is a `<button>`. | The `AppCard` lift rule keeps buttons above the overlay link. | W2, W3 |
| D10 | The API keeps `confidence`, `score` and `similarity`. The web `DocumentSummary` drops `confidence` when no consumer is left. | No field is removed, so the contract stays compatible. | A2, W3 |
| D11 | The web accepts an older API. `rating` and `flags` are optional in the web type. Without `rating`, the mapper uses `score`, then `confidence`. Without `flags`, the popover omits the table. | The API and the web deploy separately. | W3 |
| D12 | Base `main` at `acf87b68`. Loop branch `feat/unified-rating`. Plan folder `.plans/unified-rating/`. | The user pulled `main`. | Preflight, all |
| D14 | Out of scope: category-tag chips, the detail page, list sort, the admin flow, `apps/mobile`, and any SQL ordering change. | The user scoped the work this way. | all |
| D15 | The work package reaches `main` through a docs-only pull request. It opens on the user's request, before A1 starts. | Plan docs must exist on the release branch before a chapter runs. | Preflight |
| C1 | Each chapter runs the gate that the chapter names. The API chapter gate runs for A1 and A2. The web chapter gate runs for W1, W2 and W3. | The plan names both gates. The git model allows a named command. | A1, A2, W1, W2, W3 |
| C2 | The loop gate after each merge is `flock <lock> ./ci.sh`, with no argument. | `ci.sh` takes no arguments. The git model default `./ci.sh all` does not apply here. | all |
| C3 | The lock is `$(git rev-parse --git-common-dir)/ci-gate.lock`. | The plan asks for one shared lock but names no path. This path is shared by every worktree, and it is not under `/tmp`. | all |
| C4 | W2 adds `apps/web/src/components/data-display/CompletenessChips/` to its touches. `FLAG_LABELS` lives there, not in the documents feature. | The plan's refactor step moves `FLAG_LABELS`, but the touches omitted the file. | W2 |
| C5 | A2 does not touch `test_candidates_ranking_api.py`. Its rating tests go in `test_candidates_rating_api.py`. | The plan lists the file in the touches and also requires it unedited (I1). | A2 |
| C6 | The loop branch lives in the worktree `.worktrees/unified-rating`, not in the main checkout. | Git does not check out one branch in two places, and the main checkout stays on `main`. | all |
| C7 | Chapter branches are named `feat/unified-rating-<id>`, with the id in lower case. | The git model names chapter branches from the chapter file. The plan names none. | all |
| C8 | Preflight sets the loop base to the `main` head after the docs-only pull request. Code must not change after `acf87b68`. | D12 names `acf87b68`. D15 adds a docs commit before A1. | Preflight |
| O1 | D3: the rating weights are 0.5 for the category score and 0.3 for the similarity. | The user accepted the default on 2026-12-07. | A1 |
| O2 | D5: the band cut-offs are 0.25, 0.5 and 0.75. | The user accepted the default on 2026-12-07. | W1 |
| O3 | D13: the implementer writes the six new translations, and the run ledger flags them for native review. | The user accepted the default on 2026-12-07. | W1 |
| O4 | The release gets no tag. | The plan names no version. The user accepted the default on 2026-12-07. | R1 |
| O5 | The live API base for the R1 check is `https://redtape.cc`. | The plan names only the web page and the API path. The user accepted the default on 2026-12-07. | R1 |

## Open

None. The user accepted every default on 2026-12-07. The O rows above record those decisions.
