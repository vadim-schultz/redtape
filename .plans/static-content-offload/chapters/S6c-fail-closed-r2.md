---
name: Chapter S6c - Fail closed on an R2 outage
overview: "The search refresh and translation completion stop on a store failure instead of writing a degraded row or dropping the task."
id: S6c
depends_on: [S5, S6b]
touches:
  - apps/api/app/features/search/services/search.py
  - apps/api/app/features/search/services/translation_subscriber.py
  - apps/api/app/features/translation/services/translation.py
  - apps/api/app/features/translation/services/snapshot_outcomes.py
  - apps/api/tests/test_static_fail_closed.py
execution: chapter-implementer
isProject: false
---

# S6c - Fail closed on an R2 outage

**Depends on:** S5, S6b · **Plan:** `gaps-and-decisions.md` D-22, D-23, D-24 · **Rollout:** `01-rollout.md`

## Goal

When R2 is unavailable, a write must fail and leave no partial state. The search refresh must not write a row without its excerpt, because that row would have a new hash and stay degraded until the next change. Translation completion must hand the task back on any `ObjectStoreError`, not only on `ObjectStoreUnavailableError`, so a missing bundle object is never dropped.

Readers that only show text are out of scope. D-19 and D-21 still apply to them.

## Read first

- `apps/api/app/features/search/services/search.py`: `refresh` and `refresh_locale` read excerpts through `bundled_excerpts`, which is lenient.
- `apps/api/app/features/discovery/services/excerpt_stored.py`: `required_excerpts` is the strict reader. Use it for writes.
- `apps/api/app/features/translation/services/translation.py`: `_complete_candidate` and `_hand_back` catch `ObjectStoreUnavailableError` in two places.
- `apps/api/app/features/translation/services/snapshot_outcomes.py`: the same catch, for snapshot completion.
- `apps/api/app/features/search/services/translation_subscriber.py`: the stored-event subscriber calls the refresh. Check what it does when the refresh raises.
- `apps/api/tests/test_static_excerpt_readers.py`: the S6b residual-reader tests, for the pattern.

## Behaviour

1. **Search refresh (D-22).** `refresh` and `refresh_locale` read with the strict reader. An unavailable or unreadable bundle raises, and the search row keeps its previous text and hash. The write request answers 503 and writes no mention rows.
2. **Completion hand-back (D-24).** `_complete_candidate` and the snapshot completion hand the task back on any `ObjectStoreError`. A missing bundle object (`ObjectNotFoundError`) is a hand-back, not an escaping exception.
3. **Mention POST (D-23).** Already pinned by the S6b round-2 test `test_unavailable_store_on_read_refuses_the_mention_write_with_no_task`. Do not change it.

## Red

Write both tests of each pair before any production change. Confirm each fails for the right reason.

| Pair | Test | Asserts |
|---|---|---|
| Search, happy | `test_refresh_writes_the_row_with_its_excerpt_when_r2_is_up` | With R2 readable, the search row carries the excerpt text and the new hash. |
| Search, negative | `test_refresh_fails_closed_and_keeps_the_row_when_r2_is_down` | With R2 down, the refresh raises `ObjectStoreUnavailableError`, the row keeps its old text and hash, and the mention request answers 503 with no mention rows written. |
| Completion, happy | `test_completion_finishes_the_task_when_the_bundle_reads` | With a readable bundle, the task completes. This is the existing behaviour, so it must stay green. |
| Completion, negative | `test_completion_hands_back_on_a_missing_bundle_object` | With the bundle object missing (`ObjectNotFoundError`), the task is handed back, no completion is written, and no exception escapes. |

Put the new tests in `apps/api/tests/test_static_fail_closed.py`. Use a private database name, never the shared one.

## Green

- Switch the two refresh reads to `required_excerpts`.
- Make the hand-back catch `ObjectStoreError`, in `_complete_candidate` and in the snapshot path.
- Make the subscriber's behaviour on a failed refresh explicit, and test it. It must not swallow the error silently.

## Refactor

The containing class is `TranslationCompletion` (or its equivalent in `translation.py`). The two `except` blocks that hand back should become one named helper. The audit checklist in `refactor-step.md` applies to the whole class.

## Do not edit

- `apps/api/app/shared/static_content/` (S1).
- The S6 writer (`excerpt_bundle.py` write side) and the S10 guard test.
- The S9 backfill scripts (S9b owns them).
- Any file outside `touches`.

## Verification

```bash
cd apps/api && PYTHONPATH=. REQUIRE_DB=1 DATABASE_URL=<private-database> .venv/bin/python -m pytest \
  tests/test_static_fail_closed.py tests/test_static_excerpt_readers.py tests/test_candidates_translation_api.py -q
```

Then the local gate, from the worktree root: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`, with the exit code appended to the log.

## Refactor report

Filled in by the implementer.
