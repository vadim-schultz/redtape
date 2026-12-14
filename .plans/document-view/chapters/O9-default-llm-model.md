---
name: Chapter O9 - Production translation model is the translation default
overview: "Gives the translation drain its own default model, the production translation model, used only when no model is set. The LLM_MODEL default and the extraction workflows stay as they are."
id: O9
depends_on: []
touches: ["apps/discovery-ingest/discovery_ingest/translation/adapters/cloudflare_llm.py", "apps/discovery-ingest/discovery_ingest/translation/settings.py", "apps/discovery-ingest/tests/test_translation_model_default.py"]
execution: chapter-implementer
isProject: false
---

# O9 - Production translation model is the translation default

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After O9, when neither `TRANSLATION_MODEL` nor an explicit `LLM_MODEL` is set, the translation drain uses `@cf/mistralai/mistral-small-3.1-24b-instruct`. That is the production translation model, the value of the GitHub repository variable `TRANSLATION_LLM_MODEL` (owner confirmed 2026-12-14). An explicit `LLM_MODEL` still wins. The workflows set `LLM_MODEL` from `TRANSLATION_LLM_MODEL`, so production does not change. The `LLM_MODEL` code default (qwen) and the extraction workflow are not touched (owner decision, 2026-12-14).

## Read first

- [gaps-and-decisions.md](../gaps-and-decisions.md): D-18, D-21 (as narrowed by the owner, 2026-12-14) and O-9.
- `apps/discovery-ingest/discovery_ingest/translation/adapters/cloudflare_llm.py`: `_build` picks `config.model or settings.llm_model`. Because `LLM_MODEL` always has a value (its code default), the translation path never reaches a translation default today.
- `apps/discovery-ingest/discovery_ingest/translation/settings.py`: `TranslationSettings.translation_model` (`TRANSLATION_MODEL`, optional).
- `apps/discovery-ingest/discovery_ingest/llm_settings.py`: `DEFAULT_LLM_MODEL`. Do not edit it.
- `.github/workflows/discovery-translate.yml`: `LLM_MODEL` is set from `TRANSLATION_LLM_MODEL`, then `DISCOVERY_LLM_MODEL`, then a hard-coded fallback. Do not edit the workflow.
- `apps/discovery-ingest/discovery_ingest/extract/llm/prices.py`: the Mistral price row exists, and the worker checks `known_models()` at start.

## Coordination scope

**Add:**

- `apps/discovery-ingest/tests/test_translation_model_default.py` (the paired tests)

**Edit:**

- `apps/discovery-ingest/discovery_ingest/translation/adapters/cloudflare_llm.py` (the fallback in `_build`)
- `apps/discovery-ingest/discovery_ingest/translation/settings.py` (the translation default constant, only if the constant lives here)

**Do not edit:**

- `apps/discovery-ingest/discovery_ingest/llm_settings.py` and `apps/discovery-ingest/tests/test_llm_settings.py`. The `LLM_MODEL` default stays qwen. Earlier O9 commits changed it; those commits are reverted before this chapter starts.
- `.github/workflows/`, `apps/discovery-ingest/README.md` and the docs that name the qwen default. Extraction keeps its defaults.
- Other tests that set `LLM_MODEL` in their environment. They are fixtures.
- `apps/discovery-ingest/discovery_ingest/extract/llm/prices.py`.

## Work items

0. **Revert the earlier O9 commits.** On `feat/document-view-o9`, run `git revert --no-edit f2fa558a c0e5b113`. That returns the branch to `4cdbd72c` in history and leaves the `LLM_MODEL` default unchanged. Commit nothing else in this step.
1. **Loop 1: the translation default.**
   - Red, happy: `test_translation_model_defaults_to_the_production_translation_model`. With no `TRANSLATION_MODEL` and no `LLM_MODEL` set, the model the translation engine builds is the Mistral model id. It fails on the current code, which uses the qwen `LLM_MODEL` default.
   - Red, negative: `test_an_explicit_llm_model_wins_over_the_translation_default`. With `LLM_MODEL` set to another id and no `TRANSLATION_MODEL`, the built model is that id. It passes on the current code, so it is a guard. Record it as a guard, and check it with a mutation: make the translation default override an explicit `LLM_MODEL`, and confirm that the test fails.
   - Both red tests fail for the stated reason, not a missing module. Use a stub that raises `NotImplementedError` for any new name, if one is needed.
   - Green: the translation default is applied only when no `TRANSLATION_MODEL` is set and `LLM_MODEL` is not set explicitly. Find the explicit-set check in the settings model (for example `model_fields_set`), and test it. Do not change `DEFAULT_LLM_MODEL`.
   - Refactor: walk the audit over `_build` and the settings class. Report "no refactor needed" with the reason if that is the outcome.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Translation default | `test_translation_model_defaults_to_the_production_translation_model` | `test_an_explicit_llm_model_wins_over_the_translation_default` (guard, with mutation check) |

## Review gate

- The happy test fails on the qwen default before the change. The guard's mutation check is recorded in the green commit message.
- `DEFAULT_LLM_MODEL` still equals the qwen id. `git diff 4cdbd72c -- apps/discovery-ingest/discovery_ingest/llm_settings.py apps/discovery-ingest/tests/test_llm_settings.py` is empty.
- The workflow tests in `tests/test_discovery_llm_workflow.py` and the API doc tests stay green, unchanged.
- The Mistral price row is present, and the default passes the worker's `known_models()` check.

## Out of scope

- `LLM_MODEL`'s code default and the extraction model (K5 decides extraction models).
- The workflow's hard-coded llama fallback in `discovery-translate.yml`. Production sets `TRANSLATION_LLM_MODEL`, so the fallback is unused. Recorded as a residual.

## Verification

```bash
cd apps/discovery-ingest && uv run pytest tests/test_translation_model_default.py tests/test_llm_settings.py tests/test_discovery_llm_workflow.py -q -p no:cacheprovider
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff created the worktree `/mnt/projects/redtape-wt/document-view-o9` on branch `feat/document-view-o9`. Step 0 reverts the earlier commits on that branch.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
