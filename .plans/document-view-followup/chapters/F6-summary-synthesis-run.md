---
name: Chapter F6 - Rung-2 summary synthesis run (S2)
overview: "Queues the summary tasks for the rung-2 documents, drains them through the synthesis worker, checks a sample of the stored summaries, and records the neurons."
id: F6
depends_on: ["F1", "F5"]
touches: []
execution: chief-of-staff
isProject: false
---

# F6 - Rung-2 summary synthesis run (S2)

**Depends on:** F1, F5 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F6, each document that is rung 2 when the run starts has a German summary written by the synthesis worker, with `summary_origin` and `summary_input_hash` set. A sample of those summaries has passed the faithfulness gate, and the ledger holds the neurons of the run.

## Read first

- [00-architecture.md](../00-architecture.md): FD-1, FD-5 (the rung-2 set), FD-8 and I-5, I-7.
- [gaps-and-decisions.md](../gaps-and-decisions.md): FO-2, the synthesis model. It must be answered before this chapter starts.
- [chapters/F1-rung-two-summary-enqueue.md](F1-rung-two-summary-enqueue.md): the script that queues the tasks.
- [../../document-view/chapters/S2-llm-summary-synthesis.md](../../document-view/chapters/S2-llm-summary-synthesis.md) and [../../document-view/chapters/S2c-summary-worker-dispatch.md](../../document-view/chapters/S2c-summary-worker-dispatch.md): the synthesis contract. The worker writes at most 280 characters, constrained to the packet's excerpts. A blocked output fails its task, and the document keeps rung 1.
- `apps/discovery-ingest/discovery_ingest/resolution/run.py`: `run_resolve` and `_check_price`. The summarizer is set only when `RESOLVE_LLM_MODEL` is set. The model must have a price in `known_models()`.
- `apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py`: `run_resolve_batch` settles verdict packets first, then summary tasks. A verdict packet in the queue is also spent in this run.
- The F5 entry in the ledger, for the K6 documents that F5 added.

## Coordination scope

**Add:** none.

**Edit:** the run ledger only.

**Do not edit:** any code. The synthesis guard and the composer are not changed here. A guard that rejects too many outputs is reported, not tuned.

## Work items

1. **Owner gate.** Record the owner's answer to FO-2 with its date. Confirm in code, without a model call, that the model is in `known_models()`. If it is not, stop and report.
2. **Queue state.** Run `resolve summary`. Record the ready verdict packets and the ready summary tasks. If verdict packets are ready, the drain spends on them too, because verdicts run first. Record that, and the owner decides whether the run proceeds.
3. **Count.** Run the F1 dry run, `python -m scripts.enqueue_rung2_summaries`, from `apps/api`, with the probe environment sourced inside the command. Record `rung_two=N`. This count includes the F5 documents.
4. **Apply.** Run `python -m scripts.enqueue_rung2_summaries --apply`. Record `queued=N`.
5. **Per-call cost.** Run one drain chunk of 10 tasks, `--max-tasks 10 --max-batches 1`, as the first chunk of step 6. Record its neurons. The estimate for the run is N divided by 10, times that figure. Record the estimate, and get the owner's approval before the remaining chunks of step 6 start.
6. **Drain.** Run the resolve drain in chunks: `RESOLVE_LLM_MODEL=<FO-2> python -m discovery_ingest resolve drain --max-tasks 20 --max-batches 100 --neuron-budget <value> --time-budget-seconds <bound>`, with the probe environment sourced inside the command. The CLI requires `--neuron-budget`. Set it above the chunk's expected spend, so the CLI does not stop the chunk. That is a tool setting, not a cap (FD-1). Record each chunk's JSON line.
7. **Stop rules.** A chunk stops the drain when its report says `succeeded` is false, or when blocked or failed tasks are more than 10% of the tasks completed in that chunk, or when the API returns an error twice in a row. A stopped step records its partial count and does not resume on its own.
8. **Served check.** Pick one synthesized document from the run. Read it through the public API. Its `description` must be the stored summary. If it is not, the output is stored but not served. Stop and report that. It is a finding for a new chapter, not a fix in this one.
9. **Faithfulness sample.** Draw 50 synthesized summaries, with a fixed seed recorded in the ledger. For each, read the summary against its packet's excerpts (the `member_excerpts` for that document, as the run saw them). A summary is faithful when it contains no number, name or claim that the excerpts do not support. Record the count. The gate is at least 45 of 50, the same 90% gate as O-7. Below the gate, stop F7, and report the failures by document ID.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Model is priced | The model is in `known_models()` | It is not. The chapter stops before the queue is touched. |
| Queue count | `rung_two=N` matches the F1 dry run | The count differs from the F1 dry run. The chapter stops and reports. |
| Drain chunks | Each chunk reports `succeeded` true, and blocked plus failed tasks are at or below 10% of completed | A chunk breaks a stop rule. The step records the partial count and stops. |
| Served summary | The public API returns the stored summary for the sampled document | It returns the composed text. The chapter reports a served-output gap. |
| Faithfulness sample | At least 45 of 50 sampled summaries are faithful | Fewer than 45. The chapter stops before F7 and lists the failures. |

## Review gate

- FO-2 is answered in the ledger, with the date.
- The queue state, including verdict packets, is recorded before the apply.
- `rung_two=N` is recorded, with the per-call cost and the estimate. The owner's approval of the estimate is in the ledger before the drain.
- Each chunk has its neuron figure, and the total is recorded.
- The served-output check and the faithfulness sample are recorded with their counts.
- No probe value appears in the ledger, a commit or a report.

## Out of scope

- Changes to the synthesis guard, the worker, or the composer.
- Translating the synthesized summaries. That is F7.
- Rung 1 text, which is not translated (L3 translates rung 2 only).

## Verification

```bash
# Run from the repository root. The probe environment is sourced inside each command only.
cd apps/api && set -a && . ~/.config/redtape/probe.env && set +a && .venv/bin/python -m scripts.enqueue_rung2_summaries
cd apps/discovery-ingest && set -a && . ~/.config/redtape/probe.env && set +a && RESOLVE_LLM_MODEL=<FO-2 model> .venv/bin/python -m discovery_ingest resolve drain --max-tasks 20 --max-batches 100 --neuron-budget <value> --time-budget-seconds <bound>
```

Expected: the dry run reports `rung_two=N` with `queued=0`. Each drain chunk prints one JSON report, with its completed, blocked, failed and neuron counts.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Record the results in `.plans/document-view-followup/run-ledger.md`.
- The chief of staff commits the ledger change when the owner asks for a push.
- Create no chapter branch and open no pull request.
