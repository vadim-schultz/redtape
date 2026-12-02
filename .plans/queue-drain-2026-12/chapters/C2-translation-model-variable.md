---
name: Chapter C2 - Separate model variable for translation
overview: "The translate workflow reads its own model variable, TRANSLATION_LLM_MODEL, and falls back to DISCOVERY_LLM_MODEL, so translation and categorisation can use different models."
id: C2
depends_on: []
touches: [.github/workflows/discovery-translate.yml, apps/api/tests/test_discovery_operations_runbook.py, docs/operations/translation-engines.md]
execution: chapter-implementer
isProject: false
---

# C2 - Separate model variable for translation

**Depends on:** none · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

Each job in `discovery-translate.yml` reads its model from `TRANSLATION_LLM_MODEL`. If that is unset, it reads `DISCOVERY_LLM_MODEL`. If that is unset too, it uses the current default `@cf/meta/llama-3.3-70b-instruct-fp8-fast`. Categorisation in `discovery-llm.yml` and its default do not change.

## Read first

- 00-architecture.md: the Decided section, which names the GitHub variables. This file is written in parallel with this chapter, so read it before work starts. If this chapter and the architecture disagree, the architecture wins.
- 01-rollout.md: the Integration order section (item 3, the early release, R1) and the Scheduling matrix row for C5, which sets the GitHub variable after R1.
- plan.md: Findings item 2 (one model variable drives two jobs), Decision D1 (the new variable) and process rule P1 (early release to `main`).

## Coordination scope

**Add:**

- None.

**Edit:**

- `.github/workflows/discovery-translate.yml`: the two `LLM_MODEL` lines (lines 60 and 207). No other line.
- `apps/api/tests/test_discovery_operations_runbook.py`: one private helper and two tests.
- `docs/operations/translation-engines.md`: one new row in the GitHub variables table, and one added sentence in the `DISCOVERY_LLM_MODEL` row.

**Do not edit:**

- `apps/api/tests/test_discovery_task_requeue.py`: owned by C1.
- `apps/api/app`: C1 owns the requeue change in the API. C2 makes no app change.
- `.github/workflows/discovery-llm.yml`: no chapter owns it. The Goal keeps it unchanged.
- Any file under `.plans/`: owned by the chief of staff.
- `apps/api/uv.lock`, `apps/discovery-ingest/uv.lock` and `package-lock.json`: no change. CLAUDE.md, rule 4.

## Work items

The TDD rule applies to every step. Each slice needs two tests: a happy path and a negative path. Both must fail for the right reason before any workflow or document change. Then make the smallest green change. Then run the refactor audit and report every check. The refactor step adds no tests and changes no behaviour.

Facts checked on 2026-12-02:

- The translate workflow has two `LLM_MODEL` lines, at lines 60 and 207.
- The test module defines `TRANSLATE_WORKFLOW` at line 24. Its helper `_workflow_names()` already reads the workflow text.
- The table in `translation-engines.md` starts at line 44. The `DISCOVERY_LLM_MODEL` row is at line 54.
- Baseline: `apps/api/tests/test_discovery_operations_runbook.py` passes 24 tests on `main`.

1. **Helper (test code, written first).** Add the private function `_translate_llm_model_expressions() -> list[str]`. It reads `TRANSLATE_WORKFLOW` and returns the text after `LLM_MODEL:` on each line. Use the pattern `^\s*LLM_MODEL:\s*(.+?)\s*$` with `re.MULTILINE`. Both new tests call this helper, so the pattern lives in one place. The helper must exist before the red run. Otherwise the run fails on a `NameError`, which is not a valid red.

2. **Red, happy path.** Add `test_translate_workflow_reads_its_own_model_variable`, with a one-line `docs ·` docstring as the module's other tests have. It asserts:
   - The helper returns exactly two expressions, one per job. An empty result must not pass.
   - Each expression starts with `${{ vars.TRANSLATION_LLM_MODEL` and names `vars.DISCOVERY_LLM_MODEL` as the fallback.

3. **Red, negative path.** Add `test_translate_workflow_never_hardcodes_a_model_without_the_fallback`, with the same docstring style. It asserts:
   - The helper returns exactly two expressions.
   - Each expression contains a `vars.` reference. A bare string literal ignores both variables.
   - No expression starts with `${{ vars.DISCOVERY_LLM_MODEL`. Such an expression skips the translation variable.

   Both new tests fail on today's text, and the reason is the same. Both workflow lines start with `${{ vars.DISCOVERY_LLM_MODEL`. The happy-path test fails its starts-with check, because its expressions must start with `${{ vars.TRANSLATION_LLM_MODEL`. The negative-path test's first check passes on today's text, because both lines contain a `vars.` reference. Its second check fails, and it stays in the test. The TDD rule requires both paths to fail before the change.

4. **Confirm both fail for the right reason.** From `apps/api`, run the module. Both new tests must fail with `AssertionError` on the expression text. The other 24 tests must still pass. A `NameError`, `ImportError` or fixture error does not count. Copy the two failure lines into the red commit message body. Then commit the red tests with `test(ci): expect translate workflow to read TRANSLATION_LLM_MODEL`. Commit only the test module.

