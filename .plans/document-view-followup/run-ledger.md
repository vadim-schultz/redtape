# Document view follow-up - run ledger

The package is drafted. No chapter has run. F1 to F3 are code and are pending. F4 to F9 are live steps and are pending, with their owner gates open (FO-1 to FO-3).

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| F1 - Rung-2 summary enqueue script | pending | - | - | not run (policy) | none (integrated locally) |
| F2 - English evidence enqueue script | pending | - | - | not run (policy) | none (integrated locally) |
| F3 - Captured-page requeue script for K6 | pending | - | - | not run (policy) | none (integrated locally) |
| F4 - Baseline measurement | pending | - | - | not run (policy) | none (integrated locally) |
| F5 - Captured-page re-extraction run (K6) | pending, blocked on FO-1 and FO-3 | - | - | not run (policy) | none (integrated locally) |
| F6 - Rung-2 summary synthesis run (S2) | pending, blocked on FO-2 | - | - | not run (policy) | none (integrated locally) |
| F7 - Document translation drain (L3) | pending | - | - | not run (policy) | none (integrated locally) |
| F8 - Evidence translation drain, English (L4) | pending | - | - | not run (policy) | none (integrated locally) |
| F9 - Before and after report | pending | - | - | not run (policy) | none (integrated locally) |
| Final gate | pending | - | `./ci.sh` @ loop head | not run (policy) | none |

## Log

- 2026-12-16. Package drafted from the document-view P1 handover. The state it starts from is recorded in `.plans/document-view/run-ledger.md`, entries of 2026-12-16. Steps not yet run: the S2 synthesis (P1 step 3), the L3 and L4 drains (step 4), the K6 re-extraction (step 5), the recompute and the report (steps 6 and 7).
- 2026-12-16. Two outstanding steps have no production code path. No production code creates summary tasks (`enqueue_summary` has no caller outside the tests). `enqueue_evidence` has no caller and no script. F1 and F2 add those paths as scripts (FD-6).
- 2026-12-16. Recompute is not a job. A rating is computed when a document is read, and no rating column exists (FD-3). F4 and F9 measure the rating instead.
- 2026-12-16. The owner has said to drop the translation neuron gap (FD-2). The report does not reconcile it.
- 2026-12-16. The chapters are drafted inline by the chief of staff. The owner did not ask for sub-agents, so the skill's Phase A and B sub-agents were not used.
- 2026-12-16. The owner's decisions that block live steps are open: FO-1 (K6 population: 51 or 614), FO-2 (the summary model) and FO-3 (the K6 extraction model). Each has a default that applies if it is not answered.
