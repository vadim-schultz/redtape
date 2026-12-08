# Document resolution - run ledger

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| D0 | done (chief of staff), see D0 results | `docs(plans): record document resolution baseline` on the loop branch | not applicable (no code); baseline gate `./ci.sh` @ `0c1495c1` passed | not run (policy) | none (integrated locally) |
| D1 | integrated (merge `e06badc5` of chapter head `045fdbf3`) | `045fdbf3` (chapter head) | `./ci.sh @ 045fdbf3`, exit 0 | not run (policy) | none (integrated locally) |
| D2 | integrated (merge `558ef348` of chapter head `a938874b`) | `a938874b` (chapter head) | `./ci.sh @ a938874b`, exit 0, all five stages | not run (policy) | none (integrated locally) |
| D3 | integrated (merge `f463b39d` of chapter head `5d3340f8`) | `5d3340f8` (chapter head) | `./ci.sh @ 5d3340f8`, exit 0 | not run (policy) | none (integrated locally) |
| D8 | integrated (merge `f8c855c2` of chapter head `cf78f155`) | `cf78f155` (chapter head); gated at `c9d42596` | `./ci.sh @ c9d42596`, exit 0; loop gate on `f8c855c2` queued after D4's gate | not run (policy) | none (integrated locally) |
| D4 | integrated (merge `c05b9f42` of chapter head `f0fc537a`) | `f0fc537a` (chapter head) | `./ci.sh @ f0fc537a`, exit 0, all five stages | not run (policy) | none (integrated locally) |
| D9 | integrated (merge `2ec47aef` of chapter head `6785a90c`) | `6785a90c` (chapter head) | `./ci.sh @ 6785a90c`, exit 0 | not run (policy) | none (integrated locally) |
| D5 | integrated (merge `9ff97762` of chapter head `d474782f`) | `d474782f` (chapter head) | `./ci.sh @ d474782f`, exit 0 | not run (policy) | none (integrated locally) |
| D10 | pending | none | not run | not run (policy) | none (integrated locally) |
| D6 | pending | none | not run | not run (policy) | none (integrated locally) |
| D11 | pending | none | not run | not run (policy) | none (integrated locally) |
| D7 | pending | none | not run | not run (policy) | none (integrated locally) |
| D12 | pending | none | not run | not run (policy) | none (integrated locally) |
| D13 | pending | none | not run | not run (policy) | none (integrated locally) |
| D15 | pending | none | not run | not run (policy) | none (integrated locally) |
| D14 | pending | none | not run | not run (policy) | none (integrated locally) |
| R1 | pending | none | not run | not run | none |
| Final gate | pending | none | not run | not verified | none |

**Run settings**

- Release branch: `main`. Host: GitHub.
- Loop branch: `feat/document-resolution`, in the worktree `/mnt/projects/redtape-wt/document-resolution`. Created from `origin/main` at `0c1495c1` on 2026-12-07. Its upstream is unset, so a plain `git push` cannot target `main`. The main checkout at `/mnt/projects/redtape` is not used for this loop.
- Local gate: `./ci.sh` (it takes no stage argument). It starts Docker Compose for the database.
- Gate lock: every gate runs as `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. This resolves to `/mnt/projects/redtape/.git/ci-gate.lock`. The same lock path serializes gates of every worktree in this repository.
- Gate duration: about 22 minutes for the baseline gate (API pytest 18 minutes, discovery-ingest pytest 63 s, and the npm build and the other stages take the rest). Gates serialize, so each chapter costs one chapter gate, plus the loop gate under the rule below when the loop has moved.
- Loop gate after a merge: the chief runs the loop gate again when the loop branch moved. When the merged tree is byte-identical to the chapter tree that already passed the gate, the chief records the loop gate as `identical tree to gated chapter @ <sha>` and does not re-run it. The chief checks identity with `git diff --quiet <chapter-sha> HEAD` before it records this.
- Probe environment: `~/.config/redtape/probe.env`. Source it only inside the one command that reads production. Never print its values.
- Neuron cap: read the live cap before each live run. Do not reuse a value from an earlier run. The config default is 9,500 neurons per day (see D0).
- Package registries: none of `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` or `NPM_CONFIG_REGISTRY` was set on 2026-12-07. The npm registry is `https://registry.npmjs.org/`. No public fallback was needed.
- Compute: the workstation is shared with development. At most two implementers run at once.
- OpenAPI baseline: the SHA-256 of `apps/web/src/test/contract/openapi.schemas.json` at `main` (`0c1495c1`) is `a8c62354ccdaa5a01fbdaa4cb483d9f13a865c3c81fa76e7cf8c014d08876d00`. The check is I6.
- Other sessions: another session ran `./ci.sh` without the lock at 22:13 to 22:37 on 2026-12-07 (its docs-branch gate). That gate was still in its API pytest stage at 22:36, so overlapping gates are possible. The lock protects only gates that use it.

