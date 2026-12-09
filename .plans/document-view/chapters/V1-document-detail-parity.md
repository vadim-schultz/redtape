---
name: Chapter V1 - Document detail parity fields
overview: "Gives the document detail the candidate's standing fields, built from the members, and fixes the empty category table."
id: V1
depends_on: []
touches: ["apps/api/app/schema/document/", "apps/api/app/features/documents/services/document_read.py", "apps/api/app/features/documents/services/documents.py", "apps/api/tests/features/documents/test_document_detail_parity.py", "apps/api/tests/layout_ast.py", "apps/api/tests/test_feature_layout.py", "apps/api/app/features/documents/dependencies.py", "apps/api/app/features/documents/repository.py", "apps/api/tests/test_document_jurisdiction_path.py"]
execution: chapter-implementer
isProject: false
---

# V1 - Document detail: parity fields

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After V1, `GET /api/v1/documents/{id}` returns `categories`, `flags`, `rating`, `confidence`, `mention_count`, `description_source`, `representative_candidate_id`, `group` and `aliases`. `categories` is the union of the members' categories, which fixes the empty `document_category` table. For a singleton document, the shared fields equal its candidate's fields (I2). The inventory owner pattern accepts the package's owner codes (C-5).

## Read first

- [00-architecture.md](../00-architecture.md): I2, I7 and I8. Decisions D-3 and D-11 in [gaps-and-decisions.md](../gaps-and-decisions.md).
- [01-rollout.md](../01-rollout.md): loop settings and the per-chapter gate.
- The `requirements` field stays in the API unchanged. Do not read `document_requirement`.

## Coordination scope

**Add:**

- `apps/api/tests/features/documents/test_document_detail_parity.py`

**Edit:**

- `apps/api/app/schema/document/` (detail schema fields)
- `apps/api/app/features/documents/services/document_read.py` (`DocumentReadMapper.detail`)
- `apps/api/app/features/documents/services/documents.py` (detail assembly)
- `apps/api/tests/layout_ast.py` and `apps/api/tests/test_feature_layout.py` (owner pattern, C-5)
- `apps/api/app/features/documents/dependencies.py` (the card assembler provider, I7). V2 also owns this file and starts after V1 is integrated.
- `apps/api/app/features/documents/repository.py` (`DocumentRepository.aliases_of`, used by the group and alias tests)
- `apps/api/tests/test_document_jurisdiction_path.py` (the `DocumentService` constructor the detail now takes)

**Do not edit:**

- `apps/web/`. V4 and V5 own the web.
- `apps/api/app/features/candidates/`. L2 owns the candidate card builders.
- `apps/api/app/features/resolution/` and `apps/api/app/models/`.
- `apps/web/src/test/contract/openapi.schemas.json`. The chief regenerates it (C-6).

## Work items

1. **Loop 1: standing fields for a singleton.**
   - Red, happy: `test_singleton_document_detail_matches_candidate_detail` asserts that categories, flags, rating, confidence and description equal the member's.
   - Red, negative: `test_memberless_document_detail_uses_its_own_row` asserts that a document with no members returns 200, its own categories, and no member fields. The existing `test_tombstone_detail_still_redirects` stays green.
   - Green: build the detail from `DocumentCardAssembler.cards([doc])` in `document_read.py`. Remove the second member query. Stop reading `doc.categories` for documents that have members.
   - Refactor: `DocumentReadMapper.detail` passes 11 fields in one call. Extract `_standing_fields`. Walk the audit over `DocumentReadMapper` and `documents.py`. Remove any branch that exists only for the second query.
2. **Loop 2: group and aliases.** The plan names these fields but gives no test. This loop adds one happy and one negative test (C-14).
   - Red, happy: `test_detail_reports_group_and_aliases_of_its_group`.
   - Red, negative: `test_detail_without_a_group_reports_no_group_and_no_aliases`.
   - Green: read the group and its aliases from the existing group rows. Add no migration.
   - Refactor: the loop 1 mapper already covers both fields. Report "no refactor needed" with that reason, after the audit.
3. **Loop 3: owner codes.** The negative path already holds, so it is a pin. Record that in the red report. The happy path must fail first.
   - Red, happy: `test_inventory_row_with_a_document_view_owner_is_mapped` uses owner `V1`.
   - Red, negative: `test_inventory_row_with_a_lowercase_owner_is_unmapped` uses owner `v1`. It passes before the change, as a pin.
   - Green: widen `_INVENTORY_ROW` in `layout_ast.py` to `([FDVSLK]\d{1,2}[A-Za-z]?)`.
   - Refactor: keep the pattern as one named constant, with a comment that names the package families.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Standing fields | `test_singleton_document_detail_matches_candidate_detail` | `test_memberless_document_detail_uses_its_own_row` |
| Group and aliases | `test_detail_reports_group_and_aliases_of_its_group` | `test_detail_without_a_group_reports_no_group_and_no_aliases` |
| Owner codes | `test_inventory_row_with_a_document_view_owner_is_mapped` | `test_inventory_row_with_a_lowercase_owner_is_unmapped` (pin) |

## Review gate

- Each loop has its happy and negative tests, and both failed for the right reason before the green change.
- The OpenAPI diff is additive. The chief checks it at integration.
- The inventory guard passes with the widened owner pattern.

## Out of scope

- Members, sources and captures: V2.
- Related documents: V3.
- Translated text: L2.

## Verification

```bash
# Run from the chapter worktree root. Narrow run first.
cd apps/api && uv run pytest tests/features/documents/test_document_detail_parity.py tests/test_feature_layout.py -q
# Then the local gate, from the worktree root.
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: both pytest selections pass. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-v1` on branch `feat/document-view-v1` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
