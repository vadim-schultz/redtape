---
name: Chapter S5a - Object store wiring for search text
overview: "The search text service receives the metered object store from its callers, through the same dependency map that discovery and translation use, so S5 can write search text blobs through the meter. No behaviour changes."
id: S5a
depends_on: [S1]
touches:
  - apps/api/app/features/search/services/search.py
  - apps/api/app/features/search/services/translation_subscriber.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/app/features/translation/router.py
  - apps/api/scripts/backfill_search.py
  - apps/api/scripts/backfill_search_locale.py
  - apps/api/tests/conftest.py
  - apps/api/tests/search_support.py
  - apps/api/tests/test_search_text_object_store_wiring.py
  - apps/api/tests/test_backfill_search.py
  - apps/api/tests/test_backfill_search_locale.py
execution: chapter-implementer
isProject: false
---

# S5a - Object store wiring for search text

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S5a, `SearchTextService` takes the metered object store as a required argument. Its callers pass the store that the dependency map provides: the discovery candidate service, the translation-stored subscriber, and the two backfill scripts. Nothing writes or reads R2 yet, and no behaviour changes. S5 uses the store to write search text blobs. A missing store must fail closed, because a default store would bypass the meter (architecture, cap behaviour).

## Read first

- `00-architecture.md`: Decided (cap behaviour, only the API writes R2), Invariants INV-2 and INV-8.
- `01-rollout.md`: Parallel batches, Per-chapter gate.
- `apps/api/app/features/discovery/dependencies.py`: the `object_store` entry, which discovery already has. The candidate service provider is at about line 87.
- `apps/api/app/features/translation/router.py`: the translation-stored subscriber is registered here.
- Project convention: cross-feature collaborators come through a Litestar DI provider, not a direct import.

## Coordination scope

**Add:**

- `apps/api/tests/test_search_text_object_store_wiring.py`.

**Edit:**

- `apps/api/app/features/search/services/search.py`: `SearchTextService` takes `object_store` in its constructor and keeps it. `for_session` takes the store as a parameter. A `None` store raises `ObjectStoreUnavailableError`.
- `apps/api/app/features/search/services/translation_subscriber.py`: `refresh_search_text_on_stored` takes the store and passes it to the service.
- `apps/api/app/features/discovery/dependencies.py`: `provide_discovery_candidate_service` takes `object_store` from the existing metered entry.
- `apps/api/app/features/translation/router.py`: pass the store to the subscriber, from the dependency map.
- `apps/api/scripts/backfill_search.py` and `backfill_search_locale.py`: the call to `for_session` gets a store argument, built the way the scripts already build their session. Change nothing else. S9 owns the rest of these scripts.
- `apps/api/tests/conftest.py`: an `in_memory_object_store` fixture (INV-8: unit tests make no R2 call).
- `apps/api/tests/search_support.py`: the `search_service` helper passes the in-memory store. Tests that reach the service only through this helper need no change.
- Any other test that builds `SearchTextService` or calls `refresh_search_text_on_stored` directly, found by `grep -rn "SearchTextService\|refresh_search_text_on_stored" apps/api/tests`: constructor or argument changes only. No assertion changes.

**Do not edit:**

- `apps/api/app/shared/object_store/`. Use it as it is.
- `apps/api/app/features/search/repositories/` and `search/router.py`. S5 owns them.
- `apps/api/alembic/`. S5a adds no migration.

## Work items

1. **Red.** Write two tests in `test_search_text_object_store_wiring.py`:
   - Happy: `test_search_text_service_holds_the_object_store_it_is_given`. `SearchTextService.for_session(session, store)` returns a service that holds that same store instance. Red: `TypeError`, because `for_session` takes no store.
   - Negative: `test_search_text_service_without_store_raises_unavailable`. `SearchTextService.for_session(session, None)` raises `ObjectStoreUnavailableError`, and it does not return a service with a default store. Red: no error is raised.
   Run the file and confirm that both tests fail for the missing behaviour.
