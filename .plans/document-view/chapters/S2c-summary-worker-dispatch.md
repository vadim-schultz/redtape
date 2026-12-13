---
name: Chapter S2c - Summary worker dispatch
overview: "Makes the discovery worker claim summary packets, run synthesise_summary, and post the guarded result or the blocked outcome. Completes the path from the summary task to a stored summary."
id: S2c
depends_on: ["S2b"]
touches: ["apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py", "apps/discovery-ingest/discovery_ingest/resolution/models.py", "apps/discovery-ingest/discovery_ingest/resolution/api.py", "apps/discovery-ingest/discovery_ingest/resolution/run.py", "apps/discovery-ingest/tests/test_summary_dispatch.py"]
execution: chapter-implementer
isProject: false
---

# S2c - Summary worker dispatch

**Depends on:** S2b · **Rollout:** [01-rollout.md](../01-rollout.md)

## Why this chapter exists

S2 merged the summary worker half: the prompt, the parse, the guard and `synthesise_summary`. S2b merged the API half: the summary task kind, the claim and complete routes, and the store. Nothing yet connects them. The worker does not claim summary packets, and it does not post results. S2b reported that three discovery-ingest files were outside its touches. S2c covers them.

## Goal

After S2c, a worker claims a summary packet from the API, runs `synthesise_summary`, and posts the result. A guarded summary is posted as complete. A blocked outcome is posted as a failed task with its reason, and nothing is written as a summary.

## Read first

- [S2b](S2b-summary-api-and-dispatch.md): the claim and complete routes, the summary result shape, and the DD18, DD19 and DD20 rules.
- `apps/discovery-ingest/discovery_ingest/resolution/summary.py`: `synthesise_summary` returns a result or `None` on invalid output.
- `apps/discovery-ingest/discovery_ingest/resolution/models.py`, `api.py` and `run.py`: the wire models, the client methods, and where `ResolveContext` is built. `synthesise_summary` needs the language-model client from `run.py`.
- `apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py`: the batch that consumes claims.
- `apps/api/tests/fixtures/discovery_machine_contract.json`: the checked-in contract. The worker models must match it. `apps/api/tests/test_machine_contract_fixture.py` fails when they drift.

## Coordination scope

**Edit:** the four discovery-ingest modules in the touches, and one new test file.

**Do not edit:** the API, the migrations, the contract fixture (the chief regenerates it if the API changes), the web, lock files, or the OpenAPI snapshot.

**Keep in step:** `SUMMARY_ORIGIN` in the API is a copy of `SUMMARY_PROMPT_VERSION` in the worker. Both must stay `summary-v1`.

## Work items

1. **Loop 1: the batch dispatches summaries and records the outcome.**
   - Red, happy: `test_batch_posts_a_guarded_summary_as_complete` asserts that a claimed summary packet is run through `synthesise_summary`, and that the guarded text is posted as a complete result with the input hash.
   - Red, negative: `test_batch_posts_a_blocked_outcome_as_failed_and_writes_no_summary` asserts that when `synthesise_summary` returns `None`, the batch posts a failed completion with `blocked: <reason>`, and posts no summary text. This is the DD18 worker side.
   - Green: add the summary kind to the claim loop. Build the packet's `ResolveContext` in `run.py`. Post the result through the client method in `api.py`.
   - Refactor: one dispatch function per task kind, selected once at the batch boundary. Walk the audit over `resolve_batch.py`. The batch must not grow a second branch on the kind.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Dispatch | `test_batch_posts_a_guarded_summary_as_complete` | `test_batch_posts_a_blocked_outcome_as_failed_and_writes_no_summary` |

## Review gate

- Each red test failed for the stated reason before the green change.
- The worker's wire models match the checked-in contract fixture. `tests/test_machine_contract_fixture.py` stays green.
- No summary text is posted for a blocked outcome.

## Verification

```bash
cd apps/discovery-ingest && uv run pytest tests/test_summary_dispatch.py tests/test_summary_synthesis.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow run passes. The full gate exits 0. If it fails in the contract fixture test, report the test name, and do not regenerate the fixture here. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-s2c` on branch `feat/document-view-s2c` from the loop head, after S2b is integrated.
- Commit the red tests first, then the green change.
- Do not push and do not open a pull request. Do not change lock files. Revert `apps/web/package-lock.json` if the gate rewrites it.
- The chief of staff merges the branch with `git merge --no-ff`.
