---
name: Chapter N5 - Translation claim fix
overview: "A translation claim takes every ready task, so no task waits for an engine that does not run."
id: N5
depends_on: []
touches: ["apps/api/app/config.py", "apps/api/app/features/translation/", "apps/api/scripts/upgrade_tail_translations.py", "apps/api/tests/features/translation/", "apps/api/tests/test_config_translation.py", "apps/api/tests/test_translation_complete.py", "apps/api/tests/test_translation_enqueue.py", "apps/api/tests/test_translation_queue.py", "apps/api/tests/test_upgrade_tail_translations.py", "apps/api/tests/test_backfill_static_content.py", "apps/web/src/test/contract/openapi.schemas.json", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# N5 - Translation claim fix

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

A card translation claim takes any ready task in its priority band, whatever engine asks. No setting routes tasks to
an engine, and no code queues an Azure upgrade.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I7 and I8. If this chapter and the architecture disagree,
  the architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-30.

The API splits the card queue into lanes (`features/translation/domain/lanes.py`). The `llm` engine claims only the
"tail" lane: first translations of `TRANSLATION_TAIL_LOCALES`. Azure claims the rest. Production runs
`TRANSLATION_ENGINE=llm`. A production read of 2026-12-29 found 52 ready re-translation tasks (priority 10000 to
11000), which the tail lane can never take, and no pending upgrade task.

## Coordination scope

**Add:**

- None. No Alembic revision: production holds no pending upgrade task.

**Edit:**

- The files of `touches`.

**Delete:**

- `features/translation/domain/lanes.py` if nothing but lane selection is left in it,
  `apps/api/scripts/upgrade_tail_translations.py` and `tests/test_upgrade_tail_translations.py`.

**Do not edit:**

- `docs/`, `apps/discovery-ingest/`, `.github/`: N1 runs at the same time and owns them. N4 removes the doc text about
  the tail settings.
- The API tests that N1 owns: `test_crawlers_docs.py`, `test_discovery_operations_runbook.py`,
  `test_extraction_docs.py`, `test_extraction_docs_structure.py`.
- Budget code and `BudgetResource`: N2.

## Work items

1. **One lane.** Remove the lane selection, `translation_tail_locales`, `translation_tail_priority_min` and their
   validator. Keep the optional `engine` field of the claim request, so that the current client still works.
   - Red happy: `test_an_llm_claim_takes_first_and_stale_tasks_of_every_phase_with_no_tail_setting`.
   - Red negative: `test_a_claim_leaves_the_tasks_outside_its_priority_band`.
   - Refactor: `ClaimScope`, `scope_clauses`, the task repository (split it if it stays over 100 lines).
2. **No upgrade sweep.** Delete `queue_upgrades`, `enqueue_upgrades`, `upgrade_priority`, `UPGRADE_BASE` and the
   script.
   - Red happy: `test_a_settled_slot_retires_its_pending_task_at_any_priority`.
   - Red negative: `test_a_settled_slot_keeps_its_claimed_task`.
   - Refactor: `retire_pending` and `_retire_pending`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Claim | `..._of_every_phase_with_no_tail_setting` | `..._outside_its_priority_band` |
| Retire | `..._retires_its_pending_task_at_any_priority` | `..._keeps_its_claimed_task` |

## Review gate

- No claim path reads an engine name to filter tasks.
- No Alembic revision is added.
- No new `Any` or `object`; ruff `D` passes; no lock file changed.

## Out of scope

- The Azure engine, its workflows and its docs: N4.
- The budget ledger: N2.

## Verification

```bash
# Run from the repository root.
grep -rnE 'translation_tail|TAIL_ENGINE|AZURE_ENGINE|queue_upgrades|enqueue_upgrades|upgrade_priority|UPGRADE_BASE' \
  apps/api/app apps/api/scripts apps/api/tests
./ci.sh
```

Expected: the `grep` prints nothing (exit 1). `./ci.sh` exits 0.

## Refactor report

Containing entities: `TranslationQueue` and its module, `TaskRepository`, `TranslationEnqueuer`, `priority.py`.

| Smell | Evidence | Refactoring applied |
| --- | --- | --- |
| Lazy element | `ClaimScope` held only a priority band after the lanes went | Inlined into `PriorityRange`; `lanes.py` deleted |
| Divergent change, large module | `services/queue.py` read subject units and also leased and settled tasks, 149 lines | Extract Class: `SubjectUnits` in `services/units.py`; `queue.py` is 116 lines, code under 100 |
| Long function | `claim` built the locale predicate and the band predicates itself | Extract Function: `_claim_clauses` |
| Dead code | `FIRST_CEILING` had no reader after the lanes went | Remove Dead Code |

`TaskRepository` is 88 lines after the sweep removal, so no split. `_retire_pending` keeps two callers and stays.
`TranslationEnqueuer` needs no change.

Observed, not touched: `TranslationClaimRequest.engine` has no reader. It stays for the current client.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-n5`.
- Commit the red tests first, then the green change, for each work item.
- Run the local gate `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
