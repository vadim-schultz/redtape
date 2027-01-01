# Regional coverage - run ledger

Chapters N1, N2, N3, N4, N5, C2, D0 and L1 are integrated. R1 is released (PR #488, `70f0194f`). N6 is released (PR #489, `bf955479`). D1 waits on the static package (O-4).

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| N1 | integrated (merge 51e903e2; chapter head ed2c339e) | 51e903e2 | `./ci.sh` @ 51e903e2, exit 0 (API, web, ingest and actions suites passed; 2649 ingest tests). The gate covers N1, N5 and D0 together | not run (policy) | none (integrated locally) |
| N5 | integrated (merge d9d50327; chapter head 46d2428b) | 46d2428b | `./ci.sh` @ 46d2428b, exit 0 (API 2887 passed, 29 skipped, 8 xfailed; web 1109 passed; discovery-ingest 2833 passed). The merged tree equals the chapter head | not run (policy) | none (integrated locally) |
| D0 | integrated (merge 9bc65fb4; chapter head 0a88d0c7) | 9bc65fb4 | `./ci.sh` @ 9bc65fb4, exit 0 (API, web, ingest and actions suites passed; 2833 ingest tests). The gate covers N5 and D0 together | not run (policy) | none (integrated locally) |
| L1 | done | none | not run (no code) | not run (policy) | none |
| N2 | integrated (merge b61c6a32; chapter head ab144e5e) | b61c6a32 | `./ci.sh` @ b61c6a32 exit 0 (log `loop/gate-n2-merge.log`); chapter gate @ ab144e5e exit 0 | not run (policy) | none (integrated locally) |
| N3 | integrated (merge bd5f0f44; chapter head b6594c35) | bd5f0f44 | `./ci.sh` @ b6594c35 exit 0 (log `n3/gate-fix.log`); loop `./ci.sh` @ bd5f0f44 exit 0 (log `loop/gate-n3-merge.log`) | not run (policy) | none (integrated locally) |
| C2 | integrated (merge 7f415bfe; chapter head a201bd3f) | 7f415bfe | `./ci.sh` @ a201bd3f exit 0 (API 2808 passed, ingest 2679 passed); loop `./ci.sh` @ 7f415bfe exit 0 (log `loop/gate-c2-merge.log`) | not run (policy) | none (integrated locally) |
| N4 | integrated (merge c3cf2ce8; chapter head f38c8c68) | c3cf2ce8 | `./ci.sh` @ f38c8c68 exit 0 (API 2810 passed, ingest 2590 passed); loop `./ci.sh` @ c3cf2ce8 exit 0 (log `loop/gate-n4-merge.log`) | not run (policy) | none (integrated locally) |
| R1 | done (2026-12-30; released) | 70f0194f (merge of PR #488; loop head 95b708d8) | `./ci.sh` @ 95b708d8 exit 0 (API 2810 passed, web 1108 passed, ingest 2590 passed; log `loop/gate-r1-head.log`) | passed on the first run, all checks (`pr488-checks.log`) | #488, merged with `--merge` |
| D1 | integrated (merge 42e9f663; chapter head b47fd405; migration 20261229_item_registry on 20261230_contract_requirement) | 42e9f663 | `./ci.sh` @ b47fd405 exit 0 (API 2898 passed, 29 skipped, 3 xfailed; discovery-ingest 2587 passed; web 1108 passed). Merged head 42e9f663: `./ci.sh` exit 0 (API 2898; ingest 2587; web 1108; log d1/gate-loop-merge-d1.log) | not run (policy) | none (integrated locally) |
| D2 | integrated (merge 7b8129d4; chapter head 5379f738; no migration) | 7b8129d4 | `./ci.sh` @ 5379f738 exit 0 (API 2905 passed, 29 skipped, 3 xfailed; discovery-ingest 2709 passed; web 1108 passed). Merged head 7b8129d4: `./ci.sh` exit 0 (API; ingest 2709; web 1108; log d2/gate-loop-merge-d2.log) | not run (policy) | none (integrated locally) |
| D3a | integrated (merge 956b0fc2; chapter head 1df99d20; migration 20261231_item_summary_model on 20261229_item_registry) | 956b0fc2 | `./ci.sh` @ 1df99d20 exit 0 (API 2935 passed, 29 skipped, 3 xfailed; discovery-ingest 2727 passed; web 1108 passed; log `d3a/gate-d3a-head.log`). Merged head 956b0fc2: `./ci.sh` exit 0 (same counts; log `d3a/gate-loop-merge-d3a.log`) | not run (policy) | none (integrated locally) |
| D3b | integrated (merge 9cbdc62c; chapter head 680029f5; no migration) | 9cbdc62c | `./ci.sh` @ 680029f5 exit 0 (API 2935 passed, 29 skipped, 3 xfailed; discovery-ingest 2727; web 1144 passed in 193 files; log `d3b/gate-final.log`). Merged head 9cbdc62c: `./ci.sh` exit 0 (same counts; log `d3b/gate-loop-merge-d3b.log`) | not run (policy) | none (integrated locally) |
| D4a | integrated (merge 9b57940d; chapter head bbcf1551; no migration; `alembic heads` one head 20261231_item_summary_model) | 9b57940d | `./ci.sh` @ bbcf1551 exit 0 (API 2957 passed, 29 skipped, 3 xfailed; discovery-ingest 2727; web 1148 passed; log `d4a/final-gate-2.log`). Merged head 9b57940d: first run exit 2 on a transient DNS error in the actions-scripts stage (`d4a/gate-loop-merge-d4a.log`; API and web passed); rerun exit 0 (`d4a/gate-loop-merge-d4a-retry.log`) | not run (policy) | none (integrated locally) |
| D4b | integrated (merge 887ba696; chapter head eb358f08; migration 20261231_item_search on 20261231_item_summary_model) | 887ba696 | `./ci.sh` @ eb358f08 exit 0 (API 2975 passed, 29 skipped, 3 xfailed; discovery-ingest 2767; web 1148 passed; log `d4b/final-gate.log`). Merged head 887ba696: `./ci.sh` exit 0 (same counts; log `d4b/gate-loop-merge-d4b.log`) | not run (policy) | none (integrated locally) |
| D4c | integrated (merge ee1defe1; chapter head 4e31f258; no migration) | ee1defe1 | `./ci.sh` @ 4e31f258 exit 0 (API 3015 passed, 29 skipped, 2 xfailed; discovery-ingest 2769; web 1148 passed; log `d4c/final-gate.log`). Merged head ee1defe1: `./ci.sh` exit 0 (same counts; log `d4c/gate-loop-merge-d4c.log`) | not run (policy) | none (integrated locally) |
| R2 | pending | none | not run | not run | none |
| L2 | pending (live) | none | not run | not run (policy) | none |
| L3 | pending (live) | none | not run | not run (policy) | none |
| E1 | pending (provisional) | none | not run | not run (policy) | none |
| E3 | pending (provisional) | none | not run | not run (policy) | none (integrated locally) |
| E2 | pending (provisional) | none | not run | not run (policy) | none (integrated locally) |
| X1 | pending (provisional) | none | not run | not run (policy) | none (integrated locally) |
| R3 | pending | none | not run | not run | none |
| L4 | pending (provisional) | none | not run | not run (policy) | none |
| Final gate | pending | none | not run | not verified | none |

## L1 record

Owner, 2026-12-29:

- Supabase is upgraded. The spend cap is on and stays on (N-31).
- Cloudflare is already on Workers Paid.
- Billing alerts are set. The amounts are not stated.
- Azure Translator is retired (N-29), so step 7 of L1 no longer applies.

Baseline, read-only, 2026-12-29 11:09Z (`~/redtape-probes/regional-coverage/L1/baseline.txt`):

- Database 450,022,547 bytes. The soft limit of the code is 475,000,000 bytes.
- `catalogue_service`: govdata 920, pvog 1295. Candidates: 5,017.
- `discovery_task` completed / failed: fetch_url 2150 / 1101, enrich_metadata 2211 / 0, harvest_payload 1303 / 0,
  capture_screenshot 1152 / 129, render_page 1446 / 566, llm_extract 1984 / 754.
- `translation_task`: 52 candidate tasks pending and ready, all re-translations (priority 10000 to 11000). No upgrade
  task is pending. Snapshot tasks: 3108 completed, 36 failed.
- `https://redtape-api.onrender.com/health`: `{"status":"ok"}`, HTTP 200. Repository variables: `TRANSLATION_ENGINE`
  is `llm`; every schedule variable is `enabled`.

## Notes

- 2026-12-29: preflight passed. Batch 1 is N1 and D0, in worktrees under `/mnt/projects/redtape-wt/`.
- 2026-12-29: added chapter N4 (N-29, N-30). `TRANSLATION_ENGINE` is `llm`, but the `llm` claim takes only the tail
  lane. The scheduled run 52421834915 found ready card tasks, claimed none and reported 52 remaining.
- R1 also waits for S12 of `static-content-offload` (O-4), which failed on 2026-12-28.
- 2026-12-29: added chapter N5, the translation claim fix (owner request). N4 keeps the Azure removal.

- 2026-12-29 (N5 integrated): outside `touches`, one docstring in `apps/api/app/schema/translation/machine.py` (the
  claim request). The chief of staff accepts it: it describes the new claim. Stale text that other chapters own:
  `docs/operations/translation-engines.md` (N4), `docs/operations/pipeline-activation.md` line 65 (N1 owns
  `docs/operations/`), the lane docstrings in `apps/discovery-ingest/discovery_ingest/translation_models.py` and
  `client/translation_api.py` (N1 or N4), and the `card_tail` stage in `cli/pipeline/ports.py` (N1).
- 2026-12-29: `apps/web/package-lock.json` was changed by the baseline gate's `npm install` in the loop worktree. The
  chief of staff reverted it before any commit (CLAUDE.md, point 4).
- 2026-12-29: the three implementers stopped on the account usage limit (resets 14:50 Berlin). They were resumed by
  message at 14:55. N5 finished. N1 and D0 were still running at the time of writing.
- 2026-12-29: S12a, the excerpt key widening, was done in `feat/static-content-offload-s12a`. Its gate was queued behind
  D0's gate when this note was written. The static loop's own ledger records it.

- 2026-12-29 (N1 integrated): the chapter's changes stay inside its touches. Behaviour changes to watch: ingest drains
  have no spend bound on paid plans (billing alerts are the only stop, N-31); snapshot translation on Azure has no
  pacing; `CATALOGUE_REFRESH_MAX_ROWS` above 500 gets HTTP 422 (`STALE_FETCH_CEILING`); a 507 is an ordinary refusal
  for the translate drain. N2 must not remove the `/budgets` routes before the N1 ingest code is on `main`.
- 2026-12-29 (S12a deployed): pull request #487 merged into `main` as `a334fde`. Production reads
  `20261229_excerpt_key_width` and the column is 512 characters. `/health` returns 200.
- 2026-12-29 (S12 restarted): the excerpt and documents steps run from the `s12-backfill` runner, with its log in
  `~/redtape-probes/s12-run/run2.log`. The failed run's log is kept as `run-failed-2026-12-28.log`.
- 2026-12-29 (S12 excerpts done): `processed=5014`, `stopped=finished`, exit 0. Search step: `processed=0`, exit 0.
  The documents step started at 18:19:38Z.
- 2026-12-29 (N2 implemented, not integrated): `feat/regional-coverage-n2` at `6ab96a4d`, cut from `04016a4c`.
  The local gate `./ci.sh` passed on `6ab96a4d` (exit 0, 2649 discovery-ingest tests). Its files stay inside
  `touches`. Three items wait for the owner: (1) the `## Refactor report` in `N2-api-limits.md` is uncommitted, because
  the auto-mode classifier blocked the commit; (2) its accepted-risk rows say the owner accepts 500s during a deploy
  overlap, and no owner has accepted that; (3) the migration `20261229_drop_budget_ledger` drops
  `discovery_budget_ledger` on every boot (`apps/api/scripts/start.sh`), so the drop needs an expand-and-contract plan.
  N2 is not merged. N3, C2, N4 and R1 wait on it.
- 2026-12-29 (N2 audit): the remote Postgres connections came from the S12 documents backfill, not from N2. The N2
  implementer pushed nothing, opened no pull request, read no `probe.env` and connected to no production host.
- 2026-12-30 (owner decisions on N2, N-32 to N-34): N2 and N3 ship together in R1. The budget ledger table is dropped
  in its own release after R1 (chapter N6), so R1 keeps the table. The removed budget routes are accepted, because
  nothing calls them. The N2 chapter on this branch still describes the old drop until N2 integrates; the N2 branch
  carries the new text. N3 and C2 wait for N2.
- 2026-12-29 to 2026-12-30 (S12 gate passed): excerpts, documents, dry runs and verify all exited 0. Verify reports no
  missing blob, hash mismatch or unpointed row on any column. A read-only sample of 25 rows per column matched the
  inline text. R1 still waits on N2, N3, N4, C2 and the rest of its dependencies; the S12 condition is met. Details are
  in `.plans/static-content-offload/run-ledger.md` on `main` (commit `a10bf401`).
- 2026-12-30 (N2 integrated): the chapter branch at `ab144e5e` was merged into the loop with `--no-ff` as `b61c6a32`.
  Local gate: `./ci.sh @ b61c6a32` exit 0 (log `loop/gate-n2-merge.log`).
- 2026-12-30 (main merged): `origin/main` at `a334fde2` (the S12a widening) was merged as `0facb17a`, so the release
  pull request will not revert the migration that production runs. Local gate: `./ci.sh @ 0facb17a` exit 0 (API 2798
  passed, 29 skipped, 8 xfailed; ingest 2649 passed; log `loop/gate-main-merge.log`).
- 2026-12-30: N3 (`feat/regional-coverage-n3`) and C2 (`feat/regional-coverage-c2`) started from `0facb17a`, in
  `/mnt/projects/redtape-wt/regional-coverage-n3` and `-c2`. N4 waits for both.
- 2026-12-30 (N3 integrated): `feat/regional-coverage-n3` at `b6594c35` was merged as `bd5f0f44`. Chapter gate
  `./ci.sh @ b6594c35` exit 0 (log `n3/gate-fix.log`). Loop gate `./ci.sh @ bd5f0f44` exit 0 (`loop/gate-n3-merge.log`).
  Integration fix, outside the N3 touches: the extraction link check exempts the deleted `nearsStorageCap.ts`
  (`apps/api/tests/test_extraction_docs_structure.py`, `_REMOVED_SOURCES`). The chief of staff chose this under the
  standing instruction to use defaults. Deviation: the first N3 red commit `455ae7e3` does not type-check (TypeScript),
  against the TDD rule. It was not rewritten.
- 2026-12-30 (C2 integrated): `feat/regional-coverage-c2` at `a201bd3f` was merged as `7f415bfe`. Chapter gate
  `./ci.sh @ a201bd3f` exit 0 (API 2808 passed; ingest 2679 passed; log `c2/gate.log`). Loop gate `./ci.sh @ 7f415bfe`
  exit 0 (`loop/gate-c2-merge.log`). Behaviour change: one PVOG client serves every state of a run, so the 1 s spacing
  also applies between states.
- 2026-12-30 (C2 open risks, implementer's findings, not owner decisions): (1) a failed chunk leaves earlier chunks
  posted; a keyed upsert makes a rerun idempotent (trigger: a rerun leaves rows missing). (2) Federal and state rows for
  one service are separate by design, invariant I5 (trigger: a catalogue view shows one service twice). (3) The PVOG
  external id format is read by the API fanout and written by discovery-ingest, with no shared contract (trigger: any
  change to `StateTarget.external_id`). (4) No command removes state rows by prefix (trigger: a rollback after production
  state rows exist). (5) No reconcile of state-row counts (observed).
- 2026-12-30 (N4 started): `feat/regional-coverage-n4` at `7f415bfe`, in `/mnt/projects/redtape-wt/regional-coverage-n4`.
- 2026-12-30 (R1 released): PR #488 merged into `main` as `70f0194f`, with `--merge`. Before the merge, the operator
  defaults of the chapter were applied under the standing instruction to continue with defaults: the catalogue
  workflow is `disabled_manually` (N-12), and `DISCOVERY_LLM_SCHEDULE` and `PIPELINE_ORCHESTRATOR` are `paused` (O-2).
  Their old values were `enabled`. The other schedules are unchanged, and they now run with no spend cap (N-31: the
  Supabase spend cap stays on). After the merge, `/health` returns 200, and the removed route `/machine/budgets` returns
  404, so the new code is serving. The owner still confirms the deploy on the Render dashboard; this was not done here.
  R1 adds no migration. The Alembic head is `20261229_excerpt_key_width`, as before.
- Carried to later: the C2 data-design risks (open items, not owner decisions); N6 drops the budget ledger table in its
  own release (N-33). The owner's go-ahead for that drop is recorded.
- 2026-12-30 (N6, before the drop): read-only probe `n6/ro_defs.sh` (named probe, session read-only). Production
  Alembic head `20261229_excerpt_key_width`. Table `discovery_budget_ledger` exists, with 78 rows. The drop removes these
  rows, as the owner approved.
- 2026-12-30 (N6 released): PR #489 merged into `main` as `bf955479`, with `--merge`. Local gate `./ci.sh @ bf914f77`
  exit 0 (log `loop/gate-n6-merge.log`). Remote checks passed on the first run. After the deploy, the production Alembic
  head is `20261229_drop_budget_ledger`, and `discovery_budget_ledger` no longer exists (read-only probe). `/health`
  returns 200. The 78 rows were dropped, as the owner approved. Rollback before R1 builds needs
  `alembic downgrade 20261229_excerpt_key_width` first (see the PR body).
- Observed, not changed (implementer's finding): two concurrent API starts can fail the second `op.drop_table`, because
  there is no advisory lock and no `if_exists`. This applies to every migration.
- **D1 integrated (2026-12-31).** Chapter branch feat/regional-coverage-d1 (head b47fd405) merged with --no-ff as 42e9f663. The merged-head gate exited 0. Owner items raised by D1, all recorded as open and none blocking: (1) before the regional R2 deploy, confirm that no harvest_payload task is open in production (count on /admin/discovery/flow); no drain claims the kind. (2) Confirm the TASK_SYSTEM wording for task items, which was not measured. (3) Accept the rollback of 20261229_item_registry, which deletes registry-origin documents. (4) Choose the retry policy for unreadable naming answers; temperature 0 repeats the same answer. (5) Decide whether to remove the raw-payload stash keys in pvog/mapping.py, since no harvest reads them. (6) The naming run is started by hand; no workflow runs it yet. Accepted risks are in the chapter's data-design table (DD26, DD12/13, DD3, DD24, DD32, DD3 cost, DD19/20).
- **D2 integrated (2026-12-31).** Chapter branch feat/regional-coverage-d2 (head 5379f738) merged with --no-ff as 7b8129d4. The merged-head gate exited 0. Owner-only steps still open, none run: (1) the labelled key (at least 400 entries, at least 100 rows checked by the owner); (2) the live items eval against Cloudflare; (3) setting APPROVED_LINKER_VERSION (L3); (4) the second list on real data. Open data-design items for the chief of staff: an invalid reply keeps stored links (_link_counts counts them; the chapter requires it, so it is recorded, and it must be decided before D3a reads entry_link); two link runs can decide the same entry (a run lock is needed before a second run; the runbook says so); linear retry pauses (3 s, 6 s) with no jitter; the DD31 metric and the DD32 rollback command are out of scope. Pacer: 3.0 s between chat starts, shared by the threads. The Cloudflare limits page does not say which models are paid; the paid figure (20 a minute per model) is the conservative basis, and whether glm-5.3 and deepseek-v4.1 fall under the paid rule is not verified.
- **D3a integrated (2026-12-31).** Chapter branch feat/regional-coverage-d3a (head 1df99d20) merged with --no-ff as 956b0fc2. Its branch already held loop head ea61f9fb, so the merge is a fast path for the tree. The merged-head gate exited 0. Data-design rows 2 to 5 are accepted risks or observations, with triggers, in the chapter's refactor report. Row 2 is the one the owner should read first: the blob put runs inside the request while the registry item row is locked (FOR UPDATE). Owner items: none blocking.
- **Migration heads (risk, open, must be fixed before the regional R2 release).** `20261229_item_registry` (regional, merged in D1) and `20261230_contract_translation` (static S16, PR #491, not yet on main) both have `20261230_contract_requirement` as their parent. When #491 merges and main is merged into this loop, Alembic will see two heads, and `apps/api/scripts/start.sh` runs `upgrade head` on every boot. Resolve with an explicit merge revision (or a re-parent, if the owner prefers) in the merge of main, and gate it. Trigger: the first merge of main into this loop after #491 lands.
- **D3b integrated (2026-12-31).** Chapter branch feat/regional-coverage-d3b (head 680029f5) merged with --no-ff as 9cbdc62c. The loop head did not move. The merged-head gate exited 0. Chief-of-staff decisions on the implementer's items, all defaults: (a) **OPEN before release:** a native-speaker read of the nine keys in pl, ro, ru, tr and uk. The ro and tr federal labels were changed (Național, Ulusal) to pass the interface validator. (b) **OPEN before release:** a browser check of an item page with a long entry and 17 levels (no browser was available to the implementer). (c) The gate is the full `./ci.sh`; it takes no stage argument, so the preflight is the full gate. (d) Accepted: `levelName("DE")` returns `DE`; the components show the translated `documents.level_federal` label for DE. (e) Observed, not changed (D3a code): `ITEM_DESCRIBE_TIMEOUT_SECONDS` takes its default from `DEFAULT_ITEM_NAME_TIMEOUT_SECONDS`. Both are 240.0. A separate constant is a follow-up. (f) Accepted: the two extra files (`hooks/useItemUsedForLines.ts`, `ItemUsedForSection.tsx`) and the `UsedForPage` type, which the architecture test requires. (g) Accepted: the worked page in the journey README is marked as expected, not measured.
- **D4a integrated (2026-12-31).** Chapter branch feat/regional-coverage-d4a (head bbcf1551) merged with --no-ff as 9b57940d. The chapter's refresh design had no numbers; the implementer assumed 50 items per request, 50 per used-for window and a 4,000-character cap. Chief-of-staff decisions, all defaults: (1) Accepted risk: the completion handler puts the R2 blob inside the request under the document row lock (DD2, DD27). The same pattern is accepted in D3a row 2. Triggers: a pointer without a blob (must be zero), orphan count above the sweep budget, or R2 p95 above budget. A single owner decision on write-under-lock is recommended before L3. (2) Accepted risk: `_facts` reads the source hash before the lock (DD13); staleness is bounded by the re-queued task. (3) Accepted risk: the refresh enqueues every distinct used-for text of up to 50 items in one request (DD20, DD3); trigger: measured max used-for per item, or refresh p95 above budget. (4) Accepted risk: two queries per used-for window (DD25); trigger: refresh p95. (5) Accepted risk: registry links carry no contract version in provenance (DD10); links are rebuilt by refresh. (6) Observed, out of scope: partial indexes on failed rows (DD24, `app/models` and migrations are outside scope). (7) **OPEN before L3:** the staleness budget for translated item text (DD21); the owner sets the number. (8) Observed, out of scope: `evidence_translation` rows accumulate when German text changes (DD30); no prune job in scope. (9) Observed, out of scope: `resolution/services/representative.py:31` replaces `title_i18n` wholesale with no origin guard (DD12, DD7). A registry item that gains a member could lose translated names. Trigger: a `DocumentMember` row whose document has origin `registry`. (10) Accepted: a failed task skips the same hash for every subject, including resolved summaries (chapter line 121). Trigger: a resolved summary stuck in failed. Other decisions: the narrow guard exemption `SCHEMA_RECEIVER_FIELDS` for `(line, evidence)` in the S14 contract guard is accepted (happy and negative tests). Two existing assertions changed (translation `None` added to two exact evidence dicts; `summary_units` renamed `document_units` in a test call) are accepted. Open question, not decided: linked-line item names are not translated on the page; their own registry unit covers them. `items/dependencies.py` is 202 lines (follow-up, pre-existing growth). Pre-existing mypy errors in untouched files (`tests/migration_chain.py:48`, `tests/test_discovery_staging_migration_retry.py:87`) sit outside the gate's mypy scope. The chapter's `lanes.py` reference is stale: the file does not exist on the loop head. Environment: no corporate registry; installs from the public defaults; one transient DNS failure in the first merged-head run, then a clean rerun.
- **Owner decision (2026-12-31): review after the text is live.** The native-speaker read of the nine keys in pl, ro, ru, tr and uk, and the browser check of an item page with 17 levels, are not release blockers. The owner will do both once the text is out. This supersedes item (a) and item (b) in the D3b decisions above, which had marked them as blockers before release.
- **Migration heads (now live on main).** S16 is on main as `20261230_contract_translation` (merge `db2b6d05`, 2026-12-31). The regional loop head is `20261231_item_summary_model`, and its ancestry does not include the S16 revision. Merging main into this loop will therefore give two heads. The merge needs one explicit merge revision, gated, before the regional R2 release. The S17 release adds a third head once its PR lands, so the merge revision must cover that too.
- **D4b integrated (2026-12-31).** Chapter branch feat/regional-coverage-d4b (head eb358f08) merged with --no-ff as 887ba696. The loop head had not moved since 62e76e5c. The merged-head gate exited 0. The migration `20261231_item_search` adds the two search tables and has `20261231_item_summary_model` as its parent. The schedule of `discovery-items.yml` stays off until the variable `DISCOVERY_ITEMS_SCHEDULE` is set (L3). Chief-of-staff decisions on the implementer's findings, all defaults: (F2) Accepted: two overlapping refresh runs can leave a derived search text one run behind (DD15, DD16). No source fact is lost, and the next full refresh walk heals it. Trigger: an overlapping run seen in the logs, or a search text older than one daily run. (F3) **Fix before L3, not before the regional R2 release:** a corrupt blob makes the due page answer 500, and `items embed` cannot pass that row. The proposed fix is to skip and count the row (a contract change). L3 is the first production run. (F1) Observed: the vector leg does not filter merged items, so a merged item can take a `top_n` slot. The public result is correct. Trigger: a merged item in hybrid top results. (F4) Observed: `items embed` has no time budget of its own; the index job's 120-minute timeout bounds it, and the run is resumable. Consider a `--time-budget-seconds` flag before L3. (F5) Accepted: refresh writes search blobs inside the request, bounded at 50 items. Guard test `172fcfe9` passed on its first run; it is kept as a guard and is not counted as a red test. Design choices, accepted: the search text is German plus one row per other translated locale; `document_embedding` uses HALFVEC(1024) with HNSW; the planner runs keyword-only when hybrid is off or the query has no vector. Follow-ups, not in scope: a third copy of the locale title predicate in `discovery/repositories/candidate_filter.py`; `documents/repository.py` is 836 lines (pre-existing); `items/dependencies.py` is 231 lines.
- **Migration heads (updated).** The regional head is now `20261231_item_search`. Main has `20261230_contract_translation`. A merge of main into this loop gives two heads, and the merge revision must have both as parents. The S17 revision, when it lands, adds a third head to cover.
- **Main's Alembic head moved (2026-12-31).** Main is now at `20261231_contract_claim_payload` (static S17, PR #492, merge `749a329f`). The regional loop head is `20261231_item_search`. The regional merge of main needs one merge revision with both as parents, gated, before the regional R2 release.
- **Main merged into the regional loop (2027-01-01).** Main at `749a329f` (static S14 to S17, PR #491 and #492) was merged as `1e15b6ea`. Four conflicts were resolved: the discovery provider keeps the entry writer and the claim blob store; the documents readers keep the D3a `DocumentReaders` and gain the S16 translation reader; the static contract guard keeps both test sets. The first merged-head gate then failed in the migration round trip: `alembic downgrade -1` is ambiguous on a merge head. The merge revision was removed, and `20261229_item_registry` now revises `20261231_contract_claim_payload`. No regional migration is applied anywhere yet (production is at `20261231_contract_claim_payload`), so this keeps one linear history. Commit `e862ab2c`. Merged-head gate `./ci.sh @ e862ab2c` exit 0 (API 3011 passed, 29 skipped, 2 xfailed; discovery-ingest 2767; web 1148; log `regional-main/gate-main-merge-2.log`).
- **F3 chapter (2027-01-01).** The owner asked for a chapter for D4b's F3 (a corrupt blob stops `items embed`). Chapter D4c (`chapters/D4c-skip-corrupt-rows.md`, depends on D4b) skips and counts corrupt rows. It runs before R2, so the release carries the fix. This changes the earlier decision (fix before L3): the fix now ships with R2.
- **R2 preconditions (read-only, 2027-01-01).** Open `harvest_payload` tasks in production: 0. Open discovery tasks of any kind: none. No discovery run in progress or queued on GitHub. `redtape-s12-backfill` is inactive. The R2 merge still needs the owner's go-ahead (R2 step 7), after D4c is integrated and the loop gate passes.
- **Owner decision (2026-12-31, restated): the native-speaker review and the browser check are not release blockers.** The owner runs them once the text is live.
- **D4c integrated (2027-01-01).** Chapter branch feat/regional-coverage-d4c (head 4e31f258) merged with --no-ff as ee1defe1. Red tests: three due-route tests failed with the 500 (the bug); the embed count test failed on the missing field. Two guards passed at red: the missing-blob 503 and the embed 503 stop. The contract files are regenerated, and a second export run changes nothing. Chief-of-staff decisions, all defaults: (1) **Job-summary count not added.** The chapter's checkbox asks for the count in the job summary, but `discovery-items.yml` is on the do-not-edit list. The count is in the run log. **Open before L3:** a one-line summary change in the workflow, with the owner's go-ahead. (2) Accepted: a missing text blob still answers 503 and stops the run at its page on every run (D-43 keeps 503). Trigger: a 503 from the due route in the logs, or the same stop on two runs. (3) Accepted: a blob whose hash matches but whose JSON fails validation still answers 500. Trigger: a 500 from the due route. (4) Accepted: PUT does not check a vector against its blob. The only writer is our worker. Trigger: a vector stored for a text that was skipped. (5) Accepted: the store checks the hash but not the size (`store.py:52`). **Schedule before L3:** a one-line size check. The mixed-version window (old ingest code against the new API) is closed by shipping API and ingest together in R2, with the schedule off until L3. (6) Harness: `./ci.sh` has no unit stage, and a fresh worktree needs `apps/api/.venv` before the gate. The full gate ran as the preflight.
- **Cloudflare values for R2 step 4 (owner, 2027-01-01).** The owner approved reading `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN` from the probe environment, for the local end-to-end check only (`items name` and `items describe` on a small set of items). Nothing else from the probe environment is read for R2.
- **R2 local end-to-end check (2027-01-01, local stack only; not a release gate).** Database `redtape_e2e` was migrated to `20261231_item_search`, seeded, and given the OpenPLZ Bavaria import (exit 0). Store: moto S3 on 127.0.0.1:9000, bucket `redtape-e2e`. API on 127.0.0.1:8010 with `APPROVED_LINKER_VERSION=e2e-manual` and `DISCOVERY_MACHINE_OPT_IN=true` (dev only), restarted once with `DOCUMENTS_SOURCE=registry`. The first Bavaria crawl failed with 401, because the key file holds a labelled line and not the bare key; it was re-run with the bare token and exited 0 (`pvog run --land BY --max-pages 2`: 2 pages, 8 rows posted). `items name` exited 0: 8 keys seen, 7 without kind, 1 item sent, 0 refused, 0 failed batches. `items describe` exited 0: 1 due item, 0 stored, 1 rejected by the summary guard. The reply text was not captured, so the failing rule (length, language, number or capitalised word) is not known. One sample only; check it before L3. `items refresh` exited 0: 1 page, 1 category, 114 translation tasks, 1 search text. `items link` was not run (step 5). The registry held one item, "Geburt melden", of kind `task`; the decision route refused a link to a task (422). To exercise a linked decision, I added one registry item of kind `document`, "E2E-Testdokument Geburtsurkunde", through `PUT /items/` in the scratch database only. I then stored one decision by hand (`outcome=decided`, one link, linker `e2e-manual`) on entry `0590a7eb…`, which is "Geburtsurkunde oder Geburtsbescheinigung Ihres Kindes". Item page through the API with `DOCUMENTS_SOURCE=registry`: `GET /documents/{id}` returned 200. `used-for` returned one line: service "Elterngeld; Beantragung", levels `['09']`, German evidence text. **NOT VERIFIED:** the web app rendering of the item page (state labels and German text in the browser). The local API and moto are still running; both were started in this session.
- **Local gate before the R2 push (2027-01-01).** `local gate: ./ci.sh @ 45794780` exited 0: API 3015 passed, 29 skipped, 2 xfailed; web 1148 passed; discovery-ingest 2769 passed; web eslint, tsc and vite build passed. The gate left the worktree clean.
