---
name: Chapter S11b - Sweep prefixes
overview: "The orphan sweep covers every static kind in use, and no prefix is listed without a pointer source that keeps its live keys."
id: S11b
depends_on: [S11]
touches:
  - apps/api/app/shared/static_content/sweep.py
  - apps/api/scripts/sweep_static_content.py
  - apps/api/scripts/static_content_sources.py
  - apps/api/scripts/static_content_backup.py
  - apps/api/tests/test_static_sweep_prefixes.py
  - apps/api/tests/test_static_content_sweep.py
execution: chapter-implementer
isProject: false
---

# S11b - Sweep prefixes

**Depends on:** S11 · **Plan:** `release-notes-r1.md` (settings and follow-ups) · **Rollout:** `01-rollout.md`
**Revised:** 2026-12-21. The first implementer stopped at preflight with no commits. Its findings are the basis of this revision.

## Goal

Two gaps in the sweep's static-kind coverage:

1. **Six static kinds have live pointers and no sweep prefix.** `claim-metadata/`, `document-description/`, `document-notes/`, `resolution/`, `search/` and `excerpt-bundle/` are not in `STATIC_KIND_PREFIXES`. Their orphans are never swept. The backup does not copy the non-refetchable ones, and for claim payloads the blob is the only copy.
2. **The reference set does not read those six pointer columns.** `POINTER_SOURCES` in `apps/api/scripts/sweep_static_content.py` lists five sources. It does not read `document.description_storage_key`, `document_requirement.notes_storage_key`, `resolution_decision.storage_key`, `candidate_search_text.text_storage_key`, `discovery_document_candidate.excerpt_bundle_storage_key`, or the JSONB `discovery_claim.payload_pointer`. Adding a prefix before its source is the data-loss path: with `--apply` on, the sweep would delete live blobs. This chapter must not list a prefix whose source is missing.

**Correction to the earlier version of this chapter.** `discovery/` is not a data-loss path. `discovery_artifact.storage_key` is already a pointer source, and the API is the only writer of `discovery_artifact` rows. `discovery/` stays in `STATIC_KIND_PREFIXES`.

After S11b:

- every static kind in use has a prefix in `STATIC_KIND_PREFIXES`;
- every prefix has at least one `PointerSource` that declares it, and the sweep refuses to run when one does not;
- the backup copies every non-refetchable pointer source, so the six kinds are backed up when the backup is on.

## Read first

- `apps/api/app/shared/static_content/sweep.py`: `STATIC_KIND_PREFIXES` (today `translations/`, `catalogue-payload/`, `catalogue-description/`, `discovery/`), `plan_orphans`.
- `apps/api/scripts/sweep_static_content.py`: `PointerSource`, `POINTER_SOURCES`, `iter_reference_batches`, `is_referenced`.
- `apps/api/scripts/static_content_backup.py`: selects `POINTER_SOURCES` entries where `refetchable` is false.
- `apps/api/app/shared/static_content/pointer.py`: `pointer_from_column`. This reads the JSON shape of `discovery_claim.payload_pointer`. Find the storage-key field name here.
- The kind constants and writers. Confirm each path before you use it: `CLAIM_METADATA_KIND` (`discovery/services/claim_drafts.py`), `DESCRIPTION_KIND` and `NOTES_KIND` (`documents/services/promotion.py`), `DECISION_BLOB_KIND` (`resolution/services/decisions.py`), `SEARCH_TEXT_KIND` (`search/services/search.py`), `EXCERPT_BUNDLE_KIND` (`discovery/domain/excerpt_bundle.py`).
- The model columns for the six pointers, in `apps/api/app/models/`. Confirm each class and column name.

## Behaviour

1. **Every static kind in use is a candidate.** `STATIC_KIND_PREFIXES` gains `claim-metadata/`, `document-description/`, `document-notes/`, `resolution/`, `search/` and `excerpt-bundle/`. It keeps the four it has.
2. **Every candidate prefix has a source.** A new `PointerSource` exists for each of the six kinds. Each one declares its prefix and reads its live keys. The claim source reads the storage key inside the JSONB `payload_pointer`. The sweep checks this before it reads any pointer, and stops with a configuration error when a prefix has no source.
3. **Order inside the chapter.** Sources land before prefixes. No commit lists a prefix whose source is missing.
4. **Nothing else is a candidate.** A key under any other prefix is never planned, whatever its age.
5. **A referenced key is never planned.** This holds for every prefix, including the JSONB claim source.
6. **Refetchable flag.** Set `refetchable=True` only when the bytes can be rebuilt from database rows by an existing backfill command. Otherwise set it to `False`, so the backup copies the blob. Record the choice for each new source in the refactor report.

## Red

Write both tests of the slice before any production change. Confirm each fails for the right reason.

| Pair | Test | Asserts | Expected red today |
|---|---|---|---|
| Happy | `test_an_old_unreferenced_object_under_each_new_static_prefix_is_planned` | Parametrized over the six new prefixes: an unreferenced object older than the grace period, under the prefix, is in the plan. | The six prefixes are missing from the tuple, so nothing is planned under them. |
| Negative | `test_a_prefix_without_a_pointer_source_stops_the_sweep` | A prefix that no `PointerSource` declares makes the sweep raise a configuration error before it reads any pointer, and plans nothing. | The check does not exist (ImportError). |

