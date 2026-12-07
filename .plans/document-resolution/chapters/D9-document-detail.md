---
name: Chapter D9 - document detail, members and redirects
overview: "Serves the document detail with ingress and egress lifted from candidate edges, the members endpoint, and one-hop redirects for tombstoned ids."
id: D9
depends_on: [D8]
touches:
  - apps/api/app/features/documents/
  - apps/api/app/schema/document/
  - apps/api/tests/features/documents/
  - apps/web/src/test/contract/openapi.schemas.json
execution: chapter-implementer
isProject: false
---

# D9 - document detail, members and redirects

**Depends on:** D8 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D9, `GET /api/v1/documents/{id}` returns the ingress and egress lifted to the document. `GET /api/v1/documents/{id}/members` lists the candidates behind a document. A tombstoned id returns a redirect to its survivor in one hop.

## Read first

- 00-architecture.md: Decided, API and web. Read invariant I3 and decisions D-6 and D-11.
- 01-rollout.md: Loop settings and the per-chapter gate.
- Open question O-3 in [gaps-and-decisions.md](../gaps-and-decisions.md): `document_requirement` stays unpopulated.

## Coordination scope

**Edit:**

- `apps/api/app/features/documents/` (detail, members and redirect routes and services)
- `apps/api/app/schema/document/` (detail and member schemas)
- `apps/api/tests/features/documents/` (new tests)
- `apps/web/src/test/contract/openapi.schemas.json` (additive changes only)

**Do not edit:**

- `apps/api/app/features/resolution/`, `apps/api/app/features/search/` and `apps/api/app/models/`.
- `document_requirement`. Populating it is out of scope (O-3).

## Work items

1. **Loop 1: lift.**
   - Red, happy: `test_detail_lifts_ingress_and_egress_to_documents_and_merges_duplicates`.
   - Red, negative: `test_edge_between_two_members_of_one_document_is_not_a_self_requirement`.
   - Green: lift the edges at read time from `discovery_candidate_edge` through `document_member`. Merge duplicate edges.
   - Refactor: one neighbor-merge helper serves both ingress and egress.
2. **Loop 2: members.**
   - Red, happy: `test_members_endpoint_lists_candidates_with_confidence_and_method`.
   - Red, negative: `test_unknown_id_is_404`.
   - Green: the members route returns each candidate with its confidence and method.
   - Refactor: keep the member query in the repository and the mapping in the schema.
3. **Loop 3: redirects.**
   - Red, happy: `test_tombstoned_id_redirects_to_survivor_in_one_hop`.
   - Red, negative: `test_merge_target_must_be_live`.
   - Green: a tombstoned id returns a redirect to the survivor. The redirect target must be live.
   - Refactor: resolve the survivor in one function, with no loop.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Lift | `test_detail_lifts_ingress_and_egress_to_documents_and_merges_duplicates` | `test_edge_between_two_members_of_one_document_is_not_a_self_requirement` |
| Members | `test_members_endpoint_lists_candidates_with_confidence_and_method` | `test_unknown_id_is_404` |
| Redirects | `test_tombstoned_id_redirects_to_survivor_in_one_hop` | `test_merge_target_must_be_live` |
| OpenAPI | The export adds only new schema keys. | Any removed or changed key fails the check below. |

## Review gate

- The detail response adds no requirement row. `document_requirement` stays empty.
- A redirect never points to a tombstoned document.
- The OpenAPI diff is additive. The check below prints no removed lines.
- `./ci.sh` exits 0.

## Out of scope

- Search. D10 owns it.
- Resolution writes. D4 and D5 own them.

## Verification

```bash
# Run from the repository root.
(cd apps/api && uv run pytest tests/features/documents -q)
(cd apps/api && uv run python scripts/export_openapi.py)
git diff -- apps/web/src/test/contract/openapi.schemas.json | grep '^-' | grep -v '^---' || echo "additive only"
./ci.sh
```

Expected: the document tests pass. The grep prints "additive only". `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d9`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
