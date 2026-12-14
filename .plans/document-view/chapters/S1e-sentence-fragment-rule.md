---
name: Chapter S1e - Sentence fragment rule for summaries
overview: "Gives the summary composer a sentence-level fragment check, so complete main-clause sentences are accepted and real fragments are still rejected. The title rule in resolution stays as it is."
id: S1e
depends_on: ["S1b"]
touches: ["apps/api/app/features/documents/domain/sentence.py", "apps/api/app/features/documents/dependencies.py", "apps/api/tests/features/documents/test_document_sentence.py"]
execution: chapter-implementer
isProject: false
---

# S1e - Sentence fragment rule for summaries

**Depends on:** S1b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After S1e, the summary composer uses a fragment check that is written for sentences. A complete main-clause sentence passes. A real fragment fails. Example that must pass: "Die Frist wird verlängert und die Gebühr steigt erneut an." The title rule in resolution (`is_document_name`) does not change, because titles still use it.

## Read first

- [00-architecture.md](../00-architecture.md): I7. The documents domain must not import the resolution feature. The provider in `dependencies.py` may import it.
- [S1-summary-composer.md](S1-summary-composer.md): the fragment check is a parameter of `compose_summary`.
- `apps/api/app/features/resolution/domain/fragments.py` and `fragment_words.py`: the title rules and their word lists.
- The run ledger, S1b report, open item (2). The title rule flags a finite verb with no document noun as a fragment. Applied to a sentence, that flags a complete clause, so "Die Frist wird verlängert und die Gebühr steigt erneut an." is rejected. The card then keeps the representative's text. The effect is conservative, but the rule is wrong for sentences.
- `apps/api/app/features/documents/dependencies.py`: `_is_fragment` is the only wiring of the check, and it feeds only `compose_summary`.

## Coordination scope

**Add:**

- `apps/api/app/features/documents/domain/sentence.py` (the sentence rule: pure functions, one named rule per concern, and one tuple of rules)
- `apps/api/tests/features/documents/test_document_sentence.py` (the paired tests)

**Edit:**

- `apps/api/app/features/documents/dependencies.py` (`_is_fragment` uses the sentence rule)

**Do not edit:**

- `apps/api/app/features/resolution/` (the title rule and its word lists stay as they are). If a sentence rule needs a word list that lives only in resolution, the provider passes the list in as a parameter. The documents domain does not import it (I7).
- `apps/api/app/features/documents/domain/summary.py` and `card.py` (S1c and S1d own them).
- `apps/web/`.

## Work items

1. **Loop 1: main clauses pass, fragments fail.**
   - Red, happy: `test_complete_main_clause_is_not_a_fragment` checks that "Die Frist wird verlängert und die Gebühr steigt erneut an." is not a fragment.
   - Red, negative: `test_subordinate_clause_alone_is_a_fragment` checks that "Wenn die Frist abläuft." is a fragment. A second case checks that a noun phrase with no finite verb, such as "Antrag auf Verlängerung.", is a fragment.
   - Before green, the module `sentence.py` holds a stub that raises `NotImplementedError`. Both tests fail on that error, which is missing behaviour. A missing module or a typo is not an acceptable red.
   - Green: the smallest rule set that passes both happy cases and fails both negative cases. The rules are pure functions. A finite verb is required in a sentence, not a fragment signal. A subordinating opener needs a main clause after it.
   - Refactor: name each rule as a function, and collect the rules in one tuple, as `fragments.py` does. Walk the audit over `sentence.py`. Add no rule that no test needs.
2. **Loop 2: the wiring.**
   - Red, happy: `test_summary_accepts_a_complete_sentence_as_rung_0`. A document with one source and this sentence as its representative description keeps rung 0. It fails now, because the title rule rejects the sentence.
   - Red, negative: `test_summary_still_rejects_a_fragment_representative`. A fragment representative with one source does not keep rung 0 and falls to rung 2 when no excerpt is usable. It passes on current code, so it is a guard. Record it as a guard, with a mutation check that makes the sentence rule accept everything, and confirm that the test fails under that mutation.
   - Green: `_is_fragment` in `dependencies.py` calls the sentence rule, with any word list passed in from resolution.
   - Refactor: walk the audit over `dependencies.py` and `sentence.py`. Report the outcome.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Sentence rule | `test_complete_main_clause_is_not_a_fragment` | `test_subordinate_clause_alone_is_a_fragment` |
| Summary wiring | `test_summary_accepts_a_complete_sentence_as_rung_0` | `test_summary_still_rejects_a_fragment_representative` (guard) |

## Review gate

- Loop 1 red tests fail on `NotImplementedError` before green. The title tests in `apps/api/tests/features/resolution/` stay green and unchanged.
- The mutation check for the guard is recorded in the chapter commit message.
- The documents domain imports nothing from resolution (I7). `test_feature_layout.py` passes.
- After the merge, the chief runs one read-only count of documents whose summary rung changes, with the probe environment sourced only inside that command. The count goes to the ledger.

## Out of scope

- The title rule, its word lists and its tests: resolution, unchanged.
- The card and summary splits: S1c and S1d.
- A sentence rule for candidate descriptions: candidate cards keep their own text (D-5).

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents/test_document_sentence.py tests/features/documents/test_document_summary.py tests/features/resolution -q -k "fragment or sentence or summary or title" && uv run pytest tests/test_feature_layout.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: pytest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-s1e` on branch `feat/document-view-s1e` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
