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

Filled in by the implementer after the work items.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`, after R1 is integrated.
- Create the chapter branch with `git checkout -b feat/regional-coverage-n6`.
- Commit the red tests first, then the green change.
- Run the local gate `./ci.sh` on the chapter branch.
- Do not push, and do not open a pull request. The chief merges the chapter branch into the loop branch with
  `git merge --no-ff`.
