---
name: Chapter D17 - operator scripts for the backfill
overview: "Adds two operator entrypoints that the backfill runs: one enqueues every candidate once, and one runs the group pass once. Both are idempotent and print counts only."
id: D17
depends_on: [D5, D12]
touches:
  - apps/api/scripts/resolve_enqueue_all.py
  - apps/api/scripts/resolve_groups.py
  - apps/api/tests/scripts/
execution: chapter-implementer
isProject: false
---

# D17 - operator scripts for the backfill

**Depends on:** D5, D12 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D17, the chief of staff can run one command that enqueues every candidate for resolution, and one command that runs the group pass once. Each command reads `DATABASE_URL` from the environment, prints counts only, and is safe to run twice.

## Read first

- `apps/api/app/features/resolution/services/queue.py`: `ResolutionQueue.enqueue_all(model)`.
- `apps/api/app/features/resolution/services/groups.py`: `GroupPass`.
- An existing backfill script in `apps/api/scripts/` (for example `backfill_search.py`) for the pattern of configuration and session handling.

## Coordination scope

**Add:**

- `apps/api/scripts/resolve_enqueue_all.py`: builds a session from settings, calls `enqueue_all` with the configured embedding model, prints `enqueued=<n> already_open=<m>`, and exits 0.
- `apps/api/scripts/resolve_groups.py`: builds a session from settings, runs `GroupPass` once, and prints `created=<n> linked=<m> dissolved=<k>`, and exits 0.
- `apps/api/tests/scripts/` (new tests).

**Do not edit:** any feature module. The services are merged and tested. If a script needs a change in a service, stop and report.

## Work items

1. **Loop 1: enqueue all.**
   - Red, happy: `test_enqueue_all_script_creates_one_task_per_embedded_candidate`.
   - Red, negative: `test_enqueue_all_script_run_twice_creates_no_duplicates`.
   - Green: the script's `main` calls the service and prints the counts.
   - Refactor: configuration and session building in one helper.
2. **Loop 2: group pass.**
   - Red, happy: `test_group_script_links_two_sibling_documents_once`.
   - Red, negative: `test_group_script_with_one_document_creates_no_group`.
   - Green: the script's `main` runs the pass and prints the counts.
   - Refactor: the same helper as loop 1.

## Review gate

- No production database is used by any test. Tests use the narrow database only (`REQUIRE_DB=1`).
- The scripts print no value from the environment, only counts.
- The full gate exits 0 on the chapter branch.

## Out of scope

- Running either script against production. The chief of staff does that in D13.
- Scheduling the group pass. D13 runs it once, by hand.

## Refactor report

_To be written by the implementer._

## Git workflow

- Base the chapter branch on `feat/document-resolution`.
- Commit the red tests first, then the green change, then the refactor.
- Run the full gate under the shared lock, and report the exit line.
- Do not push, and do not open a pull request.
