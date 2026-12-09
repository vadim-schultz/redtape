---
name: Chapter K4 - Calibrated per-code confidence
overview: "Makes the extractor return a confidence per code, maps it to measured precision with a calibration table, and keeps only the codes at or above the gold-set threshold."
id: K4
depends_on: ["K1", "K3L"]
touches: ["apps/discovery-ingest/discovery_ingest/extract/llm/", "apps/api/app/features/discovery/domain/", "apps/discovery-ingest/tests/test_calibrated_confidence.py", "apps/api/tests/features/discovery/test_calibrated_threshold.py", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# K4 - Calibrated per-code confidence

**Depends on:** K1, K3L · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After K4, the extractor returns a confidence for each code. A calibration file maps that value to the precision measured on the reviewed gold set. The candidate's category score uses the calibrated value. The threshold comes from the gold set, at the owner's target precision of 0.80. The prompt version is `ext-7`. The extraction gold gate (I5) runs before integration.

## Read first

- [00-architecture.md](../00-architecture.md): I5 and D-9 of document-resolution, which this package follows for calibration.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- K3L's gold set and its baseline numbers. Without them this chapter does not start (C-12).

## Coordination scope

**Edit:**

- `apps/discovery-ingest/discovery_ingest/extract/llm/` (the prompt template `ext-7`, the parse of the confidence, the calibration lookup)
- `apps/api/app/features/discovery/domain/` (the score uses the calibrated value)

**Add:**

- `apps/discovery-ingest/tests/test_calibrated_confidence.py` (new)
- `apps/api/tests/features/discovery/test_calibrated_threshold.py` (new)
- A calibration file in the extraction folder, written from the gold set
- The inventory row for any new module under `apps/api/app/features/`

**Do not edit:**

- `apps/discovery-ingest/discovery_ingest/extract/llm/evaluation/` beyond reading it (K3 owns it).
- The gold set file (K3L owns it).

## Work items

1. **Loop 1: the calibrated value.**
   - Red, happy: `test_calibrated_confidence_equals_the_table_value` asserts that a raw confidence maps to the table's value for its bin.
   - Red, negative: `test_uncalibrated_extractor_version_is_rejected` asserts that an extractor version with no calibration table fails at load, with a clear error.
   - Green: the calibration lookup, one function, reads the table. The extractor version is checked when it loads.
   - Refactor: one function, `calibrated_precision(code, raw)`. Walk the audit over the calibration module.
2. **Loop 2: the threshold.**
   - Red, happy partner (added at conversion): `test_code_at_the_threshold_is_kept`. This partner is not in the plan.
   - Red, negative: `test_code_below_threshold_is_not_kept` asserts that a code below the threshold is dropped from the candidate's score.
   - Green: the score takes codes at or above the threshold from the gold-set file.
   - Refactor: the threshold is a constant read from the calibration file. The score function takes one list.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Calibrated value | `test_calibrated_confidence_equals_the_table_value` | `test_uncalibrated_extractor_version_is_rejected` |
| Threshold | `test_code_at_the_threshold_is_kept` (partner, added at conversion) | `test_code_below_threshold_is_not_kept` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The extraction gold gate (I5) passes on the 20 gold pages: the grounded rate and the tag precision do not drop. Record both numbers before and after.
- The calibration file names the gold-set version it came from.

## Out of scope

- A new model or a new prompt beyond `ext-7`: K5.
- The page-level codes: K1.

## Verification

```bash
cd apps/discovery-ingest && uv run pytest tests/test_calibrated_confidence.py -q
cd apps/api && uv run pytest tests/features/discovery/test_calibrated_threshold.py tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: both pytest selections pass. The gate exits 0. The gold gate numbers are in the ledger. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-k4` on branch `feat/document-view-k4` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow commands, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
