---
name: Chapter V3 - Related documents endpoint
overview: "Adds GET /documents/{id}/related, which returns the group's sibling documents as cards, most similar first."
id: V3
depends_on: ["V2"]
touches: ["apps/api/app/features/documents/controllers/documents.py", "apps/api/app/features/documents/services/document_related.py", "apps/api/app/features/documents/repository.py", "apps/api/app/features/documents/dependencies.py", "apps/api/app/schema/document/related.py", "apps/api/tests/features/documents/test_document_related.py", "apps/api/app/features/resolution/repositories/groups.py", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# V3 - Related documents endpoint

**Depends on:** V2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After V3, `GET /api/v1/documents/{id}/related?limit=6` returns the group's sibling documents as document cards, most similar first, with `group_total`. A document with no group returns an empty list. A tombstoned id still redirects.

## Read first

- [00-architecture.md](../00-architecture.md): I1 and I7.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- The group-pass centroid helper is `_centroids` in `apps/api/app/features/resolution/repositories/groups.py`. Read it. This chapter makes one change to it: rename it to the public `centroids`, with no behaviour change (chief decision, 2026-12-11).

## Coordination scope

**Add:**

- `apps/api/app/features/documents/services/document_related.py` (new feature module, row in the inventory)
- `apps/api/app/schema/document/related.py` (new)
- `apps/api/tests/features/documents/test_document_related.py` (new)

**Edit:**

- `apps/api/app/features/documents/controllers/documents.py` (the route)
- `apps/api/app/features/documents/repository.py` (add the class `DocumentRelatedRepository` beside `DocumentRepository`, which holds the similarity and group-member SQL; chief decision 2026-12-11: the layout guard I1 allows one repository unit at a feature root, so no `repositories/` package is added)
- `apps/api/app/features/documents/dependencies.py` (the provider for the centroid port)
- `apps/api/app/features/resolution/repositories/groups.py` (rename `_centroids` to `centroids` and update its two call sites in the same file; nothing else changes)
- `.plans/features-layering/inventory.md` (one row per new feature module; the new class sits in the existing `repository.py` row, and that row's line count and size flag must match the file)

**Do not edit:**

- `apps/api/app/features/resolution/`, except the rename in `groups.py` above. S2 is integrated, so the rest of the feature is not in this chapter's scope.
- `apps/api/app/features/documents/services/document_cards.py` and `apps/api/app/schema/document/read.py` (L2 owns them in this batch, C-8).
- `apps/web/`.

## Work items

1. **Loop 1: siblings, most similar first.**
   - Red, happy: `test_related_returns_siblings_most_similar_first` asserts the order and `group_total` for a group of four. `group_total` counts every live member, the document itself included.
   - Red, negative: `test_document_without_group_has_no_related` asserts an empty list and `group_total` 0.
   - Red, negative: `test_tombstone_related_redirects` asserts a 307 to the survivor's related route.
   - Green: compute similarity at read time from the members' vectors, read with `settings.embedding_model`. The largest group has 222 documents, so keep the query bounded by `limit`. The SQL lives in `DocumentRelatedRepository`, in `repository.py`. Reuse the centroid helper through a provider in `dependencies.py`, not a private import.
   - Refactor: one port for the centroid, with no second implementation. Extract `_similarity_ranking` as a pure function. Keep the controller flat: move the tombstone branch into one helper. Walk the audit over the controller class and the new service.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Related list | `test_related_returns_siblings_most_similar_first` | `test_document_without_group_has_no_related`, `test_tombstone_related_redirects` |

## Review gate

- The red tests failed for the stated reason before the green change.
- The inventory has one row for `document_related.py`, owned by `V3`. The `repository.py` row covers the new class.
- The new schema is additive.

## Out of scope

- The related section in the web: V6.
- Changing the centroid helper beyond the public rename: resolution owns it.

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents/test_document_related.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-v3` on branch `feat/document-view-v3` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
