---
name: Chapter K3 - Category gold set tooling
overview: "Extends the extraction evaluation with precision, recall and the none rate per code, and builds a stratified sample of captured pages for labelling."
id: K3
depends_on: []
touches: ["apps/discovery-ingest/discovery_ingest/extract/llm/evaluation/", "apps/discovery-ingest/tests/test_category_gold_metrics.py"]
execution: chapter-implementer
isProject: false
---

# K3 - Category gold set tooling

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After K3, the evaluation harness reports precision, recall and the none rate for each category code. A sample builder draws a stratified sample of about 150 captured pages, stratified by code and page kind. The chief of staff labels the sample in K3L. This chapter writes the tooling and tests it on fixtures. It does not read production.

## Read first

- [00-architecture.md](../00-architecture.md): I5 and D-10.
- [01-rollout.md](../01-rollout.md): the per-chapter gate, and D-12 for production reads.
- The existing gold pairs in `evaluation/` show the file format. Keep that format.

## Coordination scope

**Edit:**

- `apps/discovery-ingest/discovery_ingest/extract/llm/evaluation/` (metrics and the sample builder)

**Add:**

- `apps/discovery-ingest/tests/test_category_gold_metrics.py` (new)

**Do not edit:**

- `apps/discovery-ingest/discovery_ingest/extract/llm/` outside `evaluation/`. K1 and K4 own it.
- Any production database. The builder takes its rows as an argument, so the tests use fixtures.

## Work items

1. **Loop 1: metrics.**
   - Red, happy: `test_metrics_report_precision_and_recall_per_code` asserts precision, recall and the none rate for two codes, on a fixture with known answers.
   - Red, negative: `test_metrics_refuse_an_unlabelled_sample` asserts that a sample with unlabelled pages raises a clear error and reports no metric.
   - Green: a pure metrics function over labelled pairs.
   - Refactor: separate computing the metrics from formatting the report. Walk the audit over the metrics module.
2. **Loop 2: sample builder.**
   - Red, happy partner (added at conversion): `test_sample_builder_draws_each_stratum_up_to_its_size` asserts that a fixture with enough pages gives each stratum its count. This partner is not in the plan.
   - Red, negative: `test_sample_builder_never_draws_an_uncaptured_page` asserts that a page without a capture is never drawn.
   - Green: a stratified draw with a fixed seed, so a rerun gives the same sample.
   - Refactor: the stratum key is one function, and the draw uses it.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Metrics | `test_metrics_report_precision_and_recall_per_code` | `test_metrics_refuse_an_unlabelled_sample` |
| Sample builder | `test_sample_builder_draws_each_stratum_up_to_its_size` (partner, added at conversion) | `test_sample_builder_never_draws_an_uncaptured_page` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- No test reads a database. The fixtures are in the test file or in the test folder.
- The sample builder takes a fixed seed.

## Out of scope

- Labelling the sample: K3L.
- Drawing the sample from production: K3L, with the chief of staff.

## Verification

```bash
cd apps/discovery-ingest && uv run pytest tests/test_category_gold_metrics.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-k3` on branch `feat/document-view-k3` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
