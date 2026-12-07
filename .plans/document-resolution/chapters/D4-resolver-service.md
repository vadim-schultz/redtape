---
name: Chapter D4 - resolver service
overview: "Adds the resolver that plans and applies the outcome for one candidate: join, create a singleton, return an adjudication packet, or merge with a tombstone."
id: D4
depends_on: [D1, D2, D3]
touches:
  - apps/api/app/features/resolution/services/
  - apps/api/app/features/resolution/dependencies.py
  - apps/api/app/features/resolution/data/seed_v1.json
  - apps/api/tests/features/resolution/services/
  - apps/api/app/shared/
  - apps/api/app/features/suggestions/domain/slugs.py
execution: chapter-implementer
isProject: false
---

# D4 - resolver service: plan and apply

**Depends on:** D1, D2, D3 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D4, `CandidateResolver` plans and applies the outcome for one candidate. A close match joins its document. An unmatched candidate becomes a singleton. An ambiguous candidate returns an adjudication packet. A bridging candidate merges two documents and leaves a tombstone.

## Read first

- 00-architecture.md: Decided, Data model, Pipeline and Confidence. Read invariants I1, I3, I7 and I12, and decisions D-6 and D-8.
- 01-rollout.md: Loop settings and the per-chapter gate.
- D0 is integrated before this chapter starts (C-9). The seed starts from the D0 gold set. Check the run ledger before this chapter starts.

## Coordination scope

**Add:**

- `apps/api/app/features/resolution/services/` (new modules)
- `apps/api/app/features/resolution/dependencies.py` (new)
- `apps/api/app/features/resolution/data/seed_v1.json` (new)
- `apps/api/tests/features/resolution/services/` (new tests)

**Refactor only:**

- `apps/api/app/shared/`: the slug helper moves here from the suggestions feature.
- `apps/api/app/features/suggestions/domain/slugs.py`: the slug logic moves out. Keep the suggestions behavior and its tests unchanged.

**Do not edit:**

- `apps/api/app/features/search/`, `apps/api/app/features/documents/` and `apps/api/app/models/`.

## Work items

1. **Loop 1: joins.**
   - Red, happy: `test_close_alias_candidate_joins_existing_document_with_calibrated_confidence`.
   - Red, negative: `test_candidate_below_the_floor_never_merges`. The candidate becomes a singleton.
   - Green: `CandidateResolver.plan` returns a `ResolutionPlan`. `apply` writes the membership and the calibrated confidence.
   - Refactor: pick the outcome handler from a dispatch map, not an `if` chain. Use a `ResolutionPlan` DTO.
2. **Loop 2: singletons and cannot-link.**
   - Red, happy: `test_unmatched_candidate_creates_singleton_document_and_alias`.
   - Red, negative: `test_cannot_link_siblings_end_in_two_documents`.
   - Green: create a document with `origin` `suggestion` and one alias. Check the cannot-link pairs from the seed before any join.
   - Refactor: the stable slug is computed once and never recomputed. Use the shared slug helper in `apps/api/app/shared/`.
3. **Loop 3: ambiguous band.**
   - Red, happy: `test_ambiguous_band_returns_an_adjudication_packet_of_at_most_five_documents`.
   - Red, negative: `test_ambiguous_band_with_no_candidate_documents_returns_no_packet`. (Partner added at conversion, C-10.)
   - Green: build the packet from the top documents by score, at most five. Return no packet when no document qualifies.
   - Refactor: keep the packet builder in its own module.
4. **Loop 4: bridging merge.**
   - Red, happy: `test_bridging_candidate_merges_two_documents_and_tombstones_the_loser`.
   - Red, negative: `test_merge_into_a_tombstoned_document_is_refused`. (Added at conversion, C-10. It enforces I3.)
   - Green: move the members of the loser to the survivor. Set `merged_into_id` on the loser.
   - Refactor: keep the member move in one function.
5. **Loop 5: idempotence and hysteresis.**
   - Red, happy: `test_first_apply_writes_one_decision_per_candidate`. (Partner added at conversion, C-10.)
   - Red, negative: `test_reapply_is_idempotent` (I12). A second apply of the same run writes no new row.
   - Red, happy: `test_candidate_moves_when_it_beats_hysteresis_margin`. (Partner added at conversion, C-10.)
   - Red, negative: `test_candidate_moves_only_when_it_beats_hysteresis`.
   - Green: key each decision by candidate, run and `algorithm_version`. Read the hysteresis margin from `ResolutionSettings`.
   - Refactor: keep the margin check in one named function.

The seed file `data/seed_v1.json` holds the must-link aliases and the cannot-link pairs from the D0 gold set.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Joins | `test_close_alias_candidate_joins_existing_document_with_calibrated_confidence` | `test_candidate_below_the_floor_never_merges` |
| Singletons and cannot-link | `test_unmatched_candidate_creates_singleton_document_and_alias` | `test_cannot_link_siblings_end_in_two_documents` |
| Ambiguous band | `test_ambiguous_band_returns_an_adjudication_packet_of_at_most_five_documents` | `test_ambiguous_band_with_no_candidate_documents_returns_no_packet` |
| Bridging merge | `test_bridging_candidate_merges_two_documents_and_tombstones_the_loser` | `test_merge_into_a_tombstoned_document_is_refused` |
| Idempotence and hysteresis | `test_first_apply_writes_one_decision_per_candidate`, `test_candidate_moves_when_it_beats_hysteresis_margin` | `test_reapply_is_idempotent`, `test_candidate_moves_only_when_it_beats_hysteresis` |

## Review gate

- No row is written by `plan`. Only `apply` writes.
- A rejected input leaves the database unchanged.
- The slug helper runs from `app/shared`. Suggestions imports nothing from resolution.
- Types are strict, with no `Any`. Every public symbol has a docstring.
- `./ci.sh` exits 0.

## Out of scope

- Repository reads. D3 owns them.
- The queue and the machine routes. D5 owns them.
- The adjudicator model and the thresholds. D7 owns them.

## Verification

```bash
# Run from the repository root.
(cd apps/api && uv run pytest tests/features/resolution/services -q)
./ci.sh
```

Expected: the service tests pass. `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d4`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
