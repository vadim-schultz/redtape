# Document view follow-up - architecture

This package finishes the live steps that the document-view post-release run (P1) did not complete. It adds the three enqueue paths those steps need.

## Purpose

The document-view release merged to `main` as PR #482 on 2026-12-15. P1 then ran the backfill, the translation enqueue and drain, the K2 category apply, and the 100-summary faithfulness review. Five steps are still open:

- the synthesis of rung-2 summaries (S2), step 3;
- the L3 document drain and the L4 evidence drain, step 4;
- the K6 re-extraction of captured pages with no document, step 5;
- the recompute and the before and after report, steps 6 and 7.

Two of these have no production code path today:

- No production code creates summary tasks. `enqueue_summary` (`apps/api/app/features/resolution/services/queue.py:221`) has no caller outside the tests. It also queues every document that has excerpts, not only the rung-2 documents, because `build_summary_packet` returns a packet for any non-empty excerpt set.
- `enqueue_evidence` (`apps/api/app/features/translation/services/enqueue.py:44`) has no caller and no script.

This package adds three enqueue scripts, runs the live steps in order, and records the result.

Out of scope:

- changes to the document-view architecture, or to the card's behaviour;
- API route changes, which need a deploy and a release pull request;
- the translation neuron gap, which the owner has said not to pursue;
- a release of this package's code to `main`, which the owner will request separately.

## Invariants

| ID | Invariant | Enforced by |
| --- | --- | --- |
| I-1 | Each enqueue script runs as a dry run by default. It writes only with `--apply`. | Happy and negative tests in F1, F2 and F3 |
| I-2 | A document at rung 0 or rung 1 gets no summary task. | Negative test in F1 |
| I-3 | This package enqueues only English evidence. | Negative test in F2 |
| I-4 | Probe values are sourced inside one command only. No value is printed or written to the ledger. | Chief-of-staff live-step rule (P1) |
| I-5 | Each live run records its counts and its neurons in the ledger. No neuron cap is enforced. | Review gate of each live chapter, FD-1 |
| I-6 | No API route and no migration change in this package. | Touches lists in each chapter |
| I-7 | Any live step that stops does not resume on its own. The owner decides when to continue. | Stop rules in F5, F6, F7 and F8 |

## Decided

Each decision is recorded with its reason in `gaps-and-decisions.md`, under FD-1 to FD-9. In summary:

- No neuron cap. Each run records its neurons (D-16, owner 2026-12-14).
- Ratings are computed when a document is read (`rating_of` in the card builder). No rating is stored. The recompute step is a read-only measurement.
- The enqueue scripts follow the K2 pattern: dry run by default, `--apply` to write.
- The rung-2 filter uses the same composer as the card (`compose_summary`). The rung the card shows is the rung that gets a summary task.
- The enqueue paths are scripts that run from the loop branch worktree with the probe environment sourced inside one command, as K2 and L1 did. They are not API routes.
- Evidence starts with English (D-16).

## Open

The owner decisions that block live steps are in `gaps-and-decisions.md` under FO-1 to FO-5. Each has a default that applies when it is not answered.
