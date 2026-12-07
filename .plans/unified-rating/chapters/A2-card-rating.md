---
name: Chapter A2 - rating and flags on the card
overview: "Puts the four completeness flags and the rating on each candidate card and on the candidate detail, and regenerates the OpenAPI contract."
id: A2
depends_on: [A1]
touches:
  - apps/api/app/schema/candidate/read.py
  - apps/api/app/features/candidates/repositories/cards.py
  - apps/api/app/features/candidates/domain/card_builder.py
  - apps/api/app/features/candidates/services/candidates.py
  - apps/api/tests/test_candidates_public_api.py
  - apps/api/tests/test_candidates_browse.py
  - apps/api/tests/test_candidates_rating_api.py
  - apps/web/src/test/contract/openapi.schemas.json
  - apps/web/src/test/contract/contract.test.ts
execution: chapter-implementer
isProject: false
---

# A2 - rating and flags on the card

**Depends on:** A1 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After A2, each candidate card in `GET /api/v1/candidates` carries `flags` and `rating`. The candidate detail carries them too, because it extends the card. The fields `confidence`, `score` and `similarity` keep their meaning. The list order does not change.

## Read first

- 00-architecture.md: invariants I1 to I4, and the formula under Decided.
- 01-rollout.md: Local gates, the API chapter gate.
- A1 must be integrated first. Its `rating_of`, `RatingInputs` and `RatingWeights` are the interface for this chapter.
- `CandidateFlags` already exists in `apps/api/app/schema/candidate/read.py`. Reuse it. Do not create a second flags model.

## Coordination scope

**Add:**

- apps/api/tests/test_candidates_rating_api.py

**Edit:**

- apps/api/app/schema/candidate/read.py. `CandidateCard` gains `flags` and `rating`.
- apps/api/app/features/candidates/repositories/cards.py. Select the four flag columns. Add them to `CardRow`.
- apps/api/app/features/candidates/domain/card_builder.py. Add the rating weights to `CardContext`. Build the flags and the rating in `card_for`.
- apps/api/app/features/candidates/services/candidates.py. `CandidateReadService._context` fills the weights from settings.
- apps/api/tests/test_candidates_public_api.py and apps/api/tests/test_candidates_browse.py. Change them only where an existing assertion needs the new fields.
- apps/web/src/test/contract/openapi.schemas.json. Regenerate it. Do not edit it by hand.
- apps/web/src/test/contract/contract.test.ts. Update the required fields.

**Do not edit:**

- apps/api/tests/test_candidates_ranking_api.py, apps/api/tests/test_candidates_default_order.py and apps/api/tests/test_search_scoring.py. They are the regression proof for I1. They stay unedited (C5).
- apps/api/app/features/candidates/domain/rating.py and apps/api/app/config.py. A1 owns them.
- apps/api/scripts/export_openapi.py. Run it, and do not edit it. If it needs a change, stop and report.
- Every web file except the two contract files. W3 owns the web types.

## Work items

Each slice runs red, then green, then refactor.

### Slice 1: flags on the card

1. Red, happy path: `candidates API · a card carries the four completeness flags`. Each item in `GET /api/v1/candidates` has `flags` with `has_category`, `has_edges`, `has_snapshot` and `has_screenshot`. Each value equals the candidate's completeness in the test data.
2. Red, negative path: `candidates API · the list order does not depend on the rating`. Build a pool where the rating order differs from the `score` order. Assert that the items stay in `score` order. Before green, the test fails on the missing field. If it passes before green, record it as a guard. Then prove that it can fail. Change the sort key to the rating for one run, see the failure, and revert the change.
3. Green: select the four flag columns in `CardRelations.cards()`. Add `flags` to `CardRow`, and build `CandidateFlags` in `card_for`. `CardRow(*row)` is positional, and a search appends `relevance` and `cosine` last. Place the new columns before the search columns, or build the row by name.
4. Refactor: group the four flags into one value, not four loose fields. Check `CardRelations` for the same clump of four flags. Audit `cards.py` and `card_builder.py` as a whole.

