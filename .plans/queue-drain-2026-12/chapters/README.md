# Queue drain to full coverage - chapters

Each chapter is one markdown file in this folder. The chief of staff reads the chapter list in order, starting from batch 0. The execution column says who runs the chapter: `chapter-implementer` for code, and `chief-of-staff` for drains, probes, variables and the release.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| C0 | Preflight and baseline | none | `C0-preflight-baseline.md` |
| C1 | Kind filter for the transient requeue | none | `C1-requeue-kind-filter.md` |
| C2 | Separate model variable for translation | none | `C2-translation-model-variable.md` |
| C3 | Translation quality gate per locale | C0 | `C3-translation-tail-gate.md` |
| C4 | Categorisation drain under the llama model | C0 | `C4-categorisation-drain.md` |
| R1 | Early release of C1 and C2 | C1, C2 | `R1-early-release.md` |
| C5 | Translation drain through the llm tail | C3, R1 | `C5-translation-drain.md` |
| C6 | Screenshot drain for new mentions | C4, R1 | `C6-screenshot-drain.md` |
| C7 | Embedding drain | C5 | `C7-embedding-drain.md` |
| C8 | Coverage verification and final ledger | C4, C5, C6, C7 | `C8-coverage-verification.md` |

## Dependency graph

```text
C0 -> C3 -> C5 -> C7 -> C8
C0 -> C4 -> C6 -> C8
C4 -> C8
C1 -> R1 -> C5
C1 -> R1 -> C6
C2 -> R1
```
