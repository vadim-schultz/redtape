---
name: Chapter S6b - Excerpt bundle readers
overview: "Card, link, translation and search readers take their excerpts from the candidate's R2 bundle. A candidate with no bundle gets an empty description, not an error."
id: S6b
depends_on: [S6]
touches:
  - apps/api/app/features/candidates/repositories/descriptions.py
  - apps/api/app/features/candidates/domain/card_builder.py
  - apps/api/app/features/candidates/domain/links.py
  - apps/api/app/features/discovery/services/excerpt_stored.py
  - apps/api/app/features/documents/dependencies.py
  - apps/api/app/features/documents/services/document_links.py
  - apps/api/app/features/documents/services/document_page_reader.py
  - apps/api/app/features/translation/repositories/source.py
  - apps/api/app/features/translation/services/document_read.py
  - apps/api/app/features/search/
  - apps/api/app/features/translation/services/
  - apps/api/app/features/documents/repository.py
  - apps/api/app/features/resolution/services/documents.py
  - apps/api/app/features/resolution/services/queue.py
  - apps/api/app/features/discovery/services/candidate.py
  - apps/api/app/features/discovery/controllers/candidate_machine.py
  - apps/api/tests/test_static_excerpt_readers.py
execution: chapter-implementer
isProject: false
---

# S6b - Excerpt bundle readers

**Depends on:** S6 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

S6 writes each candidate's excerpts and conditions as one R2 bundle, and it keeps a pointer to the bundle on the candidate. S6b makes every reader take its excerpts from that bundle. The card description, the link readers, the translation source and the search-text build read through one bundle reader. A candidate with no bundle pointer gets an empty description, and the response is 200.

S6b is the follow-up that S6 defers. S6 is merged and expand-only, so nothing reads the bundles yet. S6b must integrate before R1, and before the S12 cutover reads depend on the bundles.

## Decisions (owner, 2026-12-19)

- D-15: the card list makes one metered R2 bundle read per card under a bounded statement and read budget. The bound is asserted, not a constant count.
- D-19: a budget exhausted on the card list answers 200 with blank descriptions. It is not an error.
- D-20: this chapter is widened. It covers the residual readers listed below, not a follow-up chapter.
- D-21: a store failure on read gives a silent empty excerpt, and operations watch the warning log for it.

## Residual readers (added by D-20)

- The translation source: `units_for` and `DescriptionRepository.best_descriptions` read the description rows. Move them to the bundle reader.
- The documents member excerpts: `documents/repository.py` `member_excerpts` and `Edge.excerpt` read the mention and edge rows. Move them to the bundle reader.
- The resolution summary packet: `resolution/services/documents.py` `member_excerpts` reads the rows. Move it to the bundle reader.
- The search refresh: `record_mentions` in `discovery/services/candidate.py` refreshes search text before the controller attaches the pointer. The refresh would read a stale pointer. Attach the pointer first, so the refresh reads the new bundle.

## Read first

- `chapters/S6-excerpt-bundle.md`: the write side, the bundle body, and the pointer columns (`excerpt_bundle_storage_key`, `excerpt_bundle_sha256`, `excerpt_bundle_size_bytes`).
- `apps/api/app/features/discovery/domain/excerpt_bundle.py` and `services/excerpt_stored.py`: the bundle body and the stored-excerpt reader that already exists.
- `00-architecture.md`: Decided section (write order), INV-1, INV-10.
- `01-rollout.md`: Per-chapter gate.

## Coordination scope

**Add:**

- `apps/api/tests/test_static_excerpt_readers.py`.

**Edit:**

