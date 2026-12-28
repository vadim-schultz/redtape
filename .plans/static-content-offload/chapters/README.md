# Static content offload - chapters

Each row names one chapter. The `Depends on` column lists the chapters that must integrate first. Chapter files carry the same metadata in their frontmatter, and the chief of staff reads the frontmatter.

## Chapter list

| ID | Chapter | Depends on | Chapter file |
| --- | --- | --- | --- |
| S0 | Measure: per-table sizes and Supabase plan (live probe) | none | `S0-measure.md` |
| S1 | Static content store and pointer type | none | `S1-static-content-store.md` |
| S2 | Catalogue payload and description to R2 | S1 | `S2-catalogue-payload.md` |
| S3 | Metadata claim payload to R2 | S1 | `S3-claim-payload.md` |
| S4a | Object store wiring for the resolution pass (prerequisite of S4) | S1 | `S4a-resolution-object-store-wiring.md` |
| S4 | Resolution evidence and verdict to R2 | S1, S4a | `S4-resolution-evidence.md` |
| S5a | Object store wiring for search text (prerequisite of S5) | S1 | `S5a-search-object-store-wiring.md` |
| S5 | Search text to R2 | S1, S5a | `S5-search-text.md` |
| S6 | Excerpt bundle per candidate (after D-3) | S1 | `S6-excerpt-bundle.md` |
| S6b | Excerpt readers, split from S6 | S6 | `S6b-excerpt-readers.md` |
| S6c | Fail closed on an R2 outage | S5, S6b | `S6c-fail-closed-r2.md` |
| S6d | Deferred deletes and subscribers | S6c | `S6d-deferred-deletes-and-subscribers.md` |
| S7 | Document description and notes to R2 (after D-4) | S1 | `S7-document-text.md` |
| S8 | Interface strings and labels (deferred, D-6) | none | none, deferred |
| S9 | Backfill and verify scripts, one per moved column | S2, S3, S4, S5, S6, S7 | `S9-backfill-scripts.md` |
| S9b | Backfill row limit and exit codes | S9 | `S9b-backfill-limit-and-exit.md` |
| S10 | Writer guard | S2, S3, S4, S5, S6, S7 | `S10-writer-guard.md` |
| S11 | Orphan sweep, read cache, retention, bucket backup | S1 | `S11-sweep-cache-retention.md` |
| S11b | Sweep prefixes for the six static kinds | S11 | `S11b-sweep-prefixes.md` |
| S13 | Documentation: checklist, limits, runbook | S0, S9, S10, S11 | `S13-docs.md` |
| R1 | Release, expand step | S1, S2, S3, S4, S5, S6, S7, S9, S10, S11, S11b, S13 | `R1-release.md` |
| S12 | Cutover: production backfill and count check (live) | R1, S9 | `S12-cutover.md` |
| S14 | Contract code: drop columns and fallback readers | S12 | `S14-contract-code.md` |
| R2 | Release, contract step | S14 | `R2-contract-release.md` |
| S15 | Reclaim disk and re-measure (live) | R2, S0 | `S15-reclaim-disk.md` |

## Dependency graph

```text
S1 -> S2, S3, S4a, S5, S6, S7, S11
S4a -> S4
S5a -> S5
S11 -> S11b
S6 -> S6b -> S6c -> S6d
S9 -> S9b
S2, S3, S4, S5, S6, S7 -> S9
S2, S3, S4, S5, S6, S7 -> S10
S0, S9, S10, S11 -> S13
S1, S2, S3, S4, S5, S6, S7, S9, S10, S11, S13 -> R1
R1, S9 -> S12
S12 -> S14 -> R2 -> S15
S0, R2 -> S15
```
