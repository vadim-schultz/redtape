---
name: Chapter O9 - Default LLM model is the production translation model
overview: "Replaces the deprecated code default for LLM_MODEL with the model the production translation drain already uses. The workflows that set LLM_MODEL are unchanged."
id: O9
depends_on: []
touches: ["apps/discovery-ingest/discovery_ingest/llm_settings.py", "apps/discovery-ingest/tests/test_llm_settings.py"]
execution: chapter-implementer
isProject: false
---

# O9 - Default LLM model is the production translation model

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After O9, `LLM_MODEL` falls back to `@cf/mistralai/mistral-small-3.1-24b-instruct` when no workflow sets it. That is the value of the GitHub repository variable `TRANSLATION_LLM_MODEL`, which the translation drain reads (owner confirmed 2026-12-14). The qwen default is gone. An empty `LLM_MODEL` still means no model. Production does not change, because the workflows set `LLM_MODEL` on every run.

## Read first

- [gaps-and-decisions.md](../gaps-and-decisions.md): D-18 and O-9.
- The run ledger, 2026-12-14 entries on the production model values. The owner confirmed `TRANSLATION_LLM_MODEL` and `DISCOVERY_LLM_MODEL`, and that the code default does not work.
- `apps/discovery-ingest/discovery_ingest/llm_settings.py`: `DEFAULT_LLM_MODEL` and the `llm_model` field, whose comment says an empty `LLM_MODEL` means no model.
- `apps/discovery-ingest/discovery_ingest/extract/llm/prices.py`: the price row for the Mistral model exists. The worker checks `known_models()` at start, so the default must have a price row.

## Coordination scope

**Add:**

- None.

**Edit:**

- `apps/discovery-ingest/discovery_ingest/llm_settings.py` (the default constant and its docstring)
- `apps/discovery-ingest/tests/test_llm_settings.py` (the pinned default, now the Mistral model)

**Do not edit:**

- The other tests that set `LLM_MODEL` in their environment (`test_i18n_cli.py`, `test_pipeline_cli.py`, `test_translate_cli.py`). They pin the qwen id on purpose, as a fixture value, and they stay as they are.
- `apps/discovery-ingest/discovery_ingest/extract/llm/prices.py`. The row exists.
- The GitHub workflows. The owner confirmed their values.

## Work items

1. **Loop 1: the default.**
   - Red, happy: `test_llm_model_defaults_to_the_production_translation_model`. With `LLM_MODEL` unset, `llm_model` is the Mistral model id. The current test pins the qwen id at `test_llm_settings.py:52`, so the red fails on the value.
   - Red, negative: `test_blank_llm_model_means_no_model`. With `LLM_MODEL` set to an empty string, `llm_model` is empty. The existing comment promises this. It passes on current code, so it is a guard. Record it as a guard, and check it with a mutation: make the default apply to an empty value, and confirm that the test fails.
   - Green: change `DEFAULT_LLM_MODEL` to the Mistral id, and update the docstring to say it is the production translation model.
   - Refactor: no refactor is expected, because the change is one constant. Report "no refactor needed" with the reason.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Default model | `test_llm_model_defaults_to_the_production_translation_model` | `test_blank_llm_model_means_no_model` (guard, with mutation check) |

## Review gate

- The happy test fails on the qwen default before the change.
- The guard's mutation check is recorded in the commit message.
- `rg "qwen3-30b-a3b-fp8" apps/discovery-ingest/discovery_ingest/llm_settings.py` returns nothing.
- The price row for the Mistral model is present, and the worker's `known_models()` check passes with the new default.

## Out of scope

- The workflow variables: the owner's values, unchanged.
- The extraction model choice for K5: K5 decides that.
- The other qwen fixtures in tests: fixture values, not defaults.

## Verification

```bash
cd apps/discovery-ingest && uv run pytest tests/test_llm_settings.py tests/test_discovery_llm_workflow.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-o9` on branch `feat/document-view-o9` from the loop head.
- Commit the red test first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
