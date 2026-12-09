---
name: Chapter K5 - Prompt or model change (conditional)
overview: "Runs only when the gold set shows precision or recall below the gate after K1, K2 and K4. Compares candidate models on the gold set and selects one only when it passes the gate."
id: K5
depends_on: ["K4"]
touches: ["apps/discovery-ingest/discovery_ingest/extract/llm/", "apps/discovery-ingest/tests/test_category_model_choice.py"]
execution: chapter-implementer
isProject: false
---

# K5 - Prompt or model change (conditional)

**Depends on:** K4 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

If K4's measured precision or recall stays below the gate, K5 compares candidate models on the category gold set and selects one only when it meets the gate. Reasoning models need 2,048 output tokens, and their answer is read from `message.content`. The model environment variable is the owner's, so the change to it waits for the owner's approval (O-6). If the gate is met without K5, the chief of staff records K5 as not run.

## Read first

- [00-architecture.md](../00-architecture.md): I5 and D-10.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- K3L's gold set and K4's calibration. The comparison uses both.
- The memory note on the extraction model: the previous model is deprecated, and two replacement models are not yet evaluated in this repository. Check the live model catalog before you choose candidates.

## Coordination scope

**Edit:**

- `apps/discovery-ingest/discovery_ingest/extract/llm/` (a comparison runner, and one adapter per model family)

**Add:**

- `apps/discovery-ingest/tests/test_category_model_choice.py` (new)

**Do not edit:**

- The model environment variable's value, unless the owner approves the chosen model (O-6).
- The gold set file, and the calibration table from K4.

## Work items

1. **Loop 1: selection rule.** This loop has no test in the plan. The partner and the negative below are added at conversion (C-13).
   - Red, happy (added at conversion): `test_selected_model_meets_the_category_gate_on_gold` asserts that the selector picks the model whose gold-set metrics meet the gate.
   - Red, negative (added at conversion): `test_model_below_gate_is_not_selected` asserts that when no model meets the gate, the selector returns none and changes nothing.
   - Green: the selector reads a comparison result and applies the gate.
   - Refactor: one adapter per model family, not per model. A reasoning family and a standard family are two adapters. Walk the audit over the extraction client module.
2. **Loop 2: the comparison run.** Only when loop 1 is green.
   - Red, happy: `test_reasoning_model_answer_is_read_from_message_content` asserts that an answer that uses the reasoning budget is parsed from `message.content`.
   - Red, negative: `test_truncated_reasoning_answer_fails_loudly` asserts that an answer cut at the token limit raises an error and is not parsed.
   - Green: the reasoning adapter sets the token limit to 2,048 and reads the content.
   - Refactor: the two adapters share the parse step. Keep the reasoning-specific part in one function.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Selection | `test_selected_model_meets_the_category_gate_on_gold` (added at conversion) | `test_model_below_gate_is_not_selected` (added at conversion) |
| Reasoning answer | `test_reasoning_model_answer_is_read_from_message_content` | `test_truncated_reasoning_answer_fails_loudly` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The extraction gold gate (I5) passes with the chosen model. Record the numbers.
- No model variable changes without the owner's approval.

## Out of scope

- Any change to the prompt beyond the prompt version K4 set.
- Production runs: P1.

## Verification

```bash
cd apps/discovery-ingest && uv run pytest tests/test_category_model_choice.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-k5` on branch `feat/document-view-k5` from the loop head. Create it only when K5 runs.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
