---
name: Chapter D16b - fragment classifier fix
overview: "Fixes the fragment classifier so that it no longer hides real documents: a clause opener is not a fragment when the clause names a document noun, and the document-noun stems cover the common document types."
id: D16b
depends_on: [D16]
touches:
  - apps/api/app/features/resolution/domain/fragments.py
  - apps/api/app/features/resolution/domain/fragment_words.py
  - apps/api/tests/features/resolution/domain/
execution: chapter-implementer
isProject: false
---

# D16b - fragment classifier fix

**Depends on:** D16 · **Decision:** D-15

## Goal

The classifier of D16 flags 22 of 113 gold document titles as fragments (precision 0.44 on the gold set). After D16b, the fragment flag precision on the gold document titles is at least 0.95. Recall on the gold `none` titles is reported, not gated, because many `none` titles are bare nouns that no clause rule can catch.

## Evidence (chief, 2026-12-08)

The false flags come from two causes:
1. `opens_with_clause_word` has no document-noun exception. Titles such as "wenn Sie ... Vollmacht ..." and "falls Ihr Unternehmen ... Handelsregisterauszug" are flagged.
2. `DOCUMENT_NOUN_STEMS` lacks common document nouns. Examples: "aktuelle Kopie der Gewerbeanmeldung", "des elektronischen Aufenthaltstitels", "eine Betriebserklärung über ...", "zusätzlich 'Fragebogen ...'", "grober Finanzierungsplan".

The chief's evaluation script is run by the chief after your gate. It reads `probes/gold_sample_v1.tsv`. Gold labels are unverified (O-1).

## Work items

1. **Loop 1: clause openers keep document nouns.**
   - Red, happy: `test_clause_with_a_document_noun_is_a_document_name` (for example "wenn Sie Ihren Pass verlieren, ... Reisepass").
   - Red, negative: `test_clause_opener_without_a_document_noun_is_a_fragment` (for example "falls Sie Fragen haben, melden Sie sich").
   - Green: `opens_with_clause_word` returns False when the title has a document-noun stem.
2. **Loop 2: document-noun stems cover common document nouns.**
   - Red, happy: `test_common_document_nouns_are_document_names` (for example "Gewerbeanmeldung", "Aufenthaltstitel", "Fragebogen", "Finanzierungsplan", "Betriebserklärung", "Handelsregisterauszug").
   - Red, negative: `test_a_clause_with_no_document_noun_stays_a_fragment` (for example "die Adresse Ihres Wohneigentums").
   - Green: add the stems to `DOCUMENT_NOUN_STEMS` in `fragment_words.py` as plain lowercase strings.
3. Refactor: keep each rule a named function. The stems stay in `fragment_words.py`.

## Review gate

- The classifier has no framework import and no I/O.
- The existing D16 tests still pass, unchanged.
- The full gate exits 0 on the chapter branch after the loop-head merge.
- Report the number of stems added, and the list of added stems, in the return.

## Refactor report

_To be written by the implementer._

## Git workflow

- Base the chapter branch on `feat/document-resolution`.
- Commit the red tests first, then the green change, then the refactor.
- Run the full gate under the shared lock, and report the exit line.
- Do not push, and do not open a pull request.
