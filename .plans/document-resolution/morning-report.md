# Document resolution: morning report

Date: 2026-12-08. Loop branch: `feat/document-resolution` (local only; not pushed; no pull request). Release branch: `main` (untouched).

## Summary

- 13 work items are integrated into the loop branch: D0, D1, D2, D3, D4, D5, D6, D8, D9, D10, D11, D12 and D15.
- Each chapter passed the full local gate (`./ci.sh`, exit 0) on the tree it merged into the loop. The run ledger records each gate, log and count.
- Four items need your decision before they can run: D7 (live adjudicator probe), D13 (production backfill), D14 (cutover) and R1 (release).
- The shipped code is off by default. The public list still reads `/api/v1/candidates`, because `VITE_DOCUMENTS_SOURCE` defaults to `candidates`, and `SEARCH_HYBRID_ENABLED` defaults to `false`.
- Recall at 10 on the gold pairs is 0.235. The threshold is 0.90. The plan's O-2 rule therefore calls for title-only vectors, which I have not started.

## What the data shows

Read these before the decisions below.

1. **About half the titles are sentence fragments.** A heuristic (lowercase first letter, length above 80, or a finite verb) flags 2,479 of 4,902 titles (50.6%). Examples: "auf Anforderung weitere Unterlagen", "die Adresse Ihres Wohneigentums". The heuristic is not checked by hand.
2. **Recall is far below the threshold.** Recall at 10 on 476 same-document ordered pairs is 0.235. Recall at 30 is 0.479. The O-2 threshold is 0.90.
3. **The category and edge evidence is thin.** 266 candidates (5.4%) have any category code. About 6.5% have an edge. The category term of the score is neutral for most of the pool.
4. **Production has one jurisdiction.** All 4,918 candidates share one jurisdiction. The lowest-common-ancestor rule (D-5) cannot be tested on real data yet.
5. **Neuron use is far above the config default.** The config default cap is 9,500 neurons per day. The ledger shows 114,798 used on 2026-12-02 and 125,684 on 2026-12-04. The live cap is not readable with the probe environment.
6. **Database headroom is fine.** The database is 264.7 MB against the 475 MB soft limit.

## Decisions needed

Ordered by what they block. For each one, my recommendation is in the last line.

**Q1. Fragments (blocks D13 and D14).** The plan's invariant I1 says every public candidate sits in exactly one live document. So every fragment would become a document on the public list.
- (a) Keep I1 as written. Clause text appears as document names.
- (b) Fragments stay candidates only. The document list shows only document-like titles. This changes I1 and needs a classifier chapter.
- (c) Fix extraction upstream. That is out of scope (invariant I5 freezes `llm_extract`).
- *Recommendation: (b). Decide the classifier threshold on the gold set.*

**Q2. Title-only vectors (O-2).** Recall is 0.235. The O-2 default is a follow-up chapter that adds a small exact-scan table of title-only embeddings for about 4,900 candidates. That is a one-time Workers AI run, so it needs the cap from Q3.
- *Recommendation: approve after Q3.*

**Q3. Live neuron cap.** Confirm the live daily cap for the Workers AI account. D7 and any embedding run need it.
- *Recommendation: confirm the value and record it in the ledger before D7.*

**Q4. Run D7, the live adjudicator probe.** D7 runs the candidate models on the gold set (O-7 names `gemma-4-26b-a4b-it` and `gpt-oss-20b`, plus one more from the catalogue). It spends neurons and writes `calibration_v1.json`.
- *Recommendation: approve with a fixed neuron budget for the probe, after Q3. The gold labels are not verified (Q5).*

**Q5. Verify the gold labels (O-1).** The 400-title gold set was labelled offline by the chief of staff, so every label is unverified. 113 titles carry a slug label, which gives 238 same-document pairs. The seed treats every pair of the 45 gold slugs as cannot-link (990 pairs). Near-duplicates such as `betriebserklaerung` and `betriebserklaerung-1241` are therefore cannot-links.
- *Recommendation: check about 100 hard pairs, and decide whether near-duplicate slugs may merge.*

**Q6. Public members route.** `GET /api/v1/documents/{id}/members` exposes each member's resolver confidence and assignment method.
- *Recommendation: keep it public only if the web needs it. Otherwise restrict it.*

**Q7. List caps.** The members, neighbours, ingress and egress lists have no cap (D9). The candidate detail caps neighbours at 50.
- *Recommendation: set the caps from the D13 counts.*

**Q8. OpenAPI snapshot exception (C-16).** D8 removed `DocumentListResponse` (19 lines) from the snapshot. The plan's rule is additive only. Nothing reads the removed schema, because `/api/v1/documents` now returns cards on purpose.
- *Recommendation: accept the exception.*

