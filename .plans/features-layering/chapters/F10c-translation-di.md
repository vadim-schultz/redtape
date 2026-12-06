---
name: Chapter F10c - Translation enqueue reads through Litestar DI
overview: "Removes the default discovery import from the translation enqueue services. The reads arrive as required arguments, and Litestar providers wire them into the discovery candidate and artifact services, and into the translation completion."
id: F10c
depends_on: [F10b, F14]
touches:
  - apps/api/app/features/translation/dependencies.py
  - apps/api/app/features/translation/services/snapshot_enqueue.py
  - apps/api/app/features/translation/services/enqueue.py
  - apps/api/app/features/translation/services/translation.py
  - apps/api/app/features/translation/router.py
  - apps/api/app/features/discovery/dependencies.py
  - apps/api/scripts/backfill_translations.py
  - apps/api/scripts/backfill_snapshot_translations.py
  - apps/api/scripts/upgrade_tail_translations.py
  - apps/api/tests/test_snapshot_enqueue_di.py
  - apps/api/tests/translation_support.py
  - apps/api/tests/test_snapshot_phase_priority.py
  - apps/api/tests/test_snapshot_enqueue_layering.py
  - apps/api/tests/test_translation_enqueue.py
  - apps/api/tests/test_translation_complete.py
  - apps/api/tests/test_search_locale_text.py
  - apps/api/tests/test_snapshot_enqueue_upload.py
execution: chapter-implementer
isProject: false
---

# F10c - Translation enqueue reads through Litestar DI

**Depends on:** F10b, F14 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Why this chapter exists

F10b moved the page candidate reads into the translation repository's constructor. The service above the repository still builds the discovery reads by default: `SnapshotEnqueuer.__init__` calls `ProcedurePageReads.for_session(session)` when no reads are given. `TranslationEnqueuer` builds its `SnapshotEnqueuer` inside its own constructor. So the translation services import discovery and construct its objects. The user ruled on 2026-12-06 that a cross-feature collaborator is wired through a Litestar DI provider, and that the default import goes. F10c finishes that ruling for the translation services.

## Goal

After F10c:

- No module under `translation/services/` or `translation/repositories/` imports a discovery module, except a discovery domain value type. The translation services name the reads they need in a Protocol that translation defines.
- `SnapshotEnqueuer` and `TranslationEnqueuer` take `pages` as a required keyword argument. Neither has a default.
- `translation/dependencies.py` provides `provide_snapshot_enqueuer` and `provide_translation_enqueuer`. Discovery's own providers receive these through Litestar DI. The discovery providers stop constructing enqueuers.
- Behavior is unchanged (I5): the same tasks are queued, in the same order, with the same priorities.

## Read first

- `apps/api/app/features/translation/services/snapshot_enqueue.py`: `SnapshotEnqueuer`, and the default `ProcedurePageReads.for_session(session)`.
- `apps/api/app/features/translation/services/enqueue.py`: `TranslationEnqueuer.__init__` builds `SnapshotEnqueuer(session, self._locales)`.
- `apps/api/app/features/translation/repositories/snapshot_enqueue.py`: `PageCandidateReads` (the Protocol F10b added). The new Protocol extends it.
- `apps/api/app/features/translation/services/translation.py`: `TranslationCompletion`, which calls `TranslationEnqueuer(self._session, [task.locale])` near line 96.
- `apps/api/app/features/translation/router.py`: `provide_translation_completion`.
- `apps/api/app/features/discovery/dependencies.py`: `provide_discovery_candidate_service` (builds `TranslationEnqueuer(session)`), `provide_discovery_artifact_upload_service` (builds `SnapshotEnqueuer(discovery_repository.session)`), and the `router_dependencies` map.
- `apps/api/app/features/discovery/services/page_reads.py`: `ProcedurePageReads`, the discovery read API that other features use. It satisfies the new Protocol without change.
- `apps/api/app/features/events/dependencies.py`: the `router_dependencies` pattern.
- `apps/api/tests/test_snapshot_enqueue_layering.py`: the layering guard. Update it only if it pins a path or a constructor.

