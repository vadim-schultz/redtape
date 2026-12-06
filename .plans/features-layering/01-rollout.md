# Features layering - rollout

Run C0 and C1 first. Then run the feature chapters in dependency batches. Z1 and R1 close the work package.

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Touches |
| --- | --- | --- | ---: | --- |
| C0 | Preflight and baseline | none | 0 | none |
| C1 | Layout guards and inventory | C0 | 1 | `apps/api/tests/` guard files, `apps/api/tests/feature_layout/`, `.plans/features-layering/inventory.md` |
| C1b | Adapter and domain guard | C1 | 1 | `apps/api/tests/test_architecture.py` |
| C1c | Feature services package guard | C1b | 1 | `apps/api/tests/test_architecture.py` |
| F01 | locales | C1 | 2 | 4 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F02 | locations | C1 | 2 | 7 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F03 | fair_selection and metrics | C1 | 2 | 10 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F04 | auth | C1 | 3 | 44 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F05 | events | C1 | 3 | 19 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F06 | documents and taxonomy | F04, F05 | 4 | 36 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F07 | suggestions and voting | F04, F05, F06 | 5 | 31 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F08 | candidates | F04, F06 | 6 | 7 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F09 | search | F04, F08 | 7 | 54 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F10 | translation | F09 | 8 | 37 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F11 | discovery: repositories | F10 | 9 | 32 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F12 | discovery: controllers | F11 | 10 | 32 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F13 | discovery: services | F12 | 11 | 41 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F14 | discovery: domain, adapters, flow and leftovers | F13 | 12 | 62 paths, listed in the chapter frontmatter (generated from inventory.md) |
| F05b | event log draft DTO | F14 | 13 | `apps/api/app/features/events/` (`domain/`, `service.py`), the suggestion and voting callers of `record`, `apps/api/tests/test_suggestion_event_log.py`, `apps/api/tests/test_event_log_draft.py` |
| F10c | translation enqueue reads through Litestar DI | F10b, F14 | 14 | `apps/api/app/features/translation/` (`dependencies.py`, two services, `router.py`), `apps/api/app/features/discovery/dependencies.py`, three scripts, translation and snapshot tests |
| Z1 | Close | F01 to F14, F05b, F10c | 15 | `apps/api/tests/feature_layout/` (deleted), `apps/api/tests/test_feature_layout.py`, five live docs (D11) |
| R1 | Release | Z1 | 16 | none |

Each batch holds chapters whose touches do not overlap. Batches 0, 1 and 4 to 14 hold one chapter each, so the check is trivial for them. Batch 2 and batch 3 hold two or three chapters each. Their check needs the importer lists that C1 writes. C1 merged at `b04b8e53`. The touches lists in the chapter files and in this table were rewritten from `inventory.md` at that merge. Each list is the chapter's own folders and allow-list files, plus each importer that imports a module the chapter owns (from the inventory's owner column) and each D19 string target the chapter owns. `app/main.py` is excluded (D5).

## Parallel batches

- Batch 0: C0. Chief of staff only.
- Batch 1: C1. One chapter. The chief stops after C1 for O1.
- Batch 2: F01, F02, F03. Run them in parallel only if the inventory shows no overlap in their touches. F01 and F02 import no other feature, and no feature imports them. F03 owns two folders that import each other. If the overlap check fails, run the batch in ID order. Checked at the C1 merge: no touches overlap, so the three chapters may run in parallel.
- Batch 3: F04, F05. Run them in parallel only if their importer files differ. Otherwise run F04 first, then F05. Checked at the C1 merge: F04 and F05 share two importer files, `apps/api/app/features/discovery/dependencies.py` and `apps/api/app/features/suggestions/dependencies.py`. Run F04 first, then F05.
- Batches 4 to 14: one chapter each. These chapters share importer files, and the import graph has cycles. Run them serially. The default places F08 in batch 6, after F07. The chief may move F08 into batch 5 with F07 only if their touches do not overlap.

