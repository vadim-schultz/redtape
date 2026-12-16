# Document view follow-up - gaps and decisions

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| FD-1 | No neuron cap on any live step. Each run records its neurons in the ledger. | D-16 (owner, 2026-12-14). The cap wording in P1 is superseded. The owner has also said the 300,000 daily figure need not be respected. | F5, F6, F7, F8, F9 |
| FD-2 | The translation neuron gap (about 51,000 neurons, unreconciled) is not pursued. The cost report states the readable totals and leaves the gap unreconciled. | Owner, 2026-12-16: "never mind the neuron gap". | F9 |
| FD-3 | No recompute job. A document's rating is computed when the document is read. | `rating_of` runs in the card builder, and no rating column exists in `apps/api/app/models`. The recompute step is a read-only measurement. | F4, F9 |
| FD-4 | Each enqueue script runs as a dry run by default and writes only with `--apply`. | The K2 pattern (owner-approved, 2026-12-16). | F1, F2, F3 |
| FD-5 | The rung-2 set is the set of documents for which `compose_summary` returns `NEEDS_SYNTHESIS`. | `enqueue_summary` queues every document with excerpts. The rung filter must sit in the script. | F1, F6 |
| FD-6 | The enqueue paths are scripts, not API routes. | An API route needs a deploy, and the deploy needs the release pull request. K2 and L1 ran as scripts. | F1, F2, F3 |
| FD-7 | Evidence starts with English. | D-16, and the owner's direction for L4b. | F2, F8 |
| FD-8 | K6 (F5) runs after the enqueue paths are integrated, and before the S2 run (F6). | The K6 pages can add documents, and the rung-2 set must include them. | F3, F5, F6 |
| FD-9 | Live steps run from the loop branch head, after the code chapters integrate. | K2 and P1 ran this way. No release is needed for scripts that run from a worktree. | F4 to F9 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| FO-1 | Which population does K6 re-extract? (a) 51 pages with a stored mention and no document, the owner's decision of 2026-12-10; or (b) 614 captured pages with no document, the snapshot-based count of 2026-12-16 (584 with no mention, 30 with a mention but no document link). | Project owner | F5 (apply) | (a) 51, the recorded decision. |
| FO-2 | Which model does the summary drain use, as `RESOLVE_LLM_MODEL`? Candidate: `@cf/meta/llama-3.3-70b-instruct-fp8-fast`, the K5 baseline. The candidate reasoning models were not selectable in K5. The model must have a neuron price in `known_models()`. | Project owner | F6 | The candidate, once its price check passes. |
| FO-3 | Which model does the K6 extraction use, as `LLM_MODEL`? That value keys the `llm_extract` tasks. The code default is qwen, which the owner accepted on 2026-12-14. Memory records Qwen as deprecated. | Project owner | F5 | The K5 baseline model, `@cf/meta/llama-3.3-70b-instruct-fp8-fast`. The owner is told before F5 runs. |
| FO-4 | Which locales get evidence after English? | Project owner | none in this package | English only. Other locales need a new decision. |
| FO-5 | Should the Render variable `BUDGET_NEURONS_DAILY` change from 300,000 to 500,000? The owner has said it may. This package does not change it, because the agent has no access to Render. | Project owner | none | Unchanged. |
