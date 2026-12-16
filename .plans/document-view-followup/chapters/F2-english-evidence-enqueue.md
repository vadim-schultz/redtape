---
name: Chapter F2 - English evidence enqueue script
overview: "Adds a dry-run-first script that queues one English translation task for each German evidence text that has no English translation, and refuses every other locale."
id: F2
depends_on: []
touches: ["apps/api/scripts/enqueue_evidence_en.py", "apps/api/tests/scripts/test_enqueue_evidence_en.py"]
execution: chapter-implementer
isProject: false
---

# F2 - English evidence enqueue script

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F2, `python -m scripts.enqueue_evidence_en` reports how many German evidence texts lack an English translation. With `--apply`, it queues one English task for each of them through `enqueue_evidence`. It refuses any locale other than English, and it writes nothing when it refuses.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I-1 and I-3, and Decided (FD-4, FD-6, FD-7).
- [01-rollout.md](../01-rollout.md): the per-chapter gate for code chapters.
- `apps/api/app/features/translation/services/enqueue.py:44`: `enqueue_evidence(texts)`. It queues each distinct German text for each target locale that has no stored translation, keyed by the SHA-256 of the German text. It returns the number of tasks that changed. Its callers: none.
- [L4b-evidence-write-path.md](../../document-view/chapters/L4b-evidence-write-path.md): what counts as an evidence text. It is a source excerpt or an edge condition. Its loop 1 tests already cover the per-text, per-locale rule, so F2 does not repeat them.
- `apps/api/app/features/translation/` and its `evidence` repository: the query that lists the German evidence texts, and the table `evidence_translation`. The implementer finds both and names them in the script's docstring.

## Coordination scope

**Add:**

- `apps/api/scripts/enqueue_evidence_en.py`
- `apps/api/tests/scripts/test_enqueue_evidence_en.py`

**Edit:**

- None.

**Do not edit:**

- `apps/api/app/features/translation/services/enqueue.py`. `enqueue_evidence` is called as it is.
- Any API route, controller or migration (FD-6, I-6).
- The L4b write path.

## Work items

The chapter has two loops. Each loop has a happy-path test and a negative-path test.

### Loop 1: the locale rule

1. **Red.** Write both tests in `apps/api/tests/scripts/test_enqueue_evidence_en.py`.
   - Happy: `test_en_backfill_enqueues_one_task_per_untranslated_text`. Seed two distinct German evidence texts with no `evidence_translation` row. Call the selection function with locale `en`. It returns both texts, and `enqueue_evidence` then creates two English tasks.
   - Negative: `test_locale_other_than_en_is_refused_with_nothing_queued`. Run `main(["--locale", "pl", "--apply"])`. The script exits with code 2, prints a refusal that names the locale, and creates no task.
   - Create `enqueue_evidence_en.py` with the selection function and `main` raising `NotImplementedError`. Both tests must fail on that exception.
   - Commit the red tests before the green change.
2. **Green.** Implement the locale check first. A locale other than `en` returns exit code 2 before any database call. Then implement the selection, which lists the German evidence texts and filters out the ones with an English row.
3. **Refactor.** Walk the refactor audit over the script.

### Loop 2: dry run and apply

1. **Red.** Add both tests to the same file.
   - Happy: `test_dry_run_counts_without_writing_then_apply_queues_the_same_set`. Run `main([])` on two untranslated texts. The report line reads `texts=2 pending=2 queued=0 dry_run=true`, and no task exists. Then run `main(["--apply"])`. The report line reads `texts=2 pending=2 queued=2`.
   - Negative: `test_apply_on_an_already_queued_set_writes_nothing`. Run `main(["--apply"])` a second time on the same data. The report line reads `queued=0`, and the task count does not change.
   - Both fail on the stub. Confirm that.
   - Commit the red tests before the green change.
2. **Green.** Implement the report and the apply path. The dry run calls only the selection. The apply path calls `enqueue_evidence` once with the selected texts.
3. **Refactor.** Audit the script again.

### Refactor candidates

- The locale check is a guard clause at the top of `main`. Do not nest it in the apply path.
- The selection and the report are separate functions, and each does one thing.
- The apply flag chooses the write path once, in `main`. It is not a boolean parameter on the selection function.
- The constant for the allowed locale is a module-level `Final`, named for the English locale. Do not repeat the string.
- Type the selected texts as `Sequence[str]`, and the counts as `int`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Locale rule | `test_en_backfill_enqueues_one_task_per_untranslated_text` | `test_locale_other_than_en_is_refused_with_nothing_queued` |
| Dry run and apply | `test_dry_run_counts_without_writing_then_apply_queues_the_same_set` | `test_apply_on_an_already_queued_set_writes_nothing` |

## Review gate

- Both loops have a red commit, a green commit and a refactor report.
- `ruff check apps/api/scripts/enqueue_evidence_en.py` passes, with docstrings on the module and on each public function.
- The script is fully typed.
- The script enqueues no locale other than `en`. A test covers the refusal.
- No file outside Coordination scope changed. The verification command passes, and the local gate passes on the chapter branch.

## Out of scope

- The live run of the script, which is F8.
- Locales after English, which need a new owner decision (FO-4).
- The evidence drain itself, which the L4b chapter owns.

## Verification

```bash
# Run from apps/api, with the chapter branch checked out.
.venv/bin/python -m pytest tests/scripts/test_enqueue_evidence_en.py -q
.venv/bin/python -m ruff check scripts/enqueue_evidence_en.py
```

Expected: the pytest run reports four passed, with no failures. Ruff reports no findings.

## Refactor report

_The refactor pass is filled in by the implementer. It must name the functions it split, the audit items it checked, and any item it did not change, with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-view`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/f2-english-evidence-enqueue`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. It passes when the log's `gate_exit=` line reads 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
