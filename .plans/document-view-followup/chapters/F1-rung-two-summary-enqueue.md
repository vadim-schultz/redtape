---
name: Chapter F1 - Rung-2 summary enqueue script
overview: "Adds a dry-run-first script that queues one summary task for each document whose summary is rung 2, and for no other document."
id: F1
depends_on: []
touches: ["apps/api/scripts/enqueue_rung2_summaries.py", "apps/api/tests/scripts/test_enqueue_rung2_summaries.py"]
execution: chapter-implementer
isProject: false
---

# F1 - Rung-2 summary enqueue script

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F1, `python -m scripts.enqueue_rung2_summaries` reports how many documents are rung 2. With `--apply`, it queues one summary task for each of them through `ResolutionQueue.enqueue_summary`, and it queues no task for a rung-0 or rung-1 document.

## Read first

- [00-architecture.md](../00-architecture.md): Purpose (the missing caller), Invariants I-1 and I-2, and Decided (FD-4, FD-5, FD-6).
- [01-rollout.md](../01-rollout.md): the per-chapter gate for code chapters.
- `apps/api/app/features/documents/domain/summary.py`: `compose_summary` and `SummaryRung`. Rung 2 is `SummaryRung.NEEDS_SYNTHESIS`. `compose_summary` returns it when the representative is not kept as rung 0 and no member excerpt is usable.
- `apps/api/app/features/documents/domain/card_standing.py:40`: `german_of`. The card builder calls it before `compose_summary` (`apps/api/app/features/documents/domain/card_builder.py:103`). The script must pass the same inputs, so that the rung it selects is the rung the card shows.
- `apps/api/app/features/documents/repository.py:609`: `member_excerpts`, which returns the `MemberExcerpt` list for each document.
- `apps/api/app/features/documents/dependencies.py:78`: `_is_fragment`, the fragment check that the composer takes.
- `apps/api/app/features/resolution/services/queue.py:221` and `:246`: `enqueue_summary` and `_summary_target`. `enqueue_summary` returns `True` when an open summary task carries the packet hash. It queues nothing when the packet is already settled.

## Coordination scope

**Add:**

- `apps/api/scripts/enqueue_rung2_summaries.py`
- `apps/api/tests/scripts/test_enqueue_rung2_summaries.py`

**Edit:**

- None.

**Do not edit:**

- `apps/api/app/features/resolution/services/queue.py`. A change there is a code fix to the queue. If `enqueue_summary` cannot serve the script as written, stop and report it to the chief of staff.
- `apps/api/app/features/documents/domain/summary.py`. The composer is the rung definition, and this chapter reads it only.
- Any API route, controller or migration (FD-6, I-6).

## Work items

The chapter has two loops. Each loop has a happy-path test and a negative-path test. Each loop is complete only when both pass.

### Loop 1: which documents get a summary task

1. **Red.** Write both tests in `apps/api/tests/scripts/test_enqueue_rung2_summaries.py`.
   - Happy: `test_rung_two_document_gets_one_summary_task`. Build a document whose representative fails the quality check, and whose member excerpts have no usable text. Call the selection function. It returns that document, and the queue then holds one open summary task for it.
   - Negative: `test_rung_zero_and_one_documents_get_no_summary_task`. Build one document at rung 0 (a passing representative and one source) and one at rung 1 (a usable excerpt). Call the selection function. Neither document is selected, neither gets a task, and neither summary column changes.
   - Create `enqueue_rung2_summaries.py` with `select_rung_two_documents` raising `NotImplementedError`. Run the tests. Both must fail with `NotImplementedError`. A failure from an import, a fixture or a typo does not count.
   - Commit the red tests before the green change.
2. **Green.** Implement `select_rung_two_documents(session)`. It loads each document with its member excerpts and its representative text, and calls `compose_summary` with `is_fragment=_is_fragment`. It keeps the documents whose rung is `SummaryRung.NEEDS_SYNTHESIS`. Then it calls `ResolutionQueue.enqueue_summary` for each kept document. It makes that call only in the apply path (loop 2). Make the minimum change that passes both tests.
3. **Refactor.** Walk the refactor audit over the script, as the refactor-step rule requires. The candidates are listed below.

### Loop 2: dry run and apply

1. **Red.** Add both tests to the same test file.
   - Happy: `test_apply_queues_the_rung_two_set_and_reports_the_count`. Run `main(["--apply"])` on a session with two rung-2 documents and one rung-0 document. The report line reads `rung_two=2 queued=2`. The queue holds two open summary tasks.
   - Negative: `test_dry_run_writes_nothing`. Run `main([])` on the same session. The report line reads `rung_two=2 queued=0 dry_run=true`. No `ResolutionTask` row exists. An unknown flag exits with code 2 and writes nothing.
   - Both fail, because `main` does not exist yet. Stub `main` so that it raises `NotImplementedError`, and confirm that both tests fail on it.
   - Commit the red tests before the green change.
2. **Green.** Implement `main(argv)`. It parses `--apply`, calls `select_rung_two_documents`, calls `enqueue_summary` only when `--apply` is set, and prints the report line. The dry run prints `queued=0 dry_run=true`.
3. **Refactor.** Audit the script again, now that both loops are in.

### Refactor candidates

- The script's `main` parses arguments, selects, enqueues and reports. Split it into named functions: one for the rung filter, one for the enqueue loop, and one for the report line. Each function does one thing.
- The rung filter is one predicate, `_is_rung_two(summary)`. It has no branch on the rung's value outside `SummaryRung`.
- The `--apply` flag selects the write path once, in `main`. Do not thread it as a boolean through the selection function (boolean-parameter check).
- The per-document loop has one level of nesting. Put the per-document work in a helper.
- Type the selection result as `list[UUID]`, and the report counts as `int`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Which documents are selected | `test_rung_two_document_gets_one_summary_task` | `test_rung_zero_and_one_documents_get_no_summary_task` |
| Dry run and apply | `test_apply_queues_the_rung_two_set_and_reports_the_count` | `test_dry_run_writes_nothing` |

## Review gate

- Both loops have a red commit, then a green commit, then a refactor report.
- `ruff check apps/api/scripts/enqueue_rung2_summaries.py` passes. The script has docstrings on the module and on each public function.
- The script's signatures are fully typed.
- No file outside Coordination scope changed.
- The verification command passes, and the local gate passes on the chapter branch.

## Out of scope

- Running the script against production. That is F6, a live step.
- The rung definition, which the S1 chapter owns.
- Any change to `enqueue_summary`.

## Verification

```bash
# Run from apps/api, with the chapter branch checked out.
.venv/bin/python -m pytest tests/scripts/test_enqueue_rung2_summaries.py -q
.venv/bin/python -m ruff check scripts/enqueue_rung2_summaries.py
```

Expected: the pytest run reports four passed, with no failures. Ruff reports no findings.

## Refactor report

_The refactor pass is filled in by the implementer. It must name the functions it split, the audit items it checked, and any item it did not change, with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-view`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/f1-rung-two-summary-enqueue`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. It passes when the log's `gate_exit=` line reads 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
