# Unified rating - rollout

Run batch 1 (A1 and W1) first. Then run batch 2 (A2 and W2), then W3, then R1. The chief of staff integrates each chapter into the loop branch in the integration order below, one chapter at a time.

## Preflight

The chief of staff runs these steps once, before A1 starts.

1. Wait for the user to ask for the docs-only pull request (D15). The pull request adds `.plans/unified-rating/`, including `plan.md`, the accepted plan. Do not open it without that request.
2. Merge that pull request into `main`. Then run `git diff --stat acf87b68 main -- ':!.plans'`. The output must be empty. If code changed, stop and ask the user for the base (C8 in [gaps-and-decisions.md](gaps-and-decisions.md)).
3. From the repository root, run `git pull --ff-only origin main`. Then create the loop worktree:

```bash
git worktree add .worktrees/unified-rating -b feat/unified-rating main
```

4. Add `.worktrees/` to `.git/info/exclude`, so the worktree folder stays out of `git status`.
5. Probe the package registries as CLAUDE.md says, before the first install. Name any public fallback in the run ledger.
6. Record the baseline OpenAPI sha256 in the run ledger. The baseline is in the run settings of [run-ledger.md](run-ledger.md).
7. In each fresh worktree, create the API virtualenv before the loop gate: `cd apps/api && uv venv`. Without it, `./ci.sh` stops at its first step with `No virtual environment found`. The loop worktree needs this before its first loop gate.

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Touches |
| --- | --- | --- | ---: | --- |
| A1 | Rating formula and weights (API domain) | none | 1 | `apps/api/app/features/candidates/domain/rating.py` (new), `apps/api/app/config.py`, `apps/api/tests/test_candidate_rating.py` (new), `apps/api/tests/test_config_search.py` |
| W1 | Band, similarity words and strings (web helpers) | none | 1 | `apps/web/src/features/documents/utils/ratingBand.ts` and `similarityWord.ts` (new) with their tests (new), and the seven `apps/web/src/i18n/fallback/*.json` files |
| A2 | Rating and flags on the card (API) | A1 | 2 | the API schema, repository, card builder and service, `apps/api/tests/test_candidates_rating_api.py` (new), two existing API test files, `apps/web/src/test/contract/openapi.schemas.json`, `apps/web/src/test/contract/contract.test.ts` |
| W2 | Rating badge (web component and theme) | W1 | 2 | `apps/web/src/theme/index.ts`, `theme.test.ts`, `recipes/status.ts` (new), `apps/web/src/features/documents/components/RatingBadgeView/` (new folder), `apps/web/src/components/data-display/CompletenessChips/` (shared `FLAG_LABELS`) |
| W3 | Wire the card and remove the rings (web) | A2, W2 | 3 | the web types, mapper and test fixtures, `DocumentCardHeader.tsx` and its tests, the seven locale files, and the ring components and their dead code (listed in the chapter) |
| R1 | Release and live check | W3 | 4 | none. The chief of staff runs it. |

Each batch holds chapters whose `touches` paths do not overlap. The disjointness check for each batch:

- Batch 1: A1 touches only `apps/api/`. W1 touches only `apps/web/src/features/documents/utils/` and `apps/web/src/i18n/fallback/`. The sets are disjoint.
- Batch 2: A2 touches `apps/api/` and two files under `apps/web/src/test/contract/`. W2 touches `apps/web/src/theme/`, the `RatingBadgeView/` folder and the `CompletenessChips/` folder. The sets are disjoint.
- Batch 3: W3 runs alone. It needs A2 and W2. It also edits locale files that W1 changed.
- Batch 4: R1 runs alone.

## Parallel batches

- Batch 1: A1 and W1. Both start from the loop branch head. Neither depends on the other, and their paths do not overlap.
- Batch 2: A2 and W2. A2 needs A1 integrated. W2 needs W1 integrated. The chief of staff integrates both before batch 2 starts. Their paths do not overlap.
- Batch 3: W3. It needs A2 for the contract and W2 for the component. It runs alone because it deletes the old rings and edits the locale files.
- Batch 4: R1. It needs W3 integrated.

## Integration order

1. A1 - Rating formula and weights (API domain)
2. W1 - Band, similarity words and strings (web helpers)
3. A2 - Rating and flags on the card (API)
4. W2 - Rating badge (web component and theme)
5. W3 - Wire the card and remove the rings (web)
6. R1 - Release and live check

## Critical path

A1 -> A2 -> W3 -> R1

The path W1 -> W2 -> W3 -> R1 has the same length.

## Local gates

Each chapter runs the gate that the chapter names. The loop gate runs after each merge.

- Chapter gate for the API chapters, A1 and A2. Run it from `apps/api`. Replace `<id>` with `a1` or `a2`. The database `redtape_pytest_<id>` must exist on `127.0.0.1:5432`. Create it when it is missing.

```bash
PYTHONPATH=. DATABASE_URL="sqlite:///test.db" uv run ruff format --check . \
  && PYTHONPATH=. DATABASE_URL="sqlite:///test.db" uv run ruff check . \
  && PYTHONPATH=. DATABASE_URL="sqlite:///test.db" uv run mypy app scripts \
  && PYTHONPATH=. DATABASE_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest_<id>" REQUIRE_DB=1 uv run pytest
```

- Chapter gate for the web chapters, W1, W2 and W3. Run it from `apps/web`. It caps the workers because the workstation is shared.

```bash
npm run lint && npm run format:check && npm run typecheck && npm test -- --maxWorkers=8 && npm run build
```

- Loop gate, after each chapter merge. The chief of staff runs it on the loop worktree head, from the repository root. It runs the full gate with no argument, under the shared lock (C2 and C3 in [gaps-and-decisions.md](gaps-and-decisions.md)). In a fresh worktree, create the API virtualenv first (Preflight step 7).

```bash
flock "$(git rev-parse --git-common-dir)/ci-gate.lock" ./ci.sh
```

`ci.sh` takes no arguments, so the git model default `./ci.sh all` does not apply. The full gate recreates the shared databases `redtape_pytest` and `redtape_migrations`. It also runs `npm install`, which can rewrite `apps/web/package-lock.json`. The features-layering run took about 17 minutes for this gate. After each run, revert any lock change with `git checkout -- <lock file>`. Do not commit a lock change (I10).

- Narrow commands while iterating: `uv run pytest <file>` from `apps/api`, and `npm test -- <file>` from `apps/web`.

## Per-chapter gate

A chapter passes the gate when all of the following are true:

1. The red tests are committed on the chapter branch, and each failed for the stated reason. A guard test is recorded as a guard, with the proof that the chapter asks for.
2. The chapter's verification commands pass on the chapter branch.
3. The chapter gate passes on the chapter branch. The loop branch is merged in first when it moved.
4. The refactor report is filled in, with the audit result for each slice.
5. The chief of staff merges the chapter branch into the loop branch with `--no-ff`. The loop gate passes on the loop branch head.

Chapters do not push, and they get no remote CI. The release chapter, R1, runs remote CI once, on the pull request into `main`.

## Final gate

Before R1 starts, the loop branch head must hold A1, W1, A2, W2 and W3, each integrated. The loop gate must pass on that head. The OpenAPI fixture must differ from the baseline only by `rating` and `flags`.

The release chapter, R1, runs this gate once. The chief of staff executes it, and no implementer does. It runs the loop gate on the loop branch head, opens one pull request from the loop branch into `main`, watches the remote checks, and merges only after they pass.
