---
name: Chapter D10 - document search
overview: "Adds a lexical alias leg over document_alias to the fused search, grouped by document, so that a document appears once and aliases never change candidate text."
id: D10
depends_on: [D9]
touches:
  - apps/api/app/features/search/repositories/retrieval.py
  - apps/api/app/features/search/repositories/fusion.py
  - apps/api/app/features/search/domain/
  - apps/api/app/features/documents/
  - apps/api/tests/features/search/
  - apps/api/tests/features/documents/
execution: chapter-implementer
isProject: false
---

# D10 - document search

**Depends on:** D9 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D10, `GET /api/v1/documents?q=...` finds documents through the existing fused search and a lexical alias leg. Each document appears once, and its best member sets its rank. Aliases never change candidate text or candidate embeddings.

## Read first

- 00-architecture.md: Decided, Pipeline. Read invariant I4 and decision D-12.
- `.plans/search-first/`: decision D9 and section 11. They name the candidate id as the seam where entity resolution plugs in.
- 01-rollout.md: Loop settings and the per-chapter gate.

## Coordination scope

**Edit:**

- `apps/api/app/features/search/repositories/retrieval.py` and `apps/api/app/features/search/repositories/fusion.py`
- `apps/api/app/features/search/domain/`
- `apps/api/app/features/documents/`
- `apps/api/tests/features/search/` and `apps/api/tests/features/documents/` (new tests)

**New search modules:** The alias leg may need one new module under `apps/api/app/features/search/repositories/`. Name the module and add its path to this list before the green step. It must not be `leased_queue.py`.

**Do not edit:**

- `apps/api/app/features/search/repositories/leased_queue.py`. D5 owns it in the same batch (C-1).
- `apps/api/app/features/search/services/` and `apps/api/app/features/search/controllers/`.
- `apps/api/app/features/search/domain/text.py`. Changing it breaks I4.
- The OpenAPI snapshot. This chapter does not change it (C-11). If the route must change the schema, stop and report.

## Work items

1. **Loop 1: alias leg.**
   - Red, happy: `test_query_passport_finds_the_reisepass_document_through_the_alias_leg`.
   - Red, negative: `test_adding_an_alias_leaves_candidate_text_hash_unchanged` (I4).
   - Green: a lexical leg over `document_alias`, fused with the existing legs by the existing RRF fusion.
   - Refactor: the documents feature takes the search planner through its own port and a DI provider. It does not import `candidates`.
2. **Loop 2: grouping and cutoffs.**
   - Red, happy: `test_two_matching_members_return_their_document_once`. The best member sets the document rank.
   - Red, negative: `test_search_mode_and_cutoffs_match_the_candidate_search`.
   - Green: group the member hits by document id. Keep the best hit for each document.
   - Refactor: keep the grouping in one pure function in `domain/`.

On a seeded database, `GET /api/v1/documents?q=passport` returns the Reisepass document once.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Alias leg | `test_query_passport_finds_the_reisepass_document_through_the_alias_leg` | `test_adding_an_alias_leaves_candidate_text_hash_unchanged` |
| Grouping and cutoffs | `test_two_matching_members_return_their_document_once` | `test_search_mode_and_cutoffs_match_the_candidate_search` |
| Seeded check | The Reisepass document appears once for `q=passport`. | A duplicate row fails the check. |

## Review gate

- `search/domain/text.py` is unchanged. `leased_queue.py` is unchanged.
- The OpenAPI snapshot is unchanged.
- No candidate `content_hash` changes when an alias is added.
- `./ci.sh` exits 0.

## Out of scope

- The queue and the machine routes. D5 owns them.
- The web. D11 owns it.

## Verification

```bash
# Run from the repository root.
(cd apps/api && uv run pytest tests/features/search tests/features/documents -q)
git diff --stat main -- apps/web/src/test/contract/openapi.schemas.json
./ci.sh
```

Expected: the search and document tests pass. The diff stat for the OpenAPI snapshot prints nothing. `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d10`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
