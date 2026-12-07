# Document resolution - chapters

Read the dependency column for each chapter. Run the chapters in batch order from [01-rollout.md](../01-rollout.md), not in list order.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| D0 | Baseline, gold set and measurements | none | [D0-baseline-gold-set.md](D0-baseline-gold-set.md) |
| D1 | Schema and models | none | [D1-schema-models.md](D1-schema-models.md) |
| D2 | Pure domain: names, evidence, scoring, calibration, confidence | none | [D2-pure-domain.md](D2-pure-domain.md) |
| D3 | Resolution repositories | D1, D2 | [D3-repositories.md](D3-repositories.md) |
| D8 | Document list cards and confidence discount | D1, D2 | [D8-document-cards.md](D8-document-cards.md) |
| D4 | Resolver service: plan and apply | D1, D2, D3 | [D4-resolver-service.md](D4-resolver-service.md) |
| D9 | Document detail, members and redirects | D8 | [D9-document-detail.md](D9-document-detail.md) |
| D5 | Task queue and machine API | D4 | [D5-queue-machine-api.md](D5-queue-machine-api.md) |
| D10 | Document search | D9 | [D10-document-search.md](D10-document-search.md) |
| D6 | Worker, LLM adapter and workflow | D5 | [D6-worker-workflow.md](D6-worker-workflow.md) |
| D11 | Web: flagged resolved read path | D10 | [D11-web-flagged-path.md](D11-web-flagged-path.md) |
| D7 | Adjudicator probe | D0, D6 | [D7-adjudicator-probe.md](D7-adjudicator-probe.md) |
| D12 | Document groups | D6, D9 | [D12-document-groups.md](D12-document-groups.md) |
| D13 | Shadow backfill and metrics | D7, D12 | [D13-shadow-backfill.md](D13-shadow-backfill.md) |
| D15 | Docs | D11, D12 | [D15-docs.md](D15-docs.md) |
| D14 | Cutover gate | D11, D13 | [D14-cutover-gate.md](D14-cutover-gate.md) |
| R1 | Release | D14, D15 | [R1-release.md](R1-release.md) |

## Dependency graph

```text
D0 -> D7
D1 -> D3 -> D4 -> D5 -> D6 -> D7 -> D13 -> D14 -> R1
D2 -> D3
D1 -> D8 -> D9 -> D10 -> D11 -> D14
D2 -> D8
D6 -> D12 -> D13
D9 -> D12
D11 -> D15 -> R1
D12 -> D15
```

D4 also needs D0 to be integrated first (C-9). That precondition is not an edge in this graph.
