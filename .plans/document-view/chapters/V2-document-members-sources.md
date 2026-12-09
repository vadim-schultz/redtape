---
name: Chapter V2 - Document detail members, sources, captures
overview: "Adds the members as cards, the deduplicated sources, the representative's captures, and the ingress and egress shape, to the document detail."
id: V2
depends_on: ["V1"]
touches: ["apps/api/app/features/documents/services/documents.py", "apps/api/app/features/documents/services/document_links.py", "apps/api/app/features/documents/dependencies.py", "apps/api/app/schema/document/", "apps/api/tests/features/documents/test_document_detail_members.py"]
execution: chapter-implementer
isProject: false
---

# V2 - Document detail: members, sources, captures

**Depends on:** V1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After V2, the document detail adds `members` (each member as a card: id, key, title, description, categories, flags, rating, method, member confidence), `sources` (deduplicated per procedure), `screenshots` (the representative's history), and `ingress` and `egress` in the same shape as the candidate neighbours. At most 50 members are returned, and the response says when the list is truncated.

## Read first

- [00-architecture.md](../00-architecture.md): I1, I7, and the card kit in V4.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- The candidate domain already has `sources_of` and `merged_neighbours`. Read them. Do not change them here.

## Coordination scope

**Edit:**

- `apps/api/app/features/documents/services/documents.py` (detail and member query path)
- `apps/api/app/features/documents/services/document_links.py` (`DocumentLinkMapper.member`, sources dedupe)
- `apps/api/app/features/documents/dependencies.py` (Litestar provider for the candidate helpers)
- `apps/api/app/schema/document/` (member, source and capture fields)

**Add:**

- `apps/api/tests/features/documents/test_document_detail_members.py`

**Do not edit:**

- `apps/api/app/features/candidates/` (reuse only, through the provider in `dependencies.py`, I7).
- `apps/api/app/features/resolution/`.
- `apps/web/`.
- `apps/web/src/test/contract/openapi.schemas.json` (the chief regenerates it, C-6).

## Work items

1. **Loop 1: members as cards.**
   - Red, happy: `test_document_detail_lists_each_member_as_a_card` asserts that each member has the card fields.
   - Red, negative: `test_members_are_capped_and_flagged_truncated` uses 51 members and asserts 50 returned with `members_truncated` set.
   - Green: build the member list from `DocumentCardAssembler` through the existing member query path.
   - Refactor: `DocumentLinkMapper.member` and `DocumentService.get_document_detail` share one query path for members. Walk the audit over both classes.
2. **Loop 2: sources and captures.**
   - Red, happy: `test_sources_are_deduplicated_per_procedure` asserts that two members of one procedure yield one source.
   - Red, negative: `test_member_without_capture_gives_empty_captures` asserts an empty capture list and no error.
   - Green: call `sources_of` and `merged_neighbours` through a provider in `dependencies.py`. Do not import the candidate service module into the document service.
   - Refactor: extract `_unique_by_procedure` as a pure function. Share one neighbour-shape helper between `ingress` and `egress`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Members | `test_document_detail_lists_each_member_as_a_card` | `test_members_are_capped_and_flagged_truncated` |
| Sources and captures | `test_sources_are_deduplicated_per_procedure` | `test_member_without_capture_gives_empty_captures` |

## Review gate

- Both loops have their red tests, failing for the stated reason, before the green change.
- No import from `features/candidates/services` or `features/resolution` appears in the document services. The layout test passes.
- The OpenAPI change is additive.

## Out of scope

- Related documents endpoint: V3.
- Summary text: S1 and S2.
- Web rendering: V5.

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents/test_document_detail_members.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-v2` on branch `feat/document-view-v2` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
