---
name: Chapter D8 - document list cards and confidence discount
overview: "Serves documents as list cards with the resolution discount, so that a one-member document shows exactly the card of its candidate."
id: D8
depends_on: [D1, D2]
touches:
  - apps/api/app/features/documents/controllers/
  - apps/api/app/features/documents/services/
  - apps/api/app/features/documents/repositories/
  - apps/api/app/features/documents/dependencies.py
  - apps/api/app/schema/document/read.py
  - apps/api/tests/features/documents/
  - apps/api/app/features/candidates/
  - apps/api/app/shared/
  - apps/web/src/test/contract/openapi.schemas.json
execution: chapter-implementer
isProject: false
---

# D8 - document list cards and confidence discount

**Depends on:** D1, D2 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D8, `GET /api/v1/documents` lists documents as cards. A one-member document shows the same card as its candidate. A document with several members shows the discounted confidence. The `/api/v1/candidates` contract does not change.

## Read first

- 00-architecture.md: Decided, Confidence and API and web. Read invariants I2, I6 and I7.
- 01-rollout.md: Loop settings and the per-chapter gate.
- `apps/api/app/features/documents/services/promotion.py`: its docstring says it is the only document write path. Update that docstring in this chapter.

## Coordination scope

**Add:**

- `apps/api/tests/features/documents/` (new tests)
- `apps/api/app/shared/` (new module for the shared card pieces, refactor only)

**Edit:**

- `apps/api/app/features/documents/controllers/`, `services/`, `repositories/` and `dependencies.py`
- `apps/api/app/schema/document/read.py`
- `apps/api/app/features/candidates/` (refactor only: the card pieces move out to `shared/`)
- `apps/web/src/test/contract/openapi.schemas.json` (additive changes only, from `apps/api/scripts/export_openapi.py`)

**Do not edit:**

- `apps/api/app/features/resolution/`. D1 to D4 own it.
- `apps/api/app/features/search/`.

## Work items

1. **Loop 1: discount.**
   - Red, happy: `test_two_member_document_shows_max_member_confidence_times_resolution_confidence`.
   - Red, negative: `test_discount_never_raises_confidence`.
   - Green: aggregate the document confidence as the best member score times `resolution_confidence`. Use the rule "selected codes, else overall" that the candidate card uses.
   - Refactor: do not copy `card_for`. Move the shared card pieces to `apps/api/app/shared/`. The candidate feature imports them from there.
2. **Loop 2: categories and visibility.**
   - Red, happy: `test_document_categories_are_the_union_of_member_scores`.
   - Red, negative: `test_tombstoned_and_memberless_documents_are_not_listed`.
   - Green: the union of member category scores. The list filters out tombstoned and memberless documents.
   - Refactor: keep the category union in its own function.
3. **Loop 3: list contract and parity.**
   - Red, happy: `test_list_supports_category_filter_sort_and_paging`.
   - Red, negative: `test_singleton_document_card_equals_candidate_card` (I2). A one-member document must not receive any discount.
   - Green: the list route takes `q`, `sort_by`, `filter[category]`, `page` and `page_size`, with the same contract as candidates.
   - Refactor: the route calls the service. The service calls the repository. No layer skips another.

Update the "only document write path" docstring in `promotion.py` to match the new read path.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Discount | `test_two_member_document_shows_max_member_confidence_times_resolution_confidence` | `test_discount_never_raises_confidence` |
| Categories and visibility | `test_document_categories_are_the_union_of_member_scores` | `test_tombstoned_and_memberless_documents_are_not_listed` |
| List and parity | `test_list_supports_category_filter_sort_and_paging` | `test_singleton_document_card_equals_candidate_card` |
| OpenAPI | The export adds only new schema keys. | Any removed or changed key fails the check below. |

## Review gate

- The candidate contract is unchanged. The candidate tests pass without edits.
- The OpenAPI diff is additive. The check below prints no removed lines.
- Every public symbol has a docstring. Types are strict, with no `Any`.
- `./ci.sh` exits 0.

## Out of scope

- Detail pages, members and redirects. D9 owns them.
- Search. D10 owns it.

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
- Create the chapter branch with `git checkout -b feat/document-resolution-d8`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