## Coordination scope

**Add:**

- `apps/api/app/features/translation/dependencies.py`: the two providers and the helpers the tests call.
- `apps/api/tests/test_snapshot_enqueue_di.py`: the four tests below.

**Edit:**

- The two translation services, `TranslationCompletion` and the translation router, as named in the touches.
- `apps/api/app/features/discovery/dependencies.py`: add `provide_procedure_page_reads`, change two providers to take their enqueuers, and register the new keys.
- The three scripts and the four test helpers and tests named in the touches. Each one passes the reads explicitly.

**Do not edit:**

- Any discovery service or repository module. `ProcedurePageReads` keeps its shape.
- `translation/repositories/snapshot_enqueue.py`. F10b is final.
- `apps/api/app/main.py` and any allow-list entry.
- Any `.plans/` file. The chief syncs the inventory on the chapter branch.

## Design (fixed by the chief; do not change it)

1. **Translation's Protocols.** In `translation/services/snapshot_enqueue.py`:
   - `class PageSnapshot(Protocol)`: a read-only `sha256` property that returns `str`. `LatestSnapshot` satisfies it without change.
   - `class SnapshotPageReads(PageCandidateReads, Protocol)`: two methods, `latest_snapshots(catalogue_ids) -> Mapping[UUID, PageSnapshot]` and `latest_snapshots_after(after, limit) -> Mapping[UUID, PageSnapshot]`. `ProcedurePageReads` satisfies it structurally. The return type is `Mapping`, not `dict`, so the covariant return matches.
2. **Required keyword `pages`.** `SnapshotEnqueuer(session, locales=None, *, pages: SnapshotPageReads)` and `TranslationEnqueuer(session, locales=None, *, pages: SnapshotPageReads)`. The default import is gone. `TranslationEnqueuer` passes `pages` to its `SnapshotEnqueuer`.
3. **`TranslationCompletion` takes `pages`.** Add `*, pages: SnapshotPageReads` to its constructor, and pass it to the `TranslationEnqueuer` built at line 96. Its other arguments do not change.
4. **Providers.** `translation/dependencies.py`:
   - `provide_snapshot_enqueuer(session: Session, procedure_page_reads: SnapshotPageReads) -> SnapshotEnqueuer`. The argument name is the dependency key.
   - `provide_translation_enqueuer(session: Session, procedure_page_reads: SnapshotPageReads) -> TranslationEnqueuer`.
   - The translation router provides `translation_completion` only. `procedure_page_reads` is registered once, in the discovery map (item 5). The translation machine and snapshot routers are nested under `discovery_machine_router` (`discovery/router.py`), which carries that map, so their handlers inherit the key. Registering the same provider in both layers makes Litestar raise `ImproperlyConfiguredException`, because `Provide` equality compares the callable. The chief amended the design on this point after the first implementer run.
   - `SnapshotPageReads` is decorated `@runtime_checkable`. Litestar checks each injected dependency with `isinstance`, and without the decorator the completion endpoint returns 500.
5. **The discovery reads are a provider too.** `discovery/dependencies.py` adds `provide_procedure_page_reads(discovery_repository: DiscoveryRepository) -> ProcedurePageReads`, registered under the key `procedure_page_reads`. Discovery builds its own reads from its own repository. The handover named a translation provider for these reads. The chief moved it here, because translation must not construct discovery objects.
6. **Discovery providers take their enqueuers.**
   - `provide_discovery_candidate_service` gains a `translation_enqueuer: TranslationEnqueuer` argument, and no longer calls `TranslationEnqueuer(session)`.
   - `provide_discovery_artifact_upload_service` gains a `snapshot_enqueuer: SnapshotEnqueuer` argument, and no longer calls `SnapshotEnqueuer(discovery_repository.session)`.
   - Both keys are registered in the discovery map only. No translation handler uses them, so the translation map does not register them.
