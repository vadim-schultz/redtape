---
name: Chapter S6d - Deferred deletes and stored-event failures
overview: "Replaced objects are deleted only after the outermost commit, and a stored-event subscriber that cannot write its object fails the request instead of logging a stale search row."
id: S6d
depends_on: [S6c]
touches:
  - apps/api/app/features/translation/adapters/deferred.py
  - apps/api/app/features/translation/services/events.py
  - apps/api/tests/test_translation_deferred_deletes.py
  - apps/api/tests/test_translation_stored_events.py
execution: chapter-implementer
isProject: false
---

# S6d - Deferred deletes and stored-event failures

**Depends on:** S6c · **Plan:** `gaps-and-decisions.md` D-24 · **Rollout:** `01-rollout.md`

## Goal

Two defects, both found while reviewing S6c, both to be fixed before R1.

1. **Deletes can run before an outer rollback.** `AfterCommitDeletes` (in `adapters/deferred.py`) runs its queued deletes on the session's `after_commit` event. SQLAlchemy fires `after_commit` when a savepoint is released as well as on the outer commit. `TranslationStoredEvents` opens a savepoint per subscriber, so an earlier item's replaced object can be deleted while the outer transaction is still open. If the outer transaction then rolls back, the index row points at a deleted object. That breaks INV-4 (no pointer without a blob). The defect predates S6c, and S6c did not change this path.
2. **A failed search write is logged, not raised.** `TranslationStoredEvents._call` catches every `Exception` and logs it. A subscriber that cannot write its object (`ObjectStoreError`) leaves the search row stale, and only the log shows it. D-24 requires the failure to hand the task back, not to hide it.

## Read first

- `apps/api/app/features/translation/adapters/deferred.py`: `AfterCommitDeletes`. `_run` is the after-commit handler; `_drop` is the after-rollback handler.
- `apps/api/app/features/translation/services/events.py`: `TranslationStoredEvents._call` and its `begin_nested` savepoint.
- `apps/api/app/features/translation/services/translation.py` and `snapshot_outcomes.py`: the two callers of `AfterCommitDeletes`.
- The SQLAlchemy 2.0 session documentation for `after_commit` and nested transactions. Confirm the behaviour with a test before relying on it.

## Behaviour

1. **Deletes after the outermost commit only (D-24).** A replaced object is deleted only after the outer transaction commits. A savepoint release does not trigger the delete. A rollback of the outer transaction deletes nothing.
2. **Subscriber store failures propagate (D-24).** An `ObjectStoreError` raised by a subscriber propagates out of `TranslationStoredEvents`, so the request fails and the outer transaction rolls back. A failed search write leaves no stored translation and no stale search row.
3. **Other subscriber exceptions keep their current behaviour.** They are logged and rolled back to the savepoint, as before. This is the chief of staff's default; the owner has not decided it. The test pins it.

## Red

Write both tests of each pair before any production change. Confirm each fails for the right reason.

| Pair | Test | Asserts |
|---|---|---|
| Deletes, happy | `test_replaced_object_is_deleted_after_the_outer_commit` | After a committed replacement, the old object is gone and the index row points at the new one. |
| Deletes, negative | `test_replaced_object_survives_an_outer_rollback_after_a_savepoint_release` | A savepoint is released, then the outer transaction rolls back. The old object still exists, and the index row still points at it. Expected red: the object is gone. |
| Subscriber, happy | `test_subscriber_write_succeeds_and_the_search_row_is_current` | A subscriber that writes succeeds; the search row carries the new text. |
| Subscriber, negative | `test_subscriber_store_failure_fails_the_request_and_stores_nothing` | A subscriber raising `ObjectStoreUnavailableError` makes the request fail. The translation row is not stored, and no stale search row is left. Expected red: the request succeeds and the failure is only logged. |

Also add one test that a non-store subscriber exception is still logged, not raised (the chief of staff's default in point 3). It should pass before the change and after it.

Put the deletes tests in `apps/api/tests/test_translation_deferred_deletes.py` and the subscriber tests in `apps/api/tests/test_translation_stored_events.py`. Use a private database name.

## Green

- In `AfterCommitDeletes`, run the queued deletes only when the outermost transaction commits. Keep the rollback handler.
- In `TranslationStoredEvents._call`, re-raise `ObjectStoreError` after the savepoint rolls back. Keep the log line for other exceptions.

## Refactor

The containing units are `AfterCommitDeletes` and `TranslationStoredEvents`. Check each against `refactor-step.md`: one nesting level, guard clauses, and no boolean flag that switches behaviour. Report the outcome.

## Do not edit

- The callers in `translation.py` and `snapshot_outcomes.py`, unless a red test proves a caller change is needed. If one is needed, stop and report it to the chief of staff first.
- Any file outside `touches`.

## Verification

```bash
cd apps/api && PYTHONPATH=. REQUIRE_DB=1 DATABASE_URL=<private-database> .venv/bin/python -m pytest \
  tests/test_translation_deferred_deletes.py tests/test_translation_stored_events.py tests/test_static_fail_closed.py -q
```

Then the local gate, from the worktree root: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`, with the exit code appended to the log.

## Refactor report

Filled in by the implementer.
