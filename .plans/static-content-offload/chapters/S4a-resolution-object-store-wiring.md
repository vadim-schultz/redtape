---
name: Chapter S4a - Object store wiring for the resolution pass
overview: "The resolution pass receives the metered object store through the Litestar dependency map, as discovery and candidates do, so S4 can write decision blobs through the meter. No behaviour changes."
id: S4a
depends_on: [S1]
touches:
  - apps/api/app/features/resolution/dependencies.py
  - apps/api/app/features/resolution/router.py
  - apps/api/app/features/resolution/services/resolver.py
  - apps/api/app/features/resolution/services/queue.py
  - apps/api/tests/features/resolution/
  - apps/api/tests/test_resolution_object_store_wiring.py
execution: chapter-implementer
isProject: false
---

# S4a - Object store wiring for the resolution pass

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S4a, the resolution pass receives the metered object store through the Litestar dependency map, the same way discovery and candidates do. `provide_candidate_resolver` takes the store and hands it to `CandidateResolver`. Nothing reads or writes R2 yet, and no behaviour changes. S4 uses the store to write decision blobs. A default store would bypass the meter, which the cap behaviour in the architecture forbids.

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

**Edit:**

- `apps/api/app/features/resolution/dependencies.py`: add the `object_store` entry, using the same metered provider that discovery uses.
- `apps/api/app/features/resolution/router.py`: `provide_candidate_resolver` takes `object_store` as a parameter.
- `apps/api/app/features/resolution/services/resolver.py`: `CandidateResolver` takes the store in its constructor and keeps it. The parameter has no default, so no call site gets a silent store.
- `apps/api/app/features/resolution/services/queue.py`: only where `ResolutionQueue` builds a resolver or must pass the store through. Keep the change to wiring.
- Resolution tests under `apps/api/tests/features/resolution/` that build `CandidateResolver` or `ResolutionQueue` directly. The support modules `controllers/support.py` (`make_queue`) and `services/support.py` (`make_resolver`) pass an `InMemoryObjectStore()`. Change constructor arguments only. Do not change any assertion.

**Do not edit:**

- `apps/api/app/features/resolution/services/apply.py` and `decisions.py`. S4 owns them.
- `apps/api/app/shared/object_store/`. Use it as it is.
- `apps/api/alembic/`. S4a adds no migration.

## Work items

1. **Red.** Write two tests in `test_resolution_object_store_wiring.py`:
   - Happy: `test_candidate_resolver_provider_receives_object_store`. Calling `provide_candidate_resolver` with an in-memory store returns a resolver that holds that same store instance. Red: the provider takes no store, so the call fails with `TypeError`.
   - Negative: `test_candidate_resolver_provider_without_store_raises_unavailable`. When the store is `None`, the provider raises `ObjectStoreUnavailableError`. It does not return a resolver with a default store. Red: the provider returns a resolver instead of raising.
   Run the file and confirm that both tests fail for the missing behaviour.
2. **Green.** Add the dependency entry. Add the `object_store` parameter to the provider. Add the constructor argument to `CandidateResolver`. Make the two tests pass. The existing resolution tests pass with only constructor arguments changed in the helpers.
3. **Refactor.** Walk the audit checklist over `router.py` and `resolver.py`, the containing modules. Check the dependency map for repeated entries. Extract a helper only if the audit finds one. Re-run the tests after each change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Resolver provider | `test_candidate_resolver_provider_receives_object_store` | `test_candidate_resolver_provider_without_store_raises_unavailable` |
| Existing resolution tests | Pass unchanged, except constructor arguments in the helpers | Not applicable |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- No default store exists in the resolution feature. `InMemoryObjectStore(` appears in no file under `apps/api/app/features/resolution/`.
- The diff of the existing resolution tests changes only constructor arguments.
- `./ci.sh` passes, including the single-head migration check.

## Out of scope

- Writing or reading a decision blob. S4 owns it.
- Storing the verdict. S4 owns the threading in `queue.py`.
- The pointer columns. S4 owns them.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. uv run pytest tests/test_resolution_object_store_wiring.py tests/features/resolution -q
cd ../.. && flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow run passes, and the gate exits 0.

## Refactor report

Status: not run. The refactor step runs on green, and the branch is not green (see the blockers in the implementer report).

- `router.py`: 67 lines before, 75 after. Branch arms: 0 before, 0 after. The provider gained one parameter and one `require_store` call. Smells found: none. No helper extracted.
- `resolver.py`: 94 lines before, 97 after. Branch arms (`if`, `elif`, `else` lines): 4 before, 4 after. The constructor gained one keyword collaborator.
- Smell, `CandidateResolver.__init__`: six keyword-only collaborators (was five). The rule for more than three arguments calls for a typed dataclass. Chosen refactoring: group the collaborators in one frozen dataclass. Not applied, because it changes every constructor call site and must run on green.
- Smell, `resolver.py`: 97 lines in one module, at the module size guideline. Not changed. It is outside the wiring scope.

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s4a`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch with the `flock` command above. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