7. **Scripts and tests are composition roots.** A script or test is not a Litestar caller. It builds the reads with `ProcedurePageReads.for_session(session)` and passes them to the constructor as `pages=`. The chief ruled this. The handover asked for scripts to use providers, but a Litestar provider cannot be injected into a plain script. Each script keeps its current behavior.

## Work items

1. **Red, loop A (translation services take the reads).**
   - Happy path: `test_translation_enqueuer_queues_snapshot_pages_from_the_reads_it_is_given`. Define a fake reads class in the test file, with `latest_snapshots`, `latest_snapshots_after` and `candidate_ids_by_page`. It returns one page with one sha. Build `TranslationEnqueuer(session, ("en", "de"), pages=fake)`, call `enqueue_many([], [page_id])`, and assert one snapshot task per locale for that page and sha. It fails today with `TypeError`, because `TranslationEnqueuer` takes no `pages` argument.
   - Negative path: `test_translation_services_import_no_discovery_module`. Parse the four modules `translation/services/snapshot_enqueue.py`, `translation/services/enqueue.py`, `translation/services/translation.py` and `translation/repositories/snapshot_enqueue.py` with `ast`. Collect every `ImportFrom` and `Import` whose module starts with `app.features.discovery`. Allow `app.features.discovery.domain` only. Assert the list is empty. It fails today.
   - Commit as `test(features): add translation enqueue DI cases`. Run both. Confirm they fail for the stated reasons.
2. **Green, loop A.** Add the two Protocols. Make `pages` a required keyword argument on both enqueuers. Remove the default import. Add `*, pages` to `TranslationCompletion` and pass it through. Update every caller in the touches list to pass `pages=ProcedurePageReads.for_session(session)`. Loop A may carry temporary wiring so the app still runs: the discovery providers construct `ProcedurePageReads` directly, and the translation router imports `provide_procedure_page_reads`. Loop B removes that wiring. Commit as `refactor(translation): take the snapshot page reads as arguments`.
3. **Refactor, loop A.** Audit `SnapshotEnqueuer`, `TranslationEnqueuer` and `TranslationCompletion` against the refactor-step checklist. `TranslationCompletion` has five constructor arguments after this change (four before). Record that in the report as a known over-limit constructor. Do not bundle its arguments into a DTO in this chapter, because that would touch the router and every test that builds it, which is outside the touches list.
4. **Red, loop B (wiring).**
   - Happy path: `test_provide_translation_enqueuer_uses_the_procedure_reads_it_is_given`. Call `provide_translation_enqueuer(session, fake)` from `app.features.translation.dependencies`, and assert the result queues the fake page's snapshot, as in loop A. It fails with `ModuleNotFoundError`, because `translation/dependencies.py` does not exist yet. That is missing behavior: the provider is the behavior under test.
   - Negative path: `test_only_the_translation_providers_construct_enqueuers`. Walk every module under `apps/api/app/`, except `translation/dependencies.py` and the files under `translation/services/`. Assert that no call node names `SnapshotEnqueuer` or `TranslationEnqueuer`. It fails today, because `discovery/dependencies.py` builds both of them. The files under `translation/services/` are exempt by design, so they do not appear as offenders. Put this test in `test_snapshot_enqueue_di.py` with the loop A tests.
   - Commit as `test(features): add translation provider DI cases`.
