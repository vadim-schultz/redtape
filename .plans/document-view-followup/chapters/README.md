# Document view follow-up - chapters

Read the list in order of dependency. The graph shows which chapters must finish first. Chapters F1, F2 and F3 are code. The others are live steps that the chief of staff runs.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| F1 | Rung-2 summary enqueue script | none | F1-rung-two-summary-enqueue.md |
| F2 | English evidence enqueue script | none | F2-english-evidence-enqueue.md |
| F3 | Captured-page requeue script for K6 | none | F3-captured-page-requeue.md |
| F4 | Baseline measurement, before the live steps | none | F4-baseline-measurement.md |
| F5 | Captured-page re-extraction run (K6) | F3, F4 | F5-captured-page-extraction-run.md |
| F6 | Rung-2 summary synthesis run (S2) | F1, F5 | F6-summary-synthesis-run.md |
| F7 | Document translation drain (L3) | F6 | F7-document-translation-drain.md |
| F8 | Evidence translation drain, English (L4) | F2 | F8-evidence-translation-drain.md |
| F9 | Before and after report | F4, F5, F6, F7, F8 | F9-before-after-report.md |

## Dependency graph

```text
F1 -> F6
F2 -> F8
F3 -> F5
F4 -> F5
F5 -> F6 -> F7
F4, F5, F6, F7, F8 -> F9
```

F4 runs before F5 so that its counts are the "before" values. F5 runs before F6, because K6 can add documents that need a summary.
