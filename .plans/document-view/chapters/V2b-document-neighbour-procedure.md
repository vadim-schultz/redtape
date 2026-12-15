---
name: Chapter V2b - Document neighbour procedure titles
overview: "Gives each document ingress and egress neighbour the procedure title of its oldest candidate edge, the shape the candidate neighbours already have."
id: V2b
depends_on: ["V2"]
touches: ["apps/api/app/features/documents/repository.py", "apps/api/app/features/documents/domain/neighbours.py", "apps/api/app/features/documents/services/document_links.py", "apps/api/app/schema/document/neighbours.py", "apps/api/tests/features/documents/test_document_neighbour_procedure.py", "apps/api/tests/features/documents/test_document_detail_lift.py"]
execution: chapter-implementer
isProject: false
---

# V2b - Document neighbour procedure titles

**Depends on:** V2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Every ingress and egress neighbour of a document carries `procedure_title`: the title, in the requested locale, of the procedure of the neighbour's oldest candidate edge. The candidate neighbours already have this field. V2 did not add it to the document neighbours. The declared shape includes it, so it is a separate chapter (chief decision, 2026-12-10).

## Read first

- [V2](V2-document-members-sources.md) and the chief's note on its deviation 2.
- `_lifted_rows` in `repository.py`. It selects the edge columns but not the procedure.
- `LiftedEdge` in `domain/neighbours.py`, and `DocumentLinkMapper.neighbours` in `services/document_links.py`.
- The candidate shape: `CandidateNeighbour.procedure_title`, set in `_merged` in `features/candidates/domain/links.py`. Read it. Do not change it.

## Coordination scope

**Edit:**

- `apps/api/app/features/documents/repository.py`: `_lifted_rows` joins `CatalogueService` on `Edge.catalogue_service_id` and selects its `title_i18n`.
- `apps/api/app/features/documents/domain/neighbours.py`: `LiftedEdge` gains the procedure's `title_i18n`, in the field order the query selects.
- `apps/api/app/features/documents/services/document_links.py`: the neighbour mapper localizes that title into `procedure_title`.
- `apps/api/app/schema/document/neighbours.py`: `DocumentNeighbour` gains `procedure_title: str`.

**Add:**

- `apps/api/tests/features/documents/test_document_neighbour_procedure.py`.

**Extend only:**

- `apps/api/tests/features/documents/test_document_detail_lift.py`. Add `procedure_title` to any expected neighbour shape. Do not remove an assertion.

**Do not edit:**

- `apps/api/app/features/candidates/` (reuse only).
- `apps/web/`.
- `apps/web/src/test/contract/openapi.schemas.json`. The chief regenerates it (C-6).
- Any lock file.

## Work items

1. **Loop 1: procedure title on ingress and egress.**
   - Red, happy: `test_ingress_and_egress_neighbours_carry_the_title_of_their_oldest_edges_procedure`. Two edges from different procedures link the same far document. The neighbour's `procedure_title` is the title of the procedure of the oldest edge, in the requested locale. Assert it on both an ingress and an egress neighbour.
   - Red, negative: `test_neighbour_without_procedure_title_is_rejected`. A `DocumentNeighbour` built without `procedure_title` raises `pydantic.ValidationError`. The mapper never falls back to an empty title.
   - Green: join the procedure in `_lifted_rows`, add the field to `LiftedEdge`, map it in the neighbour mapper, and add the schema field.
   - Refactor: the mapper's neighbour build is one call per side. Confirm that the two neighbour builders (ingress and egress) share one helper. Walk the audit over `DocumentLinkMapper` and `_lifted_rows`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Procedure title | `test_ingress_and_egress_neighbours_carry_the_title_of_their_oldest_edges_procedure` | `test_neighbour_without_procedure_title_is_rejected` |

## Review gate

- Both red tests fail for the stated reason before the green change.
- No import from `features/candidates/services` or `features/resolution` appears in the document services. The layout test passes.
- The OpenAPI change is additive. The chief regenerates the snapshot after the merge.

## Out of scope

- Summary text (S1, S2).
- Related documents (V3).
- Web rendering of the title (V5).

## Verification

- Narrow: `uv run pytest tests/features/documents/test_document_neighbour_procedure.py tests/features/documents/test_document_detail_lift.py tests/test_feature_layout.py`.
- Full: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`.
