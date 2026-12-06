# Features layering - chapters

Each chapter is one file. Read the frontmatter for `depends_on` and `touches`. The execution order is in [01-rollout.md](../01-rollout.md). This list does not set the order.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| C0 | Preflight and baseline | none | [C0-preflight-baseline.md](C0-preflight-baseline.md) |
| C1 | Layout guards and inventory | C0 | [C1-layout-guards-inventory.md](C1-layout-guards-inventory.md) |
| F01 | locales | C1 | [F01-locales.md](F01-locales.md) |
| F02 | locations | C1 | [F02-locations.md](F02-locations.md) |
| F03 | fair_selection and metrics | C1 | [F03-fair-selection-metrics.md](F03-fair-selection-metrics.md) |
| F04 | auth | C1 | [F04-auth.md](F04-auth.md) |
| F05 | events | C1 | [F05-events.md](F05-events.md) |
| F06 | documents and taxonomy | F04, F05 | [F06-documents-taxonomy.md](F06-documents-taxonomy.md) |
| F07 | suggestions and voting | F04, F05, F06 | [F07-suggestions-voting.md](F07-suggestions-voting.md) |
| F08 | candidates | F04, F06 | [F08-candidates.md](F08-candidates.md) |
| F09 | search | F04, F08 | [F09-search.md](F09-search.md) |
| F10 | translation | F09 | [F10-translation.md](F10-translation.md) |
| F11 | discovery repositories | F10 | [F11-discovery-repositories.md](F11-discovery-repositories.md) |
| F12 | discovery controllers | F11 | [F12-discovery-controllers.md](F12-discovery-controllers.md) |
| F13 | discovery services | F12 | [F13-discovery-services.md](F13-discovery-services.md) |
| F14 | discovery domain, adapters, flow and leftovers | F13 | [F14-discovery-domain-adapters.md](F14-discovery-domain-adapters.md) |
| F05b | event log draft DTO | F14 | [F05b-event-log-draft.md](F05b-event-log-draft.md) |
| F10b | translation page-state through a constructor (option A) | F10 | [F10b-translation-page-state-di.md](F10b-translation-page-state-di.md) |
| F10c | translation enqueue reads through Litestar DI | F10b, F14 | [F10c-translation-di.md](F10c-translation-di.md) |
| Z1 | Close | F01 to F14, F05b, F10c | [Z1-close.md](Z1-close.md) |
| R1 | Release | Z1 | [R1-release.md](R1-release.md) |

## Dependency graph

```text
C0 -> C1
C1 -> F01, F02, F03, F04, F05
F04, F05 -> F06
F04, F05, F06 -> F07
F04, F06 -> F08
F04, F08 -> F09
F09 -> F10
F10 -> F11 -> F12 -> F13 -> F14
F01 to F14 -> Z1 -> R1
```
