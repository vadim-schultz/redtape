# Unified rating - architecture

This work package replaces the two rings on each document card with one color dot. The dot shows one rating from 0 to 1 that the server computes.

## Purpose

Each document card in the web list shows two rings. One ring shows confidence. In a hybrid search, a second ring shows similarity. The rings are large. They repeat the same traffic-light logic. They also make the reader compare two numbers, and the numbers do not help the reader choose a document.

This package does three things:

- The server computes one rating from the completed steps, the category score and, in a hybrid search, the similarity.
- The card shows the rating as one small Chakra `Status` dot. The color comes from a band.
- A small Chakra `Popover` shows the detail. It lists the completed steps as check marks. In a hybrid search, it also shows the match in words. It shows no number.

Out of scope (D14): the category-tag confidence chips (`CategoryChip`, `DocumentTags`), the document detail page, list sort and order, the admin flow, `apps/mobile`, and any SQL ordering change.

## Invariants

| ID | Invariant | Enforced by |
| --- | --- | --- |
| I1 | The list order does not change. `score` still orders the list. | A2 slice 1, negative path. The ranking tests `test_candidates_ranking_api.py`, `test_candidates_default_order.py` and `test_search_scoring.py` stay unedited and green. |
| I2 | The API card keeps `confidence`, `score` and `similarity` with their meaning. No field is removed. `similarity` stays optional. | A2 slice 3, negative path (contract). |
| I3 | A missing similarity is not a zero similarity. | A1 slice 2, negative path. |
| I4 | The rating formula lives in one pure function, `rating_of`. The web reads `rating`. It does not compute it. | A1 (formula) and A2 slice 2 (the card calls `rating_of`). |
| I5 | The UI shows no number for the rating or the similarity. | W2 slice 2, negative path. |
| I6 | The trigger is a `<button>`. Hover and click on it do not open the document. | W2 slice 2 (the element), W3 slice 2, negative path. |
| I7 | The seven locale files share keys and placeholders. | `parity.test.ts`, run in W1 slice 3 and W3 slice 3. |
| I8 | The web accepts an API payload without `rating` or `flags`. | W3 slice 1, negative path. |
| I9 | The full gate runs under one shared lock. | 01-rollout.md, section Local gates (C2 and C3 in gaps-and-decisions.md). |
| I10 | No lock file change is committed. The lock files keep the public registry URLs. | CLAUDE.md. The chief of staff runs `git status` before each commit. |

## Decided

- The server computes one number, `rating`, from 0 to 1 (D1). The web maps it to a color band. The reason is that one formula lives in one place.
- The rating takes three inputs: the completed-step share, the category score (`confidence`), and, in a hybrid search, the similarity (D2). The user chose this blend.
- The formula is below. The result is clamped to 0 to 1 and rounded to four decimals, as `displayed_score` is.

```text
completed = (number of true flags among the four) / 4
evidence  = (1 - c) * completed + c * confidence
rating    = evidence                                  when similarity is None
rating    = (1 - s) * evidence + s * similarity       when similarity is a number
```

- `c` is the setting `rating_confidence_weight`. `s` is the setting `rating_similarity_weight`. Both sit next to `search_confidence_weight` (D3, accepted default: 0.5 and 0.3).
- `similarity is None` means the rating is the evidence alone. It is never zero. A real similarity of `0.0` does pull the rating down (I3).
- The rating is for display only. List order, `score`, `confidence` and the sort keys do not change (D4). The user chose this.
- Four color bands are cut at 0.25, 0.5 and 0.75 (D5, accepted default). The colors are the Chakra palettes red, orange, yellow and green.
- The badge shows no number. Its accessible name is a band word, so color is not the only signal (D6).
- The popover opens on hover and on keyboard focus. It toggles on click for touch. It is a controlled Chakra `Popover`, not `HoverCard` (D7).
- Chakra `Status` has the sizes `sm`, `md` and `lg` only. W2 adds an `xs` size to the theme (D8). `Popover` already has an `xs` size.
- The trigger is a `<button>`. The `AppCard` rule lifts buttons above the stretched overlay link. A `<span>` stays under the overlay, so it would not receive hover (D9).
- The API keeps `confidence`, `score` and `similarity` (D10). The web `DocumentSummary` drops `confidence` when no consumer is left.
- The web accepts an older API payload (D11). The API and the web deploy separately.
- Module placement: the formula lives in `apps/api/app/features/candidates/domain/rating.py`. The web helpers live in `apps/web/src/features/documents/utils/`. The badge lives in `apps/web/src/features/documents/components/RatingBadgeView/`.

## Open

None. On 2026-12-07 the user accepted the defaults for O1 to O3. The decisions are in [gaps-and-decisions.md](gaps-and-decisions.md).