**Q9. Document list contract (C-15).** D8 chose these rules, which differ from the chapter wording:
- A document is hidden when it is tombstoned, or when it is `resolved` and has no members. Legacy `suggestion` documents stay listed.
- `filter[category]` matches a category link or a member score.
- `offset` and `limit` paging, as on the candidate list.
- `filter[complete]` matches a document when any member is complete.
- Sort by title uses the stored document title, which D4 keeps equal to the representative's title.
- *Recommendation: accept.*

**Q10. Representative rule (D-11).** D-11 ranks the representative by best rating first, then mentions, then id. The resolver reads no rating, so D4 ranks by mentions, then the smallest candidate id.
- *Recommendation: accept for now, or name a rating source for D4.*

**Q11. Placeholders and constants.** The thresholds are placeholders until D7 writes the calibration: accept 0.80, floor 0.50, hysteresis margin 0.10. The neighbour limit (10), the algorithm version (`document-resolution-v1`) and the calibration version (`uncalibrated`) are constants in `dependencies.py`.
- *Recommendation: keep the constants until D7 has run.*

**Q12. Group labels (D12).** With no model set, a group is created with an empty label. A label cannot be an example such as "Ausweisdokument", because the closed-set reply may only name a member title. The group confidence is not stored (it needs a migration). The group code is a digest of the member ids, so a membership change creates a new group.
- *Recommendation: decide whether a model-free label rule is wanted. Approve the migration for stored group confidence, or drop it. Accept the code trade-off until D13.*

**Q13. Suggestion documents in fused search (D10).** With `search_hybrid_enabled` on, a search does not return suggestion documents that have no members. The legacy title match did return them.
- *Recommendation: fix before the D14 flip, in a small follow-up chapter.*

**Q14. Verdict audit, abstain path, and leases (D6 and the API).**
- The architecture (line 52) says `resolution_decision` stores the model and prompt version. The verdict contract forbids extra fields, so nothing stores them yet.
- A stopped batch keeps its leases for 15 minutes. The API has no release route.
- The worker has no circuit breaker around the model.
- *Recommendation: approve one API change (an optional audit field and a release route) as an expand step before any production run of the worker.*

**Q15. D1 data-design items.** The architecture's column lists do not match two columns that D1 found missing (`resolution_computed_at` and `created_by_run_id`). The plan (D-6) also writes membership during a run, so a reader can see partial membership.
- *Recommendation: add the two columns in a follow-up migration. Accept the partial reads, or require run-scoped writes.*

**Q16. Layering debt (C-18).** Five service modules hold SQL, and three call the ORM directly. The inventory classifies them as repositories. The layer guard checks only presence, so the tests pass.
- *Recommendation: move them in a follow-up chapter.*

**Q17. Embedding hook (C-20).** The embedding-completion hook is wired. After R1 deploys it, every embedding completion enqueues a resolution task. Tasks accumulate until the worker runs, and the worker's schedule is off.
- *Recommendation: accept, or hold the hook until the worker is scheduled.*

**Q18. Release (R1).** Opening a pull request into `main` is part of the chief of staff's brief. Merging into `main` deploys the migration and the code. The loop branch has not been pushed.
- *Recommendation: push the loop branch and open the pull request only. Merge after your review.*

**Q19. D13 backfill.** D13 writes the resolution tables in production, enqueues about 4,900 tasks, and dispatches capped workflow runs. It needs your explicit go after D7, Q1 and Q7.

**Q20. D14 cutover.** Switching the public list to `resolved` is your decision. The plan says the chief asks before the switch. The switch is the `VITE_DOCUMENTS_SOURCE` build variable.

**Q21. Process.** Confirm that all sessions use the same gate lock. Another session ran a gate without the lock on 2026-12-07 (22:13 to 22:37). Confirm also that a loop gate may be skipped when the merged tree is byte-identical to the gated chapter tree. I did this for 11 of the 12 chapter merges, and ran a loop gate once, after D8, because that merge changed the tree.

## Decisions I took overnight

You can reverse each one. The chapter or ledger reference is in brackets.

- Inventory rows for every new feature module, with the header count [C-12].
- The owner pattern in the layout guard accepts `D` codes as well as `F` codes [C-14].
- Five extra negative tests for D2's guards [C-13].
- Placeholder thresholds in `config.py` [C-17].
- One provider change in the search router, so the embedding hook is live in the route [C-20].
- The D8 list rules in Q9 and the OpenAPI exception in Q8 [C-15, C-16].
- The D9 redirect is 307, a tombstone whose survivor is tombstoned answers 404, and the members list redirects the same way [D9 notes].
- D10 is behind `SEARCH_HYBRID_ENABLED`, and the suggestion gap is recorded as Q13.
- D11: the detail slice (group and variants) is deferred as D11b. Translation is hidden on resolved cards. The rating badge reads `card.rating`, which the API derives from the discounted confidence.
- D12: empty group labels, the `document_group` filter name, and no scheduled caller for the group pass.
- D6: the resolve CLI runs as `python -m discovery_ingest.cli.resolve`, the transport lives in `resolution/`, and abstain is the default when no model is set.
- D4: the seed is built from the unverified gold labels, with every distinct slug pair treated as cannot-link.

