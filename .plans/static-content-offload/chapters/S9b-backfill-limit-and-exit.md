---
name: Chapter S9b - Backfill row limit and stop exit codes
overview: "The backfill takes a total row limit, and every backfill script exits 2 on any stop, so a scheduler and the runbook see a stop without reading its output."
id: S9b
depends_on: [S9]
touches:
  - apps/api/scripts/backfill_common.py
  - apps/api/scripts/backfill_search.py
  - apps/api/scripts/backfill_translations.py
  - apps/api/scripts/backfill_search_locale.py
  - apps/api/scripts/backfill_snapshot_translations.py
  - apps/api/scripts/upgrade_tail_translations.py
  - apps/api/tests/test_backfill_static_content.py
  - apps/api/tests/test_backfill_static_limit.py
execution: chapter-implementer
isProject: false
---

# S9b - Backfill row limit and stop exit codes

**Depends on:** S9 · **Plan:** `gaps-and-decisions.md` D-26 · **Rollout:** `01-rollout.md`

## Goal

S12 starts the production backfill with a small total limit. Batch size alone does not bound the total, so each static backfill takes `--limit N`. A run that reaches the limit stops with `stopped=limit`, and it exits 2, like every other stop. Resume with `--after`.

Also, five backfill scripts still return 0 on a stop: `backfill_search.py`, `backfill_translations.py`, `backfill_search_locale.py`, `backfill_snapshot_translations.py` and `upgrade_tail_translations.py`. The fix for the static backfills (`e4ee72d0`) must reach them.

## Read first

- `apps/api/scripts/backfill_common.py`: `parse_options`, `walk_source`, `StopReason`, `format_walk`, `_exit_status`, `run_cli`.
- The five scripts above: each has its own loop and its own `main`, which returns 0 unconditionally.
- `apps/api/tests/test_backfill_static_content.py`: the exit-code tests from `e4ee72d0`, for the pattern.

## Behaviour

1. **Row limit (D-26).** `--limit N` caps the rows one run walks, across batches. N must be a positive integer. A run that reaches N stops with `StopReason.LIMIT`, prints `stopped=limit last_id=...`, and exits 2. The batch that reached the limit commits as usual.
2. **Exit codes.** A run that finishes exits 0. Any stop exits 2. The five scripts use the same mapping as `run_cli`, so the rule is defined once.
3. **No other change.** Batch size, `--after`, `--dry-run` and the output of a finished run stay as they are.

## Red

| Pair | Test | Asserts |
|---|---|---|
| Limit, happy | `test_limit_stops_after_n_rows_and_resumes_after_the_last_id` | `--limit 2` over five rows writes two pointers, prints `stopped=limit`, exits 2, and leaves rows 3 to 5 with no pointer. A second run with `--after <last_id>` finishes the rest and exits 0. |
| Limit, negative | `test_limit_rejects_zero_and_negative_values_before_any_write` | `--limit 0` and `--limit -1` exit 2 with a usage error and write nothing. |
| Exit, happy | `test_each_backfill_script_exits_zero_when_it_finishes` | Parametrized over the five scripts: a finished run exits 0 and prints `stopped=finished`. |
| Exit, negative | `test_each_backfill_script_exits_two_when_it_stops_early` | Parametrized over the five scripts: a run that stops at the soft limit exits 2 and prints `stopped=`. |

Put the limit tests in `apps/api/tests/test_backfill_static_limit.py`, and the script tests where the existing script tests live. Use a private database name.

## Green

- Add the `--limit` option to `parse_options` and `LIMIT` to `StopReason`. Count rows in `walk_source`.
- Change the five `main` functions to return the shared exit mapping.

## Refactor

The containing module is `backfill_common.py`. Its exit mapping `_exit_status` should become the single shared rule for the six entry points: the static backfills and the five scripts. Watch the arm count and the `format_walk(dry_run)` flag, which is a boolean switch. Note it if it remains.

## Do not edit

- The S9 verify command (`verify_static_content.py`).
- The S10 writer guard.
- Any file outside `touches`.

## Verification

```bash
cd apps/api && PYTHONPATH=. REQUIRE_DB=1 DATABASE_URL=<private-database> .venv/bin/python -m pytest \
  tests/test_backfill_static_content.py tests/test_backfill_static_limit.py -q
```

Then the local gate, from the worktree root: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`, with the exit code appended to the log.

## Refactor report

Filled in by the implementer.