Expect little parallelism after batch 3. The chief records any reduction in the run ledger.

## Integration order

1. C1 - Layout guards and inventory
1b. C1b - Adapter and domain guard. Merges before F02, F04 and F14 integrate, because their adapter rules depend on it (I3).
2. F01 - locales
3. F02 - locations
4. F03 - fair_selection and metrics
5. F04 - auth
6. F05 - events
7. F06 - documents and taxonomy
8. F07 - suggestions and voting
9. F08 - candidates
10. F09 - search
11. F10 - translation
12. F11 - discovery: repositories
13. F12 - discovery: controllers
14. F13 - discovery: services
15. F14 - discovery: domain, adapters, flow and leftovers
15b. F05b - Event log draft DTO. Runs after F14, because the callers it changes are at their target layers. Its touches do not overlap with any later chapter's.
15c. F10c - Translation enqueue reads through Litestar DI. Runs after F05b. It is serial with F05b, because both are the last changes before Z1 and the chief keeps one gate running at a time.
16. Z1 - Close
17. R1 - Release

The chief merges each chapter pull request into `refactor/features-layering` with a merge commit. After each merge, the chief runs the per-chapter gate on the loop branch. The chief stops if that run fails.

If the loop branch moves after a chapter starts, the chief merges the loop branch into that chapter's branch and reruns the chapter gate before the merge.

## Critical path

C0 -> C1 -> F04 -> F06 -> F07 -> F08 -> F09 -> F10 -> F11 -> F12 -> F13 -> F14 -> Z1 -> R1

F05 also feeds F06. Batch 3 runs F04 and F05 in parallel only if their importers do not overlap. If they run serially, the path becomes C0 -> C1 -> F04 -> F05 -> F06 and the rest is unchanged.

## Per-chapter gate

A chapter passes the gate when all of the following are true:

1. The red tests are committed first. Each red test fails for the reason that the chapter names. The failure comes from missing behavior, not from a typo or a setup error.
2. The narrow verification command in the chapter passes on the chapter branch.
3. The local CI passes on the chapter branch: `./ci.sh` from the worktree root.
4. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline (I5).
5. The collected test count is at or above the C0 baseline, less any tests that O6 allows.
6. The diff changes only the files in the chapter's touches list. The chief checks this with `git diff --name-only` against the loop branch.
7. The refactor report lists every module over 100 lines in the chapter's audit list, with its outcome.
8. The return includes the `editorial gate` and `language gate` fields (D16).

## Final gate

The chief runs these checks on `refactor/features-layering` after Z1 merges. The chief runs them before R1 opens the release pull request.

1. `./ci.sh` passes at the head of the loop branch.
2. The full `pytest` count is at or above the C0 baseline, less any tests that O6 allows.
3. The strict guards pass with no allow-list: `tests/test_architecture.py`, `tests/test_feature_layout.py` and `tests/test_snapshot_enqueue_layering.py`.
4. The OpenAPI JSON hash and the machine contract hash equal the C0 baseline.
5. No live doc cites a removed path. A search for each legacy path under `docs/` finds none. Historical `.plans/` records are excluded (D7).
6. No module remains at a legacy path (I6). Every module under `features/` appears in `inventory.md` at its target path.
7. The app starts. `uvicorn app.main:app` runs, then `GET /health` returns 200 and `GET /schema` returns 200 (O9).

## Git and host

- Host: GitHub, through `gh` (D9).
- Loop branch: `refactor/features-layering`, created from `origin/main` by C0.
- Chapter branch: `refactor/features-<id>` in lowercase, for example `refactor/features-f01`. Each chapter has its own worktree at `.worktrees/features-<id>`.
- Pull request: `gh pr create --base refactor/features-layering`. The implementer does not merge. The chief merges with `gh pr merge --merge` after the required checks pass.
- Release: `gh pr create --base main --head refactor/features-layering`, from R1.
- Commits follow Conventional Commits: `test(layout): ...` for red commits, `refactor(<feature>): ...` for green commits.
