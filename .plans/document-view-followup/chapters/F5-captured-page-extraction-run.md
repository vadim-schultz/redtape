---
name: Chapter F5 - Captured-page re-extraction run (K6)
overview: "Re-extracts the captured pages that the owner's K6 population names, after the dry run reproduces the owner's count, and records the neurons."
id: F5
depends_on: ["F3", "F4"]
touches: []
execution: chief-of-staff
isProject: false
---

# F5 - Captured-page re-extraction run (K6)

**Depends on:** F3, F4 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F5, the captured pages in the owner's K6 population have an extraction under the model in FO-3, and the ledger holds the neuron count of the run. The run also records how many documents the new extractions added, and what the K2 dry run reports after it.

## Read first

- [00-architecture.md](../00-architecture.md): FD-1 (no cap), FD-8 (K6 runs before S2), FD-9 (live steps run from the loop branch head) and I-4, I-5 and I-7.
- [gaps-and-decisions.md](../gaps-and-decisions.md): FO-1 (the population) and FO-3 (the model). Both must have an answer before this chapter starts. If either is open, the default applies, and the ledger says so.
- [chapters/F3-captured-page-requeue.md](F3-captured-page-requeue.md): the script and its refusals.
- The F4 row in the ledger: the before values.
- [../../document-view/run-ledger.md](../../document-view/run-ledger.md), entries of 2026-12-16: the two populations and their definitions.

## Coordination scope

**Add:** none.

**Edit:** the run ledger only.

**Do not edit:** any code. If a run needs a code change, stop and report it.

## Work items

1. **Owner gate.** Record the owner's answer to FO-1 and FO-3 in the ledger, with the date. Record the model's neuron price from `known_models()`, read in code without a model call. Record the estimate: the population count times the per-page cost from the K6 entry, about 50 neurons each.
2. **Dry run.** Run `python -m scripts.requeue_captured_pages --population <mention|snapshot>` from `apps/api`, with the probe environment sourced inside the command and `LLM_MODEL` set to the model in FO-3. The report line gives `selected=N queued=0 dry_run=true`. The stop rule applies here: if N is not the owner's count (51 or 614), stop and report the difference. Do not apply.
3. **Apply.** After the owner has approved N, run the same command with `--apply`. Record `queued=N`.
4. **Drain.** Run the extraction queue with `python -m discovery_ingest worker drain`, restricted to `llm_extract`. The chief of staff confirms the kind option with `--help` before the first run. The chapter's model is the same as FO-3. Run in chunks of 100 batches, as P1 did for the translation drain. After each chunk, record its JSON line: completed, failed, and neurons.
5. **Stop rules.** A chunk stops the drain when its report says `succeeded` is false, or when failed tasks are more than 10% of the tasks completed in that chunk, or when the API returns an error twice in a row. A stopped step records its partial count and does not resume on its own. The owner decides when to continue. The stop rules do not use a neuron cap (FD-1).
6. **Post-run counts.** Count the documents again, and the `document_member` rows. Record the difference from the F4 counts.
7. **K2 check.** Run the K2 dry run, `python -m scripts.backfill_pvog_category_codes` without `--apply`. Record its `planned_updates`. If it is above zero, the owner decides whether a second K2 apply runs. That is a new approval, separate from the one of 2026-12-16.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Population reproduces the owner's count | The dry run reports N equal to the owner's count | N differs from the owner's count. The chapter stops before `--apply` and reports the difference. |
| Extraction drains to completion | Each chunk reports `succeeded` true, and the queue for `llm_extract` is empty or below the stop rule | A chunk stops on a rule in step 5. The step records the partial count and stops. |
| Neurons recorded | The ledger holds the neurons of each chunk and the total | A chunk without a neuron figure is recorded as unknown, and the total is marked partial. |

## Review gate

- The owner's answers to FO-1 and FO-3 are recorded with their dates.
- The dry-run count matches the owner's count, or the step stopped and reported.
- Each chunk has its neuron figure in the ledger.
- The post-run counts and the K2 dry-run result are recorded.
- No probe value appears in the ledger, a commit or a report.

## Out of scope

- The S2 run, which is F6. It runs after this chapter, so that the K6 documents are in the rung-2 set (FD-8).
- A second K2 apply. It needs its own approval.
- Any change to the extraction model or code.

## Verification

```bash
# Run from the repository root. The probe environment is sourced inside each command only.
cd apps/api && set -a && . ~/.config/redtape/probe.env && set +a && LLM_MODEL=<FO-3 model> .venv/bin/python -m scripts.requeue_captured_pages --population <FO-1 population>
cd apps/discovery-ingest && set -a && . ~/.config/redtape/probe.env && set +a && LLM_MODEL=<FO-3 model> .venv/bin/python -m discovery_ingest worker drain --max-batches 100 --time-budget-seconds <bound>
```

Expected: the dry-run count equals the owner's count. Each drain chunk reports its completed and failed counts and its neurons, and the ledger holds them.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Record the results in `.plans/document-view-followup/run-ledger.md`.
- The chief of staff commits the ledger change when the owner asks for a push.
- Create no chapter branch and open no pull request.
