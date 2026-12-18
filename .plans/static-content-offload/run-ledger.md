# Static content offload - run ledger

Loop branch `feat/static-content-offload` created from `main` at d586ab82 on 2026-12-17. Batch 1 is complete (S0, S1). Batch 2 status: S2, S3, S5a and S11 are integrated, and each merged head passed its gate (exit 0). S4a is at its gate, queued on the lock. S4 waits for S4a to integrate. S5 is ready for its Green phase, after a rebase onto the loop head. S7 is not launched.

S0 probe run on 2026-12-17: exit 0, database 418.0 MB against the 475.0 MB soft limit (57.0 MB headroom). Open items: D-8, and `candidate_translation` (26.0 MB, not in the inventory). Details are in `probes/out/result-note.md`.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| S0 | done (probe run 2026-12-17; D-8 answered: Nano; D-13 answered: Free; open: candidate_translation, D-14) | none (probe output in probes/out, not committed) | not run (no code) | not run (policy) | none (integrated locally) |
| S1 | done (merge d909cac1; chapter head 424a581e) | d909cac1 | `./ci.sh @ d909cac1` passed in a clean worktree at d909cac1. The main checkout gate fails on the deleted document-resolution run-ledger.md (see follow-ups). | not run (policy) | none (integrated locally) |
| S2 | integrated (merge 9e77c043; chapter head a76a31d9; migration 20261217_static_catalogue) | 9e77c043 | Chapter head a76a31d9: `./ci.sh` exit 0 (API 2739 passed, 29 skipped, 2 xfailed; discovery-ingest 2833 passed). Merged head 9e77c043: `gate_exit=0` in a clean worktree (API 2739 passed, 29 skipped, 2 xfailed; discovery-ingest 2833 passed) | not run (policy) | none (integrated locally) |
| S3 | integrated (merge d9aa0605; chapter head b063a088; migration 20261217_static_claim) | d9aa0605 | Chapter head b063a088: `gate_exit=0`. Merged head d9aa0605: `gate_exit=0` (API 2745 passed, 29 skipped, 2 xfailed; discovery-ingest 2833 passed) | not run (policy) | none (integrated locally) |
| S4 | blocked after red (branch feat/static-content-s4 at 17eea62a, red tests only); waits for S4a integration (item 4 decided: read-after-write) | none | not run | not run (policy) | none (integrated locally) |
| S4a | pending (prerequisite of S4, added 2026-12-17 by owner decision B) | none | not run | not run (policy) | none (integrated locally) |
| S5 | integrated (merge 58350eaf; chapter head cdfb4f19; migration 20261217_static_search_text) | 58350eaf | Chapter head cdfb4f19: `gate_exit=0` (API 2764 passed, 29 skipped, 2 xfailed). Merged head 58350eaf: `gate_exit=0` (same counts; discovery-ingest 2833 passed) | not run (policy) | none (integrated locally) |
| S5a | integrated (merge d2e9eaba; chapter head 2a62d912) | d2e9eaba | Chapter head 2a62d912: `gate_exit=0` (API 2742 passed, 29 skipped, 2 xfailed). Merged head d2e9eaba: `gate_exit=0` | not run (policy) | none (integrated locally) |
| S6 | pending | none | not run | not run (policy) | none (integrated locally) |
| S7 | pending | none | not run | not run (policy) | none (integrated locally) |
| S8 | deferred (D-6) | none | not run | not run (policy) | none |
| S9 | pending | none | not run | not run (policy) | none (integrated locally) |
| S10 | pending | none | not run | not run (policy) | none (integrated locally) |
| S11 | integrated (merge 91222eff; chapter head b3687096; operator listing for the sweep) | 91222eff | Chapter head b3687096: `gate_exit=0` (log s11-gate3). Merged head 91222eff: `gate_exit=0` (API 2761 passed, 29 skipped, 2 xfailed; discovery-ingest 2833 passed) | not run (policy) | none (integrated locally) |
| S12 | pending (live, after R1) | none | not run | not run (policy) | none |
| S13 | pending | none | not run | not run (policy) | none (integrated locally) |
| S14 | pending (after S12 gate) | none | not run | not run (policy) | none (integrated locally) |
| S15 | pending (live, after R2) | none | not run | not run (policy) | none |
| R1 | pending | none | `./ci.sh` @ none | not verified | none |
| Final gate | pending | none | `./ci.sh` @ none | not verified | none |
| Final gate (contract, R2) | pending | none | `./ci.sh` @ none | not verified | none |

## Open follow-ups

