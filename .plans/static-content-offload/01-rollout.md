# Static content offload - rollout

Chapters run in five batches before the first release. The expand release (R1) ships first. The live cutover (S12) runs after R1 deploys. The contract release (R2) and the disk reclaim (S15) run last.

## Preconditions

Each item must hold before the chief of staff creates the loop branch.

1. The plan folder `.plans/static-content-offload/` exists on `main`. The git model requires plan docs on the release branch. The owner confirms that a plan-only commit to `main` is allowed.
2. The working tree holds uncommitted changes in `.plans/document-resolution/` (`morning-report.md`, `run-ledger.md`). They belong to another work package. Do not stage or commit them, and do not carry them into the loop branch. Ask the owner what to do with them before bootstrap.
3. `gh auth status` and `gh repo view --json nameWithOwner,url` succeed. The origin is `github.com`.
4. Docker runs, because `./ci.sh` starts the Postgres service for the DB-backed tests.
5. The probe env (`~/.config/redtape/probe.env`) exists for S0 only. No other chapter reads it.

## Scheduling matrix

The status column is as of batch 1. `run-ledger.md` holds the current status, and it wins.

| ID | Chapter | Depends on | Batch | Touches (summary) | Execution | Status |
| --- | --- | --- | ---: | --- | --- | --- |
| S0 | Measure (probe) | none | 1 | `.plans/static-content-offload/probes/` | chief-of-staff | pending |
| S1 | Store and pointer type | none | 1 | `apps/api/app/shared/static_content/`, two translation adapters | chapter-implementer | pending |
| S2 | Catalogue payload | S1 | 2 | catalogue model and upsert, discovery machine, fanout reader, one migration | chapter-implementer | pending |
| S3 | Metadata claim payload | S1 | 2 | claim model, claim ingest, claim payload schema, one migration | chapter-implementer | pending |
| S4a | Object store wiring for the resolution pass (prerequisite of S4) | S1 | 2 | resolution dependencies, router, resolver, queue, resolution test support | chapter-implementer | pending |
| S4 | Resolution evidence | S1, S4a | 2 | resolution model, decisions, apply, resolution machine, one migration | chapter-implementer | pending |
| S5a | Object store wiring for search text (prerequisite of S5) | S1 | 2 | search service, subscriber, discovery and translation dependencies, backfill call sites, test support | chapter-implementer | pending |
| S5 | Search text | S1, S5a | 2 | search model, search service, search repository, search router, embedding repository, one migration | chapter-implementer | pending |
| S6 | Excerpt bundle | S1 (after D-3) | 3 | candidate readers, mention and edge models, candidate machine, one migration | chapter-implementer | integrated, write side (d1a48f23) |
| S6b | Excerpt readers (split from S6) | S6 | 3 | see chapter file | chapter-implementer | integrated (03aeb61b) |
| S6c | Fail closed on an R2 outage | S5, S6b | 3 | see chapter file | chapter-implementer | integrated (0d93e119) |
| S6d | Deferred deletes and subscribers | S6c | 3 | see chapter file | chapter-implementer | integrated (0e0e9810) |
| S7 | Document text | S1 (after D-4) | 2 | document model, promotion, document cards and links, resolution documents, one migration | chapter-implementer | pending |
| S8 | Interface strings | none | deferred | none (D-6) | n/a | deferred |
| S9 | Backfill and verify scripts | S2, S3, S4, S5, S6, S7 | 4 | `apps/api/scripts/` backfill and verify scripts | chapter-implementer | integrated (d54c1b9e) |
| S9b | Backfill row limit and exit codes | S9 | 4 | see chapter file | chapter-implementer | integrated (3d5bff4d) |
| S10 | Writer guard | S2, S3, S4, S5, S6, S7 | 4 | one new test file | chapter-implementer | pending |
| S11 | Sweep, cache, retention | S1 | 2 | `static_content` sweep and cache, retention service, sweep script, workflow | chapter-implementer | integrated (91222eff) |
| S11b | Sweep prefixes for the six static kinds | S11 | 2 | sweep script, `static_content_sources.py`, backup source list | chapter-implementer | integrated (979c32ed) |
| S13 | Documentation | S0, S9, S10, S11 | 5 | `docs/operations/`, deployment checklist test | chapter-implementer | pending |
| R1 | Release, expand | S1 to S7, S9, S10, S11, S11b, S13 | gate | none | chief-of-staff | pending (D-32 to D-34) |
| S12 | Cutover (live) | R1, S9 | live | none | chief-of-staff | pending |
| S14 | Contract code | S12 | 6 | models, migrations, readers, one test file | chapter-implementer | pending |
| R2 | Release, contract | S14 | gate | none | chief-of-staff | pending |
| S15 | Reclaim disk (live) | R2, S0 | live | none | chief-of-staff | pending |

Each batch holds chapters whose `touches` paths do not overlap. The batch checks follow.

## Parallel batches

