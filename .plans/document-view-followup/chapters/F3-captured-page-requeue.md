---
name: Chapter F3 - Captured-page requeue script for K6
overview: "Adds a dry-run-first script that selects the captured pages named by the owner's K6 population and queues one llm_extract task for each, without changing any API route."
id: F3
depends_on: []
touches: ["apps/api/scripts/requeue_captured_pages.py", "apps/api/tests/scripts/test_requeue_captured_pages.py"]
execution: chapter-implementer
isProject: false
---

# F3 - Captured-page requeue script for K6

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F3, `python -m scripts.requeue_captured_pages --population mention` (or `--population snapshot`) reports how many captured pages the population selects, and it queues nothing. With `--apply`, it queues one `llm_extract` task for each selected page, keyed by the model in `LLM_MODEL`. It refuses to run without a model, and it selects no page that has a document.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I-1 and I-6, and Decided (FD-4, FD-6, FD-8).
- [01-rollout.md](../01-rollout.md): the per-chapter gate for code chapters.
- [gaps-and-decisions.md](../gaps-and-decisions.md): FO-1, which sets the two populations, and FO-3, which sets the model.
- `.plans/document-view/run-ledger.md`, entries of 2026-12-15 and 2026-12-16. They hold the two counts and their definitions. The mention population is 51 pages with a stored mention and no document. The snapshot population is 614 services, which is 584 with no mention and 30 with a mention and no `document_member` link. F3 must reproduce whichever count the owner chooses, using the same definition, before `--apply` is allowed.
- `apps/discovery-ingest/discovery_ingest/cli/llm/commands.py:131`: `llm requeue`. It queues `llm_extract` for the latest snapshots under the current model key, with a `--host` filter and a `--stale-only` option. It refuses to run without `LLM_MODEL` (exit code `EXIT_MISSING_MODEL`). F3 follows its key and its refusal, and it does not change it.
- The API service and controller behind `llm requeue`: `apps/api/app/features/discovery/services/task_queue.py` and `apps/api/app/features/discovery/controllers/machine_tasks.py`. The implementer reads them to find the task row that `llm requeue` writes, and writes the same row from the script.

## Coordination scope

**Add:**

- `apps/api/scripts/requeue_captured_pages.py`
- `apps/api/tests/scripts/test_requeue_captured_pages.py`

**Edit:**

- None.

**Do not edit:**

- Any API route, controller or migration (FD-6, I-6). If the task row cannot be written from a script, stop and report. Do not add a route.
- `apps/discovery-ingest/`. The `llm requeue` command is the reference for the key and the refusal, and this chapter does not change it.

## Work items

The chapter has two loops. Each loop has a happy-path test and a negative-path test.

### Loop 1: the population

1. **Red.** Write both tests in `apps/api/tests/scripts/test_requeue_captured_pages.py`.
   - Happy: `test_mention_population_selects_pages_with_a_mention_and_no_document`. Seed one catalogue service with an `html_snapshot` and a mention whose candidate is not a `document_member`, and one service with a snapshot and a document link. Call `select_pages(session, population="mention")`. It returns the first service's snapshot only.
   - Negative: `test_page_with_a_document_is_never_selected_in_any_population`. Run the selection for both `mention` and `snapshot` on a service that has a document link. Neither selects it. Run `main(["--population", "unknown"])`. It exits with code 2, and it selects nothing.
   - Create `requeue_captured_pages.py` with `select_pages` and `main` raising `NotImplementedError`. Both tests must fail on that exception.
   - Commit the red tests before the green change.
2. **Green.** Implement `select_pages`. Each population is a query: `mention` selects a service with a mention and no document link, and `snapshot` selects a service with an `html_snapshot` and no document link. An unknown population is refused before any query runs.
3. **Refactor.** Walk the refactor audit over the script.

### Loop 2: dry run, model check and apply

1. **Red.** Add both tests to the same file.
   - Happy: `test_apply_queues_one_extract_task_per_selected_page_under_the_model`. Set `LLM_MODEL` to a test model and run `main(["--population", "mention", "--apply"])` on two selected pages. The report reads `selected=2 queued=2 model=<test model>`, and two `llm_extract` tasks exist, each keyed by that model.
   - Negative: `test_dry_run_queues_nothing_and_missing_model_is_refused`. Run `main(["--population", "mention"])` on the same data. The report reads `selected=2 queued=0 dry_run=true`, and no task exists. Run it with `LLM_MODEL` unset and `--apply`. It exits with the same code that the `llm requeue` refusal uses (`EXIT_MISSING_MODEL` in discovery-ingest, whose value the implementer reads there), and it queues nothing.
   - Both fail on the stub. Confirm that.
   - Commit the red tests before the green change.
2. **Green.** Implement the report, the model check and the apply path. The model check runs before the apply path. The apply path writes one task row for each selected page, with the key that `llm requeue` writes.
3. **Refactor.** Audit the script again.

### Refactor candidates

- The population names map to query functions through one dispatch table, `_SELECTORS: Final[Mapping[str, Callable[...]]]`. Do not put a `match` on the name inside `select_pages` with query logic in each arm (match-dispatch rule).
- The model check is a guard clause in `main`, before the apply branch.
- The apply flag chooses the write path once, in `main`.
- The task row is built in one helper, `_extract_task_for(page, model)`, so the key is set in one place.
- The count and the model are reported in one function, which returns the report line.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Population | `test_mention_population_selects_pages_with_a_mention_and_no_document` | `test_page_with_a_document_is_never_selected_in_any_population` |
| Dry run, model and apply | `test_apply_queues_one_extract_task_per_selected_page_under_the_model` | `test_dry_run_queues_nothing_and_missing_model_is_refused` |

## Review gate

- Both loops have a red commit, a green commit and a refactor report.
- `ruff check apps/api/scripts/requeue_captured_pages.py` passes, with docstrings on the module and on each public function.
- The script is fully typed.
- The script's dry run reproduces the owner's count against the production database before any `--apply`. That run is part of F5, and it is recorded there. F3's own tests use seeded data only.
- No file outside Coordination scope changed. The verification command passes, and the local gate passes on the chapter branch.

## Out of scope

- The live dry run and apply against production, which is F5.
- The choice of population and model, which the owner makes (FO-1, FO-3).
- Any change to `llm requeue` or to the extraction code.

## Verification

```bash
# Run from apps/api, with the chapter branch checked out.
.venv/bin/python -m pytest tests/scripts/test_requeue_captured_pages.py -q
.venv/bin/python -m ruff check scripts/requeue_captured_pages.py
```

Expected: the pytest run reports four passed, with no failures. Ruff reports no findings.

## Refactor report

_The refactor pass is filled in by the implementer. It must name the functions it split, the audit items it checked, and any item it did not change, with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-view`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/f3-captured-page-requeue`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. It passes when the log's `gate_exit=` line reads 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
