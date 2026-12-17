---
name: Chapter S1 - Static content store and pointer type
overview: "One content-addressed store and pointer type serve every static payload, and the translation and snapshot stores reuse its hash, key and error code."
id: S1
depends_on: []
touches:
  - apps/api/app/shared/static_content/
  - apps/api/app/features/translation/adapters/translation_store.py
  - apps/api/app/features/translation/adapters/snapshot_store.py
  - apps/api/tests/test_static_content_store.py
execution: chapter-implementer
isProject: false
---

# S1 - Static content store and pointer type

**Depends on:** none · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S1, the API has one `StaticContentStore` over the `ObjectStore` port. It puts a JSON payload under the content-addressed key `{kind}/v1/{entity}/{sha256}.json` and returns a pointer. `TranslationStore` and `SnapshotStore` use the shared hash, key and error code. No product route changes in S1.

## Read first

- `00-architecture.md`: Decided (key layout, write order, cap behaviour), and Invariants INV-3, INV-5, INV-8.
- `01-rollout.md`: Per-chapter gate.
- `apps/api/app/shared/object_store/port.py`, `memory.py` and `metered.py`: the port, the in-memory fake and the metered wrapper.
- `apps/api/app/features/translation/adapters/translation_store.py` and `snapshot_store.py`: the two stores whose shared code moves.

## Coordination scope

**Add:**

- `apps/api/app/shared/static_content/__init__.py`, `pointer.py`, `keys.py`, `errors.py` and `store.py`. Keep each file under about 100 lines.
- `apps/api/tests/test_static_content_store.py`.

**Edit:**

- `apps/api/app/features/translation/adapters/translation_store.py`: delegate hash, key and error code to the shared package.
- `apps/api/app/features/translation/adapters/snapshot_store.py`: the same.

**Do not edit:**

- `apps/api/app/shared/object_store/`. The port, the in-memory store and the metered wrapper stay as they are.
- `apps/api/alembic/`. S1 adds no migration.

## Work items

1. **Red.** Write both tests in `test_static_content_store.py`:
   - Happy: `test_static_store_round_trips_payload_under_content_key`. Put a JSON payload, then get it. The payload is equal, and the key is `{kind}/v1/{entity}/{sha256}.json`.
   - Negative: `test_static_store_rejects_object_whose_hash_differs_from_pointer`. A stored object whose hash differs from the pointer raises `StaticContentInvalidError`.
   - Negative: `test_unconfigured_static_store_raises_unavailable_and_writes_nothing`. An unconfigured store raises `ObjectStoreUnavailableError`, and the in-memory store holds no object afterwards.
   - Run `pytest` on the file. Confirm that all three fail with `ImportError` or a missing attribute, and not with a typo.
2. **Green.** Add the package. `pointer.py` defines the pointer type with `storage_key`, `content_sha256` and `size_bytes`. `keys.py` builds the key. `store.py` holds `StaticContentStore`, which hashes, checks, puts and gets. Make the three tests pass with no extra behaviour.
3. **Refactor.** Remove the duplicated hash, key and error code from `TranslationStore` and `SnapshotStore`. These are the containing classes. Three stores now share one contract, which is past the rule of three. The adapters keep their public method names, so their callers do not change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Put and get under the content key | `test_static_store_round_trips_payload_under_content_key` | `test_static_store_rejects_object_whose_hash_differs_from_pointer` |
| Unconfigured store | Not applicable | `test_unconfigured_static_store_raises_unavailable_and_writes_nothing` |
| Existing adapters still pass | Existing `translation_store` and `snapshot_store` tests pass unchanged | Not applicable |

## Review gate

- Both loops have a happy and a negative test that fail before the green change and pass after it.
- `TranslationStore` and `SnapshotStore` hold no hash, key or error code of their own.
- `ruff`, `mypy` and the existing translation and snapshot tests pass.
- Each new file is under about 100 lines, and every public name has a docstring (`docstrings` rule).

## Out of scope

- Any product route that writes a payload. S2 to S7 own those.
- The sweep, cache and retention. S11 owns them.

## Verification

```bash
# Run from the repository root.
cd apps/api && PYTHONPATH=. REQUIRE_DB=0 uv run pytest tests/test_static_content_store.py tests/ -k "translation_store or snapshot_store or static_content" -q
cd ../.. && ./ci.sh
```

Expected: the first command reports the three new tests and the existing adapter tests as passed. `./ci.sh` exits 0.

## Refactor report

Smell scan (refactoring skill, phase 1) of `TranslationStore` and `SnapshotStore`:

| smell | evidence | chosen refactoring | action |
| --- | --- | --- | --- |
| Duplicated Code | `write()` in both adapters repeats the hash, key, put and result sequence | Extract Function: `StaticContentStore.put_bytes` | apply (R1, R2) |
| Duplicated constant | `CONTENT_TYPE = "application/json"` in both adapter modules | Replace with `JSON_CONTENT_TYPE` | apply (R1, R2) |
| Speculative wrapper | `snapshot_object_key` has one caller and no importer | Inline Function | apply (R2) |
| Data Clumps | `key`, `content_sha256` and `size_bytes` are copied from the pointer into `StoredObject` in both adapters | none in scope: a shared mapping belongs in `translation_payload.py`, which is not in the touches list | observed |
| Dead code | `object_key` and `KEY_PREFIX` in `translation_payload.py` have no caller after R1 and R2 | none in scope: the file is not in the touches list | observed |
| Duplicated canonicalisation | `TranslationPayload` and `SnapshotPayload` each repeat the `json.dumps` call that `canonical_json` defines | none in scope: the chapter names the hash, key and error code only | observed |

Smells found: Duplicated Code, Duplicated constant, Speculative wrapper. Refactorings applied: Extract Function, Replace with shared constant, Inline Function. Narrow suite green after each step.

- R1: `TranslationStore.write` delegates to `StaticContentStore.put_bytes`. The `CONTENT_TYPE` constant and the `object_key` import are removed.
- R2: `SnapshotStore` delegates the same way. `snapshot_object_key` is inlined into `write`. The `hashlib`, `KEY_PREFIX` and `require_store` imports are removed.

Helper extracted into the shared package: `StaticContentStore.put_bytes`, in `apps/api/app/shared/static_content/store.py`. The adapters keep their public names: `TranslationStore.write`, `read` and `delete`, and `SnapshotStore.write`.

Branch count per containing class (decision arms: `if`, `elif`, `else`, `match`, `case`, `except`):

- `TranslationStore`: 1 before (the `except ObjectNotFoundError` arm in `read`), 1 after.
- `SnapshotStore`: 0 before, 0 after.

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s1`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
