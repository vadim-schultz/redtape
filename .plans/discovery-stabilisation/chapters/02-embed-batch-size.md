---
name: Chapter C2 - Embedding batch size of 20
overview: "Caps each embedding request at 20 texts, in the client default and in the scheduled workflow."
id: C2
depends_on: []
touches:
  - apps/discovery-ingest/discovery_ingest/extract/embedding/
  - apps/discovery-ingest/discovery_ingest/operations/embed_drain.py
  - .github/workflows/discovery-embed.yml
execution: chapter-implementer
isProject: false
---

# C2 - Embedding batch size of 20

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After this chapter, an embedding request carries at most 20 texts. The client default, the embed drain default and the scheduled workflow default all say 20.

## Read first

- [00-architecture.md](../00-architecture.md): sections Invariants (INV-2) and Decided. If this chapter and the architecture disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): sections Per-chapter gate and Final gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): DEC-2.

## Coordination scope

**Add:**

- None.

**Edit:**

- `apps/discovery-ingest/discovery_ingest/extract/embedding/client.py`: change `EMBED_BATCH_LIMIT` from 50 to 20.
- `apps/discovery-ingest/discovery_ingest/operations/embed_drain.py`: no value change. Its default follows `EMBED_BATCH_LIMIT`. Add a check only if the default is not already validated.
- `.github/workflows/discovery-embed.yml`: change the `MAX_TASKS` default from `'50'` to `'20'`. Add a validation step that refuses a value above 20.
- `apps/discovery-ingest/tests/test_embed_drain.py` and `test_embed_workflow.py`: add the tests below.

**Do not edit:**

- `apps/discovery-ingest/discovery_ingest/worker/policy.py`: `MAX_TASKS_PER_CLAIM` is the limit for the other drains. This chapter does not change it.
- `apps/discovery-ingest/discovery_ingest/operations/drain.py`: the LLM and translate drains keep their own batch sizes.

## Work items

1. **Red, client.** Add `test_embed_batch_limit_is_twenty` (happy: `EMBED_BATCH_LIMIT == 20` and the embed drain default `max_tasks == 20`). Add `test_embed_drain_refuses_claim_above_batch_limit` (negative: `max_tasks=21` raises `ValueError` with a message that names the limit). Run both. Confirm that both fail. The first fails on the value, and the second fails because the validation does not exist.
2. **Red, workflow.** Add `test_embed_workflow_default_max_tasks_is_twenty` (happy) and `test_embed_workflow_refuses_max_tasks_above_limit` (negative: the validation step exits non-zero for `max_tasks=50`). Confirm that both fail.
3. **Green.** Set `EMBED_BATCH_LIMIT = 20`. Add the validation to the drain, if it is missing. Change the workflow default and add the validation step. Run the tests until they pass.
4. **Refactor.** Have the workflow test read the limit from the client module, so the value exists in one place. Walk the audit checklist for `client.py` and `embed_drain.py`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Client limit | `test_embed_batch_limit_is_twenty` | `test_embed_drain_refuses_claim_above_batch_limit` |
| Workflow default | `test_embed_workflow_default_max_tasks_is_twenty` | `test_embed_workflow_refuses_max_tasks_above_limit` |
| Live check | After the change, `discovery-embed.yml` run from `workflow_dispatch` finishes with `failed: 0` | Any task failed with 'input too big' in the run: stop and open a new decision |

## Review gate

- Both red groups were committed before the green change, and each failed for the stated reason.
- `rg -n "EMBED_BATCH_LIMIT|MAX_TASKS" apps/discovery-ingest .github/workflows/discovery-embed.yml` shows one value, 20, in each place.
- The local gate passes on the chapter branch.

## Out of scope

- The batch sizes of the LLM, translate and capture drains: they keep their values.
- The root cause of error 3030: DEC-2 records the batch limit as the fix, with the live evidence.

## Verification

```bash
# Run from the repository root.
apps/discovery-ingest/.venv/bin/python -m pytest -q apps/discovery-ingest/tests/test_embed_drain.py apps/discovery-ingest/tests/test_embed_workflow.py
rg -n "EMBED_BATCH_LIMIT|MAX_TASKS" apps/discovery-ingest/discovery_ingest .github/workflows/discovery-embed.yml
```

Expected: pytest exits 0. The `rg` output shows the value 20 for the limit and for the workflow default.

## Refactor report

_Pending. The chief of staff fills this in after the refactor step._

## Git workflow

- Check out the loop branch with `git checkout feat/plans-discovery-stabilisation`.
- Create the chapter branch with `git checkout -b fix/discovery-embed-batch-20`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
