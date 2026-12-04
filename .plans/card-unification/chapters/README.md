# Card unification - chapters

Read the chapters in dependency order: C1 defines the linked-card contract, C2 uses it for the document card, and R1 releases both.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| C1 | AppCard stretched link | none | [C1-app-card-stretched-link.md](C1-app-card-stretched-link.md) |
| C2 | DocumentCard on the linked AppCard | C1 | [C2-document-card.md](C2-document-card.md) |
| R1 | Release and live check | C1, C2 | [R1-release.md](R1-release.md) |

## Dependency graph

```text
C1 -> C2 -> R1
```
