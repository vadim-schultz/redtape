# Unified rating - chapters

Read the chapter list for each chapter's dependencies. Run the chapters in the batch order in [01-rollout.md](../01-rollout.md), not in list order.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| A1 | Rating formula and weights (API domain) | none | [A1-rating-formula.md](A1-rating-formula.md) |
| W1 | Band, similarity words and strings (web helpers) | none | [W1-band-words-strings.md](W1-band-words-strings.md) |
| A2 | Rating and flags on the card (API) | A1 | [A2-card-rating.md](A2-card-rating.md) |
| W2 | Rating badge (web component and theme) | W1 | [W2-rating-badge.md](W2-rating-badge.md) |
| W3 | Wire the card and remove the rings (web) | A2, W2 | [W3-wire-card-remove-rings.md](W3-wire-card-remove-rings.md) |
| R1 | Release and live check | W3 | [R1-release.md](R1-release.md) |

## Dependency graph

```text
A1 -> A2 -> W3 -> R1
W1 -> W2 -> W3
```
