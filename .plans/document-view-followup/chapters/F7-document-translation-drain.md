---
name: Chapter F7 - Document translation drain (L3)
overview: "Drains the document translation units that the rung-2 summaries created, for each target locale, and records the coverage and the neurons."
id: F7
depends_on: ["F6"]
touches: []
execution: chief-of-staff
isProject: false
---

# F7 - Document translation drain (L3)

**Depends on:** F6 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F7, each rung-2 document has a translation in each target locale that the drain reached, stored in `description_i18n`. The ledger holds the coverage per locale and the neurons of the run.

## Read first

- [00-architecture.md](../00-architecture.md): FD-1, FD-9 and I-5, I-7.
- [../../document-view/chapters/L3-document-translation.md](../../document-view/chapters/L3-document-translation.md): a rung-2 summary enqueues one document unit per target locale. A rung-0 document reuses its representative's translation and adds no unit. A rung-1 text is not translated.
- [chapters/F6-summary-synthesis-run.md](F6-summary-synthesis-run.md): the F6 entry in the ledger, with the count of rung-2 summaries and the faithfulness result. F7 runs only if that gate passed.
- `apps/discovery-ingest/discovery_ingest/worker/translate_drain.py` and `translate_batch.py`: how the translation drain claims a subject kind. The `translate drain` CLI takes `--unit card` or `--unit snapshot`. Whether the card unit claims document subjects is confirmed in step 2.

## Coordination scope

**Add:** none.

**Edit:** the run ledger only.

**Do not edit:** any code.

## Work items

1. **Owner gate.** Record the owner's approval of the drain and its neuron estimate, with the date. The estimate is the number of pending document units times the per-unit cost measured in step 4.
2. **Claim check.** Run `translate summary`. Record the pending document units by locale. Read the translation drain, and confirm that it claims the document subject. If it does not, stop and report. A code chapter is then needed. Do not write one in this chapter.
3. **Engine.** Use the engine and model that P1 used: `TRANSLATION_ENGINE=llm` and `TRANSLATION_LLM_MODEL=@cf/mistralai/mistral-small-3.1-24b-instruct`. Read them from the live configuration before the run. Record the values.
4. **Per-unit cost.** Run one chunk of 10 batches, `--max-tasks 10 --max-batches 1`. Record its neurons. The estimate is the pending count times the cost per task.
5. **Drain.** Run the translation drain in chunks of 100 batches, `python -m discovery_ingest translate drain --engine llm --max-batches 100 --neuron-budget <value>`, with the probe environment sourced inside the command. The CLI requires `--neuron-budget`. Set it above the chunk's expected spend. That is a tool setting, not a cap (FD-1). Record each chunk's JSON line.
6. **Stop rules.** A chunk stops the drain when its report says `succeeded` is false, or when failed tasks are more than 10% of the tasks completed in that chunk, or when the API returns an error twice in a row. A stopped step records its partial count and does not resume on its own.
7. **Coverage.** For each target locale, count the rung-2 documents with a `description_i18n` value for that locale, and record the share of the rung-2 documents.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Claim check | The translation drain claims document subjects, and `translate summary` shows them pending | The drain does not claim them. The chapter stops and reports that a code chapter is needed. |
| Drain chunks | Each chunk reports `succeeded` true, and failed tasks are at or below 10% of completed | A chunk breaks a stop rule. The step records the partial count and stops. |
| Coverage | Each locale is recorded, with its count and share | A locale cannot be read. It is recorded as unavailable, with the reason. |

## Review gate

- The owner's approval and the estimate are in the ledger before the drain.
- The claim check is recorded, with the result of the read of the drain.
- Each chunk has its neuron figure, and the total is recorded.
- The coverage per locale is recorded, with the rung-2 denominator.
- No probe value appears in the ledger, a commit or a report.

## Out of scope

- Translating rung-1 text, which L3 does not do.
- A code change to the drain, if the claim check fails. That needs a new chapter.

## Verification

```bash
# Run from apps/discovery-ingest. The probe environment is sourced inside the command only.
cd apps/discovery-ingest && set -a && . ~/.config/redtape/probe.env && set +a && TRANSLATION_ENGINE=llm TRANSLATION_LLM_MODEL=<live value> .venv/bin/python -m discovery_ingest translate drain --engine llm --max-batches 100 --neuron-budget <value>
```

Expected: each chunk prints one JSON report, with its completed, failed and neuron counts. The coverage counts for each locale are recorded.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Record the results in `.plans/document-view-followup/run-ledger.md`.
- The chief of staff commits the ledger change when the owner asks for a push.
- Create no chapter branch and open no pull request.