5. **Green, smallest change.**
   - In `discovery-translate.yml`, replace both `LLM_MODEL` lines with `LLM_MODEL: ${{ vars.TRANSLATION_LLM_MODEL || vars.DISCOVERY_LLM_MODEL || '@cf/meta/llama-3.3-70b-instruct-fp8-fast' }}`. Keep each line's indentation. Change no other line.
   - In `translation-engines.md`, add this row after the `DISCOVERY_LLM_MODEL` row at line 54. Its default is the value of `DISCOVERY_LLM_MODEL`. Its purpose says that it applies only to the translate workflow, and that categorisation does not read it.
   - In the `DISCOVERY_LLM_MODEL` row, add one sentence: it is also the fallback for `TRANSLATION_LLM_MODEL`.
   - The existing test `test_the_translation_runbook_names_every_translation_variable_that_settings_read` collects every `vars.` and `secrets.` name in the translate workflow (helper `_workflow_names()`), and checks that `translation-engines.md`, the translation runbook, names each one as a whole word. After this step the workflow names `TRANSLATION_LLM_MODEL`, so the runbook table must name it too, in the new row. That test fails unless the document names it. So the document row belongs in this same green commit, not in a later one.
   - Run the module. Both new tests pass, and every existing test still passes.
   - Commit the change with `fix(ci): read the translation model from its own variable`.

6. **Refactor audit.** Walk the test module as the containing entity, and walk the new helper. Apply `refactor-step.md`. Record the outcome of each check in the Refactor report section. Re-run the module after each extraction. Never leave it red.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Translate workflow reads `TRANSLATION_LLM_MODEL` first, then `DISCOVERY_LLM_MODEL`, in both jobs | `test_translate_workflow_reads_its_own_model_variable` | `test_translate_workflow_never_hardcodes_a_model_without_the_fallback` |
| Runbook names every translation variable the workflow reads (existing guard, must stay green) | `test_the_translation_runbook_names_every_translation_variable_that_settings_read` | `test_a_new_azure_variable_without_documentation_fails_the_docs_check` (existing) |

## Review gate

A reviewer runs these checks before the chapter merges into the loop branch:

- `git diff --name-only` against the loop branch lists exactly the three `touches` files.
- The red commit changes only the test module. Its message records the two failure lines.
- The green commit changes exactly two lines in the workflow, and one row plus one sentence in the document.
- Both `LLM_MODEL` lines in `discovery-translate.yml` read the new chain. `discovery-llm.yml` is unchanged.
- The helper and both new tests have docstrings in the module's style.
- The narrow pytest run and `./ci.sh` both exit 0 on the chapter branch.
- The Refactor report records one outcome for each audit check.
- No lock file and no file under `.plans/` changed.

## Out of scope

- Setting the repository variable `TRANSLATION_LLM_MODEL` in GitHub: C5, after R1.
- Choosing the translation model and measuring the 90% gate: C3.
- The release merge to `main` and the user's confirmation of it: R1.
- The `llm` row in the Engines table (line 20), which still names the retired Qwen model. C2 leaves it unchanged. The plan does not name an owner for it.
- The requeue kind filter and its tests: C1.

## Verification

```bash
# Run from the chapter worktree root: /mnt/projects/redtape-wt-C2
cd apps/api && .venv/bin/python -m pytest tests/test_discovery_operations_runbook.py -q
cd ../.. && ./ci.sh
```

Expected: the pytest run prints `26 passed` and exits 0. `./ci.sh` exits 0. `./ci.sh` takes no stage argument, and it starts Docker Compose for Postgres, so Docker must be running.

A new worktree has no `apps/api/.venv`, because `.venv` is untracked. Create it with the public-index fallback in CLAUDE.md, rule 3. Leave the lock files unchanged.

## Refactor report

_Obligations (`refactor-step.md`): keep behaviour identical, add no tests, re-run the module after each extraction, and never leave it red. Audit each check below against the containing entity, which is the test module and the new helper. Count every existing branch. Report every outcome, including "no change needed" with its reason._

_Known before the pass: the test module has 366 lines, which is over the ~100 LOC rule. C2 adds no file, so this chapter does not split it. The split is a later chapter's job. Record it as the trigger._

_Checks to record after step 6:_

- ~5 LOC per function: outcome to be recorded by the implementer.
- ~100 LOC per file: outcome to be recorded by the implementer.
- One nesting level: outcome to be recorded by the implementer.
- Rule of three, all branches in the containing entity: outcome to be recorded by the implementer.
- Duplication. The workflow is read in `_workflow_names()` and in the new helper. The read is a one-line call, so no shared reader is extracted. Both new tests use the helper. Outcome to be recorded by the implementer.
- Boolean parameters, data clumps, names, types and docstrings: outcome to be recorded by the implementer.

## Git workflow

- The loop branch `feat/queue-drain-2026-12` and its checkout `/mnt/projects/redtape-queue-drain` do not exist yet, as of 2026-12-02. C0 creates them from `main`. C2 starts only after C0 is integrated. C2's own branch `feat/translate-model-variable` and worktree `/mnt/projects/redtape-wt-C2` do not exist either, and the command below creates them.
- Create the chapter worktree from the loop branch. This replaces the `git checkout` and `git checkout -b` steps: `git -C /mnt/projects/redtape-queue-drain worktree add -b feat/translate-model-variable /mnt/projects/redtape-wt-C2 feat/queue-drain-2026-12`.
- Commit the red tests first (step 4), then the green change (step 5). Use `test(ci): expect translate workflow to read TRANSLATION_LLM_MODEL` and `fix(ci): read the translation model from its own variable`.
- Run the local gate on the chapter branch. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