## Known gaps in the code

These are present in the branch and are off by default.

- The resolved detail page shows no group and no variants (D11b).
- Translation for resolved cards is missing, because the API does not return a candidate id (D14).
- A resolved keyword search cannot show the keyword hint, because the API sends no search mode (D14).
- The web `DocumentCard` type is written by hand, and no contract test guards it.
- The group label is never written by the worker (D12b). The group pass has no caller (D13 or D14).
- Stopped worker batches wait for lease expiry. There is no release route (Q14).
- The resolve CLI has no SIGTERM handler. It runs outside `cli/main.py`.

## Status of each work item

| Item | Status | Merge | Gate (merged tree) |
| --- | --- | --- | --- |
| D0 baseline, gold set, recall | done (read-only probes) | `21ddc543` | not applicable (no code) |
| D1 schema and models | integrated | `e06badc5` | `045fdbf3`, exit 0 |
| D2 pure domain | integrated | `558ef348` | `a938874b`, exit 0 |
| D3 repositories | integrated | `f463b39d` | `5d3340f8`, exit 0 |
| D8 document cards | integrated | `f8c855c2` | `c9d42596`, exit 0; loop gate on `822bdcbe`, exit 0 |
| D4 resolver service | integrated | `c05b9f42` | `f0fc537a`, exit 0 |
| D9 document detail | integrated | `2ec47aef` | `6785a90c`, exit 0 |
| D5 queue and machine API | integrated | `9ff97762` | `d474782f`, exit 0 |
| D10 document search | integrated | `56d58c5c` | `5799cafa`, exit 0 |
| D6 worker and workflow | integrated | `809dfede` | `9256d88f`, exit 0 |
| D11 web flagged path | integrated | `dcd44207` | `b951861e`, exit 0 |
| D12 document groups | integrated | `6c93346b` | `ff5dfee8`, exit 0 |
| D15 docs and runbook | integrated | `2bcb9eec` | `d603d95b`, exit 0 |
| D7 adjudicator probe | not started | — | needs Q3 and Q4 |
| D13 shadow backfill | not started | — | needs D7, Q1, Q7, Q19 |
| D14 cutover gate | not started | — | needs D13 and Q20 |
| R1 release | not started | — | needs D14 and Q18 |
| O-2 title-only vectors | not started | — | needs Q2 |

Last gate counts on the merged tree (D12 and D15 gates): API 2,521 passed, 29 skipped, 2 xfailed. Discovery-ingest 2,765 passed. Actions 60 passed. Web vitest 1,063 passed.

## Gate history

Gates that did not pass, and the reason:

- D6 gate 1 (`d6-gate.log`): exit 2 at the first API stage. The fresh worktree had no `apps/api/.venv`. My assignment left that setup out. This was not a code failure.
- D10 gate 1 (`d10-gate.log`): exit 1 on two existing tests. D10's refactor had changed a keyword API. Fixed in `1632b4c5`.
- D11 gate 3 (`d11-gate3.log`): exit 1, one web architecture test. A component imported a feature service. Fixed in `b951861e`.
- D11 gate 1: exit 2, no `apps/api/.venv`. Environment only.

Gates the chief stopped before they produced a result:

- Two D2 gate runs, one queued and one on a pre-merge tree.
- One D9 gate, queued on a tree that lacked D4.
- One D6 gate on a pre-merge tree.
- One D11 gate on a tree that the fixes later changed.

None of these stops produced a test result. Each was stopped so the lock would go to a tree that matters.

## Scope and safety

- Production was read only, in two D0 commands (`baseline_probe.py` and `recall_probe.py`). Each probe ran with `default_transaction_read_only=on`. Each sourced `probe.env` only inside its own command. No credential value was printed.
- No production write, no Workers AI call, no Azure call and no workflow dispatch happened. No repository variable was set.
- Nothing was pushed. No pull request was opened.
- The main checkout `/mnt/projects/redtape` was not changed. Other sessions' worktrees and branches were not changed.
- The gate's `npm install` rewrote `apps/web/package-lock.json` in each new worktree. Each time it was reverted with `git checkout --`, and none was committed. The `uv.lock` files were not changed.

## Where to look

- Run ledger: `.plans/document-resolution/run-ledger.md` on the loop branch. It holds every merge, gate and decision.
- Chapter worktrees: `/mnt/projects/redtape-wt/document-resolution-d1` through `-d15`. The loop worktree is `/mnt/projects/redtape-wt/document-resolution`.
- Probe outputs: `.plans/document-resolution/probes/out/` (`baseline-2026-12-07.json`, `recall-2026-12-07.json`) and the gold set `probes/gold_sample_v1.tsv`.
- Gate logs: `/tmp/claude-1000/s/837016087924/scratchpad/`. This path is session-specific and can be cleared. The ledger keeps the counts.
- Runbook: `docs/operations/document-resolution.md` on the loop branch.
