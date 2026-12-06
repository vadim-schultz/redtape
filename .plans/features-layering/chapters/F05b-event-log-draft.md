---
name: Chapter F05b - Event log draft DTO
overview: "Replaces the five-argument EventLogService.record with one frozen Pydantic draft. Behavior stays identical. The suggestion and voting callers build the draft."
id: F05b
depends_on: [F14]
touches:
  - apps/api/app/features/events/domain/
  - apps/api/app/features/events/service.py
  - apps/api/app/features/suggestions/services/suggestion.py
  - apps/api/app/features/suggestions/services/transitions.py
  - apps/api/app/features/voting/services/vote.py
  - apps/api/tests/test_suggestion_event_log.py
  - apps/api/tests/test_event_log_draft.py
execution: chapter-implementer
isProject: false
---

# F05b - Event log draft DTO

**Depends on:** F14 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Why this chapter exists

`EventLogService.record` takes five arguments: the suggestion id, the event type, `data`, `actor_user_id` and `actor_api_key_id`. The code-structure rule says a function with more than three arguments takes one typed model instead. The F05 chapter was a no-op, so the rule was never applied to this method. The user ruled on 2026-12-05 that this method gets a DTO. The chapter runs after F14 because its callers moved through F07 and F12 to F14.

## Goal

After F05b, `EventLogService.record` takes one argument: a frozen `SuggestionEventDraft`. The draft lives in `events/domain/`. It validates the event type and carries the fields. Every caller in `suggestions/` and `voting/` builds the draft. The stored rows and their order are unchanged (I5). The database constraint that forbids two actors on one event stays in the database, and it still rejects that input (no behavior change).

## Read first

- `apps/api/app/features/events/service.py`: `EventLogService.record` and `list_for`.
- `apps/api/app/features/events/repository.py`: `EventLogRepository.add` flushes the row.
- `apps/api/app/models/suggestion_event.py`: `EventType`, `SuggestionEvent`, and the check constraint `ck_suggestion_event_actor_exclusive`.
- The four call sites: `suggestions/services/suggestion.py` (`_log_submitted`), `suggestions/services/transitions.py` (`_promote_and_log`, `_log_status_change`), and `voting/services/vote.py` (`VoteService.cast`).
- `apps/api/tests/test_suggestion_event_log.py`: the round-trip test at line 55 and the public-method test, which must keep `{"record", "list_for"}`.
- A value type in an existing `domain/` package, for example `apps/api/app/features/candidates/domain/list_query.py`, for the module and docstring style.

## Coordination scope

**Add:**

- `apps/api/app/features/events/domain/__init__.py`, with a one-line docstring.
- `apps/api/app/features/events/domain/event_draft.py`, with `SuggestionEventDraft`.
- `apps/api/tests/test_event_log_draft.py`, with the two tests below.

**Edit:**

- `apps/api/app/features/events/service.py`: `record` takes the draft.
- The four call sites named above: each builds a `SuggestionEventDraft` and passes it to `record`.
- `apps/api/tests/test_suggestion_event_log.py`: the round-trip test passes a draft.

**Do not edit:**

- `apps/api/app/models/suggestion_event.py`. The database constraint stays as it is.
- Any other file under `.plans/`. The chief syncs the inventory on the chapter branch (see Git workflow).
- Any other module of `events/`, `suggestions/`, `voting/` or `discovery/`.
- Any allow-list entry, and any file under `apps/api/app/main.py`.

## Work items

1. **Red.** In `apps/api/tests/test_event_log_draft.py`, add two tests:
   - `test_record_appends_the_event_the_draft_describes` (happy path). Build `SuggestionEventDraft(suggestion_id=..., event_type=EventType.VOTED, data={"value": 1}, actor_user_id=user.id)`. Call `EventLogService.record(draft)`. Assert that `list_for` returns one event, with `event_type` `VOTED`, `data` `{"value": 1}`, `actor_user_id` equal to `user.id`, and `actor_api_key_id` `None`.
   - `test_record_rejects_two_actors_and_keeps_no_row` (negative path). Build a draft with both `actor_user_id` and `actor_api_key_id` set. Inside a savepoint, call `record`. Assert that `IntegrityError` is raised and names `ck_suggestion_event_actor_exclusive`. After the savepoint rolls back, assert that `list_for` returns an empty list.

   Commit the red tests as `test(features): add event log draft cases`. Run them. Confirm that both fail because `app.features.events.domain.event_draft` does not exist. That is missing behavior, because the draft type is the behavior under test. Do not proceed until you have seen both fail.