## Decisions made during the run

- C-12 (2026-12-07, chief). Any chapter that adds a module under `apps/api/app/features/` also adds one row per new module to `.plans/features-layering/inventory.md`. The row names the layer, the target, the owner (the chapter ID) and the line count. The guard `tests/test_feature_layout.py::test_inventory_lists_every_feature_module` fails on any module without a row. The guard checks presence only. D2 is the first chapter this applies to. Its owner value is `D2`. Every later chapter that adds a feature module (D3, D4, D5, D8, D9, D10, D12) must list the inventory file in its touches and add its own rows. Rows stay sorted by module path, so adjacent chapters edit nearby lines and the chief resolves any merge conflict by keeping both sets of rows.
- C-14 (2026-12-07, chief). The inventory owner column in `tests/layout_ast.py` accepted only features-layering codes (`F\d{2}`). New rows owned by this loop's chapters need `D` codes, so the owner pattern widens to `[FD]\d{1,2}`. Two tests in `tests/test_feature_layout.py` pin the change: a document-resolution owner is mapped, and an unknown owner code is not. D2 is the first chapter to change these two files. The owner value for resolution modules is the chapter ID (for example `D2`), not an F-code.
- C-13 (2026-12-07, chief). D2 gets five negative tests beyond its chapter table, for invariant I7 and the guards the implementer found untested: clamp, empty member sequence, zero total weight, empty calibration table and misspelt seed key. Each has a happy partner that already exists in the chapter.

## Run log

