---
name: Chapter K2c - Named rollback for the PVOG backfill apply
overview: "Keeps each mention's prior and written category values in a backup table, in the same transaction as the apply, and adds a reverse command that restores them by run."
id: K2c
depends_on: ["K2b"]
touches: ["apps/api/scripts/", "apps/api/tests/scripts/", "apps/api/alembic/versions/"]
execution: chapter-implementer
isProject: false
---

# K2c - Named rollback for the PVOG backfill apply

**Depends on:** K2b · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

An apply run of the backfill overwrites `category_codes` and `direct_category_confidence` on PVOG mentions. A committed apply cannot be undone today, because the prior values are not kept. This chapter keeps them. Each apply run writes a backup row for every mention it changes, in the same transaction as the change. A reverse command restores one run's changes. The owner chose this design on 2026-12-11: a backup table in the production database, written in the same transaction as the update.

## Read first

- `apps/api/scripts/pvog_category_store.py`: `write_updates`, `_write_one` and `_still_planned`. The apply writes here.
- `apps/api/scripts/backfill_pvog_category_codes.py`: `_write_planned` commits the apply. The backup must commit with it.
- `apps/api/app/models/discovery/discovery_candidate_mention.py`, lines 70 and 71: `category_codes` is `ARRAY(String(64))`, nullable. `direct_category_confidence` is `Float`, nullable. The backup holds both types as they were.
- `apps/api/alembic/versions/`: the single head is `20261211_document_summary` (S2b; corrected 2026-12-11 from `20261210_procedure_categories`). The new revision follows it. `alembic heads` must print one head before and after.
- The `sqlalchemy-alembic` rules for the migration and the `data-design` gate. DD29 and DD32 name the missing rollback. This chapter closes them.

## Coordination scope

**Edit:** `apps/api/scripts/` (a new backup module and a new reverse command), `apps/api/tests/scripts/`, and one new revision under `apps/api/alembic/versions/`.

**Do not edit:** `apps/api/app/models/` (the backup table is defined in the script module, not in the app models), the planner from K2b, the contract JSON, lock files, or any web file.

**Do not run against production.** This chapter runs tests against private databases only. The release applies the revision (R1). P1 runs the apply and the reverse, if needed.

## Design

- **Table** `pvog_category_backfill_backup`. Columns: `run_id` (UUID), `mention_id` (UUID), `prior_category_codes` (`ARRAY(String(64))`, nullable), `prior_direct_category_confidence` (`Float`, nullable), `written_category_codes` (`ARRAY(String(64))`, nullable), `written_direct_category_confidence` (`Float`, nullable), `captured_at` (timestamptz, server default now). Primary key `(run_id, mention_id)`. No foreign key, so a deleted mention does not cascade into the backup.
- **Run id.** One UUID per `--apply` invocation. A dry run has no run id and writes no backup.
- **Same transaction.** For each planned mention, read the prior values with `SELECT ... FOR UPDATE`, insert the backup row, then update. The existing `_still_planned` guard stays. The apply commits once, so the backup and the update commit together or not at all.
- **Counts must match.** The number of backup rows written equals the number of rows updated. A mismatch raises, and the transaction rolls back.
- **Reverse command.** `scripts/backfill_pvog_category_rollback.py --run-id <uuid>` is a dry run by default. `--apply` writes. It restores the prior values only where the current values equal the written values. A mention that has changed since the apply is skipped and counted, never overwritten. A mention already at its prior values is counted as already restored. The command commits once, and it keeps the backup rows.
- **Unknown run id.** The reverse raises an error that names the run id, and it writes nothing.
- **Module split.** The backup table, capture and restore live in `scripts/pvog_category_backup.py`. The reverse CLI lives in its own module. `_write_planned` calls the capture; it does not hold the logic.

## Red: paired tests per loop

Loop 1, backup on apply.
- Happy: an `--apply` run over two planned mentions writes two backup rows. Each row holds the prior values (null for both in the fixture) and the written values, and each mention holds the written values.
- Negative: when the second mention's update fails inside the apply, the backup table has no rows for the run, and neither mention has changed.

Loop 2, reverse.
- Happy: after an apply, the reverse with `--apply` restores both mentions to their prior values and reports two restored rows.
- Negative: the reverse with an unknown run id raises an error that names the run id and changes no row. A mention changed after the apply is skipped and counted as changed, and its current value is kept.

Loop 3, the existing K2b rules, unchanged, and the reverse dry run.
- The default apply writes no backup row. A rerun of the apply plans no update and writes no backup row.
- The reverse dry run writes no row.

Each test must fail for the right reason before any production code is written: the missing table, the missing command, or the missing capture. Not an import error in the test file.

## Green and refactor

Smallest change per loop. The migration and its test run together: `alembic upgrade head`, `alembic downgrade -1`, `alembic upgrade head`, all against the private database, then `alembic heads` with one head.

Refactor audit over the containing modules, per the rules. Expected candidates: `_write_planned` in the apply script, which should hold one call for capture and one for the write; and the reverse CLI, whose main function should only dispatch.

## Report

The apply reports: updated rows; backup rows; the run id. The reverse reports: restored rows; already restored; skipped as changed; unknown rows. The two counts for one run must reconcile: backup rows equal restored plus already restored plus skipped.

## Gate

Narrow: `uv run pytest tests/scripts --no-cov`, against a private database, plus the migration round trip above.

Full: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`, with `EXIT=0`.

The data-design gate applies, because the script writes stored classification data. Items DD12 (stale plan), DD19 (one transaction) and DD30 (reconcile counts) apply, as stated above.

## Integration

Integrate into the loop branch before R1. The migration then ships with the release, and the production table exists before P1 runs an apply.
