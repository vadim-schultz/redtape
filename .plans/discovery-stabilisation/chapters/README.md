# Discovery stabilisation - chapters

Each chapter is one file in this folder. Read the rollout first, then the chapter.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| C1 | Remove the `extract_page` stage | none | [01-remove-extract-page.md](01-remove-extract-page.md) |
| C2 | Embedding batch size of 20 | none | [02-embed-batch-size.md](02-embed-batch-size.md) |
| C3 | Enable all translation locales | OPEN-1 and OPEN-2 | [03-enable-all-translation-locales.md](03-enable-all-translation-locales.md) |
| C4 | Cookie banner robustness | none | [04-cookie-banner-robustness.md](04-cookie-banner-robustness.md) |
| C5 | Hybrid search | none | [05-hybrid-search.md](05-hybrid-search.md) |
| C6 | Release | C1, C2, C3, C4, C5 | [06-release.md](06-release.md) |

## Dependency graph

```text
C1 ─┐
C2 ─┤
C3 ─┤ (waits for OPEN-1 and OPEN-2)
C4 ─┼─> C6
C5 ─┘
```

C1 to C5 have no dependencies on each other. C6 waits for all five.
