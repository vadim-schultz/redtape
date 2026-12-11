---
name: Chapter K2b - PVOG path-aware category backfill
overview: "Maps PVOG mentions to categories from their full PVOG source path, under the harvest rule, instead of from the stored leaf alone."
id: K2b
depends_on: ["K2"]
touches: ["apps/api/scripts/", "apps/api/tests/scripts/test_pvog_crosswalk_backfill.py"]
execution: chapter-implementer
isProject: false
---

# K2b - PVOG path-aware category backfill

**Depends on:** K2 · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The owner wants a best-effort categorisation of every PVOG mention. Where the full PVOG source path is stored, use it, and apply the rule the harvest applies: a leaf maps only when the path's parent is a source parent of the leaf's categories. A mention with only a stored leaf and no path stays unmapped, because a bare leaf must not decide a category. The script stays dry run by default. Production runs belong to P1.

## Read first

- `apps/discovery-ingest/discovery_ingest/pvog/category_mapping.py`: `MachineCrosswalk.evidence_for_path` and `_parent_is_source`. This is the rule to match.
- `apps/discovery-ingest/discovery_ingest/harvest/pvog.py`, around line 76: the raw payload's `_pvog_source_path`. Find where that path is persisted for a mention, in the mention's raw payload or in the catalogue service payload. K0 found 35 mentions with a stored leaf and 5,992 without one. The path is the missing input.
- `apps/api/app/models/discovery/discovery_candidate_mention.py`: `_pvog_source_path` is an in-memory attribute, not a column. Do not assume it persists.
- `apps/api/app/shared/taxonomy/category_contract_v1.json`, read through `load_contract()`: the crosswalk the K2 script already reads.

## Coordination scope

**Edit:** the planner, store and command under `apps/api/scripts/`, and `apps/api/tests/scripts/test_pvog_crosswalk_backfill.py`.

**Do not edit:** `apps/discovery-ingest`, the contract JSON, migrations, lock files, or any web file.

## Parity rule

`apps/api` cannot import `discovery_ingest`. Either implement the same rule from the contract loader, or add a parity test. The parity test checks the API-side mapping against `MachineCrosswalk.evidence_for_path` on the real contract, for every leaf and parent pair in it. Do not copy the rule without that test.

## Red: paired tests per loop

Loop 1, the path rule.
- Happy: a mention whose path is (parent P, leaf L), where P is a source parent of L's categories, plans L's codes and confidence.
- Negative: a mention whose parent is not a source parent of L's categories plans nothing, even though L is mapped.

Loop 2, the missing path.
- Happy: a mention with no stored leaf but a raw path that maps plans its codes.
- Negative: a mention with a stored leaf and no path plans nothing. A bare leaf never decides a category.

Loop 3, K2 behaviour, unchanged. These tests already exist and must still pass: dry run writes nothing, apply writes only with the flag, a rerun changes nothing, and a mention changed after planning is skipped.

## Green and refactor

Smallest change per loop. Then the refactor audit over the containing module, per the rules.

## Report

Dry-run counts: PVOG mentions in total; with a path; mapped by path; planned updates; skipped with no path; skipped because the parent is not a source parent. Compare with K2's 35. No production run. The P1 step uses this report.

## Gate

Narrow: `uv run pytest tests/scripts/test_pvog_crosswalk_backfill.py --no-cov`, against a private database. Full: `flock ... ./ci.sh`, EXIT=0. The data-design gate applies, because the script writes stored classification data.
