---
name: Chapter D5 - task queue and machine API
overview: "Adds the resolution_task queue, enqueued on embedding completion, with machine routes for claim, complete and summary, and verdicts validated as a discriminated union."
id: D5
depends_on: [D4]
touches:
  - apps/api/app/features/resolution/controllers/
  - apps/api/app/features/resolution/router.py
  - apps/api/app/features/resolution/services/queue.py
  - apps/api/app/schema/resolution/
  - apps/api/tests/features/resolution/controllers/
  - apps/api/app/features/search/repositories/leased_queue.py
  - apps/api/app/features/search/services/
  - apps/api/app/main.py
  - apps/api/tests/fixtures/discovery_machine_contract.json
  - apps/web/src/test/contract/openapi.schemas.json
execution: chapter-implementer
isProject: false
---

# D5 - task queue and machine API

**Depends on:** D4 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D5, the machine API serves `claim`, `complete` and `summary` for `resolution_task`. Embedding completion enqueues one open task for each candidate. A verdict is validated as a discriminated union before it changes state.

## Read first

- 00-architecture.md: Decided, Data model (`resolution_task`) and Pipeline. Read invariants I8 and I9, and decision D-10.
- 01-rollout.md: Loop settings and the per-chapter gate.
- The existing `LeasedQueue` in `apps/api/app/features/search/repositories/leased_queue.py` and the `task_settle` helper. Read them before you change the type variable.

## Coordination scope

**Add:**

- `apps/api/app/features/resolution/controllers/` (new)
- `apps/api/app/features/resolution/router.py` (new)
- `apps/api/app/features/resolution/services/queue.py` (new)
- `apps/api/app/schema/resolution/` (new)
- `apps/api/tests/features/resolution/controllers/` (new tests)

**Edit:**

- `apps/api/app/features/search/repositories/leased_queue.py`: the type variable only. Add `ResolutionTask` to it.
- `apps/api/app/features/search/services/`: one new subscriber hook beside `translation_subscriber.py`.
- `apps/api/app/main.py`: register the resolution router.
- `apps/api/tests/fixtures/discovery_machine_contract.json` and `apps/web/src/test/contract/openapi.schemas.json`: additive changes only, from the export scripts.

**Do not edit:**

- `apps/api/app/features/search/repositories/retrieval.py`, `fusion.py` and `features/search/domain/`. D10 owns them in the same batch.
- `apps/api/app/features/documents/`.

## Work items

1. **Loop 1: enqueue on embedding completion.**
   - Red, happy: `test_embedding_completion_enqueues_one_open_task`.
   - Red, negative: `test_duplicate_enqueue_is_idempotent`. Only one open task exists for each `(candidate_id, kind)`.
   - Green: add `ResolutionTask` to the `LeasedQueue` type variable. The subscriber hook calls the enqueue service through a port. The port is defined where it is used, and a DI provider wires it.
   - Refactor: the settle step shares `task_settle` with the other queues.
2. **Loop 2: claim and lease.**
   - Red, happy: `test_claim_leases_a_packet`.
   - Red, negative: `test_expired_lease_cannot_complete`.
   - Green: `claim` returns a packet with a lease. `complete` checks the lease before it changes state.
   - Refactor: keep the lease check in one function.
3. **Loop 3: verdict.**
   - Red, happy: `test_accept_verdict_applies_membership`.
   - Red, negative: `test_verdict_naming_a_document_outside_the_packet_is_rejected_with_no_state_change`.
   - Green: the verdict is a discriminated union with the variants `accept`, `new` and `abstain`. Validate it with `TypeAdapter`.
   - Refactor: one handler for each variant, chosen by a dispatch map.
4. **Loop 4: enqueue all and access.**
   - Red, happy: `test_enqueue_all_creates_one_task_per_candidate`. This is a service function. D6 adds the CLI that calls it.
   - Red, negative: `test_missing_machine_key_is_forbidden`. The request returns 403 and creates no task.
   - Green: the service function enqueues every candidate. The machine routes check the machine key before they run.
   - Refactor: keep the key check in one dependency.

After the routes change, regenerate the machine fixture with `apps/api/scripts/export_machine_contract.py`. Check that the diff only adds keys.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Enqueue | `test_embedding_completion_enqueues_one_open_task` | `test_duplicate_enqueue_is_idempotent` |
| Lease | `test_claim_leases_a_packet` | `test_expired_lease_cannot_complete` |
| Verdict | `test_accept_verdict_applies_membership` | `test_verdict_naming_a_document_outside_the_packet_is_rejected_with_no_state_change` |
| Enqueue all and access | `test_enqueue_all_creates_one_task_per_candidate` | `test_missing_machine_key_is_forbidden` |
| Contract | The machine fixture diff only adds keys. | Any removed key fails the check below. |

## Review gate

- The search changes are the type variable and the new hook only.
- A rejected verdict leaves every table unchanged.
- The machine fixture and the OpenAPI snapshot diffs are additive.
- `./ci.sh` exits 0.

## Out of scope

- The worker and the LLM. D6 owns them.
- Search retrieval changes. D10 owns them.

## Verification

```bash
# Run from the repository root.
(cd apps/api && uv run pytest tests/features/resolution/controllers -q)
(cd apps/api && uv run python scripts/export_machine_contract.py)
git diff -- apps/api/tests/fixtures/discovery_machine_contract.json | grep '^-' | grep -v '^---' || echo "additive only"
./ci.sh
```

Expected: the controller tests pass. The grep prints "additive only". `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d5`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
