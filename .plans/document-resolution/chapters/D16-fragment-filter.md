---
name: Chapter D16 - fragment filter
overview: "Keeps sentence fragments out of documents: a pure classifier marks clause text, and the resolver leaves such candidates without a document. Amends invariant I1 (decision D-15)."
id: D16
depends_on: [D4, D5]
touches:
  - apps/api/app/features/resolution/domain/
  - apps/api/app/features/resolution/services/
  - apps/api/tests/features/resolution/domain/
  - apps/api/tests/features/resolution/services/
  - .plans/features-layering/inventory.md
execution: chapter-implementer
isProject: false
---

# D16 - fragment filter

**Depends on:** D4, D5 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md · **Decision:** D-15 (owner, 2026-12-08)

## Goal

After D16, a candidate whose title is a sentence fragment (a clause that names no document type) has no document, no alias, no membership and no decision row. It stays a candidate. A document-like candidate resolves as before. Invariant I1 is amended by the chief, as D-15 records: every document-like candidate sits in exactly one live document, and a fragment sits in none.

## Read first

- 00-architecture.md: invariant I1 (as amended by D-15), and Pipeline.
- gaps-and-decisions.md: D-15.
- The D0 measurements: about half the production titles are fragments on a heuristic (2,479 of 4,902). The gold labels are in `.plans/document-resolution/probes/gold_sample_v1.tsv`. Label `none` marks a title that names no document type. Labels `multi` and `unclear` are excluded from the evaluation.

## Coordination scope

**Add:**

- `apps/api/app/features/resolution/domain/fragments.py`: a pure function `is_document_name(title: str) -> bool`. It is the only classifier.
- Tests under `apps/api/tests/features/resolution/domain/` and `apps/api/tests/features/resolution/services/`.

**Edit:**

- The resolver plan in `apps/api/app/features/resolution/services/` (D4 modules): a fragment yields no plan rows.
- The claim path in `services/queue.py` (D5): a task whose candidate is a fragment settles with no verdict and no document.
- `.plans/features-layering/inventory.md`: one row for each new module (C-12), owner `D16`.

**Do not edit:**

- The candidates feature, the search feature, and the D6 worker. A fragment stays visible on the candidate list.
- `DISCOVERY_LLM_MODEL` and the `llm_extract` prompt or schema (I5).

## Work items

1. **Loop 1: the classifier.**
   - Red, happy: `test_document_title_is_a_document_name` (for example `Reisepass`, `Antrag auf Reisepass`, `Kopie Ihres Personalausweises`).
   - Red, negative: `test_clause_is_not_a_document_name` (for example `auf Anforderung weitere Unterlagen` and `die Adresse Ihres Wohneigentums`).
   - Partner: `test_title_with_a_pronoun_but_a_document_noun_is_a_document_name` (`Ihr Zeugnis über die Ärztliche Prüfung`). This one matters, because a pronoun alone is not a fragment signal.
   - Green: the smallest rule set that passes these tests. The implementer may use the signals in D-15's gold evaluation: a lowercase first letter, a leading conditional or causal word, a finite verb with no document noun. Each rule is a named function.
   - Refactor: the rules are an ordered tuple of small functions. No `if` chain.
2. **Loop 2: the resolver and the claim.**
   - Red, happy: `test_document_candidate_resolves_as_before` (an unchanged singleton path).
   - Red, negative: `test_fragment_candidate_writes_no_document_alias_membership_or_decision`.
   - Red, happy partner: `test_fragment_task_settles_without_a_verdict` (the claim path settles it, and the queue does not offer a packet).
   - Green: the plan returns an empty plan for a fragment. The claim settles the task.
   - Refactor: one predicate in the plan, not a second check in the queue.
3. **Evaluation (the chief runs it, not the implementer).** The chief runs the classifier over the gold set with the committed evaluation script and records, in the ledger, the precision of the fragment flag against gold documents and the recall against gold `none` labels.

## Gate for the classifier (set by the chief before the evaluation)

- Precision of the fragment flag on gold document titles: at least 0.95. A real document must not be hidden.
- Recall of the fragment flag on gold `none` titles: at least 0.70. If it is lower, the chief reports it to the owner. The chapter does not weaken the gate.

## Review gate

- Every new module has one inventory row, with owner `D16`.
- The candidate contract and the search tests pass without edits.
- The classifier has no framework import and no I/O.

## Out of scope

- Changing `llm_extract` or the candidate extraction (I5).
- Showing fragments differently on the candidate list.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch head as the base: `feat/document-resolution-d16` from `feat/document-resolution`.
- Commit the red tests first, then the green change, then the refactor.
- Run the full gate under the shared lock, and report the exit line.
- Do not push, and do not open a pull request.
