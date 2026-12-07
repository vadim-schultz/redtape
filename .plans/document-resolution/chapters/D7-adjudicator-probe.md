---
name: Chapter D7 - adjudicator probe
overview: "Chooses the adjudicator model on the gold set against a fixed gate, sets the floor and accept thresholds, and writes calibration_v1.json. Spends neurons inside the ledger cap."
id: D7
depends_on: [D0, D6]
touches:
  - .plans/document-resolution/probes/
  - .plans/document-resolution/run-ledger.md
  - apps/api/app/features/resolution/data/calibration_v1.json
execution: chief-of-staff
isProject: false
---

# D7 - adjudicator probe

**Depends on:** D0, D6 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D7, the adjudicator model is chosen on the gold set with recorded metrics. The floor and accept thresholds are set. `calibration_v1.json` is written. When no model passes the gate, `RESOLVE_LLM_MODEL` stays unset, and the chapter reports why.

## Read first

- 00-architecture.md: Decided, Pipeline and Confidence. Read invariants I5, I8 and I11, and decisions D-8 and D-9.
- Open question O-7 in [gaps-and-decisions.md](../gaps-and-decisions.md): the candidate models.
- The D0 baseline and gold set in the probes folder. The D6 worker must be integrated.

## Coordination scope

**Add:**

- `apps/api/app/features/resolution/data/calibration_v1.json` (new)
- The probe script and its outputs in `.plans/document-resolution/probes/`

**Edit:**

- `.plans/document-resolution/run-ledger.md`

**Do not edit:**

- Any other repository path. This chapter is run by the chief of staff. It changes no other code.
- `DISCOVERY_LLM_MODEL` and the `llm_extract` prompt or schema (I5).

## Work items

1. **Check the inputs.** Confirm that D0 and D6 are integrated. Read the current neuron cap from the run ledger. Do not reuse a value from an earlier run.
2. **Run the probe for at least two models.** Use the candidates in O-7. For each model, record these values:
   - the valid JSON rate.
   - the agreement with the gold labels.
   - the neurons for each call.
   - the projected neurons for the D0 ambiguous band.

   Stop when the run reaches the ledger cap.
3. **Apply the gate.** Pick a model only when its valid JSON rate is at least 0.95 and its agreement is at least 0.90. When no model passes, leave `RESOLVE_LLM_MODEL` unset. Report the result.
4. **Set the thresholds.** Set the floor and accept thresholds from the same data. Write `calibration_v1.json`. Give it a version and a precision table that is sorted and monotone, as D2 requires.
5. **Record the results.** Write each model's metrics to the ledger. Each line names its probe file and its run date.

Source `~/.config/redtape/probe.env` inside the single probe command only. Never print its values. Never source it before `./ci.sh` or pytest.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Model gate | A model with valid JSON of at least 0.95 and agreement of at least 0.90 passes. | A model below either threshold is rejected. `RESOLVE_LLM_MODEL` stays unset. |
| Calibration file | `calibration_v1.json` loads through the D2 `Calibration` parser. | `test_non_monotone_table_is_rejected` (D2) rejects a non-monotone table. |
| Ledger | Each model has a line with metrics, neurons, cap and date. | A model without a line fails the review gate. |

## Review gate

- The ledger records each model, its metrics, its neurons spent, the cap and the run date.
- The chosen model and thresholds follow the gate.
- Spend stays within the cap.
- No value from `probe.env` appears in any file or log.
- `./ci.sh` exits 0 on the loop branch after the calibration file is committed.

## Out of scope

- The adjudicator prompt and its schema. D6 owns them.
- The shadow backfill. D13 owns it.

## Verification

```bash
# Run from the repository root. The probe env is sourced inside this one command.
set -a; . ~/.config/redtape/probe.env; set +a; python3 .plans/document-resolution/probes/adjudicator_probe.py
(cd apps/api && uv run pytest tests/features/resolution -q -k calibration)
./ci.sh
```

Expected: the probe writes its metrics to the probes folder and prints no credential value. The calibration tests pass. `./ci.sh` exits 0.

## Refactor report

_Not applicable. The chief of staff runs this chapter. It adds data and a probe, not code._

## Git workflow

- The chief of staff runs this chapter on the loop branch. Create no chapter branch.
- Commit the calibration file and the ledger update on the loop branch, with the Conventional Commit `feat(resolution): add calibration v1`.
- Do not push, and do not open a pull request.