2. **Green.**
   - Create `SuggestionEventDraft`, a frozen Pydantic `BaseModel`. Its fields are `suggestion_id: UUID`, `event_type: EventType`, `data: Mapping[str, str | int]` (default: empty), `actor_user_id: UUID | None = None` and `actor_api_key_id: UUID | None = None`. Use `Mapping`, not `dict`, because the call sites pass `dict[str, str]` and `dict[str, int]` literals, and `dict` is invariant in its value type.
   - Change `EventLogService.record` to `record(self, draft: SuggestionEventDraft) -> SuggestionEvent`. It builds the `SuggestionEvent` row from the draft's fields, with `data` converted to a plain dict, and calls `self._repo.add`. The behavior stays the same.
   - Update the four call sites to build the draft. Keep the event types, the data keys and the actor values identical.
   - Update the round-trip test in `test_suggestion_event_log.py` to pass a draft.

   Commit the change as `refactor(events): pass suggestion event records as a draft`.
3. **Happy path.** `test_record_appends_the_event_the_draft_describes` passes. The existing round-trip test passes with the draft.
4. **Negative path.** `test_record_rejects_two_actors_and_keeps_no_row` passes. The database still rejects the two-actor row, and no row remains.
5. **Refactor.** Walk the containing entities against the refactor-step checklist:
   - `events/service.py`: the whole class. Two public methods, one concern.
   - Each changed caller method: `_log_submitted`, `_promote_and_log`, `_log_status_change` and `VoteService.cast`. Look for any repeated actor-or-None mapping, and extract a helper only if the same shape appears three or more times.
   - `_actor_id` in `transitions.py`: keep it. Report the count of arms in the containing module.

   Report the outcome, including "no refactor needed" if that applies. Add no test in this step.

## Gate

1. The red commit comes first. Both tests fail for the reason named above.
2. Narrow suite passes on the chapter branch:
   `PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest_f05b REQUIRE_DB=1 uv run pytest tests/test_event_log_draft.py tests/test_suggestion_event_log.py tests/test_suggestion_service.py tests/test_suggestion_transitions.py tests/test_vote_service.py tests/test_promote_new_document.py tests/test_promote_requirement_edge.py tests/test_discovery_emit_service.py tests/test_suggestion_duplicates.py tests/test_suggestion_list_filters.py tests/test_discovery_candidate_emit.py -q`
3. `ruff format --check`, `ruff check` and `ruff check --select I` pass on the changed files, and `mypy app` passes.
4. The chief adds the inventory rows and runs the full gate once, under the lock (see Git workflow). The inventory test must pass.
5. The three hashes equal the baseline: `openapi.schemas.json` `2fe1eec0…4f7b56`, `discovery_machine_contract.json` `c3e3359b…630321e`, `machine_vocabulary.json` `eb6134acc…dead439`. The chapter does not change the OpenAPI schema or the contract.
6. The collected count is at or above the loop head's count. The loop head collected 2368 tests at `f3c5fcdc`, from the CI run that passed after F14.
7. `git diff --name-only refactor/features-layering...refactor/features-f05b` lists only the touches above, plus the chief's inventory commit under `.plans/features-layering/inventory.md`.
8. The refactor report names each changed method and the outcome of the audit.

## Git workflow

- Branch `refactor/features-f05b` from the local loop branch `refactor/features-layering` (head `f3c5fcdc` or later). Worktree `.worktrees/features-f05b`.
- Create the test database first: `docker exec redtape-db-1 psql -U postgres -tAc "CREATE DATABASE redtape_pytest_f05b"`.
- Run `uv sync --frozen --extra dev` in `apps/api` before any test. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Run `uv run` for pytest, ruff and mypy.
- Revert `apps/web/package-lock.json` if any gate rewrites it. Never commit a lock file.
- Do not edit `.plans/`. The chief adds the inventory rows for `events/domain/__init__.py` and `events/domain/event_draft.py` on the chapter branch as a plan-only commit, then runs the full gate under the lock: `flock <lock> ./ci.sh` from the worktree root, with one lock path for all gates.
- Do not push. Do not open a pull request. The chief merges with `git merge --no-ff refactor/features-f05b` into the loop branch, then runs the loop gate once more and removes the worktree.
- Commit prefixes: `test(features): ...` for red, `refactor(events): ...` for green.
