# Regional coverage - chapters

Each chapter file is one unit of work. The [rollout](../01-rollout.md) gives the order.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| N1 | Ingest limits | none | N1-ingest-limits.md |
| N5 | Translation claim fix | none | N5-translation-claim.md |
| D0 | Journey README | none | D0-journey-readme.md |
| L1 | Providers and baseline | none | L1-providers-baseline.md |
| N2 | API limits | N1, N5 | N2-api-limits.md |
| N3 | Dashboard limits | N2 | N3-dashboard-limits.md |
| C2 | All states | N2 | C2-all-states.md |
| N4 | Retire Azure Translator | N3, C2 | N4-retire-azure-translator.md |
| R1 | Release 1 | N1, N2, N3, N4, N5, C2, D0, L1 | R1-release.md |
| N6 | Drop budget ledger table | R1 | N6-drop-budget-ledger.md |
| D1 | Registry and entries | R1 | D1-registry-entries.md |
| D2 | Linking worker | D1 | D2-linking-worker.md |
| D3a | Page API | D2 | D3a-page-api.md |
| D3b | Web pages | D3a | D3b-web-pages.md |
| D4a | Item translation | D3b | D4a-item-translation.md |
| D4b | Item search | D4a | D4b-item-search.md |
| R2 | Release 2 | D1, D2, D3a, D3b, D4a, D4b | R2-release.md |
| L2 | Load all states | R2 | L2-load-states.md |
| L3 | Link and publish | L2 | L3-link-publish.md |
| E1 | Municipal measurement (provisional) | L2 | E1-municipal-measure.md |
| E3 | Source survey (provisional) | R2 | E3-source-survey.md |
| E2 | Linked content (provisional) | L2 | E2-linked-content.md |
| X1 | Retire old layers (provisional) | L3, E2 | X1-retire-old-layers.md |
| R3 | Release 3 | E2, E3, X1 | R3-release.md |
| L4 | Extend (provisional) | R3, E1 | L4-extend.md |

## Dependency graph

```text
N5 -> N2
N1 -> N2 -> N3 -------> N4 ----------> R1
             \-> C2 --/
D0 ----------------------------------> R1
L1 ----------------------------------> R1
R1 -> N6 (its own release, N-33)
R1 -> D1 -> D2 -> D3a -> D3b -> D4a -> D4b -> R2 -> L2 -> L3 -> X1 -> R3 -> L4
R2 -> E3 ------------------------------------------> R3
L2 -> E2 -------------------------------------> X1
L2 -> E1 --------------------------------------------------> L4
```
