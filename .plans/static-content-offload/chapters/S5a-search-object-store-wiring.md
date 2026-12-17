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

## Refactor report

_Filled in by the implementer: the branch count of `search.py` before and after, and any helper extracted._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s5a`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch with the `flock` command above. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