### Slice 2: rating on the card

1. Red, happy path: `candidates API · a browse card rating equals the formula of its flags and confidence`. Also `candidates API · a hybrid card rating includes its similarity`. Assert one literal value that you compute by hand from the formula. Also compare the rounded value with the result of `rating_of` on the same inputs.
2. Red, negative path: `candidates API · a keyword-mode card has no similarity and the rating is the evidence alone`. In keyword mode, `similarity` is `null`, and `rating` equals the evidence alone.
3. Also red: `candidates API · the detail response carries the same rating and flags`. The detail response is `CandidateDetail`, which extends `CandidateCard`.
4. Green: add `rating_weights: RatingWeights` to `CardContext`. `CandidateReadService._context` fills it with `RatingWeights.from_settings()`. `card_for` calls `rating_of` once. Add `rating: float` and `flags: CandidateFlags` to `CandidateCard`. Both fields are required. `CandidateDetail` inherits them.
5. Refactor: `CardContext` gains a seventh field. Check it for a data clump with `min_similarity`. If `CardContext` with its methods passes about 100 lines, split it. Keep each field of `card_for` as one expression.

### Slice 3: contract

1. Red, happy path: `contract · CandidateCard requires rating and flags`. The contract test expects `rating` and `flags` in the required list of `CandidateCard`. The committed fixture is still the baseline, so the test fails. The plan lists the regeneration first. The TDD order used here puts the failing test first, and the green step regenerates the fixture.
2. Red, negative path: `contract · confidence, score and similarity are unchanged`. No field of `CandidateCard` is removed. `similarity` stays optional. This test may pass before green. Record it as a guard, as in slice 1.
3. Green: from `apps/api`, run `uv run python scripts/export_openapi.py`. The script writes `apps/web/src/test/contract/openapi.schemas.json`. Update `contract.test.ts` where it names the required fields.
4. Refactor: no refactor is expected. Report "no change needed" with the reason, or describe the change. Give the new OpenAPI sha256 in the chapter report.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Completeness flags on the card | `candidates API · a card carries the four completeness flags` | `candidates API · the list order does not depend on the rating` |
| Rating on the card | `candidates API · a browse card rating equals the formula of its flags and confidence`; `candidates API · a hybrid card rating includes its similarity`; `candidates API · the detail response carries the same rating and flags` | `candidates API · a keyword-mode card has no similarity and the rating is the evidence alone` |
| Contract | `contract · CandidateCard requires rating and flags` | `contract · confidence, score and similarity are unchanged` |

## Review gate

- Both tests of each slice exist. Each failed before its green change, or it is recorded as a guard with the proof from slice 1.
- `test_candidates_ranking_api.py`, `test_candidates_default_order.py` and `test_search_scoring.py` show no diff.
- The regenerated fixture differs from the baseline sha256, `2fe1eec01aec1b8b3d2f65336fdc5e5af7ca6f86d7e67d3d25b4bdb31f4a7b56`, only by `rating` and `flags` on `CandidateCard` and `CandidateDetail`. Check it with `git diff` on the fixture.
- The API chapter gate passes, with `a2` as the id.
- The web contract test passes.

## Out of scope

- `rating_of` and the settings. A1 owns them.
- The web types, the mapper and the card. W3 owns them.
- The `score` ordering and any SQL ordering. D4 and D14 keep them unchanged.

## Verification

```bash
# Run from apps/api. This narrow run is for iterating.
PYTHONPATH=. DATABASE_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest_a2" REQUIRE_DB=1 uv run pytest tests/test_candidates_rating_api.py
# Regenerate the contract fixture. Run from apps/api.
uv run python scripts/export_openapi.py
# Run the contract test. Run from apps/web.
npm test -- src/test/contract/contract.test.ts
```

Expected: the narrow run passes. The export changes only the fixture. The contract test passes. Then run the API chapter gate from 01-rollout.md, with `a2` as the id.

## Refactor report

### Slice 1: flags on the card

