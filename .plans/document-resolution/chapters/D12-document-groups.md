---
name: Chapter D12 - document groups
overview: "Groups identity documents under one label for navigation. Groups never change membership, never hold a single document, and are auto-accepted with a confidence."
id: D12
depends_on: [D6, D9]
touches:
  - apps/api/app/features/resolution/controllers/
  - apps/api/app/features/resolution/domain/
  - apps/api/app/features/resolution/repositories/
  - apps/api/app/features/resolution/services/
  - apps/api/app/features/resolution/dependencies.py
  - apps/api/app/features/documents/
  - apps/api/app/schema/document/
  - apps/api/tests/features/resolution/
  - apps/api/tests/features/documents/
  - apps/web/src/test/contract/openapi.schemas.json
  - apps/discovery-ingest/discovery_ingest/resolution/group_prompt.py
  - apps/discovery-ingest/tests/
execution: chapter-implementer
isProject: false
---

# D12 - document groups

**Depends on:** D6, D9 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D12, sibling documents that share an identity are linked under one group, for example "Ausweisdokument". The group links siblings for navigation only. It never changes which candidates a document holds, and it never shows a single member.

## Read first

- 00-architecture.md: Decided, Data model (`document_group`). Read invariants I1 and I9, and decision D-2.
- 01-rollout.md: Loop settings and the per-chapter gate.

## Coordination scope

**Edit:**

- `apps/api/app/features/resolution/controllers/`, `domain/`, `repositories/` and `services/`, and `dependencies.py`
- `apps/api/app/features/documents/` (the group field on cards and the group filter)
- `apps/api/app/schema/document/` (the group field)
- `apps/api/tests/features/resolution/` and `apps/api/tests/features/documents/` (new tests)
- `apps/web/src/test/contract/openapi.schemas.json` (additive changes only)

**New:**

- `apps/discovery-ingest/discovery_ingest/resolution/group_prompt.py`
- Tests under `apps/discovery-ingest/tests/`

**Do not edit:**

- `apps/api/app/features/resolution/data/`. D7 owns `calibration_v1.json`, and D4 owns `seed_v1.json` (C-2).

## Work items

1. **Loop 1: grouping.**
   - Red, happy: `test_three_identity_documents_land_in_one_group`.
   - Red, negative: `test_dissimilar_document_stays_ungrouped`.
   - Green: build group candidates from document centroids. A centroid is the mean of the member vectors. Scan exactly over a few hundred documents. Use a looser threshold than the merge threshold. The `group` task kind proposes the label through the D6 worker. The group is auto-accepted with a confidence.
   - Refactor: share the closed-set check between candidate adjudication and group adjudication.
2. **Loop 2: card contract.**
   - Red, happy: `test_cards_and_filter_expose_the_group`.
   - Red, negative: `test_grouping_never_changes_membership`.
   - Green: each card carries its `group`. The list filters by group.
   - Refactor: keep the group mapping in the schema module.
3. **Loop 3: dissolve.**
   - Red, happy: `test_group_of_two_documents_is_kept`. (Partner added at conversion, C-10.)
   - Red, negative: `test_single_document_group_is_dissolved`.
   - Green: dissolve any group that has one document. The data model forbids an empty group and a single-member group.
   - Refactor: keep the dissolve rule in one function.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Grouping | `test_three_identity_documents_land_in_one_group` | `test_dissimilar_document_stays_ungrouped` |
| Card contract | `test_cards_and_filter_expose_the_group` | `test_grouping_never_changes_membership` |
| Dissolve | `test_group_of_two_documents_is_kept` | `test_single_document_group_is_dissolved` |
| OpenAPI | The export adds only new schema keys. | Any removed or changed key fails the check below. |

## Review gate

- Membership counts are the same before and after the group pass.
- No group has zero or one document.
- The OpenAPI diff is additive. The check below prints no removed lines.
- `./ci.sh` exits 0.

## Out of scope

- The shadow run over the full pool. D13 owns it.
- Changes to the model or its thresholds. D7 owns them.

## Verification

```bash
# Run from the repository root.
(cd apps/api && uv run pytest tests/features/resolution tests/features/documents -q)
(cd apps/discovery-ingest && uv run pytest tests -q)
(cd apps/api && uv run python scripts/export_openapi.py)
git diff -- apps/web/src/test/contract/openapi.schemas.json | grep '^-' | grep -v '^---' || echo "additive only"
./ci.sh
```

Expected: the API and worker tests pass. The grep prints "additive only". `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d12`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
