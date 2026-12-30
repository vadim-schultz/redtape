---
name: Chapter N4 - Retire Azure Translator
overview: "Cloudflare Workers AI is the only paid translation engine."
id: N4
depends_on: [N3, C2]
touches: ["apps/discovery-ingest/", "apps/api/", "apps/web/src/test/contract/openapi.schemas.json", ".github/workflows/", "docs/operations/", "docs/document-journey/", "render.yaml", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# N4 - Retire Azure Translator

**Depends on:** N3, C2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

No code, workflow or runbook uses Azure Translator. `TRANSLATION_ENGINE` defaults to `llm`, and an `llm` card drain
needs no other setting.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I7 and I8. If this chapter and the architecture disagree,
  the architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-29.

N5 runs first: a claim then takes every ready task, and the upgrade sweep is gone.

## Coordination scope

**Add:**

- None.

**Edit:**

- `apps/api/.env.example`, and the tests and contract fixtures that name Azure.
- `apps/discovery-ingest/`: `translation/`, `cli/translate/`, `operations/{translate_probe,snapshot_drain}.py`,
  `worker/run.py`, `README.md`, `.env.example`, their tests and golden help files.
- `.github/workflows/discovery-{translate,daily}.yml`, `render.yaml`.
- `docs/operations/` pages that name Azure or a tail setting, and row 7 of `docs/document-journey/README.md`.

**Delete:**

- `translation/adapters/azure_translator*.py`, `translation/azure_settings.py`, `translation/probe_azure*.py`, and
  the tests and fixtures that cover only these files.

**Do not edit:**

- Stored translations. A row with `engine='azure-translator'` stays valid and is not translated again.
- Old Alembic revisions.
- `i18n/manifest.py`: its pattern names engines of committed locale strings.
- The `characters_used` and `spend` report fields. They are part of the API contract.
- `apps/web/src/` except the contract file. N3 removes the dashboard strings.

## Work items

1. **No Azure engine.** Set `DEFAULT_ENGINE = "llm"`. Delete the adapter, its settings and its probe, and the
   `--units` and `--report` options. Delete the character-billed branches that no engine reaches. The `claude-code`
   engine stays.
   - Red happy: `test_the_default_engine_is_llm`.
   - Red negative: `test_the_azure_translator_engine_is_refused` (exit 2).
   - Refactor: `cli/translate/commands.py`, `meter_for_engine`, `operations/translate_probe.py`.
2. **Workflows.** Default the engine to `llm`. Pass the Cloudflare secrets when the variable is unset or `llm`.
   Remove every `AZURE_` line and step.
   - Red happy: `test_the_translate_workflows_pass_cloudflare_secrets_when_the_engine_is_unset`.
   - Red negative: `test_no_workflow_names_an_azure_secret_or_variable`.
   - Refactor: one parametrized test for the two workflows.
3. **Docs.** Rewrite `translation-engines.md` for `llm` and `claude-code`. Remove the Azure settings from the other
   runbooks, `render.yaml` and both `.env.example` files. List the values that the owner can delete: the
   `AZURE_TRANSLATOR_*` GitHub secrets, `TRANSLATION_TAIL_*` on Render, and the Azure resource.
   - Red happy: `test_the_translation_runbook_names_llm_as_the_default_engine`.
   - Red negative: `test_the_operations_docs_name_no_azure_or_tail_setting`.
   - Refactor: delete doc assertions that only repeat removed text.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Engine | `test_the_default_engine_is_llm` | `..._azure_translator_engine_is_refused` |
| Workflows | `..._when_the_engine_is_unset` | `..._names_an_azure_secret_or_variable` |
| Docs | `..._llm_as_the_default_engine` | `..._no_azure_or_tail_setting` |

## Review gate

- Stored translations are unchanged.
- No new `Any` or `object`; ruff `D` passes; no lock file changed.

## Out of scope

- Translation of registry items: D4a.
- Deleting the Azure resource and the GitHub secrets: the owner, after R1.
- A change of the translation model.

## Verification

```bash
# Run from the repository root.
grep -rniE 'azure|translation_tail' apps/api/app apps/api/.env.example apps/discovery-ingest/discovery_ingest \
  apps/discovery-ingest/.env.example .github/workflows render.yaml docs/operations
./ci.sh
```

Expected: the `grep` prints only the engine pattern in `i18n/manifest.py`. `./ci.sh` exits 0.

## Refactor report

Each work item had a red commit, then a green commit. The narrow suite ran after each refactor step, and the full
ingest suite ran after items 1 and 2. The Azure engine went as N-29 decided: the owner's decision on 2026-12-29. No other
decision was used.

| Containing entity | Smell found | Evidence | Refactoring applied |
| --- | --- | --- | --- |
| `cli/translate/commands.py` (module) | Engine-specific arm in the probe command | `_locales` exempted one engine from `--locale`; `translate_probe_command` routed two engines | Removal of the Azure arm, `_azure_probe`, `AZURE_ENGINE`, `--units`, `--report`. `_locales` is `_locale`: one guard, one locale. Each function has at most two decisions |
| `operations/translate_probe.py` | Dead code | `AzureProbeRequest`, `translate_azure_probe`, `AZURE_PROBE_MIN_INTERVAL_SECONDS` had no caller | Removal |
| `translation/settings.py` | Stale comment | The default's comment called `llm` a rollback | Comment rewritten |
| `cli/translate/queue.py` (`translate_drain` help and docstring) | False text: the `--engine` help said llm claims only the tail locales, which N5 removed. The docstring named the Azure snapshot engine | N5 commit `aa04a27d` | Help and docstring rewritten. No other change: the command keeps two decisions |
| `worker/run.py` `_spend` | Key named after the removed engine | `azure_translator_chars` | Kept. The API spend contract names it. Docstring explains the zero value |
| `tests/snapshot_fakes.py`, `tests/test_snapshot_drain.py` | Test double named after Azure | `ScriptedAzure` | Renamed `ScriptedPageEngine`. The fake keeps its behaviour |
| `tests/test_snapshot_drain_cli.py` | Tests of the Azure adapter's wire | `faithful_answer`, `metered` header | Moved to the Workers AI transport. Assertions name `neurons_used` |
| `tests/test_i18n_cli.py` | Azure tests duplicate the Workers AI tests | Quota stop, rejection and rerun are covered by Workers AI tests | Four Azure tests and their helpers removed. The machine-text plural test covered a path that no engine reaches |
| `tests/test_translate_group.py` | Azure engine built only to read a flag | `EngineRun(azure_engine(...)).repairs` | Local declaration `_DeclaresNoRepair` |
| `tests/test_translate_workflow.py` | Dead code after the precheck test went | `_run_step` and the `runner` fixture had no callers | Removal, with `os` and `subprocess` imports |
| `tests/test_translate_workflow.py`, `test_snapshot_drain_workflow.py` | Duplicate gate assertions per workflow | Cloudflare gate asserted in two places | One parametrized test over the two workflows |
| `tests/test_discovery_operations_runbook.py` | Doc assertions that repeated removed text | Needles `translate probe --engine azure-translator`, `403001`, `O5`; a synthetic `AZURE_` name | Needles now `translate probe --engine llm` and `llm_quota`. `O5` removed. The synthetic name is `TRANSLATION_UNDOCUMENTED` |

Smells I checked and did not change:

- `meter_for_engine`, named in the work item, does not exist on this branch. The probe command was checked instead.
- `EngineRun.characters`, the `characters` value of `UsageUnit`, and the machine-text branch of `i18n/translate_ui.py` remain.
  The branch is reached only by a character-billed engine, and no registered engine is one now. `translate_ui.py` is not in
  this chapter's edit list, and the `characters_used` field is part of the API contract. See the observed items.
- The `card_tail` pipeline stage stays. It is not Azure, and it is outside the edit list.

Observed, not changed (the implementer's findings, not owner decisions):

- Machine-text path with no producer. Trigger: a registered engine that bills in characters. Affected: `apps/discovery-ingest/discovery_ingest/i18n/machine_text.py` and `translate_ui._translator_for`. Follow-up: remove the path together with `characters_used` when the API contract changes.
- API spend key `azure_translator_chars` (`apps/api/app/schema/discovery/machine.py`, `worker/run.py`). Trigger: a change to the spend contract. Renaming it needs a contract version.
- `card_tail` stage and `tail_locales` in `operations/pipeline/reader.py`. `cli/pipeline/ports.py` passes no tail locales, so the stage is always omitted. Trigger: the pipeline plan changes.
- `docs/planning/directions/i18n-localization/README.md` still names Azure. It is outside this chapter's `touches`.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-n4`.
- Commit the red tests first, then the green change, for each work item.
- Run the local gate `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
