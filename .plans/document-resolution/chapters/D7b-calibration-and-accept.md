---
name: Chapter D7b - calibration and accept threshold
overview: "Writes calibration_v1.json from the gold pairs and sets the accept threshold to the lowest score whose measured precision is at least 0.97, or 1.0 when no band reaches it. Records that no adjudicator model passed the D7 gate."
id: D7b
depends_on: [D7]
touches:
  - apps/api/app/features/resolution/data/calibration_v1.json
  - apps/api/app/config.py
  - apps/api/tests/test_config_resolution.py
  - apps/api/tests/features/resolution/domain/
  - .plans/document-resolution/probes/
execution: chapter-implementer
isProject: false
---

# D7b - calibration and accept threshold

**Depends on:** D7 · **Decision:** D-9 (calibration), D-8 (the model gate result)

## Goal

After D7b, `calibration_v1.json` holds a monotone precision table built from the gold pairs, and the `resolution_accept` default in `config.py` equals the accept threshold it implies. The floor stays at its placeholder unless the table says otherwise. No adjudicator model passed the D7 gate, so `RESOLVE_LLM_MODEL` stays unset.

## Inputs

- `.plans/document-resolution/probes/gold_pairs_v1.tsv`: every gold slug pair with its cosine on the German vectors and a same-document flag (6,328 pairs, 238 same).
- The D2 domain: `score_pair` and the `Calibration` parser in `apps/api/app/features/resolution/domain/`.

## Work items

1. **Loop 1: the raw score of a gold pair.** Red, happy: `test_gold_pair_raw_score_uses_the_best_member_cosine` (a pair with cosine 0.9 scores by its member term, the other signals neutral). Red, negative: `test_missing_member_cosine_scores_neutral_not_zero`. Green: a probe script in `probes/` builds the raw score per pair with the D2 function. Add no production code for this step.
2. **Loop 2: the precision table.** Red, happy: `test_calibration_v1_loads_through_the_d2_parser`. Red, negative: `test_calibration_v1_rejects_a_non_monotone_table`. Green: write `calibration_v1.json` with a version and the table, computed by the probe from the raw scores of loop 1.
3. **Loop 3: the accept default.** Red, happy: `test_accept_default_is_the_calibrated_accept`. Red, negative: `test_accept_below_the_floor_is_rejected`. Green: set `resolution_accept` in `config.py` to the calibrated value. Do not change the floor, the hysteresis margin or the weights.

## The accept rule (set by the chief, not free to change)

- Accept is the lowest raw score whose precision over all gold pairs at or above it is at least 0.97, taken from the table.
- If no score reaches 0.97, accept is 1.0. Record that case in the calibration file and in the return.

## Review gate

- No other production code changes. Only the touches list changes.
- The probe script is committed under `probes/`, and its output names the gold file and the date.
- No credential is read. The probe reads only `gold_pairs_v1.tsv`.
- The full gate exits 0 on the chapter branch after the loop-head merge.

## Refactor report

_To be written by the implementer._

## Git workflow

- Base the chapter branch on `feat/document-resolution`.
- Commit the red tests first, then the green change, then the refactor.
- Run the full gate under the shared lock, and report the exit line.
- Do not push, and do not open a pull request.
