---
name: Chapter A1 - rating formula and weights
overview: "Adds the pure rating formula, its two weights and their settings, each with a paired red test."
id: A1
depends_on: []
touches:
  - apps/api/app/features/candidates/domain/rating.py
  - apps/api/app/config.py
  - apps/api/tests/test_candidate_rating.py
  - apps/api/tests/test_config_search.py
execution: chapter-implementer
isProject: false
---

# A1 - rating formula and weights

**Depends on:** none · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After A1, `rating_of(inputs, weights)` returns the rating for one candidate. Two settings hold the weights, with the defaults 0.5 and 0.3. No other code calls the function yet.

## Read first

- 00-architecture.md: the formula under Decided, and invariants I3 and I4. If this chapter and the architecture disagree, the architecture wins.
- 01-rollout.md: Local gates, the API chapter gate.

## Coordination scope

**Add:**

- apps/api/app/features/candidates/domain/rating.py
- apps/api/tests/test_candidate_rating.py

**Edit:**

- apps/api/app/config.py. Add two settings next to `search_confidence_weight`.
- apps/api/tests/test_config_search.py. Add the two settings tests.

**Do not edit:**

- apps/api/app/features/search/domain/scoring.py. Read it for its existing checks. Change nothing. No chapter owns it.
- apps/api/tests/test_search_scoring.py. It is the regression proof for I1. It stays unedited.
- The card files. A2 owns them.
- Every file under apps/web/. W1, W2 and W3 own them.

## Work items

Each slice runs red, then green, then refactor. The formula tests are in apps/api/tests/test_candidate_rating.py. The settings tests are in apps/api/tests/test_config_search.py.

### Slice 1: steps and category score

1. Red, happy path: `rating · steps and category score blend by the confidence weight`. Four true flags, confidence `0.6` and `c = 0.5` give `0.8`. Two true flags, confidence `0.5` and `c = 0.5` give `0.5`. The first run fails with `ModuleNotFoundError`. That is missing behavior, not a typo.
2. Red, negative path: `rating · a weight outside 0..1 is rejected`. `RatingWeights(confidence=1.5, similarity=0.3)` raises `pydantic.ValidationError`. No rating is computed.
3. Green: add `rating.py` with three parts.
   - `RatingWeights`, a frozen Pydantic model. Both fields use `Field(ge=0, le=1)`.
   - `RatingInputs`, with four boolean step flags, `confidence` and `similarity`. Keep the flags as four booleans. The domain module must not import the schema package.
   - `rating_of(inputs, weights) -> float`. In this slice it handles the case with no similarity.
4. Refactor: audit `rating.py` and its tests. Do not copy the `_checked` helper from `scoring.py`. The `Field` constraints do that check. Keep `rating_of` at about 5 lines. Report "no change needed" when the audit confirms it.

### Slice 2: similarity

1. Red, happy path: `rating · a similarity blends in by the similarity weight`. Evidence `0.8`, similarity `0.9` and `s = 0.3` give `0.83`.
2. Red, negative path: `rating · no similarity is not zero similarity`. `similarity=None` returns the evidence, `0.8`. `similarity=0.0` with the same evidence and `s = 0.3` returns `0.56`.
3. Green: add the similarity branch to `rating_of`, as one expression behind a guard clause. Put the clamp to 0..1 and the rounding to four decimals in one named helper.
4. Refactor: `rating_of` has two arms, with a similarity or without one. Two arms do not reach the rule-of-three threshold. Check that the clamp and the rounding sit in the helper and that `rating_of` stays at about 5 lines.

### Slice 3: settings

