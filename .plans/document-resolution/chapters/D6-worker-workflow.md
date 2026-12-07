---
name: Chapter D6 - worker, LLM adapter and workflow
overview: "Adds the resolution worker that claims a packet, prompts a closed-set model at temperature 0, and posts a verdict, with a neuron budget and an abstain default when no model is set."
id: D6
depends_on: [D5]
touches:
  - apps/discovery-ingest/discovery_ingest/resolution/
  - apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py
  - apps/discovery-ingest/discovery_ingest/worker/embed_batch.py
  - apps/discovery-ingest/discovery_ingest/cli/resolve/
  - apps/discovery-ingest/tests/
  - .github/workflows/discovery-resolve.yml
execution: chapter-implementer
isProject: false
---

# D6 - worker, LLM adapter and workflow

**Depends on:** D5 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D6, a worker claims a `resolution_task` packet, asks the configured model for a verdict, and posts the verdict. With `RESOLVE_LLM_MODEL` unset, the worker posts an abstain for each packet, so the ambiguous candidates stay singletons.

## Read first

- 00-architecture.md: Decided, Pipeline (the ambiguous band and the closed set). Read invariants I5 and I8, and decisions D-8 and D-10.
- 01-rollout.md: Loop settings and the per-chapter gate.
- `apps/discovery-ingest/discovery_ingest/worker/embed_batch.py` and `.github/workflows/discovery-embed.yml`. The new worker and workflow mirror them.

## Coordination scope

**Add:**

- `apps/discovery-ingest/discovery_ingest/resolution/` (the adapter, the prompt builder and the verdict parser)
- `apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py`
- `apps/discovery-ingest/discovery_ingest/cli/resolve/`
- `.github/workflows/discovery-resolve.yml`
- Tests under `apps/discovery-ingest/tests/`

**Refactor only:**

- `apps/discovery-ingest/discovery_ingest/worker/embed_batch.py`: the budget reservation moves into a helper that both workers share (C-8).

**Do not edit:**

- The `llm_extract` schema, its prompt and `DISCOVERY_LLM_MODEL` (I5).
- `apps/web/` and `apps/api/`.

## Work items

1. **Loop 1: batch.**
   - Red, happy: `test_batch_claims_packet_prompts_and_posts_accept_verdict`.
   - Red, negative: `test_invalid_json_posts_abstain_and_changes_nothing`.
   - Green: `resolve_batch.py` follows the `embed_batch.py` pattern. It claims a packet, builds the prompt, parses the reply and posts the verdict.
   - Refactor: share the budget reservation with the embed worker through one helper. Use one prompt builder for each task kind, selected by a registry.
2. **Loop 2: prompt and reply.**
   - Red, happy: `test_prompt_is_closed_set_and_versioned`. The prompt lists only the packet's document ids, and it carries a version string.
   - Red, negative: `test_unknown_document_id_in_reply_posts_abstain`.
   - Green: the prompt builder sets temperature 0 and asks for JSON output. The prompt carries a version constant.
   - Refactor: keep the reply parser separate from the transport.
3. **Loop 3: budget.**
   - Red, happy: `test_budget_remaining_allows_the_next_claim`. (Partner added at conversion, C-10.)
   - Red, negative: `test_exhausted_neuron_budget_stops_before_the_next_claim`.
   - Green: check the budget before each claim. Record the neurons that each run spends.
   - Refactor: keep the budget check in one function, shared with the embed worker.
4. **Loop 4: workflow and schedule.** (Added at conversion, C-10.)
   - Red, happy: `test_schedule_runs_when_enabled`. The workflow runs on schedule when `DISCOVERY_RESOLVE_SCHEDULE` is `enabled`.
   - Red, negative: `test_schedule_is_skipped_when_variable_unset`.
   - Red, negative: `test_unset_model_posts_abstain_for_every_packet`. With `RESOLVE_LLM_MODEL` unset, the worker abstains.
   - Green: `discovery-resolve.yml` mirrors `discovery-embed.yml`. The model comes from `RESOLVE_LLM_MODEL`.
   - Refactor: keep the model check in one function.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Batch | `test_batch_claims_packet_prompts_and_posts_accept_verdict` | `test_invalid_json_posts_abstain_and_changes_nothing` |
| Prompt | `test_prompt_is_closed_set_and_versioned` | `test_unknown_document_id_in_reply_posts_abstain` |
| Budget | `test_budget_remaining_allows_the_next_claim` | `test_exhausted_neuron_budget_stops_before_the_next_claim` |
| Schedule and model | `test_schedule_runs_when_enabled` | `test_schedule_is_skipped_when_variable_unset`, `test_unset_model_posts_abstain_for_every_packet` |

## Review gate

- `llm_extract` and `DISCOVERY_LLM_MODEL` are unchanged (I5).
- The worker stops before a claim when the budget is spent (I8).
- The workflow schedule is off unless `DISCOVERY_RESOLVE_SCHEDULE` is `enabled`.
- `./ci.sh` exits 0.

## Out of scope

- The model choice and the thresholds. D7 owns them.
- Groups. D12 owns them.

## Verification

```bash
# Run from the repository root.
(cd apps/discovery-ingest && uv run pytest tests -q)
./ci.sh
```

Expected: the discovery-ingest tests pass. `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d6`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
