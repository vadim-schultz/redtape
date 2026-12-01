---
name: Chapter C1 - Remove the extract_page stage
overview: "Removes the dead extract_page stage from the flow and the worker, so no drain creates or claims extract_page tasks."
id: C1
depends_on: []
touches:
  - apps/api/app/features/discovery/flow/
  - apps/discovery-ingest/discovery_ingest/worker/
  - apps/web/src/features/discovery-admin/components/FlowView/
  - docs/operations/discovery-layer.md
execution: chapter-implementer
isProject: false
---

# C1 - Remove the extract_page stage

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After this chapter, the flow page shows seven stages, the render drain completes without creating an `extract_page` task, and the worker has no extract_page handler.

## Read first

- [00-architecture.md](../00-architecture.md): sections Invariants (INV-1) and Decided (the enum value stays). If this chapter and the architecture disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): sections Per-chapter gate and Final gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): DEC-1.

## Coordination scope

**Add:**

- None.

**Edit:**

- `apps/api/app/features/discovery/flow/topology.py`: remove the `extract_page` stage and the `render -> extract_page` edge.
- `apps/discovery-ingest/discovery_ingest/worker/drain.py`: remove the default after-snapshot action that enqueues `extract_page`. Keep the `llm_enqueue` hook.
- `apps/discovery-ingest/discovery_ingest/worker/extract.py` and `worker/extract_enqueue.py`: delete when no import remains. Delete `extract/registry.py` only if nothing else imports it.
- `apps/web/src/features/discovery-admin/components/FlowView/flowFixture.ts` and `FlowDetailPanel.test.tsx`: remove the `extract_page` stage from the fixture and the test.
- `docs/operations/discovery-layer.md`: remove the extract stage from the stage list.

**Do not edit:**

- `apps/api/alembic/versions/`: no migration. The enum value stays (DEC-1).
- `apps/api/app/models/` enum definitions: the enum value stays, so historical rows still load.
- `apps/discovery-ingest/discovery_ingest/schemas.py` task-kind literals: the value stays for historical rows.
- `apps/discovery-ingest/discovery_ingest/extract/llm/`: owned by the LLM path, not by this chapter.

## Work items

1. **Red, flow topology.** Add `test_flow_topology_omits_extract_page` to the API flow tests. Happy path: the stage ids equal the seven remaining ids. Negative path: `test_flow_topology_has_no_edge_to_extract_page`, which asserts that no edge names `extract_page` as source or target. Run the tests. Confirm that both fail because the stage exists.
2. **Red, drain.** Add `test_render_drain_completes_without_extract_task` (happy: a render that completes creates no extract task) and `test_after_snapshot_enqueues_no_extract_page_task` (negative: no `POST /tasks` carries the kind `extract_page`). Run them. Confirm that both fail for the right reason.
3. **Red, web.** Add `FlowView renders seven stage cards` (happy) and `FlowView never renders an extract_page card` (negative). Confirm that both fail.
4. **Green.** Remove the stage and the edge from `topology.py`. Remove the default `ExtractEnqueuer` from the after-snapshot chain in `drain.py`. Delete the extract modules when no import remains. Run the three test groups until they pass.
5. **Refactor.** Remove unused imports and any `DrainDeps.extractors` field that no caller reads. Walk the audit checklist in refactor-step for `drain.py` and `topology.py`. Re-run each suite after each change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Flow topology | `test_flow_topology_omits_extract_page` | `test_flow_topology_has_no_edge_to_extract_page` |
| Render drain | `test_render_drain_completes_without_extract_task` | `test_after_snapshot_enqueues_no_extract_page_task` |
| Flow page | `FlowView renders seven stage cards` | `FlowView never renders an extract_page card` |
| Operator document | `docs/operations/discovery-layer.md` lists seven stages | A search of the document for `extract_page` finds no stage row |

## Review gate

- The three red groups were committed before the green change, and each failed for the stated reason.
- No file under `apps/api/alembic/versions/` changed.
- `rg extract_page apps/discovery-ingest/discovery_ingest` finds only the enum literal in `schemas.py`.
- The local gate passes on the chapter branch.

## Out of scope

- The enum value and the migration question: DEC-1 decides them, and no chapter changes them.
- The stale variable `DISCOVERY_EXTRACT_SCHEDULE`: OPEN-6 owns it.
- Host-specific extractors: a future chapter, if the owner asks for them.

## Verification

```bash
# Run from the repository root.
(cd apps/api && .venv/bin/python -m pytest -q -k "flow")
(cd apps/discovery-ingest && .venv/bin/python -m pytest -q -k "extract or drain")
cd apps/web && npx vitest run src/features/discovery-admin/components/FlowView
rg -n "extract_page" apps/discovery-ingest/discovery_ingest
```

Expected: each pytest and vitest command exits 0. The `rg` command prints only the enum literal in `schemas.py`.

## Refactor report

_Pending. The chief of staff fills this in after the refactor step._

## Git workflow

- Check out the loop branch with `git checkout feat/plans-discovery-stabilisation`. The loop branch is created from `main` when execution starts.
- Create the chapter branch with `git checkout -b chore/discovery-remove-extract-page`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
