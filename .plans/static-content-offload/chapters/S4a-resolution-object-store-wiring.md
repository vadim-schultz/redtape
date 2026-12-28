---
name: Chapter S4a - Object store wiring for the resolution pass
overview: "The resolution pass receives the metered object store through the Litestar dependency map, as discovery and candidates do, so S4 can write decision blobs through the meter. One behaviour change: with no store configured, the resolution routes answer 503."
id: S4a
depends_on: [S1]
touches:
  - apps/api/app/features/resolution/dependencies.py
  - apps/api/app/features/resolution/router.py
  - apps/api/app/features/resolution/services/resolver.py
  - apps/api/app/features/resolution/services/queue.py
  - apps/api/scripts/resolve_enqueue_all.py
  - apps/api/tests/features/resolution/
  - apps/api/tests/test_resolution_object_store_wiring.py
  - apps/api/tests/scripts/test_resolve_enqueue_all.py
  - apps/api/tests/test_embedding_machine_api.py
execution: chapter-implementer
isProject: false
---

# S4a - Object store wiring for the resolution pass

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S4a, the resolution pass receives the metered object store through the Litestar dependency map, the same way discovery and candidates do. `provide_candidate_resolver` takes the store and hands it to `CandidateResolver`. Nothing reads or writes R2 yet. The one behaviour change is a 503 when no store is configured, listed under Behaviour change. S4 uses the store to write decision blobs. A default store would bypass the meter, which the cap behaviour in the architecture forbids.

## Read first

- `00-architecture.md`: Decided (cap behaviour, only the API writes R2), Invariants INV-2 and INV-8.
- `01-rollout.md`: Parallel batches, Per-chapter gate.
- `apps/api/app/features/discovery/dependencies.py`: the `object_store` entry in the dependency map. This is the pattern to copy.
- `apps/api/app/features/resolution/dependencies.py` and `router.py`: the resolution dependency map and the two providers.
- `apps/api/app/shared/object_store/metered.py` and `provider.py`: the metered store and its provider.
- Project convention: cross-feature collaborators come through a Litestar DI provider, not a direct import.

## Coordination scope

**Add:**

- `apps/api/tests/test_resolution_object_store_wiring.py`.
- `apps/api/tests/scripts/test_resolve_enqueue_all.py`: two new tests for the enqueue script, with and without a configured store. The file already holds two script tests, and they get the same stub.

**Edit:**

- `apps/api/app/features/resolution/dependencies.py`: add the `object_store` entry, using the same metered provider that discovery uses. The metered provider needs the discovery budget service and repository, so those two entries are added too.
- `apps/api/app/features/resolution/router.py`: `provide_candidate_resolver` takes `object_store` as a parameter.
- `apps/api/app/features/resolution/services/resolver.py`: `CandidateResolver` takes its collaborators, including the store, as one typed dataclass, `ResolverCollaborators`. The store has no default, so no call site gets a silent store.
- `apps/api/app/features/resolution/services/queue.py`: only where `ResolutionQueue` builds a resolver or must pass the store through. Keep the change to wiring.
- `apps/api/scripts/resolve_enqueue_all.py`: the store comes from the discovery provider and budget meter, as the routes use it, and is passed to `provide_candidate_resolver`. No default store, and no hard-coded `None`. Added to the touches by the chief of staff (blocker 1).
- Resolution tests under `apps/api/tests/features/resolution/` that build `CandidateResolver` or `ResolutionQueue` directly. The support modules `controllers/support.py` (`make_queue`) and `services/support.py` (`make_resolver`) pass an `InMemoryObjectStore()`. Change constructor arguments only. Do not change any assertion. The three tests that answer 503 without a store get one monkeypatch each, as the review gate states.

**Do not edit:**

- `apps/api/app/features/resolution/services/apply.py` and `decisions.py`. S4 owns them.
- `apps/api/app/shared/object_store/`. Use it as it is.
- `apps/api/alembic/`. S4a adds no migration.

## Work items