5. **Green, loop B.** Create `translation/dependencies.py` with the two providers. Add `provide_procedure_page_reads` to the discovery map. Change `provide_discovery_candidate_service` and `provide_discovery_artifact_upload_service` to take their enqueuers. Remove the loop A interim wiring: the discovery providers stop constructing `ProcedurePageReads`, and the translation router drops its `procedure_page_reads` entry and its import (design item 4). Register the enqueuer keys in the discovery map only. Update the three scripts to pass `pages=ProcedurePageReads.for_session(session)`. Update the tests in the touches list. Two callers outside the first list are now in scope: `tests/test_search_locale_text.py` (lines 78 and 92) passes `ProcedurePageReads.for_session(db_session)` as the third argument to `provide_translation_completion`, and `tests/test_snapshot_enqueue_upload.py` (line 29) passes `SnapshotEnqueuer(session, pages=ProcedurePageReads.for_session(session))` as the third argument to `provide_discovery_artifact_upload_service`. Commit as `refactor(discovery): take translation enqueuers through Litestar DI`.
6. **Refactor, loop B.** Audit `translation/dependencies.py`, the discovery map and the two changed providers. Report the outcome. Note the size of `discovery/dependencies.py` (220 lines before this chapter). Do not split it here. O2 sizes stay as they are.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Pages are injected | `test_translation_enqueuer_queues_snapshot_pages_from_the_reads_it_is_given` queues one task per locale | A missing `pages` raises `TypeError` (verified by reading the signature; no separate test) |
| No discovery import in translation services | The four modules import only translation and discovery domain modules | `test_translation_services_import_no_discovery_module` fails on any other discovery import |
| Providers wire the reads | `test_provide_translation_enqueuer_uses_the_procedure_reads_it_is_given` | `test_only_the_translation_providers_construct_enqueuers` fails when `discovery/dependencies.py` constructs an enqueuer |
| Behavior (I5) | The existing snapshot and translation tests pass unchanged in their assertions | Any assertion change means behavior changed: stop and report |

## Review gate

- Red commits come first, and each fails for the reason named above.
- The narrow suite passes on the final commit.
- `./ci.sh` passes under the lock on the final commit. Only the inventory test may fail before the chief's sync.
- The OpenAPI JSON hash and the machine contract hash equal the C0 baseline. This chapter changes no schema.
- The scripts still start: `uv run python scripts/backfill_translations.py --help`, `scripts/backfill_snapshot_translations.py --help` and `scripts/upgrade_tail_translations.py --help` each exit 0.
- `git diff --name-only` lists only the touches above, plus the chief's inventory commit under `.plans/`.
- The refactor report names each changed class and provider, and the outcome for each.
- The return includes the commit SHAs, the diff summary, the test evidence, the refactor outcome, the lint and mypy results, the integration conflicts, and the `editorial gate` and `language gate` fields (D16).

## Verification

```bash
# Run from apps/api of the chapter worktree.
PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest_f10c REQUIRE_DB=1 uv run pytest tests/test_snapshot_enqueue_di.py tests/test_snapshot_enqueue_layering.py tests/test_snapshot_enqueue_backfill.py tests/test_snapshot_phase_priority.py tests/test_translation*.py tests/test_discovery_phase_aware_claim_order.py -q
uv run ruff format --check . && uv run ruff check . && uv run ruff check --select I . && uv run mypy app
uv run python scripts/backfill_translations.py --help
uv run python scripts/backfill_snapshot_translations.py --help
uv run python scripts/upgrade_tail_translations.py --help
```

Expected: pytest passes. Ruff and mypy exit 0. Each script prints its help text and exits 0. The full `./ci.sh` runs under the lock, after the chief's inventory sync.

## Git workflow

- Branch `refactor/features-f10c` from the loop branch, after F05b merges. Worktree `.worktrees/features-f10c`.
- Create the database first: `docker exec redtape-db-1 psql -U postgres -tAc "CREATE DATABASE redtape_pytest_f10c"`.
- Run `uv sync --frozen --extra dev` in `apps/api`. If the registry does not answer, follow [CLAUDE.md](../../../CLAUDE.md). Never commit `uv.lock`.
- Revert `apps/web/package-lock.json` if any gate rewrites it.
- Do not edit `.plans/`. Do not push. Do not open a pull request. The chief merges with `git merge --no-ff` into the loop branch, then runs the full gate under the lock.
- Commit prefixes: `test(features): ...` for red, `refactor(translation): ...` and `refactor(discovery): ...` for green.
