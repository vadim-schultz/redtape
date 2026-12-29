---
name: Chapter X1 - Retire old layers
overview: "Remove the resolution queue, the adjudicator, the calibration and the requirement candidates after the new pages are live."
id: X1
depends_on: [L3, E2]
touches: ["apps/", ".github/workflows/", "docs/", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# X1 - Retire old layers

**Depends on:** L3, E2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

**Provisional.** The scope depends on results that do not exist yet. Before this chapter starts, the chief of staff
revises it with those results and shows the user the change.

## Goal

The code, the workflows and the database hold one way to build a document: service keys and linked entries.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I1 and I8, and Cutover. If this chapter and the architecture
  disagree, the architecture wins.
- The L3 report.

## Coordination scope

**Add:**

- One Alembic migration.

**Edit:**

- `apps/`, `.github/workflows/`, `docs/`, `.plans/features-layering/inventory.md`

**Do not edit:**

- `apps/api/uv.lock`, `apps/discovery-ingest/uv.lock`.

## Work items

1. **Inventory first.** List every module, route, table, workflow, page and test of the four old layers, and which of
   them other features still use. Show the user the list and wait. The public site must run with
   `DOCUMENTS_SOURCE=registry` for this step to start.
   D3a reuses `write_summary`, `guard_summary` and a model client from the resolution code. Keep what it imports.
2. **One slice for each layer**, in the order resolution queue, adjudicator, calibration, requirement candidates. Red:
   the route answers 404 and the registry page still renders. Green: delete the layer. Refactor: remove the settings
   and helpers that lose their last caller.
3. **Migration.** Red: after `alembic upgrade head` the old tables are gone and the registry tables hold their rows.
   Green: the drop migration. A downgrade creates empty tables and states that the data is not restored.
4. **Cutover setting.** Remove `DOCUMENTS_SOURCE` when `resolved` has no user.
5. **Left-over fields.** Remove the `bytes_cap` fields that N2 keeps at 0, in the API and in ingest.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Registry pages | A page renders after each slice | A removed route answers 404 |
| Migration | Old tables are gone | Registry rows are unchanged |

## Review gate

- The inventory lists each removal, and the user saw it.
- The migration drops only listed tables.

## Out of scope

- The production migration. R3 owns it.

## Verification

```bash
# Run from the repository root.
./ci.sh
```

Expected: exit 0.

## Refactor report

_<WHAT THE REFACTOR PASS CHANGED, OR "no refactor needed" WITH THE REASON>_

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`.
- Create the chapter branch with `git checkout -b feat/regional-coverage-x1`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch with `git merge --no-ff`.
