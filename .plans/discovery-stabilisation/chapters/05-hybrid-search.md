---
name: Chapter C5 - Hybrid search
overview: "Verifies the hybrid search path and documents the production switch, so the owner can turn on semantic search with one variable."
id: C5
depends_on: []
touches:
  - apps/api/tests/
  - docs/operations/search-hybrid.md
execution: chief-of-staff
isProject: false
---

# C5 - Hybrid search

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After this chapter, the owner knows that hybrid search works end to end, and has a short operator document for the production switch. After the switch, `GET /api/v1/candidates/?q=Gewerbe anmelden` returns `search_mode: hybrid` with at least one result.

## Read first

- [00-architecture.md](../00-architecture.md): sections Invariants (INV-5) and Open.
- [gaps-and-decisions.md](../gaps-and-decisions.md): OPEN-4. The production switch waits for this answer.

## Coordination scope

**Add:**

- `docs/operations/search-hybrid.md`: the switch, the expected response fields, the query-embedding ledger reservation, the breaker, and the rollback.

**Edit:**

- None.

**Do not edit:**

- `apps/api/app/config.py`: the flag `search_hybrid_enabled` already exists, and its default stays `False`.
- The search code. This chapter checks the code. It does not change it.

## Work items

1. Start a local Postgres with the pgvector extension. Run the existing search test files with `REQUIRE_DB=1`: `apps/api/tests/test_candidates_search_api.py`, `test_search_fallback.py` and `test_config_search.py`. Record the counts.
2. If a test fails, stop. Record the failure in `run-ledger.md`, and open a new decision in `gaps-and-decisions.md`.
3. Write `docs/operations/search-hybrid.md`. Cover the variable `SEARCH_HYBRID_ENABLED`, the expected `search_mode` and `similarity` fields, the query-embedding reservation (`QUERY_EMBED_NEURONS`), the breaker settings, and the rollback.
4. Ask the owner to answer OPEN-4. If the answer is yes, the owner sets `SEARCH_HYBRID_ENABLED=true` on the Render API service.
5. After the switch, run the verification commands. Record the `search_mode` and one similarity value in `run-ledger.md`. If the mode is still `keyword`, roll back and record why.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Existing hybrid tests | `test_candidates_search_api.py` passes with `REQUIRE_DB=1` | A failing test stops the chapter before the switch |
| Fallback | `test_search_fallback.py` passes: a query with no vector falls back to keyword search | (The fallback test is the negative path) |
| Production switch | `search_mode` is `hybrid` and a vector hit has a non-null `similarity` | `search_mode` stays `keyword` after the switch: roll back |
| Document | `search-hybrid.md` lists the variable, the fields and the rollback | The document lacks the rollback step: stop and fix the document |

## Review gate

- The three existing test files pass with `REQUIRE_DB=1`, and the counts are recorded.
- The operator document is merged with the chapter.
- OPEN-4 is answered in `gaps-and-decisions.md`.
- If the switch runs, the live verification is recorded.

## Out of scope

- Changing the ranking or the similarity cut-off. The search evaluation owns them.
- Adding a new embedding model. The model stays `@cf/qwen/qwen3-embedding-0.6b`.

## Verification

```bash
# Run from the repository root, with a local Postgres running.
REQUIRE_DB=1 apps/api/.venv/bin/python -m pytest -q apps/api/tests/test_candidates_search_api.py apps/api/tests/test_search_fallback.py apps/api/tests/test_config_search.py
curl -sS -G "$DISCOVERY_API_URL/api/v1/candidates/" --data-urlencode "q=Gewerbe anmelden" --data-urlencode "limit=3"
```

Expected: pytest exits 0. After the switch, the curl response shows `"search_mode": "hybrid"`.

## Refactor report

No refactor needed. The chapter adds a document and runs existing tests.

## Git workflow

- Check out the loop branch with `git checkout feat/plans-discovery-stabilisation`.
- Create the chapter branch with `git checkout -b docs/discovery-hybrid-search`.
- Commit the document.
- Run the local gate on the chapter branch.
- Do not push, and do not open a pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