1. Red, happy path: `config · the rating weights default to 0.5 and 0.3`. `settings.rating_confidence_weight` is `0.5`. `settings.rating_similarity_weight` is `0.3`. `RatingWeights.from_settings()` reads both.
2. Red, negative path: `config · a rating weight above 1 fails settings validation`. Follow the pattern of the existing negative test in `test_config_search.py`.
3. Green: add two `Field(ge=0, le=1)` settings with descriptions, next to `search_confidence_weight`. Add the classmethod `RatingWeights.from_settings()` in `rating.py`.
4. Refactor: `Settings` is long, and this chapter does not own it. Add only the two fields. Report the outcome. Do not refactor other settings.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Steps and category score | `rating · steps and category score blend by the confidence weight` | `rating · a weight outside 0..1 is rejected` |
| Similarity | `rating · a similarity blends in by the similarity weight` | `rating · no similarity is not zero similarity` |
| Settings | `config · the rating weights default to 0.5 and 0.3` | `config · a rating weight above 1 fails settings validation` |

Compare the rounded results with `pytest.approx`.

## Review gate

- Both tests of each slice exist. Each failed for the stated reason before its green change. The chapter report gives the first failure line of each.
- `rating.py` has no `Any` and no `object`. Each public name has a docstring.
- `rating.py` imports nothing from `apps/api/app/schema/`.
- `scoring.py` and `test_search_scoring.py` show no diff.
- The API chapter gate passes, with `a1` as the id.

## Out of scope

- Card fields, the card builder, the repository and the service. A2 owns them.
- The OpenAPI fixture and the contract test. A2 owns them.
- Every web file. W1, W2 and W3 own them.

## Verification

```bash
# Run from apps/api. This narrow run is for iterating.
PYTHONPATH=. DATABASE_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest_a1" REQUIRE_DB=1 uv run pytest tests/test_candidate_rating.py tests/test_config_search.py
```

Expected: every test in both files passes. Then run the API chapter gate from 01-rollout.md, with `a1` as the id.

## Refactor report

### Slice 1: steps and category score

Refactor gate: smells found -> Mysterious Name; refactorings applied -> Rename Variable (`share` to `confidence_weight`). Commit `62a4f32a`. The narrow suite stayed green.

Audit of `rating.py`, whole module:

- About 5 lines per function: yes. `rating_of` has 4 lines.
- About 100 lines per module: yes. The module has 40 lines.
- Single concern: yes.
- Rule of three: no decision chain. `rating_of` has no branch.
- One nesting level: yes.
- Dispatch only in `match`: not applicable.
- Duplication: none.
- Boolean parameters: none.
- Data clumps: the four step flags are read in one place.
- Names: checked.
- Types: no `Any` and no `object`. Each public name has a docstring.

### Slice 2: similarity

Refactor gate: smells found -> Long Function (`rating_of`, 8 lines), Magic number (`4` in `_as_rating`); refactorings applied -> Extract Function (`_completed_share`), Extract Function (`_evidence`), Name constant (`_RATING_DECIMALS`). Commit `aff689da`. The narrow suite stayed green after each step.

Audit of `rating.py`, whole module:

- About 5 lines per function: yes. `rating_of` has 5 body lines.
- About 100 lines per module: yes. The module has 56 lines.
- Single concern: yes. Each part of the formula has a helper.
- Rule of three: `rating_of` has one `if` with two arms, with or without a similarity. The total is below three, so no factory.
- One nesting level: yes.
- Clamp and rounding: both in `_as_rating`.
- Data clumps: the four flags are read together only in `_completed_share`.
- Names: checked. Types: no `Any` and no `object`.

### Slice 3: settings

Refactor gate: no change needed. The new code is one classmethod with a one-line body.

Observed, not touched:

- `from_settings` takes a `source` that defaults to the process settings. The default is Global Data. The chapter asks for `from_settings()` to read the settings, so the default stays. Tests pass their own `source`.
- `Settings` is a long class that predates this chapter. The chapter says to add only the two fields, so no other setting changed.

The narrow suite stayed green.

## Git workflow

- Start from the loop branch head, `feat/unified-rating`, in the isolated worktree that the chief of staff gives you. Do not pull. The loop branch has no upstream.
- Create the chapter branch in that worktree with `git checkout -b feat/unified-rating-a1`.
- Commit the red tests first, then the green change.
- Run the API chapter gate on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
