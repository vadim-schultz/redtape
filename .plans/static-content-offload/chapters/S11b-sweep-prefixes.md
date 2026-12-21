---
name: Chapter S11b - Sweep prefixes
overview: "The orphan sweep plans deletions only under the static-kind prefixes, and it never plans a key that belongs to a discovery artifact or to another feature."
id: S11b
depends_on: [S11]
touches:
  - apps/api/app/shared/static_content/sweep.py
  - apps/api/scripts/static_content_backup.py
  - apps/api/tests/test_static_sweep_prefixes.py
execution: chapter-implementer
isProject: false
---

# S11b - Sweep prefixes

**Depends on:** S11 · **Plan:** `release-notes-r1.md` (settings and follow-ups) · **Rollout:** `01-rollout.md`

## Goal

`STATIC_KIND_PREFIXES` in `sweep.py` is wrong in both directions:

1. **It includes `discovery/`.** Discovery artifacts use the key `discovery/{catalogue_service_id}/{kind}/{sha256}.{ext}` (`features/discovery/domain/artifact_policy.py`). They share the bucket. The sweep's referenced set comes from static pointers only, so a sweep with `apply` on would delete live discovery artifacts as orphans. This is a data-loss path.
2. **It omits most static kinds.** The writers use `claim-metadata`, `document-description`, `document-notes`, `resolution`, `search` and `excerpt-bundle`, and none of these prefixes is listed. Their orphans are never swept, so they accumulate.

After S11b, the sweep plans deletions only for keys under a static-kind prefix, and every static kind in use is covered.

## Read first

- `apps/api/app/shared/static_content/sweep.py`: `STATIC_KIND_PREFIXES`, `plan_orphans`, `delete_orphans`.
- `apps/api/app/shared/static_content/keys.py`: `static_key`, the `{kind}/v1/{entity}/{digest}.json` shape.
- The kind constants: `CLAIM_METADATA_KIND` (`discovery/services/claim_drafts.py`), `PAYLOAD_KIND` and `DESCRIPTION_KIND` (`discovery/services/catalogue_upsert.py`), `DESCRIPTION_KIND` and `NOTES_KIND` (`documents/services/promotion.py`), `DECISION_BLOB_KIND` (`resolution/services/decisions.py`), `SEARCH_TEXT_KIND` (`search/services/search.py`), `EXCERPT_BUNDLE_KIND` (`discovery/domain/excerpt_bundle.py`), and the translation key prefix `translations/` (`translation/adapters/translation_store.py`).
- `apps/api/scripts/static_content_backup.py`: check whether it keeps its own list of kinds. If it does, it must use the same list.

## Behaviour

1. **Every static kind is a sweep candidate.** The prefix tuple covers each static kind in use.
2. **Nothing else is a candidate.** `discovery/` is removed. A key under any other prefix is never planned for deletion, whatever its age.
3. **The list has one source.** The prefixes are defined once. A test compares them with the kind constants, so a new kind cannot be missed silently.

## Red

Write both tests of each pair before any production change. Confirm each fails for the right reason.

| Pair | Test | Asserts |
|---|---|---|
| Static kinds, happy | `test_an_old_unreferenced_object_under_each_static_kind_is_planned` | Parametrized over the static kinds: an unreferenced object older than the grace period, under the kind's prefix, is in the plan. Expected red: the kinds missing from the tuple are not planned. |
| Non-static, negative | `test_no_unreferenced_object_outside_the_static_kinds_is_planned` | Parametrized over `discovery/...`, `snapshots/...` and an unrelated key: old and unreferenced, none is in the plan, and the outside count includes them. Expected red: `discovery/` is planned. |

Add one guard test, which is red today: `test_the_static_prefixes_match_the_kind_constants`. It imports each kind constant, and it asserts that each one's prefix is in `STATIC_KIND_PREFIXES`, and that no prefix starts with `discovery/`.

Put the tests in `apps/api/tests/test_static_sweep_prefixes.py`. The existing sweep tests stay as they are.

## Green

- Replace the tuple with the static kind prefixes. Remove `discovery/`.
- If `static_content_backup.py` keeps its own kinds, import the same tuple there.

## Refactor

The containing module is `sweep.py`. Check it against `refactor-step.md`. The module should stay about 100 lines. If it grows past that, extract the prefix list into a small module, and report the outcome.

## Do not edit

- The discovery artifact code, and the static writers. The fix is in the sweep.
- Any file outside `touches`.

## Verification

```bash
cd apps/api && PYTHONPATH=. REQUIRE_DB=1 DATABASE_URL=<private-database> .venv/bin/python -m pytest \
  tests/test_static_sweep_prefixes.py tests/test_static_content_sweep.py -q
```

Then the local gate, from the worktree root: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`, with the exit code appended to the log.

## Refactor report

Filled in by the implementer.