- 2026-12-07 22:33. Loop bootstrap. `origin/main` fetched. The loop branch was created in its worktree. The API virtualenv was created with `uv venv`.
- 2026-12-07 22:41 to 23:02. Baseline local gate `./ci.sh` @ `0c1495c1`, under the gate lock. Result: exit 0. API pytest passed 2,345 tests, with 29 skipped and 2 xfailed (1,098.8 s). Discovery-ingest pytest passed 2,740 tests (62.8 s). The web and discovery-ingest lint and build stages passed.
- 2026-12-07 23:03. The gate's `npm install` in the fresh worktree rewrote `apps/web/package-lock.json` by dropping the `libc` fields (an npm version difference). Every resolved URL stays on `https://registry.npmjs.org`. The change was reverted with `git checkout --` and is not committed. Every chapter gate in a fresh worktree can repeat this, so implementers revert the file before they commit (I10).
- 2026-12-07 22:50. D0 probes ran against production in read-only sessions (`default_transaction_read_only=on`). Each probe source was `probe.env`, sourced only inside its own command.
- 2026-12-07, evening. Batch 1 started. D1 and D2 ran in parallel in their own worktrees. The D2 gate first failed on `tests/test_feature_layout.py::test_inventory_lists_every_feature_module`, because the resolution modules had no inventory rows. The owner pattern also rejected the chapter-ID owners that the rows needed. Decisions C-12 and C-14 resolved both.
- 2026-12-07, evening. The chief stopped two queued or stale D2 gate runs before they produced a result (a queued run that would have failed on the owner test, then a run that had started on a pre-merge tree). Neither run produced a test result. Both stops were recorded here, and the D2 chapter gate was re-run on the merged tree.
- 2026-12-07, late evening. D1 integrated. Gate `./ci.sh @ 045fdbf3`, exit 0, log `d1-ci-gate.log`: migration check passed, web 1049 tests passed, actions 60 passed, discovery-ingest 2740 passed, API 2356 passed (the D1 report quotes this count with 29 skipped and 2 xfailed). Merge `e06badc5`, tree identical to the gated commit, so the loop gate was not re-run.
- 2026-12-08 00:20. D2 integrated. Gate `./ci.sh @ a938874b`, exit 0, log `d2-gate4.log`: API 2390 passed, 29 skipped, 2 xfailed (1040 s); web eslint 0 errors and 3 warnings, vitest 1049 passed; actions 60 passed; discovery-ingest 2740 passed. Merge `558ef348`, tree identical to the gated commit, so the loop gate was not re-run.
- 2026-12-08, 00:59. D3 integrated. Gate `./ci.sh @ 5d3340f8`, exit 0, log `d3-gate.log`: API 2403 passed, 29 skipped, 2 xfailed; discovery-ingest 2740 passed; actions 60 passed; vitest 1049 passed. Merge `f463b39d`, tree identical to the gated commit, so the loop gate was not re-run. The inventory header is 377.
- D3 notes for later chapters (not changed in D3). (1) D4 must bind `apply_vector_scan` through a Litestar provider, because the `VectorScanSetup` port has no production binding yet. (2) The edge neighbourhood joins only the far end, so a new candidate that is not yet assigned gets no edge evidence; D4 must handle that. (3) D4 must move a merged-away document's members and aliases to the survivor. (4) Observed: the HNSW ordered scan filters model and locale after the scan, so a filtered query can return fewer neighbours than its limit. Check against the D0 or D13 numbers.
- C-15 (2026-12-08, chief, D8 decisions). Three decisions let D8 finish without editing legacy tests. (a) A document is hidden from the list when it is tombstoned, or when its origin is `resolved` and it has no members. Legacy `suggestion` documents stay listed. (b) A `filter[category]` value matches a document-category link or a member score (union), so legacy filters are unchanged. (c) Paging and the `q` and `sort_by` contract follow the candidates contract (`offset`, `limit`, the candidates' sort keys), with `Document.id` as the last sort key. The three legacy test files named by D8 are not edited. The D8 partner tests were added during implementation, not at conversion, and this is recorded here.
- 2026-12-08, 01:15 to 01:40. D8 gate `./ci.sh @ c9d42596`, exit 0, log `d8-gate.log`: API 2442 passed, 29 skipped, 2 xfailed; discovery-ingest 2740 passed; actions 60 passed; vitest 1049 passed. Two docstring-only commits followed (cf78f155). The narrow checks on cf78f155 passed (ruff, layout, architecture and document tests: 84 passed). The merge `f8c855c2` is not byte-identical to the gated tree, so the loop gate is queued on the merged head, behind the D4 gate that was already running.
- C-16 (2026-12-08, chief). The OpenAPI snapshot is not additive for D8. It drops `DocumentListResponse` (19 lines) and adds `DocumentCard`, `DocumentCardListResponse` and `DocumentGroupRead`. The removal is accepted: `GET /api/v1/documents` returns cards on purpose, the table is empty, the web reads `/api/v1/candidates`, and nothing references the dropped schema. The plan's additive-only rule (I6) is therefore broken for this one dormant route. This needs the owner's confirmation (morning report).
- D8 decisions the chief confirmed (2026-12-08). `filter[complete]` matches a document when any member is complete. The title sort uses the document's stored title, and D4 keeps that title equal to the representative candidate's title. The header is 383 (it follows `feature_modules`).
- 2026-12-08, 02:20 to 02:35. Loop gate on the D8 merge head `822bdcbe`, queued and then run under the lock: exit 0. API 2442 passed, 29 skipped, 2 xfailed; discovery-ingest 2740 passed; actions 60 passed; vitest 1049 passed. The loop tree was clean afterwards.
- 2026-12-08, 02:56. D4 integrated. Gate `./ci.sh @ f0fc537a`, exit 0, log `d4-gate-merged.log`: API 2481 passed, 29 skipped, 2 xfailed; discovery-ingest 2740 passed; actions 60 passed; vitest 1049 passed. Merge `c05b9f42` (the D4 branch first merged the loop head `822bdcbe` as `88b9c00d`, and the header was set to 401). The merged tree is identical to the gated tree, so the loop gate was not re-run.
- C-17 (2026-12-08, chief). D2 and D4 may edit `apps/api/app/config.py`, which holds the resolution settings and the placeholder thresholds. D4 adds `resolution_accept` (0.80), `resolution_floor` (0.50) and `resolution_hysteresis_margin` (0.10), each bounded to [0, 1], with a rule that the floor is below accept. These are placeholders until D7 sets them from calibration. D4 also adds `tests/test_config_resolution.py`. The three values are the only settings. The neighbour limit (10), the algorithm version (`document-resolution-v1`) and the calibration version (`uncalibrated`) stay as constants in `dependencies.py`, to be moved to settings only if the owner asks.
- C-18 (2026-12-08, chief). Known layering deviation. Five service modules (`decisions.py`, `documents.py`, `edge_overlap.py`, `merge.py`, `representative.py`) hold SQL, and the inventory classifies them as repositories. Three more (`apply.py`, `evidence.py`, `resolver.py`) call the ORM directly. The guard checks only presence, so the tests pass. The owner moves these into `repositories/` in a follow-up, which needs a touches expansion and a gate cycle.
- D4 accepted risks (for the owner). The copied document title goes stale when a candidate title changes without a reselect (D5 or D6 must call reselect in the same write). Membership is read then updated, which one open resolution task per candidate serialises. The slug race rolls back through `IntegrityError`. Row locks and claim order are proven by ordering and refusal tests only, not by a concurrency test. The seed's cannot-link set is every pair of the 45 gold slugs (990 pairs). Near-duplicate slugs such as `betriebserklaerung` and `betriebserklaerung-1241` are cannot-links under that rule. This is unverified (O-1).
- 2026-12-08, 03:20. D9 integrated. Gate `./ci.sh @ 6785a90c`, exit 0, log `d9-full-gate-merged.log`: API 2489 passed, 29 skipped, 2 xfailed; discovery-ingest 2740; actions 60; vitest 1049. Merge `2ec47aef`, tree identical to the gated commit. The inventory header is 403. The D9 branch merged loop head `55a12461` first (as `6785a90c`). The chief stopped one queued D9 gate before it produced a result. It would have run on a tree that did not yet include D4. It is not a test result.
- 2026-12-08, 05:03. D5 integrated. Gate `./ci.sh @ d474782f`, exit 0, log `d5-gate2.log`: API 2508 passed, 29 skipped, 2 xfailed; discovery-ingest 2740; actions 60; vitest 1049. Merge `9ff97762`, tree identical to the gated commit. The inventory header is 408. D5 adds the embedding-completion hook through the search router, the approved touches expansion C-20. The change runs in production only after R1 deploys it.
- C-19 (2026-12-08, chief). Test-path additions made by the chapter implementers, all under the chapter's own feature test folders. D5 added `tests/features/resolution/controllers/`. D10 added `tests/features/search/test_document_alias_leg.py` and `tests/features/documents/test_document_search.py`. D10 also added the new module `apps/api/app/features/search/repositories/alias.py`, which the chapter's coordination scope allows.
- C-20 (2026-12-08, chief). D5 may change `apps/api/app/features/search/router.py`, only to pass the resolution hook as a subscriber on the embedding completion route. The three providers come from `apps/api/app/features/resolution/`. Nothing else in that router changes.
- D10 open item (decided by the chief, 2026-12-08). A fused document search (behind `search_hybrid_enabled`) does not return suggestion documents with no members. The legacy title match did. This is new behaviour that needs its own loop, so it stays open for the owner before the D14 flip.
- D1 deviations (accepted). Four happy-path partner tests passed at red, because each guards a valid input that the constraint must keep accepting. The red for each loop came from its negative test. D1 also added four tests beyond the chapter table from its data-design review (one decision per candidate and run, and a locale-first alias index).
- D1 data-design findings for the owner (not implemented). Finding 3, `resolution_computed_at`, and finding 4, `created_by_run_id` on `document_group`, contradict the architecture's column lists. Finding 6 says incremental assignment (D-6) writes membership during a run, so readers may see partial state. Findings 5 and 7 are accepted risks with triggers named in the D1 report. Finding 8 (indexes on `resolution_decision.candidate_id` and `document_member.run_id`) is deferred until a query needs it.

## D0 results (2026-12-07, unverified where marked)

### Pool metrics

Source: `probes/baseline_probe.py` writes `probes/out/baseline-2026-12-07.json`. Every metric in that file names its SQL under `queries`.

- Candidates: 4,918. All are `staged`. Jurisdictions: 1. Titles with a `de` value: 4,902. Titles with an `en` value: 18.
- Distinct normalised German titles: 4,902. Every title is unique after lowercasing and whitespace normalisation. Top-10 coverage is 0.2 percent. Top-100 coverage is 2.0 percent. Top-500 coverage is 10.2 percent.
- Fragment-like titles (heuristic, not verified by hand): 2,479 of 4,902 (50.6 percent). The heuristic flags a lowercase first letter (1,343), a length over 80 characters (1,601), or a finite verb or pronoun.
- Category codes: 266 of 4,918 candidates (5.4 percent) have any category code on a mention. The category evidence in D-8 is absent for 95 percent of the pool.
- Mentions per candidate: median 1, p90 2, max 42. About 84 percent of candidates have exactly one mention.
- Edge degree per candidate: median 0, mean 0.065, max 24. Most candidates have no edge.
- Embedding coverage (model `@cf/qwen/qwen3-embedding-0.6b`): locale `de` covers 4,918 of 4,918. Other locales cover 1,552 to 4,842 candidates.
- Database size: 264,686,739 bytes. Soft limit (`db_soft_limit_bytes`): 475,000,000 bytes. Headroom: 210,313,261 bytes.
- Neurons: at probe time, 5,952.51 neurons were used on 2026-12-07. The config default cap is 9,500 per day. The live cap cannot be read with the probe environment, so this is recorded as `unreached`. Earlier days used more than 9,500 (for example 114,798 on 2026-12-02), so the cap in force is not confirmed. Owner question Q-3.

### Ambiguous band

- The top-10 neighbour pairs under the German vectors (48,857 ordered pairs, from `knn10_de` in the baseline JSON) fall mostly between cosine 0.55 and 0.80. Those bands hold about 64 percent of the pairs. The plan asks for all pairs. This measure covers only each candidate's top-10 neighbours, which is what retrieval uses.

### Gold set (400 titles, labels unverified)

- File: `probes/gold_sample_v1.tsv`. It lists each title with its jurisdiction, categories and label status. Strata: 25 head-noun groups with up to 12 titles each (113 titles), 40 "Antrag auf" titles, and 60 random titles. The sample is not random, and the recall numbers apply to this set.
- Labelling rule: a slug names one document type, with a form number when the title gives one. `multi` names several document types. `none` names none. `unclear` is ambiguous and is excluded from pair metrics. One reviewer (the chief of staff) labelled the set offline, so every label is `unverified` (O-1).
- Labelled counts: 113 slug labels, 71 `multi`, 38 `none`, 178 `unclear`. Twenty slugs have two or more members, which gives 238 unordered same-document pairs (476 ordered).

### Recall and separation (O-2)

Source: `probes/recall_probe.py` writes `probes/out/recall-2026-12-07.json`.

- Recall at k=10 on the 476 ordered same-document pairs: **0.235**. Recall at k=30: 0.479.
- The O-2 threshold is 0.90. **Recall is below the threshold, so the O-2 default applies: title-only vectors are needed, through a follow-up chapter that adds a small exact-scan table.** That chapter is not started. It adds a table and live Workers AI spend, so it needs the owner's decision (Q-1).
- Cosine of same-document pairs: median 0.625 (238 unordered pairs). Cosine of different-document slug pairs: median 0.389 (6,090 pairs). Hard negatives among each gold title's top-10 neighbours: 88 pairs, median cosine 0.76.