1. **Red.** Write two tests in `test_resolution_object_store_wiring.py`:
   - Happy: `test_candidate_resolver_provider_receives_object_store`. Calling `provide_candidate_resolver` with an in-memory store returns a resolver that holds that same store instance.
   - Negative: `test_candidate_resolver_provider_without_store_raises_unavailable`. When the store is `None`, the provider raises `ObjectStoreUnavailableError`. It does not return a resolver with a default store.
   Run the file and confirm that both tests fail for the missing behaviour.
   **Red reason, as observed (deviation):** both tests fail with `TypeError`, because the provider has no `object_store` parameter yet, so the call fails before it can return a resolver. The earlier wording, "the provider returns a resolver instead of raising", did not match the run. The missing parameter is the missing behaviour, and the negative test can pass only after the provider raises `ObjectStoreUnavailableError`.
2. **Green.** Add the dependency entries. Add the `object_store` parameter to the provider. Add the store to `CandidateResolver`. Make the two tests pass. The existing resolution tests pass with only constructor arguments changed in the helpers, plus the three monkeypatches in the review gate.
3. **Script, red.** Write two tests in `tests/scripts/test_resolve_enqueue_all.py` for `run_enqueue_all`:
   - Happy: `test_enqueue_all_runs_with_a_configured_store`. With a configured store, the run enqueues the embedded candidate and returns its counts.
   - Negative: `test_enqueue_all_without_a_store_raises_and_enqueues_nothing`. With no store, the run raises `ObjectStoreUnavailableError` and creates no resolution task.
   Run them and confirm that both fail for the missing behaviour.
4. **Script, green.** The script builds its store through the discovery provider and budget meter, as the routes do, and passes it to `provide_candidate_resolver`. Make the two script tests pass.
5. **Refactor.** Walk the audit checklist over `router.py` and `resolver.py`, the containing modules. The finding on `CandidateResolver.__init__` (six keyword collaborators, more than three arguments) is applied: the collaborators become the typed dataclass `ResolverCollaborators` in `services/resolver.py`. The provider, `make_resolver` and the script use it. Behaviour does not change. Re-run the tests after each change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Resolver provider | `test_candidate_resolver_provider_receives_object_store` | `test_candidate_resolver_provider_without_store_raises_unavailable` |
| Enqueue script | `test_enqueue_all_runs_with_a_configured_store` | `test_enqueue_all_without_a_store_raises_and_enqueues_nothing` |
| Existing resolution tests | Pass with constructor arguments and the three monkeypatches | Not applicable |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- No default store exists in the resolution feature. `InMemoryObjectStore(` appears in no file under `apps/api/app/features/resolution/`.
- The diff of the existing resolution tests changes only constructor arguments, plus one `monkeypatch.setattr` of `app.features.discovery.dependencies.get_object_store` in each of the three tests that answer 503 without a store: `test_claim_over_http_returns_the_packet` (`controllers/test_routes.py`), `test_completion_route_enqueues_one_open_resolution_task` and `test_second_completion_at_the_same_text_enqueues_nothing_new` (`controllers/test_embedding_hook.py`). The monkeypatch returns an in-memory store under the ledger meter, as the discovery tests do. No other change to those tests.
- Beyond the three named tests (chief of staff to confirm): the two existing script tests in `tests/scripts/test_resolve_enqueue_all.py`, `test_enqueue_all_script_creates_one_task_per_embedded_candidate` and `test_enqueue_all_script_run_twice_creates_no_duplicates`, get the same one-line stub. The script now needs a store, so without it they raise. Each test changes only its signature and that one call.
- `./ci.sh` passes, including the single-head migration check.

## Out of scope

- Writing or reading a decision blob. S4 owns it.
- Storing the verdict. S4 owns the threading in `queue.py`.
- The pointer columns. S4 owns them.

## Behaviour change

With no object store configured, `provide_candidate_resolver` raises `ObjectStoreUnavailableError`, and the app answers 503 Service Unavailable. Nothing is written. The routes that build the resolver answer 503:

- `POST /api/v1/discovery/machine/resolution/claim`
- `POST /api/v1/discovery/machine/resolution/complete`
- `POST /api/v1/discovery/machine/embeddings/complete`, which enqueues resolution when a vector is stored.

This is the one behaviour change in S4a. There is no dev fallback. The owner must confirm that R2 is configured before R1 deploys.

## Decisions

Recorded by the chief of staff for S4a:

