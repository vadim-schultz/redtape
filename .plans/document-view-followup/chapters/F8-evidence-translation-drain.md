---
name: Chapter F8 - Evidence translation drain, English (L4)
overview: "Queues the English translation of each German evidence text that lacks one, drains the queue, and records the coverage and the neurons."
id: F8
depends_on: ["F2"]
touches: []
execution: chief-of-staff
isProject: false
---

# F8 - Evidence translation drain, English (L4)

**Depends on:** F2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F8, each German evidence text has an English translation in `evidence_translation`, for every text the drain reached. The ledger holds the counts and the neurons of the run.

## Read first

- [00-architecture.md](../00-architecture.md): FD-1, FD-7 (English first), FD-9 and I-3, I-5, I-7.
- [../../document-view/chapters/L4-evidence-translation.md](../../document-view/chapters/L4-evidence-translation.md) and [../../document-view/chapters/L4b-evidence-write-path.md](../../document-view/chapters/L4b-evidence-write-path.md): the evidence subject, keyed by the SHA-256 of the German text. Completion writes one `evidence_translation` row for each text and locale.
- [chapters/F2-english-evidence-enqueue.md](F2-english-evidence-enqueue.md): the script that queues the English tasks.
- [../../document-view/gaps-and-decisions.md](../../document-view/gaps-and-decisions.md), D-16: the evidence drain starts with English.

## Coordination scope

**Add:** none.

**Edit:** the run ledger only.

**Do not edit:** any code.

## Work items

This chapter can run while F5 runs. The two drains use different queues.

1. **Owner gate.** Record the owner's approval of the English run and its neuron estimate, with the date.
2. **Dry run.** Run `python -m scripts.enqueue_evidence_en` from `apps/api`, with the probe environment sourced inside the command. Record `texts` and `pending`. Then run it with `--apply`, and record `queued`.
3. **Claim check.** Run `translate summary`. Record the pending evidence units. Read the translation drain, and confirm that it claims the evidence subject. If it does not, stop and report. Do not write code in this chapter.
4. **Engine.** Use the engine and model that F7 uses, read from the live configuration. Record the values.
5. **Per-task cost.** Run one chunk of 10 batches, `--max-tasks 10 --max-batches 1`. Record its neurons. The estimate is the pending count times the cost per task.
6. **Drain.** Run the translation drain in chunks of 100 batches, with `--engine llm` and the same `--neuron-budget` setting as F7. Record each chunk's JSON line. The CLI requires the budget. Set it above the chunk's expected spend. That is a tool setting, not a cap (FD-1).
7. **Stop rules.** A chunk stops the drain when its report says `succeeded` is false, or when failed tasks are more than 10% of the tasks completed in that chunk, or when the API returns an error twice in a row. A stopped step records its partial count and does not resume on its own.
8. **Coverage.** Count the `evidence_translation` rows for `en`, and count the distinct German texts. Record both, and the share.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Enqueue | `queued` equals `pending` in the apply | The apply queues fewer tasks than pending. The chapter stops and reports. |
| Claim check | The translation drain claims evidence subjects | It does not. The chapter stops and reports that a code chapter is needed. |
| Drain chunks | Each chunk reports `succeeded` true, and failed tasks are at or below 10% of completed | A chunk breaks a stop rule. The step records the partial count and stops. |
| Coverage | The English row count is recorded beside the distinct text count | A count cannot be read. It is recorded as unavailable, with the reason. |

## Review gate

- The owner's approval and the estimate are in the ledger before the apply.
- Dry-run and apply counts are recorded.
- The claim check is recorded, with the result of the read of the drain.
- Each chunk has its neuron figure, and the total is recorded.
- The coverage is recorded for English only. No other locale is drained.
- No probe value appears in the ledger, a commit or a report.

## Out of scope

- Locales other than English (FO-4).
- A code change to the drain, if the claim check fails. That needs a new chapter.

## Verification

```bash
# Run from apps/api, then from apps/discovery-ingest. The probe environment is sourced inside each command only.
cd apps/api && set -a && . ~/.config/redtape/probe.env && set +a && .venv/bin/python -m scripts.enqueue_evidence_en --apply
cd apps/discovery-ingest && set -a && . ~/.config/redtape/probe.env && set +a && TRANSLATION_ENGINE=llm TRANSLATION_LLM_MODEL=<live value> .venv/bin/python -m discovery_ingest translate drain --engine llm --max-batches 100 --neuron-budget <value>
```

Expected: the apply reports `queued` equal to `pending`. Each drain chunk prints one JSON report, with its counts and neurons.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Record the results in `.plans/document-view-followup/run-ledger.md`.
- The chief of staff commits the ledger change when the owner asks for a push.
- Create no chapter branch and open no pull request.