Add these guard tests. Each one passes today and must keep passing after the change:

- `test_the_static_prefixes_match_the_kind_constants`: imports each kind constant and asserts its prefix is in `STATIC_KIND_PREFIXES`. This one is red today, because the six kind prefixes are missing.
- `test_a_claim_payload_referenced_only_by_payload_pointer_is_kept`: a database test. A claim whose only reference is `payload_pointer` keeps its blob when the blob is old.
- `test_a_referenced_key_under_each_static_prefix_is_kept`: parametrized over every prefix, including `discovery/`.
- `test_an_unreferenced_discovery_artifact_row_key_is_kept`: a discovery artifact that a `discovery_artifact` row references is kept, even when it is old.

Put the tests in `apps/api/tests/test_static_sweep_prefixes.py`. Leave the existing tests in `test_static_content_sweep.py` unchanged, except where a fixture must seed a source.

## Green

Write the smallest change that passes each pair, in this order:

1. Add `prefix` to `PointerSource`. Add the five column sources and the JSONB claim source. Keep the existing five sources as they are.
2. Add the configuration check, and call it at the start of the run.
3. Extend `STATIC_KIND_PREFIXES` with the six prefixes. Only now does the happy-path test pass.
4. Confirm that `static_content_backup.py` picks up the new non-refetchable sources through `POINTER_SOURCES`. If it keeps its own list, import the shared one.

Do not change the static writers, the readers, or the discovery artifact code.

## Refactor

The containing module of each change is `sweep.py` and `scripts/sweep_static_content.py`. Check both against `refactor-step.md` and report the outcome for each.

- `scripts/sweep_static_content.py` is already over 100 lines. Its concerns are the source table, keyset paging, plan formatting, argument parsing and the run. Extract the source table and `PointerSource` into their own module if the file stays over the limit. Do not split it for its own sake.
- The JSONB source needs a SQL expression, not an `InstrumentedAttribute`. Type `PointerSource` to take a column expression, so the column sources and the JSONB source share one shape. This is the main refactor candidate.
- Name the configuration check after what it checks: every static prefix has a declared source.

## Do not edit

- The static writers and readers, and the discovery artifact code.
- Any file outside `touches`. If the fix needs another file, stop and report it.
- Do not run `--apply` against any database or bucket. Tests only.
- Do not read `~/.config/redtape/probe.env`. The test harness sets the chapter's private database.

## Verification

Narrow, from the worktree root:

```bash
cd apps/api && PYTHONPATH=. REQUIRE_DB=1 .venv/bin/python -m pytest \
  tests/test_static_sweep_prefixes.py tests/test_static_content_sweep.py -q
```

Then the local gate, from the worktree root, with the exit code read from the log:

```bash
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh > "$LOG" 2>&1; echo "gate_exit=$?" >> "$LOG"
```

## Refactor report

Filled in by the chief of staff. The refactor gate was not met when the chapter's commits were reviewed, so the extraction and this report were finished on the chapter branch.

- **`scripts/sweep_static_content.py`:** `PointerSource`, `POINTER_SOURCES` and `require_every_prefix_has_a_source` moved to `scripts/static_content_sources.py`, which is added to `touches`. 175 lines before this chapter, 155 after. Still over the ~100-line guideline. The rest is keyset paging, reference collection, plan formatting, option parsing and the run, which is one entry-point script. Split it again when a later chapter touches it.
- **`scripts/static_content_sources.py`:** 94 lines, one concern: the pointer sources and their configuration check.
- **`app/shared/static_content/sweep.py`:** 137 lines, 127 before this chapter. Already over the guideline. This chapter adds constants and one exception class, so there is no change. Split the listing, plan and delete concerns when a chapter next touches it.
- **Names:** `require_every_prefix_has_a_source` says what it checks.
- **Types:** `PointerSource.storage_key` takes a column or a column expression, so the JSONB claim source has the same shape as the column sources. mypy passes on the three scripts.
- **Branches and duplication:** the check has one `if`. The table has no branches. No duplication.
- **Refetchable choices:**
  - `claim-metadata/`: `False`. The blob is the only copy of the claim payload.
  - `resolution/`: `False`. Evidence and verdict cannot be rebuilt from rows.
  - `document-description/` and `document-notes/`: `True`, because the existing backfills rebuild them from the inline columns. This holds only while those columns exist. S14 drops them, so S14 must set these two to `False`. S14 does not say so yet.
  - `search/` and `excerpt-bundle/`: `True` for the same reason, under the same condition. S14 must set these to `False` as well.
  - `translations/`, `catalogue-payload/`, `catalogue-description/`, `discovery/`: unchanged.
- **Tests:** `tests/test_static_sweep_prefixes.py` and `tests/test_static_content_sweep.py`: 36 passed on a private database, `redtape_s11b`. The new happy and negative tests were red before the change. Against the pre-chapter tree, the six prefix tests fail on an empty plan, the negative test fails on `ImportError`, and the kind-constant guard fails on the missing prefixes.
