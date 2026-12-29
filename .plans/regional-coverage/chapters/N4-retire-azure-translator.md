---
name: Chapter N4 - Retire Azure Translator
overview: "Cloudflare Workers AI is the only paid translation engine, and it claims every translation task."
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
claims every ready translation task.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I7 and I8. If this chapter and the architecture disagree,
  the architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-29 and N-30.

The API splits the card queue into lanes (`features/translation/domain/lanes.py`). The `llm` engine claims only the
"tail" lane, which is empty unless `TRANSLATION_TAIL_LOCALES` is set. Azure claims the rest. Production runs
`TRANSLATION_ENGINE=llm`, and the scheduled run of 2026-12-29 found ready tasks and claimed none.

## Coordination scope

**Add:**

- One Alembic revision that deletes the pending Azure upgrade tasks.

**Edit:**

- `apps/api/`: `app/config.py`, `.env.example`, `app/features/translation/` (lanes, priority, task repository,
  enqueue service, machine controller), their tests and the contract fixtures.
- `apps/discovery-ingest/`: `translation/`, `cli/translate/`, `operations/{translate_probe,snapshot_drain}.py`,
  `worker/run.py`, `README.md`, `.env.example`, their tests and golden help files.
- `.github/workflows/discovery-{translate,daily}.yml`, `render.yaml`.
- `docs/operations/` pages that name Azure, and row 7 of `docs/document-journey/README.md`.

**Delete:**

- `translation/adapters/azure_translator*.py`, `translation/azure_settings.py`, `translation/probe_azure*.py`,
  `apps/api/scripts/upgrade_tail_translations.py`, and the tests and fixtures that cover only these files.

**Do not edit:**

- Stored translations. A row with `engine='azure-translator'` stays valid and is not translated again.
- Old Alembic revisions.
- `i18n/manifest.py`: its pattern names engines of committed locale strings.
- The `characters_used` and `spend` report fields. They are part of the API contract.
- `apps/web/src/` except the contract file. N3 removes the dashboard strings.

## Work items

1. **One lane.** Delete `lanes.py` lane selection, `TRANSLATION_TAIL_LOCALES` and `TRANSLATION_TAIL_PRIORITY_MIN`.
   A claim takes any ready task in its priority band. Keep the optional `engine` field of the claim request, so that
   an older client still works.
   - Red happy: `test_an_llm_claim_takes_first_and_stale_tasks_of_every_phase_with_no_tail_setting`.
   - Red negative: `test_a_claim_leaves_the_tasks_outside_its_priority_band`.
   - Refactor: `ClaimScope`, `scope_clauses`, the task repository (split it if it stays over 100 lines).
2. **No upgrade sweep.** Delete `queue_upgrades`, `enqueue_upgrades`, `upgrade_priority`, `UPGRADE_BASE` and the
   script. An upgrade task is a pending task with `priority % 100000 >= 20000`. The revision deletes those rows,
   because their translation is already current.
   - Red happy: `test_the_revision_deletes_pending_upgrade_tasks`.
   - Red negative: `test_the_revision_keeps_first_stale_and_claimed_tasks`.
   - Refactor: `retire_pending` and `_retire_pending`.
3. **No Azure engine.** Set `DEFAULT_ENGINE = "llm"`. Delete the adapter, its settings and its probe, and the
   `--units` and `--report` options. Delete the character-billed branches that no engine reaches. The `claude-code`
   engine stays.
   - Red happy: `test_the_default_engine_is_llm`.
   - Red negative: `test_the_azure_translator_engine_is_refused` (exit 2).
   - Refactor: `cli/translate/commands.py`, `meter_for_engine`, `operations/translate_probe.py`.
4. **Workflows.** Default the engine to `llm`. Pass the Cloudflare secrets when the variable is unset or `llm`.
   Remove every `AZURE_` line and step.
   - Red happy: `test_the_translate_workflows_pass_cloudflare_secrets_when_the_engine_is_unset`.
   - Red negative: `test_no_workflow_names_an_azure_secret_or_variable`.
   - Refactor: one parametrized test for the two workflows.
5. **Docs.** Rewrite `translation-engines.md` for `llm` and `claude-code`. Remove the Azure settings from the other
   runbooks, `render.yaml` and both `.env.example` files. List the values that the owner can delete: the
   `AZURE_TRANSLATOR_*` GitHub secrets, `TRANSLATION_TAIL_*` on Render, and the Azure resource.
   - Red happy: `test_the_translation_runbook_names_llm_as_the_default_engine`.
   - Red negative: `test_the_operations_docs_name_no_azure_or_tail_setting`.
   - Refactor: delete doc assertions that only repeat removed text.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Claim | `..._of_every_phase_with_no_tail_setting` | `..._outside_its_priority_band` |
| Revision | `..._deletes_pending_upgrade_tasks` | `..._keeps_first_stale_and_claimed_tasks` |
| Engine | `test_the_default_engine_is_llm` | `..._azure_translator_engine_is_refused` |
| Workflows | `..._when_the_engine_is_unset` | `..._names_an_azure_secret_or_variable` |
| Docs | `..._llm_as_the_default_engine` | `..._no_azure_or_tail_setting` |

## Review gate

- `alembic heads` prints one head, and the revision downgrades without an error.
- No claim path reads an engine name to filter tasks.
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

_<WHAT THE REFACTOR PASS CHANGED, OR "no refactor needed" WITH THE REASON>_

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-n4`.
- Commit the red tests first, then the green change, for each work item.
- Run the local gate `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
