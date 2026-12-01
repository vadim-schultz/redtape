# Discovery stabilisation - rollout

The five chapters run in parallel where their paths do not overlap. The release chapter runs last, after every chapter is integrated.

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Execution owner | Gate | Status | Touches |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| C1 | [Remove the extract page stage](chapters/01-remove-extract-page.md) | none | 1 | chapter-implementer | red tests fail for the stated reason; local gate passes | merged (PR #454) | `apps/api/app/features/discovery/flow/`, `apps/discovery-ingest/discovery_ingest/worker/`, `apps/web/src/features/discovery-admin/components/FlowView/`, `docs/operations/discovery-layer.md` |
| C2 | [Embedding batch size of 20](chapters/02-embed-batch-size.md) | none | 1 | chapter-implementer | red tests fail; live embed run reports `failed: 0` | merged (PR #453) | `apps/discovery-ingest/discovery_ingest/extract/embedding/`, `apps/discovery-ingest/discovery_ingest/operations/embed_drain.py`, `.github/workflows/discovery-embed.yml` |
| C3 | [Enable all translation locales](chapters/03-enable-all-translation-locales.md) | none | 1 | chief-of-staff | OPEN-1 and OPEN-2 answered; translation summary lists six locales | merged into the loop branch (merge b48d5641); six locales configured, pages and cards on Workers AI | `docs/operations/translation-engines.md` |
| C4 | [Cookie banner robustness](chapters/04-cookie-banner-robustness.md) | none | 1 | chapter-implementer | red tests fail; live canary counts visible leftover banners against the baseline (no hard target) | merged into the loop branch (merge 98b7d3a4) | `apps/discovery-ingest/discovery_ingest/browser/`, `apps/discovery-ingest/tests/fixtures/consent/`, `apps/discovery-ingest/discovery_ingest/operations/probes.py` |
| C5 | [Hybrid search](chapters/05-hybrid-search.md) | none | 1 | chief-of-staff | existing hybrid tests pass with `REQUIRE_DB=1`; OPEN-4 answered | merged into the loop branch (merge 16eedb9f); `search_mode` is `hybrid` in production | `apps/api/tests/`, `docs/operations/search-hybrid.md` |
| C6 | [Release](chapters/06-release.md) | C1, C2, C3, C4, C5 | 2 | chief-of-staff | final gate holds; local gate passes on the loop branch head | pending | none |

Each batch holds chapters whose `touches` paths do not overlap. The disjointness check for batch 1 is:

- C1 edits the flow package, the worker package and the admin FlowView, and it updates one operator document.
- C2 edits the embedding client, the embed drain and one workflow file.
- C3 edits one operator document.
- C4 edits the browser package and adds a fixtures folder.
- C5 adds one test file and one operator document.

No two chapters edit the same file.

## Parallel batches

- Batch 1: C1, C2, C3, C4, C5. Their paths do not overlap, as the matrix shows. C3 waits for its gate (OPEN-1 and OPEN-2) before the chief of staff runs its live step.
- Batch 2: C6, the release chapter. It runs once every chapter is integrated.

## Integration order

1. C2 - Embedding batch size of 20
2. C1 - Remove the `extract_page` stage
3. C4 - Cookie banner robustness
4. C5 - Hybrid search
5. C3 - Enable all translation locales
6. C6 - Release

The order is a choice, not a dependency. No two of C1 to C5 depend on each other.

## Critical path

C4 -> C6

C4 has the most work: the fixtures, the detector and a live canary run. C6 runs last.

## Per-chapter gate

A chapter passes the gate when all of the following are true:

1. Red tests are committed and fail for the right reason. Chapters C1, C2 and C4 apply this item. Chapters C3 and C5 apply the document checks instead.
2. The verification commands in the chapter pass on the chapter branch.
3. The local gate passes on the chapter branch, with the loop branch merged in.
4. The refactor report is filled in.
5. The chief of staff merges the chapter branch into the loop branch with `--no-ff`, and the local gate passes on the loop branch.

Chapters do not push and get no remote CI. The release chapter, C6, runs remote CI once, on the pull request into `main`.

## Final gate

Before the release pull request opens, all of the following hold on the loop branch:

- Every chapter in `run-ledger.md` shows `done`.
- Hybrid search is serving `search_mode: hybrid` in production, if OPEN-4 is answered yes.
- The embedding summary still reports zero failed and zero stale tasks after the batch change.
- The translation summary lists the locales that OPEN-1 approved.

The release chapter, C6, runs this gate once. The chief of staff executes it, and no implementer does. It runs the local gate on the loop branch head, opens one pull request from the loop branch into `main`, watches the remote checks and tags the release only after they pass.