- Smells found: a data clump. The four flag booleans sat loose on `CardRow` and a helper rebuilt them into `CandidateFlags`. `cards.py` was 101 lines at f9efa49f, and it grew to 123.
- Refactoring applied: `CardRow.flags` returns the one `CandidateFlags` value. `card_for` reads `row.flags`, and the helper is gone. The narrow run stayed green after the step.
- Audit of `cards.py`, `card_builder.py`, `CardRow` and `CardRelations`:
  - ~5 LOC: `card_for` is one constructor call with one expression per field, as the chapter asks. Kept.
  - ~100 LOC: `card_builder.py` is 79 lines. `cards.py` is 123 lines and was already over the limit. A split needs a new module, and the inventory row for it is owned by the layering guard. Not split. Reported.
  - Single concern, one nesting level, no boolean parameters, no `match`: pass.
  - Rule of three: no decision chain in either file.
  - Duplication: the flag column list is built once, from `FLAG_NAMES`.
  - Names: pass.
- Commit: the refactor is folded into `1d6cb00f` with the green change.
- Guard proof (negative path, list order): with the list sorted by `rating` for one run, the test failed with `assert ['thorough', 'confident'] == ['confident', 'thorough']`. The mutation was reverted. The proof ran after slice 2 green, because `rating` did not exist before that.

### Slice 2: rating on the card

- Smells found: the helper `_rating_of` shared a name with the imported domain function `rating_of`. The four flags map to `RatingInputs` in one place only.
- Refactoring applied: rename `_rating_of` to `_card_rating` (`6ba117b9`). The `CardContext` docstring names the rating weights. The narrow run stayed green.
- Audit of `card_builder.py`:
  - ~5 LOC: `_card_rating` is one mapping and one call. `card_for` keeps one expression per field. `similarity` is computed once and shared by the card field and the rating input.
  - ~100 LOC: 87 lines. No split.
  - `CardContext` has seven fields. Its class is about 25 lines.
  - Data clump with `min_similarity`: none. `min_similarity` maps the cosine to the similarity. `rating_weights` is used only by `_card_rating`. The two are never checked or passed together.
  - Single concern, one nesting level, no `match`, no boolean parameters: pass.

### Slice 3: contract

- Smells found: none in production code. The slice adds two test blocks and a generated fixture.
- Refactoring applied: no change needed. The reason is that the fixture is generated and the new test code has no duplication to remove.
- OpenAPI sha256 after regeneration: `a8c62354ccdaa5a01fbdaa4cb483d9f13a865c3c81fa76e7cf8c014d08876d00`. The baseline was `2fe1eec01aec1b8b3d2f65336fdc5e5af7ca6f86d7e67d3d25b4bdb31f4a7b56`.
- Diff against f9efa49f: 16 insertions and 0 deletions. The diff adds `flags` and `rating` to `CandidateCard` and `CandidateDetail`, and to their required lists. Nothing else changes.
- Guard proof (`confidence, score and similarity are unchanged`): with `CandidateCard.score` removed in a temporary copy of the fixture, the test failed with `expected [ 'categories', 'confidence', …(8) ] to deeply equal ArrayContaining{…}`. The copy was reverted to the baseline.
- Open: `contract · the web type has exactly the API fields of CandidateCard` fails with `missing: ["flags", "rating"]`. The web `CandidateCard` type lacks the two fields, and that type belongs to W3. This failure is not resolved by A2.
- Scope change: the chief of staff widened A2 to make the web contract pass. `CandidateCard` in `apps/web/src/features/candidates/types/index.ts` gains the optional `rating` and `flags` (D11), and `PUBLIC_CARD` lists both keys. This is commit `df2bdf2f`. The contract test passes, and the web chapter gate passes.

## Git workflow

- Start from the loop branch head, `feat/unified-rating`, in the isolated worktree that the chief of staff gives you. Do not pull. The loop branch has no upstream.
- Create the chapter branch in that worktree with `git checkout -b feat/unified-rating-a2`.
- Commit the red tests first, then the green change.
- Run the API chapter gate on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
