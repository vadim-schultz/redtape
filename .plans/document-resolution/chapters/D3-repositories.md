---
name: Chapter D3 - resolution repositories
overview: "Adds the read-only repositories for neighbors, alias lookup, edge neighborhoods and document scope, with empty results for missing data."
id: D3
depends_on: [D1, D2]
touches:
  - apps/api/app/features/resolution/repositories/
  - apps/api/tests/features/resolution/repositories/
execution: chapter-implementer
isProject: false
---

# D3 - resolution repositories

**Depends on:** D1, D2 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D3, the resolution repositories return the documents of the nearest assigned members, the alias matches, the edge neighborhoods and the document scope. They only read. Missing data gives empty results, not errors.

## Read first

- 00-architecture.md: Decided, Data model and Pipeline (retrieve). Read invariant I1 and decision D-7.
- 01-rollout.md: Loop settings and the per-chapter gate.

## Coordination scope

**Add:**

- `apps/api/app/features/resolution/repositories/` (new modules)
- `apps/api/tests/features/resolution/repositories/` (new tests)

**Do not edit:**

- `apps/api/app/features/search/`. The vector-scan session setup is shared through a port defined in `features/resolution/repositories/`. Do not change the search files. If the shared code must move, stop and report it.
- `apps/api/app/features/resolution/domain/`. D2 owns it.

## Work items

1. **Loop 1: neighbors.**
   - Red, happy: `test_neighbours_return_documents_of_nearest_assigned_members`. The test checks the document and the cosine of each nearest assigned member.
   - Red, negative: `test_neighbours_exclude_the_candidate_itself_and_unassigned_candidates`.
   - Red, negative: `test_missing_embedding_returns_no_neighbours_without_error`.
   - Green: SQL over `candidate_embedding`, joined to `document_member`, using the HNSW order.
   - Refactor: put the vector-scan session setup behind a port. Do not copy it.
2. **Loop 2: alias lookup.**
   - Red, happy: `test_alias_lookup_finds_exact_normalized_match`.
   - Red, negative: `test_alias_lookup_misses_a_different_normalized_text`. (Partner added at conversion, C-10.)
   - Green: select from `document_alias` by locale and `normalized_text`.
   - Refactor: keep the query and the row mapping in separate functions.
3. **Loop 3: edge neighborhood.**
   - Red, happy: `test_edge_neighbourhood_maps_far_ends_to_documents`.
   - Red, negative: `test_edge_to_unassigned_candidate_is_dropped`. (Partner added at conversion, C-10.)
   - Green: join `discovery_candidate_edge` through `document_member` at both ends.
   - Refactor: share the end-mapping between the two directions.
4. **Loop 4: locale.**
   - Red, happy: `test_canonical_locale_vectors_are_used`. (Partner added at conversion, C-10.)
   - Red, negative: `test_non_canonical_locale_vectors_are_ignored`.
   - Green: filter on the canonical locale constant.
   - Refactor: keep the locale constant in one place.
5. **Loop 5: document scope.** The scope is the lowest common ancestor (LCA) of the members' jurisdictions (D-5). (Loop added at conversion, C-10.)
   - Red, happy: `test_scope_is_lowest_common_ancestor_of_members`.
   - Red, negative: `test_scope_with_no_members_is_absent`.
   - Green: an LCA read over the jurisdiction path.
   - Refactor: keep the LCA walk in a pure function.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Neighbors | `test_neighbours_return_documents_of_nearest_assigned_members` | `test_neighbours_exclude_the_candidate_itself_and_unassigned_candidates`, `test_missing_embedding_returns_no_neighbours_without_error` |
| Alias | `test_alias_lookup_finds_exact_normalized_match` | `test_alias_lookup_misses_a_different_normalized_text` |
| Edges | `test_edge_neighbourhood_maps_far_ends_to_documents` | `test_edge_to_unassigned_candidate_is_dropped` |
| Locale | `test_canonical_locale_vectors_are_used` | `test_non_canonical_locale_vectors_are_ignored` |
| Scope | `test_scope_is_lowest_common_ancestor_of_members` | `test_scope_with_no_members_is_absent` |

## Review gate

- Every repository function reads only. No function writes a row.
- The repositories import no Litestar module.
- Every public symbol has a docstring. Types are strict, with no `Any`.
- `./ci.sh` exits 0.

## Out of scope

- Writes and the apply step. D4 owns them.
- The search feature. It stays unchanged in this chapter.

## Verification

```bash
# Run from the repository root.
(cd apps/api && uv run pytest tests/features/resolution/repositories -q)
./ci.sh
```

Expected: the repository tests pass. `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d3`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
