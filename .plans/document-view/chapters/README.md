# Document view - chapters

Each chapter is one executable plan. Read the scheduling matrix in [01-rollout.md](../01-rollout.md) before you start a chapter, and check that its dependencies are integrated into the loop branch.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| V1 | Document detail: parity fields | none | V1-document-detail-parity.md |
| V4 | Shared card kit (moves first) | none | V4-shared-card-kit.md |
| L1 | Card translation text in the database | none | L1-card-translation-columns.md |
| K0 | Category coverage measurement | none | K0-category-measurement.md |
| K3 | Category gold set tooling | none | K3-category-gold-tooling.md |
| V2 | Document detail: members, sources, captures | V1 | V2-document-members-sources.md |
| S1 | Summary composer and quality check | V1 | S1-summary-composer.md |
| L5a | Machine notes out, disclaimer in | V4 | L5a-machine-notes-disclaimer.md |
| K1 | Page-level categories | K0, L1 | K1-page-level-categories.md |
| K2 | PVOG crosswalk backfill script | K0 | K2-pvog-crosswalk-backfill.md |
| K3L | Category gold labels and review | K3 | K3L-category-gold-labels.md |
| V3 | Related documents endpoint | V2 | V3-related-documents.md |
| L2 | Inline localized text in the API | L1, V2 | L2-inline-localized-text.md |
| S2 | LLM summary synthesis | S1, K1 | S2-llm-summary-synthesis.md |
| V5 | Document page rebuild | V1, V2, V4 | V5-document-page.md |
| V6 | Related documents and aliases UI | V3, V5 | V6-related-aliases-ui.md |
| L3 | Document-level translation | L1, S2 | L3-document-translation.md |
| L5b | Translation button out, inline text in | L2, V4, L5a | L5b-translation-button-inline.md |
| K4 | Calibrated per-code confidence | K1, K3L | K4-calibrated-confidence.md |
| L4 | Evidence text translation | L2, L3 | L4-evidence-translation.md |
| L6 | Locale-switch completeness | V5, L5b | L6-locale-switch.md |
| K5 | Prompt or model change (conditional) | K4 | K5-prompt-or-model.md |
| D1 | Operations docs | V5, V6, S2, L4, L5b, L6, K2, K4 | D1-operations-docs.md |
| R1 | Release | D1, K5 | R1-release.md |
| S1c | Rung 1 provenance | S1b | S1c-rung-1-provenance.md |
| S1e | Sentence fragment rule for summaries | S1b | S1e-sentence-fragment-rule.md |
| S1d | Split the size-heavy document modules | S1c, S1e | S1d-document-module-split.md |
| V5b | Document header parity | V5 | V5b-document-header-parity.md |
| O9 | Translation model default is the production translation model (narrow scope) | none | O9-default-llm-model.md |
| P1 | Post-release live steps | R1 | P1-post-release-live.md |

## Dependency graph

```text
V1 -> V2, S1, V5
V2 -> V3, L2, V5
V3 -> V6
V4 -> L5a, L5b, V5
L1 -> K1, L2, L3
K0 -> K1, K2
K1 -> S2, K4
K3 -> K3L
K3L -> K4
S1 -> S2
S2 -> L3, D1
L2 -> L5b, L4
L3 -> L4
L5a -> L5b
V5 -> V6, L6, D1
V6 -> D1
L5b -> L6, D1
L4 -> D1
L6 -> D1
K2 -> D1
K4 -> K5, D1
D1 -> R1
K5 -> R1
R1 -> P1
```