- Batch 1: S0 and S1. S0 writes only under `.plans/static-content-offload/probes/`. S1 adds a new package and edits two translation adapters. No path overlaps.
- Batch 2: S2, S3, S4a, S5, S7 and S11. S4 waits for S4a to integrate. Its item 4 is decided: a read-after-write check. S5 waits for S5a to integrate. Each chapter edits its own feature folder and adds one new file under `apps/api/alembic/versions/`. Two paths are shared, and each has a partition:
  - `apps/api/alembic/versions/` is shared by every chapter that adds a revision. The integration order below fixes the chain of revisions, and each chapter rebases its `down_revision` onto the loop branch head before its gate.
  - `apps/api/app/features/discovery/controllers/machine_ingest.py` is shared by S2 and S3. S2 edits only the `POST /catalogue/batch` handler. S3 edits only the `POST /claims` handler. S3 integrates after S2 and rebases onto it before its gate.
- Batch 3: S6. The plan places S6 here because it waits for the D-3 decision. It touches candidate readers and the mention and edge models, which no batch 2 chapter touches. If D-3 is confirmed before batch 2 starts, S6 may run in batch 2 with the same checks.
- Batch 4: S9 and S10. S9 edits `apps/api/scripts/backfill_common.py` and `backfill_search.py`, and adds backfill and verify scripts. S10 adds one test file. No overlap.
- Batch 5: S13. Documentation only.
- Gate: R1, once batch 5 integrates.
- Live: S12, after R1 deploys.
- Batch 6: S14, after the S12 gate passes. The contract code cannot integrate before that gate, because its drops must not run before the backfill counts match.
- Gate: R2.
- Live: S15, after R2 deploys.

## Integration order

Integrate one chapter at a time with `git merge --no-ff`. Run `./ci.sh` after each merge.

1. S0 - Measure (records probe outputs only)
2. S1 - Static content store and pointer type
3. S2 - Catalogue payload (first migration in the chain)
4. S3 - Metadata claim payload (rebases onto S2's revision)
5. S4a - Object store wiring (no migration), then S4 - Resolution evidence (rebases onto S3's revision)
6. S5a - Search object store wiring (no migration), then S5 - Search text (rebases onto S4's revision)
7. S7 - Document text (rebases onto S5's revision)
8. S11 - Sweep, cache, retention (no migration)
9. S6 - Excerpt bundle (rebases onto S7's revision)
10. S9 - Backfill and verify scripts
11. S10 - Writer guard
12. S13 - Documentation
13. R1 - Release, expand (chief of staff)
14. S12 - Cutover (live, chief of staff)
15. S14 - Contract code (the loop branch merges `main` after R1, then S14 integrates)
16. R2 - Release, contract (chief of staff)
17. S15 - Reclaim disk (live, chief of staff)

After R1 merges, the chief of staff runs `git checkout feat/static-content-offload && git merge --no-ff main`, so the loop branch holds the R1 merge commit. The loop branch is not deleted and not reset.

## Critical path

S1 -> S6 -> S9 -> R1 -> S12 -> S14 -> R2 -> S15

S6 sits on the path because S9 needs every moved column. If D-3 is confirmed before batch 2, S6 moves to batch 2 and the path is one batch shorter.

## Per-chapter gate

A chapter passes the gate when all of the following are true:

1. Both tests for each loop are committed on the chapter branch, and each fails for the right reason before the green change.
2. The verification commands in the chapter pass on the chapter branch.
3. `./ci.sh` passes on the chapter branch, with the loop branch merged in.
4. The refactor report in the chapter is filled in, including "no refactor needed" with the reason.
5. The chief of staff merges the chapter branch into the loop branch with `--no-ff`, and `./ci.sh` passes on the loop branch.

Chapters do not push and get no remote CI. The release chapter, R1, runs remote CI once, on the pull request into `main`. R2 does the same for the contract release.

Chief-of-staff chapters (S0, S12, S15) pass when their verification commands pass and the run ledger records the result.

## Final gate

Before R1 opens its pull request, all of the following must be true on the loop branch head:

- Every chapter in batches 1 to 5 is integrated, and the run ledger shows `done`.
- `./ci.sh` passes on the loop branch head.
- The Alembic history has one head (`scripts/check_migrations.sh`).
- The writer guard (S10) passes. Each inline write to a listed column is an expected failure in S10 that names its owner. These expand-step dual writes stay for as long as the expand, backfill and cutover need. The contract code (S14) removes them after the cutover, and the contract gate requires no expected failure left for a listed column (D-18).
- The verify command (S9) runs in dry-run mode against a test database, and it reports no pointer without a blob.

The release chapter, R1, runs this gate once. The chief of staff executes it, and no implementer does.

R2 has its own final gate: S14 is integrated, `./ci.sh` passes on the loop branch head, and the S12 gate is recorded as passed in the run ledger.

## Live gates

These steps touch production. Only the chief of staff runs them. The probe env is read only by the named probe commands, and no value is printed.

- **S0.** Run the measure probe against production, read-only. Record the per-table, TOAST and disk figures. Record the Supabase plan (D-8).
- **S12.** After R1 deploys: run the backfill scripts in dry-run mode, then with a small `--after` batch, then in full. Run the verify command after each step. Stop at any R2 cap or at the soft limit. Cut readers over to the pointers, and confirm that no fallback read is needed for backfilled rows.
- **S15.** After R2 deploys: reclaim disk per table, with `VACUUM FULL` or `pg_repack`. Check that free disk covers the table size first. Run the S0 probe again and record the new figures.
