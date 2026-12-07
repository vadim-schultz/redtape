---
name: Chapter D2 - pure domain
overview: "Adds the pure functions for names, evidence, scoring, calibration and confidence, with unit tests and no database or framework import."
id: D2
depends_on: []
touches:
  - apps/api/app/features/resolution/__init__.py
  - apps/api/app/features/resolution/domain/
  - apps/api/app/config.py
  - apps/api/tests/features/resolution/domain/
execution: chapter-implementer
isProject: false
---

# D2 - pure domain

**Depends on:** none · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D2, the pure functions for names, evidence, scoring, calibration and confidence exist, with unit tests. The domain package imports no Litestar, SQLAlchemy or database module.

## Read first

- 00-architecture.md: Decided, Pipeline and Confidence. Read invariants I7 and I9.
- 01-rollout.md: Loop settings and the per-chapter gate.

## Coordination scope

**Add:**

- `apps/api/app/features/resolution/__init__.py`
- The modules under `apps/api/app/features/resolution/domain/`
- The tests under `apps/api/tests/features/resolution/domain/`

**Edit:**

- `apps/api/app/config.py`: the `resolution_*` settings only.

**Do not edit:**

- `apps/api/app/models/` and `apps/api/alembic/`. D1 owns them.
- `apps/api/app/features/search/`.

## Work items

1. **Loop 1: names.**
   - Red, happy: `test_procedural_prefix_variants_share_a_name_key`. "Antrag auf Reisepass" and "Reisepass" give the same name key.
   - Red, negative: `test_sibling_types_keep_distinct_keys`. Kinderreisepass and Reisepass, and Geburtsurkunde and Heiratsurkunde, give different keys.
   - Red, negative: `test_unresolvable_title_is_reported`. A title with no usable text returns a reported failure, not a key.
   - Green: normalize names with an ordered list of small rule functions. One function returns the key or the failure.
   - Refactor: use an ordered tuple of rule functions, not an `if` chain. Keep each function short.
2. **Loop 2: evidence and scoring.**
   - Red, happy: `test_exact_alias_scores_one`.
   - Red, negative: `test_cannot_link_pair_scores_zero_whatever_the_cosine`.
   - Red, negative: `test_missing_signal_is_neutral_not_zero`.
   - Green: a frozen `PairEvidence` dataclass that holds the signals. A scoring function returns a value in [0, 1].
   - Refactor: `PairEvidence` carries the signals, so no function takes more than three arguments.
3. **Loop 3: calibration.**
   - Red, happy: `test_calibration_maps_score_to_measured_precision`.
   - Red, negative: `test_non_monotone_table_is_rejected`. A table whose precision falls as the score rises raises a validation error.
   - Green: a frozen `Calibration` dataclass. Lookup maps a score to the precision of the nearest table point.
   - Refactor: keep table validation in its own function.
4. **Loop 4: confidence.**
   - Red, happy: `test_document_confidence_is_mention_weighted_mean`.
   - Red, negative: `test_discount_never_exceeds_category_confidence`.
   - Red, negative: `test_singleton_discount_is_identity`.
   - Green: the confidence function. It multiplies the card confidence by the resolution confidence and never returns a value above the card confidence.
   - Refactor: keep the weighting and the discount in separate named functions.
5. **Loop 5: seed schema.** (Partner added at conversion, C-10.)
   - Red, happy: `test_seed_parses_must_link_and_cannot_link_pairs`.
   - Red, negative: `test_seed_rejects_an_unknown_document_key`.
   - Green: the seed model as a Pydantic model, with frozen fields.
   - Refactor: keep the seed model in its own module.

Settings in `config.py` use the `resolution_*` prefix. Each setting has a default that the tests read.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Names | `test_procedural_prefix_variants_share_a_name_key` | `test_sibling_types_keep_distinct_keys`, `test_unresolvable_title_is_reported` |
| Evidence and scoring | `test_exact_alias_scores_one` | `test_cannot_link_pair_scores_zero_whatever_the_cosine`, `test_missing_signal_is_neutral_not_zero` |
| Calibration | `test_calibration_maps_score_to_measured_precision` | `test_non_monotone_table_is_rejected` |
| Confidence | `test_document_confidence_is_mention_weighted_mean` | `test_discount_never_exceeds_category_confidence`, `test_singleton_discount_is_identity` |
| Seed | `test_seed_parses_must_link_and_cannot_link_pairs` | `test_seed_rejects_an_unknown_document_key` |

## Review gate

- No module under `domain/` imports `litestar`, `sqlalchemy` or a database module.
- Every public symbol has a docstring. Types are strict, with no `Any`.
- `ruff check` and `mypy` pass.
- `./ci.sh` exits 0.

## Out of scope

- Repositories and database reads. D3 owns them.
- The resolver service. D4 owns it.
- The calibration values. D7 writes them from the gold set.

## Verification

```bash
# Run from the repository root.
(cd apps/api && uv run pytest tests/features/resolution/domain -q)
grep -rE "litestar|sqlalchemy" apps/api/app/features/resolution/domain/ || echo "no framework imports"
./ci.sh
```

Expected: the domain tests pass. The grep prints "no framework imports". `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d2`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