- `apps/api/app/features/candidates/repositories/descriptions.py`, `domain/card_builder.py` and `domain/links.py`: each reads excerpts through the bundle reader, not from the mention and edge rows.
- `apps/api/app/features/discovery/services/excerpt_stored.py`: the bundle reader that the three readers above call.
- `apps/api/app/features/documents/dependencies.py`: provide the object store to the card builder and the public candidate repository. Use the same metered provider the S7 documents routes use.
- `apps/api/app/features/documents/services/document_links.py` and `document_page_reader.py`: pass the bundle reader through.
- `apps/api/app/features/translation/repositories/source.py` and `services/document_read.py`: take excerpts from the bundle.
- `apps/api/app/features/search/`: the search-text build takes mention excerpts from the bundle. Find the reader with `grep -rn excerpt apps/api/app/features/search/`.

**Do not edit:**

- `apps/api/app/shared/static_content/`. S1 owns it.
- The write side: `apps/api/app/features/discovery/services/excerpt_bundle.py` and the migration `20261218_static_excerpt_bundle.py`. S6 owns them.
- `controllers/candidate_machine.py` may change only to attach the pointer before the search refresh in `record_mentions`. Nothing else in that file changes.
- `apps/api/app/features/documents/services/promotion.py` and the document text columns. S7 owns them.

## Work items

1. **Red.** Write the tests in `test_static_excerpt_readers.py`:
   - Happy: `test_best_mention_excerpt_reads_from_bundle`. A candidate with a bundle returns its best excerpt for the card description.
   - Negative: `test_missing_bundle_returns_empty_description_not_500`. A candidate with no bundle pointer returns an empty description, and the response is 200.
   - Happy: `test_link_reader_takes_edge_excerpt_from_bundle`. A link reader returns the edge excerpt from the bundle.
   - Negative: `test_unavailable_store_on_read_returns_empty_excerpt_not_500`. The reader's store is unavailable; the reader gives an empty excerpt and does not raise.
   - Happy: `test_translation_source_takes_excerpt_from_bundle`, `test_member_excerpts_read_from_bundle` (documents), `test_summary_packet_reads_excerpts_from_bundle` (resolution). Each reader returns the bundle's excerpt, not the row's.
   - Happy: `test_search_refresh_reads_the_new_bundle_after_record_mentions`. The search text built by `record_mentions` contains the excerpt written in the same request. It fails before the attach moves.
   - Negative: `test_list_budget_exhausted_answers_200_with_blank_descriptions` (D-19). The card is present, its description is empty, and no read reaches the store.
   - Run the file and confirm each test fails for the missing behaviour.
2. **Green.** Make the bundle reader the one place that reads excerpts. Make the card builder, the link builder, the description repository, the translation source and the search-text build call it. Make the tests pass.
3. **Refactor.** `descriptions.py`, `card_builder.py` and `links.py` each choose "which excerpt is best" on their own. Put one choice in the bundle reader and have each module call it. Count the arms of that decision in each module; more than two arms gets a named unit per variant. Re-run the tests after each change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Card description | `test_best_mention_excerpt_reads_from_bundle` | `test_missing_bundle_returns_empty_description_not_500` |
| Link excerpt | `test_link_reader_takes_edge_excerpt_from_bundle` | `test_unavailable_store_on_read_returns_empty_excerpt_not_500` |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- No reader reads excerpts from the mention or edge rows. This covers the card, link, translation source, documents member excerpts, resolution summary packet and the search refresh (D-20).
- `record_mentions` attaches the pointer before the search refresh, and the refresh reads the new bundle.
- A candidate with no bundle pointer returns 200 with an empty description.
- `./ci.sh` passes, including the single-head migration check (S6b adds no migration).

## Out of scope

- The backfill that writes bundles for existing candidates. S9 owns it.
- Dropping the excerpt columns on the mention and edge rows. S14 owns it.
- The write side and its migration. S6 owns them.

## Verification

```bash
cd apps/api && PYTHONPATH=. .venv/bin/python -m pytest tests/test_static_excerpt_readers.py tests/test_static_excerpt_bundle.py -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports the new tests passed, and the S6 tests still pass. `./ci.sh` exits 0.

## Git workflow

- Create the worktree from the loop head with `git worktree add -b feat/static-content-s6b <path> <loop-head-sha>`.
- Commit the red tests first, then the green change, then the refactor.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