- Blocker 1: `apps/api/scripts/resolve_enqueue_all.py` is in the touches. Its store comes from the discovery provider and budget meter, as the routes use it.
- Blocker 2: the three named tests get one monkeypatch each, as the review gate states. Nothing else in them changes.
- Blocker 3: the 503 is the one behaviour change, listed above.
- Refactor: `CandidateResolver` takes one typed dataclass, `ResolverCollaborators`. The six collaborators are the same. Behaviour does not change.
- Red deviation: see work item 1.
- Gate fix: `apps/api/tests/test_embedding_machine_api.py` is in the touches. Its three complete-route tests get the same `stub_object_store` helper. The complete route builds the resolver, so its fixtures, which configure no store, got 503 instead of 200 or 422.

## Findings

- The first full gate, on `d91d5e40`, exited 1 with three failures in `tests/test_embedding_machine_api.py`. The cause is the accepted 503 with no store configured. The fixtures were fixed, and the route was not changed.
- Ordering: with no store configured, the 503 answers before body validation. `test_complete_refuses_more_than_fifty_items` sent 51 items and got 503, not 422. With the stub, the same request answers 422. A malformed body therefore gets 503 when storage is not configured. This follows from the accepted 503 decision.
- That gate run stopped at the API stage, because `ci.sh` exits at its first failing step. The web, actions and discovery-ingest stages did not run on `d91d5e40`. They must run in the next full gate.
- Gate on `3f0c54ab` passed with `gate_exit=0`. The API stage reported 2740 passed, 29 skipped and 2 xfailed. The web stage reported 1109 passed. The actions stage reported 60 passed. The discovery-ingest stage reported 2833 passed.
- Loop merge: `feat/static-content-offload` at `d169f123` (the S5 merge `58350eaf` and one later docs commit) was merged into this branch with `git merge --no-ff`. The merge commit is `25454f0e`. A tree-only preview showed one conflict, in `apps/api/tests/features/resolution/controllers/test_embedding_hook.py`.
- Resolution of that conflict: the two hook route tests request `search_route_store` after `client`, as S5 requires. Their `monkeypatch` parameter and the `stub_object_store` call were removed. S5's fixture already patches the same `get_object_store` target with the shared search store. A stub call in the test body runs after the fixture, so it replaces that store with an empty one. The claim route then answers 500, because it cannot read the blobs the test wrote. The helper `stub_object_store` stays for the resolution route tests that do not request `search_route_store`. This is a deviation from "keep both", decided here for the chief to confirm.
- `apps/api/tests/test_embedding_machine_api.py` takes S5's version in the merge. S5 applies `search_route_store` to the whole module through `pytestmark`, which covers the three complete-route tests. The per-test stub from `fc31b3a5` was redundant there, and it would have had the same override effect.
- A narrow database created before the merge kept the old schema, because `create_all` does not alter existing tables. It was dropped and recreated. The failures it caused were not code defects.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. uv run pytest tests/test_resolution_object_store_wiring.py tests/scripts/test_resolve_enqueue_all.py tests/features/resolution -q
cd ../.. && flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow run passes, and the gate exits 0.

## Refactor report

Status: applied on green. The narrow suite passed, 142 of 142, after the change, and mypy on `app scripts` exited 0.

- `router.py`: 67 lines at the base, 77 at head. Branch arms (`if`, `elif`, `else`, `match`, `case`): 0 at the base, 0 at head. Smells found: none. The provider builds the collaborators dataclass and calls `require_store`. No helper extracted.
- `resolver.py`: 94 lines at the base, 101 at head. Branch arms: 3 at the base, 3 at head.
- Smell, `CandidateResolver.__init__`: six keyword-only collaborators, more than three arguments. The base had five, and S4a added one. Applied: the collaborators are one frozen dataclass, `ResolverCollaborators`, in `services/resolver.py`. The constructor takes that dataclass, and the provider and `make_resolver` build it. Commit `b54c16dc`. Behaviour is unchanged.
- Smell, `resolver.py` module size: 101 lines, over the module guideline. Not split. The dataclass and the class are one coupled unit, so the split rule for independent types does not apply. Revisit if the module grows further.

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s4a`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch with the `flock` command above. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
