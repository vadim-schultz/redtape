---
name: Chapter N6 - Drop budget ledger table
overview: "Drop discovery_budget_ledger in its own release, after R1 is live, once no running instance writes to it."
id: N6
depends_on: [R1]
touches: ["apps/api/alembic/versions/", "apps/api/app/models/discovery/", "apps/api/tests/"]
execution: chapter-implementer
isProject: false
---

# N6 - Drop budget ledger table

**Depends on:** R1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The table `discovery_budget_ledger` is dropped in its own release, after R1 is live. R1 keeps the table, because a
rolling deploy can leave an old instance that still writes to it (N-33).

## Read first

- [gaps-and-decisions.md](../gaps-and-decisions.md): N-32 and N-33.
- [N2-api-limits.md](N2-api-limits.md): N2 removes every code path that uses the table and keeps the ORM model until this
  chapter. The model stays because `alembic check` compares the model with the database. A removed model would show as a
  table to drop.
- `apps/api/scripts/start.sh`: the API runs `alembic upgrade head` on every start, so a drop in a migration runs when the
  new version starts.

## Coordination scope

**Add:**

- One Alembic revision that drops `discovery_budget_ledger`. Its `down_revision` is the head that `alembic heads` prints
  on the loop branch after R1. Do not guess it. The downgrade recreates the table with the definition of
  `20261028_discovery_budget_ledger.py`, empty.
- The migration and its test existed on the N2 branch, in commits `991f6b3c` and `d050b167`. Restore them from history
  with `git show`, then set the head.

**Edit:** nothing outside `touches`.

**Delete:** `apps/api/app/models/discovery/discovery_budget_ledger.py` and its export. N2 kept the model for `alembic check`.

**Do not edit:** the N2 code paths, and R1.

## Work items

1. **Drop the table.**
   - Red happy (`test_budget_ledger_drop_migration.py`): `test_upgrade_head_leaves_no_budget_ledger_table`.
   - Red negative: `test_the_downgrade_recreates_the_ledger_empty`. The downgrade recreates the table with no rows.
   - Green: the revision. Delete the model and its export. Run `alembic check` on a fresh database.
   - Refactor: keep the revision to one `upgrade` and one `downgrade`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Migration | `test_upgrade_head_leaves_no_budget_ledger_table` | `test_the_downgrade_recreates_the_ledger_empty` |

## Review gate

- The release does not start before R1 is live on production and the owner has given the go-ahead for the drop.
- The production row count is recorded before the drop, with a named read-only probe.
- One Alembic head exists, `alembic check` passes, and no lock file changed.

## Out of scope

- The API code paths of N2 and the release of R1.

## Release steps (chief of staff, after integration)

1. Confirm that R1 is live: `https://redtape-api.onrender.com/health` returns 200, and the production revision is the R1
   head.
2. Read the row count of `discovery_budget_ledger` with a named read-only probe. Record it in the run ledger.
3. Ask the owner for the go-ahead to drop the table. Stop until the owner answers.
4. Open the release pull request into `main`, as R1 does, and merge it after its remote CI passes.
5. Confirm that the production revision is the N6 head and that the table is gone, with a read-only probe. Record the
   result.

## Verification

```bash
# Run from the repository root.
(cd apps/api && .venv/bin/alembic heads)   # prints one head: the N6 revision
grep -rn 'discovery_budget_ledger\|DiscoveryBudgetLedger' apps/api/app apps/api/scripts apps/api/tests
./ci.sh
```

Expected: one head. The `grep` prints only the migration and its test. `./ci.sh` exits 0.

## Refactor report

Refactor gate: 2 smells found in the revision. 0 refactorings applied. This pass changed no code.

### Containing entity: `apps/api/alembic/versions/20261229_drop_budget_ledger.py`

| smell | evidence | chosen refactoring | action |
| --- | --- | --- | --- |
| Duplicated Code | `downgrade()` repeats the 10-line `create_table` of `20261028_budget_ledger`. A diff of the two blocks is empty. | None. A revision must not import another revision, and migration history stays frozen. | observed |
| Long Function | `downgrade()` is 12 lines: one declarative `create_table` call and no branches. | None. The call has one caller and no second variant. Extraction moves the lines and does not remove them. | observed |

Audit: about 5 lines per function (`upgrade` is 1 line; `downgrade` is 12 declarative lines, see above). 38 lines per module. One concern: drop and recreate one table. No branches, no nesting, no boolean parameters, no data clumps. Names match the revision. `ruff` and `mypy` pass. The module docstring states that the usage rows are not restored.

### Containing entity: `apps/api/tests/test_budget_ledger_drop_migration.py`

No smell found. Two helpers and two tests. The tests did not change in this pass.

### Containing entity: `apps/api/app/models/discovery/__init__.py`

No smell found. One import and one `__all__` entry were removed.

### Containing entity: `apps/api/tests/test_discovery_models.py`

No smell in the removed code. The module was already 464 lines and holds several concerns. It is outside this chapter's scope, so it is `observed` and not changed.

### Data-design gate

Mode: design pass, because the chapter has no design note, then the review scan of the diff. Numbers: not stated in the chapter.

| # | rule | evidence | class | fix (cost) | action |
| --- | --- | --- | --- | --- | --- |
| 1 | DD32 | `20261229_drop_budget_ledger.py` drops the table. `downgrade()` recreates it empty. `scripts/start.sh:15` runs `alembic upgrade head` on every boot and never downgrades. A rollback to a build from before R1 would run code that writes to a missing table. | operability | The release runbook names the rollback step: run `alembic downgrade 20261229_excerpt_key_width` before such a build starts. Cost: one manual step. | observed |
| 2 | DD6 | `scripts/start.sh:15` runs the upgrade on every start. `alembic/env.py` takes no lock. `op.drop_table` has no `if_exists`. When two starts run at once, the second drop fails, and `set -e` stops that start. This race exists for every migration. | operability | An advisory lock around the upgrade (cost: a boot waits for the lock), or `if_exists=True` on the drop (cost: a missing table passes without an error). | observed (outside `touches`) |
| 3 | DD32 | The drop discards the usage rows. The downgrade restores an empty table only. | integrity: no code reads the table; no budget code is left in `apps/api/app` or `apps/api/scripts` | None. The owner approved the drop (N-33). The chief records the row count before the release. | observed |

Checked, clean: DD6 for the table writers (the current build has no writer, so it cannot reach the dropped table; the rollback case is finding 1). DD8 (the code removal shipped in R1, and the table drop is a later release). DD7, DD9 and DD10: no document write, change feed or pinned version in this change.

No finding has the action `apply`, so this gate added no happy-path or negative-path test.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`, after R1 is integrated.
- Create the chapter branch with `git checkout -b feat/regional-coverage-n6`.
- Commit the red tests first, then the green change.
- Run the local gate `./ci.sh` on the chapter branch.
- Do not push, and do not open a pull request. The chief merges the chapter branch into the loop branch with
  `git merge --no-ff`.
