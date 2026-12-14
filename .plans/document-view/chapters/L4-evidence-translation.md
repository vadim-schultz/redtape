---
name: Chapter L4 - Evidence text translation
overview: "Translates the source excerpts and the edge conditions, and serves them in the request locale. Starts only after the chief of staff records the unit count and the neuron estimate."
id: L4
depends_on: ["L2", "L3"]
touches: ["apps/api/app/features/translation/", "apps/api/app/features/candidates/domain/links.py", "apps/api/app/schema/candidate/", "apps/discovery-ingest/discovery_ingest/translation/", "apps/api/tests/features/translation/test_evidence_translation.py"]
execution: chapter-implementer
isProject: false
---

# L4 - Evidence text translation

**Depends on:** L2, L3 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After L4, source excerpts and edge conditions are translated and served in the request locale, with `text_locale`. Untranslated evidence falls back to German, and `text_locale` says `de` (D-8).

## Read first

- [00-architecture.md](../00-architecture.md): I3, and D-8.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- L2 defines the `text_locale` contract and L3 defines the document unit. Both are integrated before this chapter starts.

## Coordination scope

**Edit:**

- `apps/api/app/features/translation/` (the evidence unit and its write)
- `apps/api/app/features/candidates/domain/links.py` (the neighbour and source evidence in the request locale)
- `apps/api/app/schema/candidate/` (`text_locale` on evidence fields)
- `apps/discovery-ingest/discovery_ingest/translation/` (the worker writes evidence units)

**Add:**

- `apps/api/tests/features/translation/test_evidence_translation.py` (new)

**Do not edit:**

- `apps/web/`. The web change for evidence is out of scope here.
- The candidate card text. L2 owns it.

## Work items

0. **Before the first red test: the chief of staff measures.** The chief counts the evidence units, estimates the neurons, and records both in the ledger. The implementer starts only when the numbers are recorded. If the estimate exceeds the cap read live from the configuration, the chapter stops and reports. The cap is not reused from an earlier run. This step is read-only (C-12).
1. **Loop 1: the evidence in the request locale.**
   - Red, happy: `test_source_excerpt_is_served_in_the_request_locale` asserts that an excerpt has its translation for the request locale and `text_locale` for that locale.
   - Red, negative: `test_untranslated_excerpt_falls_back_to_german_with_text_locale_de` asserts that an excerpt with no translation is served in German with `text_locale` `de`.
   - Green: read the evidence translations in the existing batch query. Add no query per excerpt.
   - Refactor: one function returns the served evidence text and its locale. Walk the audit over `links.py`, and extract the `sources_of` locale branch into that function.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Evidence text | `test_source_excerpt_is_served_in_the_request_locale` | `test_untranslated_excerpt_falls_back_to_german_with_text_locale_de` |

## Review gate

- The red tests failed for the stated reason before the green change.
- The chief's measurement is in the ledger before the first red test.
- Every evidence field has a `text_locale` (I3).

## Out of scope

- The web display of evidence: a follow-up.
- Running the evidence drain in production: P1.

## Verification

```bash
cd apps/api && uv run pytest tests/features/translation/test_evidence_translation.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_Filled by the chief from the implementer's report, 2026-12-14. Refactor on `links.py`, one step at a time with the narrow suite green after each step. Data clump: the excerpt and its condition travelled together through six helpers, so `EvidenceText` now carries them (introduce parameter object). Duplication: the presence check appeared three times, and `_edge_evidence` was computed twice in `_merged`. The check now lives in `EvidenceText.present()`, and `_merged` binds the evidence once. Locale branch: `served_evidence` decides the locale and returns text and locale, and `_source` and `_merged` both call it. Behaviour fix found in the pass: a blank excerpt in an English response raised `KeyError` (a 500). The lookup now falls back to the text itself, with a regression test. Audit: no function over about 20 lines, one nesting level, no boolean parameters. The module is about 150 lines, over the guideline; the split needs an inventory row outside the touches, so it is recorded as a residual._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l4` on branch `feat/document-view-l4` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