2. **Green.** Add the constructor argument and the parameter. Pass the store through the four callers and the two scripts. Add the fixture and the helper change. Make the two tests pass. The existing search tests pass with only argument changes.
3. **Refactor.** Walk the audit checklist over `search.py` and `translation_subscriber.py`, the containing modules. Check the branch count of `search.py`. Extract a helper only where the audit finds one. Re-run the tests after each change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Service holds the store | `test_search_text_service_holds_the_object_store_it_is_given` | `test_search_text_service_without_store_raises_unavailable` |
| Existing search tests | Pass with argument changes only | Not applicable |

## Review gate

- Both tests fail before the green change and pass after it.
- No default store exists in the search feature. `InMemoryObjectStore(` appears in no file under `apps/api/app/features/search/`.
- The diff of the existing tests changes only constructor and argument lines.
- The backfill scripts change only their `for_session` call.
- `./ci.sh` passes, including the single-head migration check.

## Out of scope

- Writing or reading search text blobs, and the pointer columns. S5 owns them.
- The embed claim's read path. S5 owns it.
- The backfill of existing rows. S9 owns it.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. uv run pytest tests/test_search_text_object_store_wiring.py tests/test_search_service.py tests/test_search_translated_retrieval.py -q
cd ../.. && flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow run passes, and the gate exits 0.

## Behaviour note

Decisions of the chief of staff, taken after the first implementer report. These rules apply to S5a.

- **Touches.** `apps/api/tests/test_backfill_search.py` is on the list. Its only change is the `_run` helper, which passes an in-memory store to `run_backfill`. `apps/api/tests/test_backfill_search_locale.py` is on the list for one negative-path test.
- **Signatures.** `SearchTextService.for_session(session, object_store)` requires the store. `run_backfill(session, store, options, headroom)` takes the store as its second argument.
- **No store: candidate recording (fail closed).** The service refuses a missing store, as in chapter S4a. The route `POST /api/v1/discovery/machine/candidates/mentions` answers 503, and it writes nothing. This is the only route that builds the candidate service. It is a write route. No read-only route builds it, because only the `record_mentions` handler requests `discovery_candidate_service`, and no provider requests it. The service is not made lazy.
- **No store: translation completion (unchanged).** `POST /api/v1/discovery/machine/translations/complete` answers 200 with per-item `unavailable` outcomes, and it writes nothing. The subscriber builds the search service inside each stored event, so the check runs only after a store write.
- **No store: locale backfill.** `scripts/backfill_search.py --locale <code>` prints the stop line `stopped=object_store_unavailable` and exits 0. It writes nothing. The entry point maps the missing-store error to the existing stop report.
- **Not decided: German backfill with no store.** `scripts/backfill_search.py` without `--locale` still raises `ObjectStoreUnavailableError` at start when no store is configured. This path differs from the locale path, and the chief of staff has not decided it.

## Gate note

- The local gate is the repo's `./ci.sh`, run unchanged with `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`.
- The script drops and recreates `redtape_pytest` and `redtape_migrations` on the compose `db` service. The chief of staff accepts those drops as part of the project gate. If Postgres refuses a drop because another session is connected, the gate fails. Save the log, report it, and stop. Do not change `ci.sh`.
- `./ci.sh` takes no arguments and has no `unit` stage. Any argument runs the full gate.
- The gate exit code is read from the saved log file, not from a pipe.

## Refactor report

- `search.py`: the branch count of decisions is 4 before and 4 after. Each decision has two arms. No helper was extracted.
- `scripts/backfill_search.py`: extracted `_object_store(session)`, which removes the store construction that `main` and `_backfill_locales` had duplicated, and `_run_locale(session, store, locale_options)`, which maps the missing-store error to the stop report.
- `translation_subscriber.py`: one function with one nested function. No change needed beyond the store argument.

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s5a`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch with the `flock` command above. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
