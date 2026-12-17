---
name: Chapter S6 - Excerpt bundle per candidate
overview: "Mention and edge excerpts and conditions for one candidate are written as one R2 bundle, and card, link and description readers take excerpts from that bundle. A missing bundle yields an empty description, not an error."
id: S6
depends_on: [S1]
touches:
  - apps/api/app/features/candidates/repositories/descriptions.py
  - apps/api/app/features/candidates/domain/card_builder.py
  - apps/api/app/features/candidates/domain/links.py
  - apps/api/app/models/discovery/discovery_candidate_mention.py
  - apps/api/app/models/discovery/discovery_candidate_edge.py
  - apps/api/app/features/discovery/controllers/candidate_machine.py
  - apps/api/alembic/versions/
  - apps/api/tests/test_static_excerpt_bundle.py
execution: chapter-implementer
isProject: false
---

# S6 - Excerpt bundle per candidate

**Depends on:** S1 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

After S6, `POST /mentions` and `POST /edges` write each candidate's excerpts and conditions as one R2 bundle. The candidate keeps a pointer to its bundle. The card description, the search-text build and the link readers take excerpts from that bundle. A candidate with no bundle gets an empty description. A failed put writes no mention or edge row.

This chapter is gated on D-3. The default is one bundle per candidate in R2.

## Read first

- `00-architecture.md`: Static content still in Postgres (row 4), Decided (excerpts as one bundle, D-3), Invariants INV-1, INV-3.
- `01-rollout.md`: Parallel batches (batch 3), Per-chapter gate.
- `apps/api/app/features/candidates/repositories/descriptions.py`, `domain/card_builder.py` and `domain/links.py`: each reads the excerpts separately today.

## Coordination scope

**Add:**

- One migration under `apps/api/alembic/versions/` that adds the bundle pointer to the candidate row. Name it with the date and `static_excerpt_bundle`. Rebase its `down_revision` onto the loop branch head before the gate.
- `apps/api/tests/test_static_excerpt_bundle.py`.

**Edit:**

- `apps/api/app/features/candidates/repositories/descriptions.py`: read the best excerpt from the bundle.
- `apps/api/app/features/candidates/domain/card_builder.py`: take the description from the bundle reader.
- `apps/api/app/features/candidates/domain/links.py`: take the link excerpts from the bundle reader.
- `apps/api/app/models/discovery/discovery_candidate_mention.py` and `discovery_candidate_edge.py`: keep the ids and scores. Leave `excerpt` and `condition` in place for the expand step.
- `apps/api/app/features/discovery/controllers/candidate_machine.py`: write the bundle before the rows, for `POST /mentions` and `POST /edges`. Map the store unavailable error to a typed 503.

**Do not edit:**

- `apps/api/app/features/documents/`. S7 owns the document readers.
- `apps/api/app/shared/static_content/`. S1 owns it.

## Work items

1. **Red.** Write both tests in `test_static_excerpt_bundle.py`:
   - Happy: `test_best_mention_excerpt_reads_from_bundle`. A candidate with a bundle returns its best excerpt for the card description.
   - Negative: `test_missing_bundle_returns_empty_description_not_500`. A candidate with no bundle pointer returns an empty description, and the response is 200.
   - Negative: `test_failed_bundle_put_writes_no_mention_or_edge_row`. A put that raises writes no mention or edge row.
   - Run the file and confirm all tests fail for the missing behaviour.
2. **Green.** Add the migration and the pointer column. Make the controller write the bundle, then the rows. Make the three readers take their excerpts from the bundle reader. Make the tests pass.
3. **Refactor.** `descriptions.py`, `card_builder.py` and `links.py` each read the excerpts on their own. Put one bundle reader in front of them and have each call it. Check the total arms of the decision "which excerpt is best" in each module. Re-run the tests after each change.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Best excerpt for the card | `test_best_mention_excerpt_reads_from_bundle` | `test_missing_bundle_returns_empty_description_not_500` |
| Failed put | Not applicable | `test_failed_bundle_put_writes_no_mention_or_edge_row` |

## Review gate

- Both loops have a happy and a negative test, and each fails before the green change.
- The bundle is written before the rows in every code path.
- Card descriptions for the existing fixtures match their previous text.
- `./ci.sh` passes, including the single-head migration check.

## Out of scope

- The backfill of existing excerpts. S9 owns it.
- Dropping `excerpt` and `condition`. S14 owns it.
- Document descriptions. S7 owns them.

## Verification

```bash
# Run from the repository root. DB-backed tests need Postgres: docker compose up -d --wait db
cd apps/api && PYTHONPATH=. uv run pytest tests/test_static_excerpt_bundle.py tests/ -k "candidate and (card or link or description)" -q
cd ../.. && ./ci.sh
```

Expected: the narrow run reports the new tests passed, and the existing candidate tests pass. `./ci.sh` exits 0.

## Refactor report

_Filled in by the implementer: the bundle reader introduced, and the arm count of the excerpt decision before and after._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/static-content-s6`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch: `./ci.sh`. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
