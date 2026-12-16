# Document view follow-up - rollout

Three enqueue scripts (F1, F2, F3) are built test first and integrated locally. Four live steps then run in order, and a report closes the package. The live steps are run by the chief of staff, not by an implementer.

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Touches |
| --- | --- | --- | ---: | --- |
| F1 | Rung-2 summary enqueue script | none | 1 | `apps/api/scripts/enqueue_rung2_summaries.py`, `apps/api/tests/scripts/test_enqueue_rung2_summaries.py` |
| F2 | English evidence enqueue script | none | 1 | `apps/api/scripts/enqueue_evidence_en.py`, `apps/api/tests/scripts/test_enqueue_evidence_en.py` |
| F3 | Captured-page requeue script for K6 | none | 1 | `apps/api/scripts/requeue_captured_pages.py`, `apps/api/tests/scripts/test_requeue_captured_pages.py` |
| F4 | Baseline measurement, before the live steps | none | 1 | none (live) |
| F5 | Captured-page re-extraction run (K6) | F3, F4 | 2 | none (live) |
| F8 | Evidence translation drain, English (L4) | F2 | 2 | none (live) |
| F6 | Rung-2 summary synthesis run (S2) | F1, F5 | 3 | none (live) |
| F7 | Document translation drain (L3) | F6 | 4 | none (live) |
| F9 | Before and after report | F4, F5, F6, F7, F8 | 5 | none (live) |

Each batch holds chapters whose `Touches` paths do not overlap. Batch 1 has three code chapters with three different script files and three test files. F4 touches no path. Batch 2 has two live steps. F5 uses the `llm_extract` queue and F8 uses the translation queue, so they do not share a queue. Owner direction (2026-12-10) allows a second drain to run in parallel.

## Parallel batches

- Batch 1: F1, F2, F3 (code), and F4 (live). The three code chapters touch disjoint files, and F4 touches none.
- Batch 2: F5 and F8 (live). They drain different queues, and both depend only on batch 1.
- Batch 3: F6 (live). It needs F5, so that the K6 documents are in the rung-2 set (FD-8).
- Batch 4: F7 (live). It needs F6 for the document units that the S2 writes.
- Batch 5: F9 (live). It needs every live step to have finished or been recorded as stopped.

## Integration order

1. F1 - Rung-2 summary enqueue script
2. F2 - English evidence enqueue script
3. F3 - Captured-page requeue script for K6
4. F4 - Baseline measurement (live, after the three code chapters are integrated)
5. F5 - Captured-page re-extraction run (K6)
6. F8 - Evidence translation drain, English (L4)
7. F6 - Rung-2 summary synthesis run (S2)
8. F7 - Document translation drain (L3)
9. F9 - Before and after report

The code chapters touch disjoint files, so they integrate in any order. The live steps run in the order above, subject to their dependencies.

## Critical path

F3 -> F5 -> F6 -> F7 -> F9

F1 must be integrated before F6, and F2 before F8. Neither is on the critical path, because each is ready before its live step is reached.

## Per-chapter gate

A code chapter (F1, F2, F3) passes the gate when all of the following are true:

1. The red tests for the happy path and the negative path are committed, and each fails for the right reason. A stub that raises `NotImplementedError` gives a behavioural failure. A missing module or a typo does not count.
2. The chapter's verification command passes on the chapter branch.
3. The local gate passes on the chapter branch, with the loop branch merged in: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`, exit 0. The gate result comes from the log's own `gate_exit=` line.
4. The refactor report in the chapter is filled in, and it covers the containing script.
5. The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`, and the local gate passes on the loop branch.

A live chapter (F4 to F9) passes the gate when all of the following are true:

1. The ledger row holds the chapter's counts and its neurons for each run. A run with no model call records zero.
2. The owner's gate for the step is recorded in the ledger, before the step runs.
3. No probe value appears in the ledger, a commit or a report.
4. Any stop rule that fired is recorded with its partial count. The step does not resume on its own.

Chapters do not push, and they get no remote CI. The loop branch is pushed when the owner asks.

## Final gate

The loop branch head passes the local gate, with F1, F2 and F3 integrated. The ledger holds a row for each of F1 to F9, with its status, and F9 is complete or explicitly blocked by a recorded owner decision. No release pull request is opened by this package. The owner asks for that separately, when the scripts are to reach `main`.
