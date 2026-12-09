---
name: Chapter S2 - LLM summary synthesis
overview: "Adds a resolution task that writes a German summary of at most 280 characters from the excerpts, guards it, and stores it with its origin and input hash."
id: S2
depends_on: ["S1", "K1"]
touches: ["apps/api/app/features/resolution/", "apps/discovery-ingest/discovery_ingest/resolution/", "apps/api/alembic/versions/", "apps/api/tests/features/resolution/test_document_summary_synthesis.py", "apps/discovery-ingest/tests/test_summary_synthesis.py", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# S2 - LLM summary synthesis

**Depends on:** S1, K1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After S2, a document that needs rung 2 gets a German summary. A new task kind on the resolution queue sends the worker a closed packet of excerpts. The worker writes at most 280 characters, constrained to those excerpts. The result is stored in `description_i18n["de"]`, with `summary_origin` and `summary_input_hash`. A guard rejects output that has a number or a proper noun absent from the inputs, output of the wrong length, or output in the wrong language. A rejected output falls back to rung 1.

## Read first

- [00-architecture.md](../00-architecture.md): I5 and the summary ladder (D-4).
- [01-rollout.md](../01-rollout.md): the per-chapter gate and C-3, the alembic order.
- The adjudicator in `apps/discovery-ingest/discovery_ingest/resolution/` already has a closed packet and parse pattern. Reuse it. Do not write a second client (C-8).

## Coordination scope

**Edit:**

- `apps/api/app/features/resolution/` (the task kind and the apply step)
- `apps/discovery-ingest/discovery_ingest/resolution/` (the worker call, the prompt `summary-v1`, the parse and the guard)
- `apps/api/alembic/versions/` (new nullable columns `summary_origin` and `summary_input_hash`; its `down_revision` is the head that K1 left, C-3)

**Add:**

- `apps/api/tests/features/resolution/test_document_summary_synthesis.py` (new)
- `apps/discovery-ingest/tests/test_summary_synthesis.py` (new)
- The inventory row for any new module under `apps/api/app/features/`

**Do not edit:**

- `apps/api/app/features/documents/`. The composer from S1 is read only here.
- `apps/web/`.

## Work items

1. **Loop 1: store with origin and hash.**
   - Red, happy: `test_synthesis_stores_summary_with_origin_and_input_hash` asserts that the stored summary carries `summary_origin` and a hash of its inputs.
   - Red, negative: `test_summary_with_an_invented_number_is_rejected_and_falls_back` asserts that the number guard rejects the output and that rung 1 is used.
   - Green: the packet, the prompt `summary-v1` at temperature 0, the parse, the guard, then the apply step. The migration adds the two nullable columns.
   - Refactor: extract `_violations(output, inputs)` as a pure function. Keep the apply step separate from the guard. Walk the audit over the worker class.
2. **Loop 2: no re-summary when nothing changed.**
   - Red, happy partner (added at conversion): `test_changed_inputs_resummarise` asserts that a new input hash triggers one task. This partner is not in the plan.
   - Red, negative: `test_unchanged_inputs_do_not_resummarise` asserts that the same hash enqueues nothing and writes nothing.
   - Green: compare the stored hash with the packet's hash before the task is enqueued.
   - Refactor: share the closed packet and parse pattern with the adjudicator. No second client.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Store and guard | `test_synthesis_stores_summary_with_origin_and_input_hash` | `test_summary_with_an_invented_number_is_rejected_and_falls_back` |
| Re-summary | `test_changed_inputs_resummarise` (partner, added at conversion) | `test_unchanged_inputs_do_not_resummarise` |

## Review gate

- The red tests failed for the stated reason before the green change.
- The migration has one head after the merge (C-3). The migration test asserts it.
- No secret or key value appears in a test fixture or a log line.

## Out of scope

- Translating the summary: L3.
- The gold gate for summaries: P1, with the sample review (O-7).

## Verification

```bash
cd apps/api && uv run pytest tests/features/resolution/test_document_summary_synthesis.py -q
cd apps/discovery-ingest && uv run pytest tests/test_summary_synthesis.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: both pytest selections pass. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-s2` on branch `feat/document-view-s2` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow commands, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