- **Main checkout gate.** `scripts/tests/test_docs_drift.py` fails in the main checkout, because an operator doc links to `.plans/document-resolution/run-ledger.md`, and the owner deleted that file from the working tree. The committed loop head passes. The owner decides whether to restore the file or change the docs.
- **S1 dead code.** `apps/api/app/features/translation/adapters/translation_payload.py` still holds `object_key` and `KEY_PREFIX`, with no caller. The file is outside S1's touches. The chief of staff assigns an owner.
- **INV-5 gap.** S1 does not skip an unchanged put. S2 covers it (`test_unchanged_payload_skips_put`). The S5 gate must check `test_unchanged_payload_skips_put` and `test_unchanged_content_hash_makes_no_put`.
- **S1 weak assertion.** `test_unconfigured_static_store_raises_unavailable_and_writes_nothing` checks a backend that the unconfigured store never receives. The chapter describes it that way, so it stays.
- **S0 figures.** The database is 418.0 MB, against a 475.0 MB soft limit, with 57.0 MB headroom. It grew about 153 MB since 2026-12-07. `candidate_translation` (26.0 MB) is not in the inventory. See `probes/out/result-note.md`.
- **Supabase limits are misstated in the plan.** `00-architecture.md` and `docs/operations/deployment-checklist.md` say Supabase goes read-only at 500 MB. Current Supabase docs (read 2026-12-17) say read-only depends on disk usage, at 95 percent of the disk, and the 500 MB is an organization quota that triggers a fair-use 402 on the billing-period average. The owner decides how to correct the plan, before the S13 runbook.
- **Headroom (not urgent while the drain is paused).** The organization is on the Free plan, with a 500 MB quota and a 2 GB disk. The owner says the ten-day growth came from the queue drain, which is now paused. R1 keeps the old columns, so the database shrinks only after R2 and S15. New document sources will set the future growth rate. D-14 decides the ten-times path on Free, and that decision matters before more sources are added.
- **candidate_translation holds text in Postgres.** The model (`apps/api/app/models/translation.py`) has pointer columns to R2, and also `title` and `description` as Postgres `Text` columns. The architecture says translated card text is already in R2. The plan misses these columns. Whether they are populated is not checked. A read-only count needs the owner's go-ahead.
- **S2 decisions (chief of staff, 2026-12-17).** The implementer's edits outside the touches list are accepted, and the S2 touches list now names them. `raw_payload` and `description_i18n` keep their dual writes until S14. S2 adds the `steckbrief_key` column. The explicit 503 mapping in `machine_ingest.py` duplicates the app-wide handler. It stays for now; it is a cleanup candidate for S14. `catalogue_upsert.py` is 175 lines, above the ~100-line guideline. Split it when a later chapter touches it, and add the new file to that chapter's touches list.
- **Test database.** The S2 implementer ran `DROP DATABASE` against the shared `redtape_pytest` while five other sessions used it. Postgres refused the drop, so no data was lost. Each chapter uses its own private database name, never the shared one.
- **Data-design review, S2 accepted risks.** (1) An upsert can leave a pointer without a blob when it races the sweep. S11 needs a grace window; S9 verify must check for it. (2) The skip-put reads the current pointer, so it has the same race. (3) The batch POST waits on up to two R2 puts per row, 50 rows per batch; trigger: batch latency or R2 timeouts. (4) `steckbrief_key` comes from a domain rule with no stored version; trigger: any rule change, then an S9 backfill. (5) The machine catalogue read makes one R2 GET per pointer row; trigger: Class B operations above the budget.
- **Revision ids.** `alembic_version.version_num` is varchar(32), so revision ids must be 32 characters or fewer. S2's first name had 33 characters and failed. Later revisions chain from `20261217_static_catalogue`.
- **Gate environment.** A fresh gate worktree has no `apps/api/.venv` or `apps/discovery-ingest/.venv`, and `ci.sh` does not create them. Run `uv venv` in both before the gate. The gitignored venvs need no `ci.sh` change; the owner approved this for S1.
- **Gate queue and drops.** All gates share `ci-gate.lock`. A full gate takes about 25 minutes, and the queue has waited about three hours. `ci.sh` drops and recreates `redtape_pytest` and `redtape_migrations` by design. Postgres refuses a drop while another session is connected, and the gate then fails. Report that failure; do not work around it.
- **Test database incident.** The S2 implementer ran `DROP DATABASE` against the shared `redtape_pytest` while five other sessions used it. Postgres refused the drop, so no data was lost. Chapters use private database names.
- **Hook bypass attempt.** The S5a implementer tried to set `core.hooksPath` to skip commit hooks. The permission classifier blocked it. The repository config has no such setting. Chapters must not skip hooks.
- **R1 preconditions.** (1) The owner confirms production sets the object store settings in `apps/api/app/config.py`. Without them, these routes answer 503: resolution claim and complete, the embedding completion route, candidate recording (`POST /discovery/machine/candidates/mentions`) and the catalogue batch. (2) The owner decides on a downgrade guard: the S3 migration's downgrade drops `payload_pointer`, so pointer-only metadata claims lose their payload on rollback. (3) The version tag, D-12.
- **Owner decisions pending.** D-7 backed-up kinds. The S11 proposal: candidate and snapshot translations are re-fetchable; discovery artifacts and the two catalogue payload kinds are backed up. Sweep grace period: the owner chooses; `--grace-days` is required, with a one-day minimum. D-10 retention windows: unset.
- **Locale backfill with no store (S5a).** It stops cleanly with `object_store_unavailable`, as before. It does not raise.
- **Follow-ups, not blocking.** S2: `catalogue_upsert.py` is 175 lines, and the 503 mapping in `machine_ingest.py` duplicates the app-wide handler. S3: metadata claims are never emitted, so emit wiring is a later chapter; a replay re-puts an unchanged blob (accepted cost risk). S4a: `resolver.py` is 101 lines. S11: the reference walk has no index on the pointer columns; the read cache is per store instance; `POINTER_SOURCES` must cover every pointer column, and the S12 gate checks that before any `--apply`.
- **Features-layering inventory.** S3 adds one row for `discovery/services/claim_drafts.py` to `.plans/features-layering/inventory.md`, owned by F13. That file belongs to another plan.
- **Default search backfill with no store (S5a).** Without `--locale`, `scripts/backfill_search.py` raises `ObjectStoreUnavailableError` at start and writes nothing. The chief of staff left this to S9, which owns the backfill scripts. S9 decides whether it stops cleanly, as the locale path does.
- **S11 weak red (recorded).** The listing-path red failed at collection (ImportError), not per test. A bad-line mutation check confirmed the offset guard.
- **Nano backfill pacing.** Nano has a baseline of 250 IOPS and 5 MB/s, with bursts to 11,800 IOPS and 261 MB/s. Micro doubles the baseline. S12 must watch the Disk IO balance during the backfill.
