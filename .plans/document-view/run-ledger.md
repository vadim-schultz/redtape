# Document view - run ledger

The loop is running. The loop bootstrap is done, and batch 1 is starting. No chapter is integrated yet.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| V1 | integrated | `fd858106` snapshot, merged as `82117153` | `flock ... ./ci.sh @ 29348f71` exit 0; `@ 82117153` exit 0 | not run (policy) | none (integrated locally) |
| V4 | integrated | `f33cde4b` on the chapter branch, merged as `ecdc7b7d` | `flock ... ./ci.sh @ f33cde4b` exit 0; `@ ecdc7b7d` exit 0 | not run (policy) | none (integrated locally) |
| L1 | integrated | `f37cd8b1` on the chapter branch, merged as `f8ab9322` | `flock ... ./ci.sh @ a79f2ce1` exit 0; `@ f8ab9322` exit 0 | not run (policy) | none (integrated locally) |
| K0 | done (read-only, 2026-12-09) | none (ledger only) | not applicable (read-only) | not run (policy) | none |
| K3 | integrated | `d669474f` on the chapter branch, merged as `4baa4607` | `flock ... ./ci.sh @ d669474f` exit 0; `@ 4baa4607` exit 0 | not run (policy) | none (integrated locally) |
| V2 | pending | none | not run | not run (policy) | none (integrated locally) |
| S1 | pending | none | not run | not run (policy) | none (integrated locally) |
| L5a | pending | none | not run | not run (policy) | none (integrated locally) |
| K1 | pending | none | not run | not run (policy) | none (integrated locally) |
| K2 | pending | none | not run | not run (policy) | none (integrated locally) |
| K3L | pending | none | not applicable (labels) | not run (policy) | none |
| V3 | pending | none | not run | not run (policy) | none (integrated locally) |
| L2 | pending | none | not run | not run (policy) | none (integrated locally) |
| S2 | pending | none | not run | not run (policy) | none (integrated locally) |
| V5 | pending | none | not run | not run (policy) | none (integrated locally) |
| V6 | pending | none | not run | not run (policy) | none (integrated locally) |
| L3 | pending | none | not run | not run (policy) | none (integrated locally) |
| L5b | pending | none | not run | not run (policy) | none (integrated locally) |
| K4 | pending | none | not run | not run (policy) | none (integrated locally) |
| L4 | pending | none | not run | not run (policy) | none (integrated locally) |
| L6 | pending | none | not run | not run (policy) | none (integrated locally) |
| K5 | pending (conditional, see O-6) | none | not run | not run (policy) | none (integrated locally) |
| D1 | pending | none | not run | not run (policy) | none (integrated locally) |
| R1 | pending | none | not run | not run | none |
| P1 | pending | none | not run | not run | none |
| Final gate | pending | none | not run | not verified | none |

**Run settings**

- Release branch: `main`. Host: GitHub.
- Loop branch: `feat/document-view`, in the worktree `/mnt/projects/redtape-wt/document-view`. Created at `49bb1659` from `origin/main`. It has no upstream, so `git pull` is never run on it. Chapter worktrees are `/mnt/projects/redtape-wt/document-view-<id>` on `feat/document-view-<id>`, created with `git worktree add -b` from the loop branch.
- Local gate: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. The lock path resolves to the repository's common `.git` directory.
- Concurrency: two implementers at once (O-2).
- Baselines (recorded at loop bootstrap, 2026-12-09, read-only production session):
  - OpenAPI snapshot `apps/web/src/test/contract/openapi.schemas.json` at `origin/main`: SHA-256 `eda50f0ac161919f014feb933435e2eb7ddc1172025588428853f32aa5c0c755`.
  - Database size: 276,638,867 bytes. Soft limit `DB_SOFT_LIMIT_BYTES`: 475,000,000 bytes. Headroom: 198,361,133 bytes.
  - Candidates: 4,918. Documents: 3,894.
- Package registries: `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` and `NPM_CONFIG_REGISTRY` are not set in the environment or in `.env`. The lock files point at `https://pypi.org/simple`. `apps/api` was synced with `uv sync --frozen` from that index. No fallback was used, and no lock file changed.

## K0 category measurement (read-only, 2026-12-09)

Each count came from its own read-only session (`default_transaction_read_only=on`), with `probe.env` sourced inside that command only. Counts only, no row content. Timestamps are UTC.

| Fact | Query name | Count | Timestamp |
| --- | --- | ---: | --- |
| PVOG catalogue services | `pvog_services` | 1,292 | 09:42:18 |
| PVOG mentions | `pvog_mentions_total` | 6,027 | 09:42:19 |
| PVOG mentions with a leaf code | `pvog_mentions_with_leaf_code` | 35 | 09:42:20 |
| PVOG mentions without a leaf code | `pvog_mentions_without_leaf_code` | 5,992 | 09:42:21 |
| PVOG mentions with a captured page (`artifact_id` set) | `pvog_mentions_with_artifact` | 208 | 09:42:22 |
| PVOG payloads with a leaf code (`_personal_matter_code`) | `pvog_payloads_with_leaf_code` | 513 | 09:42:23 |
| PVOG payloads with a captured source path (`_pvog_source_path`) | `pvog_payloads_with_source_path` | 513 | 09:42:26 |
| Candidates | `candidates_total` | 4,918 | 09:42:27 |
| Candidates with a coded mention | `candidates_with_coded_mention` | 266 (5.4%) | 09:42:28 |
| Pages with a stored mention and no document | `pages_with_extraction_no_document` | 51 | 09:42:29 |
| Distinct leaves recoverable from payloads | `leaf_coverage` (in-process, see below) | 43 | 09:43:05 |
| Of those: `mapped` / `review` / unmapped | `leaf_coverage` | 36 (83.7%) / 0 (0%) / 7 (16.3%) | 09:43:05 |
| PVOG mentions with a mapped leaf | `pvog_mentions_with_mapped_leaf` | 35 | 09:43:18 |

- The crosswalk is `apps/api/app/shared/taxonomy/category_contract_v1.json`. It holds 46 `pvog_leaf_mappings`, all in state `mapped`. None is in state `review`. The contract is a repository file, so this count is not a production read.
- Raw extraction output is not stored. A search of `apps/api/app/models` and `apps/discovery-ingest/discovery_ingest` for `raw_output`, `raw_response`, `raw_text`, `raw_json`, `llm_raw` and `raw_extraction` found no match. The dropped categories in `ground.py` are not recorded in the database.

**Sizes for K1 and K2**

- K1 (page-level categories): the stored data shows 51 pages with a mention and no document. Pages that lose every category at grounding leave no mention, so the stored data cannot count them. The architecture's "about 1,050 pages" is not reproduced from stored data. Owner decision needed before K1 and K6 are sized.
- K2 (PVOG crosswalk backfill): the expected update count is 35 mentions, the ones with a stored mapped leaf. The 5,992 mentions without a stored leaf code are not sized. Mapping them needs the source path, and that was not measured.

**Mismatch with the plan baseline**

- The plan says 5,819 PVOG mentions carry no code. The read-only count is 5,992 (6,027 total minus 35). The 35 leaf-coded mentions and 266 coded candidates match the plan. The difference of 173 is not reconciled. The plan's exact predicate is not known.

**Leaf coverage probe (in-process)**

`leaf_coverage` read the distinct `_personal_matter_code` values from PVOG payloads in one read-only session, and compared them with the contract mappings in the same process. It printed counts only.

## Decisions made during the run

- K1 was blocked by its touches. The chief amended K1's touches on 2026-12-10. Added: the ORM model directory `apps/api/app/models/discovery/`, the request DTO `apps/api/app/schema/discovery/candidates.py`, and four discovery-ingest files that carry page codes (`worker/llm_steps.py`, `worker/llm_extract.py`, `client.py`, `mentions.py`). The backfill is a data step in the migration, not a separate script. `test_mapping_code_guard.py` is not edited. Its two tests stay green: a candidate's mention codes stay empty when no document survives, and page codes go to the per-procedure table, which candidates inherit from.
- K1 gold gate: **the owner chose Option B**, the production run, with an endpoint and a neuron budget the chief names. The question in chat defined Option A as a local stack (recommended) and Option B as production. An earlier entry of this ledger had the labels reversed; this entry corrects it. The chief named the run as follows. Endpoint: the production Discovery API from `~/.config/redtape/probe.env`; the value is not recorded here. Model: `@cf/meta/llama-3.3-70b-instruct-fp8-fast`, the repo variable `DISCOVERY_LLM_MODEL`. The code default `@cf/qwen/qwen3-30b-a3b-fp8` is deprecated and was not used. Prompt: `ext-6`. Neuron cap: 6,000 per run. K1 can build and test now. It cannot integrate until the after-measurement is recorded.
- K1 gold gate, before (base `003f6482`, 20 gold pages, taxonomy digest `8a57074f`). Precision 0.64 (target 0.80). Recall 0.30 (target 0.60). Quote-grounded rate 0.85 (target 0.95). Kept rate 0.50. Category tag agreement 0.51 (target 0.60). Page-kind accuracy 0.17. Two pages did not score. `ble-fleisch-intervention` timed out twice (`ReadTimeout`). The run total rose by 665 neurons on the retry, although the page record shows 0 neurons; the retry made one live call, the failed page. The eight gold documents of that page count as misses. `verwaltung-js-shell` had no cleaned text (`empty_page`). Neurons: 2,962.9 on the first run and 665.0 on the retry, which reused the answer cache. Output: `scratchpad/k1-gold/before.json`. The chief does not retry again. The timeout costs neurons on every run, so the owner decides whether to raise the client timeout or accept the miss.
- Owner decisions, 2026-12-10:
  - **K3 none rate.** The definition stands: the share of a code's gold pages where the model predicted no category code. For a code with no gold pages, the rate is 0.0. The owner asked for estimates that keep most documents passing. The stored data does not support that from calibration alone: 266 of 4,918 candidates (5.4%) carry a code today. K4's threshold must therefore be checked against pass-through. If the threshold keeps less than half of the documents, the chief reports it to the owner before changing the 0.80 precision target.
  - **K3 per-stratum sample.** The owner's assumption of four certainty levels does not hold. The code has five page kinds (`service`, `form`, `list`, `login_or_error`, `other`). No certainty levels are stored: all 6,557 mention rows have a NULL `direct_category_confidence`. Decision: the per-stratum cap is 30 (150 ÷ 5 page kinds). The stratum key stays (page kind, smallest code), as built. The realized total cannot be estimated from stored data, because page kind is not stored. The K3L run reports it. The owner can ask for 38 instead.
  - **L1 backfill, I6.** No size stop for the backfill. If P1 needs a neuron ceiling, use 300,000 neurons.
  - **K1 gold gate.** A live model run is allowed. K1 records the neurons each run uses.
  - **Count discrepancies.** The database is the source of truth. K6 and P1: 51 pages with a stored mention and no document, not 1,050. Uncoded PVOG mentions: 5,992, not 5,819. The plan text is updated in K0, C-9 and P1. Caveat for P1: the database holds only pages that produced a mention. Pages whose extraction kept no candidate are not stored, so K6's recovery population cannot be counted from the database.
  - **Browser check.** The owner checks the candidate header, with and without tags, before release. The chief raises it at R1, the release gate.
- V4 is integrated as `ecdc7b7d`. Three follow-ups come with it:
  - `bandLookup.ts` moved with the rating utilities. Both import it, so leaving it behind would make a shared file import a feature. It was not in the owner's list, and it is a necessary dependency.
  - `features/documents/components/RatingBadgeView/index.ts` is a transitional alias that re-exports `RatingBadge` from `components/data-display`. `DocumentCardHeader.tsx` still imports it, and that file is outside V4's touches. L5b owns `DocumentCardHeader.tsx`, so L5b deletes the alias when it moves that importer.
  - Visual parity was checked by code, not in a browser. The meta row uses `display="contents"`, so an empty row adds no gap when there are no tags. **The owner checks the candidate header in a browser, with and without tags, before the release.**
- The deferred tag deletions stay deferred. `DocumentTags` is imported by `DocumentHeader.tsx` (L5b). The candidate tag badge duplicate has no owner yet.
- Owner accepted the default decisions for V4 on 2026-12-10:
  1. The rating utilities `ratingBand.ts` and `similarityWord.ts` move from `features/documents/utils/` to `apps/web/src/utils/`. Both paths are added to V4's touches.
  2. The duplicate tag deletions are deferred. `DocumentTags` is imported by `DocumentHeader.tsx`, which belongs to L5b. The candidate tag badge duplicate has no owning chapter, so it is recorded as a follow-up.
  3. `test_features_import_no_sibling_feature_components` is a regression guard for V4, not a red. V4's negative path for the accordion is `test_section_accordion_keeps_unlisted_sections_collapsed`.
  4. EntityHeader is built, with its own loop, because D-2 requires it. `CaptureView`, `SourceList` and `CategoryChips` are dropped from this package, because no chapter uses them.
- The two K3 definitions (the "none rate" and the per-stratum sample size) are not part of this acceptance. They stay open for the owner.
- K3 was merged before V4, out of the declared integration order (V4 is 4, K3 is 5). K3 shares no file with V4, and its gate passed on its own. K3L cannot start until K3 is integrated. V4 will merge after K3, and it has no files in common with K3. Accepted.
- K3's red tests failed at collection (the modules did not exist yet), not at assertion level. That is missing behaviour, so the gate is met. Recorded as a weaker red.
- K3's "none rate" is the share of a code's gold pages where the model predicted no category code. For a code with no gold pages, the rate is 0.0. K4 depends on this definition. **Owner to confirm.**
- K3's sample size is per stratum, not total. A stratum is the page kind with the smallest category code, or "none" when the page has no code. An empty gold tuple is a valid "no category" label. K3L chooses the per-stratum count for about 150 pages. **Owner to confirm.**
- V4 is not integrated. Its gate passes on the partial branch, but five items of its Goal are unmet. The owner must decide four open items: (1) the RatingBadge utilities move, which needs a touches amendment; (2) deferring the duplicate tag deletions to the owning chapters; (3) treating the architecture test as a regression guard, not a V4 red; (4) EntityHeader, which D-2 requires and V4 must build with two loops, and CaptureView, SourceList and CategoryChips, which no chapter uses and which should be dropped from V4.
- L1 is integrated as `f8ab9322`. The chapter's negative test for the human row was red for missing schema, not for the human guard. The guard already exists, so its own assertion has not yet failed for its own reason. Accepted, because the schema is part of the behaviour under test.
- L1 names no `TranslationService` write method. The write path is `TranslationRepository.upsert_row` and `write_card_text`. Accepted.
- L1's migration revision id was shortened to 30 characters, because `alembic_version.version_num` is `varchar(32)`.
- L1 data-design, for P1 and the chief:
  - Row locks are held across object reads during the backfill. Accepted risk. Trigger: completion latency rises during the P1 backfill. Then lower the batch size.
  - Rows with a missing or invalid object have no terminal state, so every rerun counts them as skipped. P1 must review the skipped count.
  - No reconcile check exists. P1 counts rows with a `storage_key` and a NULL title, and expects only skipped rows.
  - The backfill has no soft-limit stop (I6), unlike its sibling backfills. The chief decides before P1.
- K0 is complete. The 1,050-page and 5,819-mention figures are open. They are reported to the owner, and neither is used as an input to K1 or K2.
- V1 boundary amended by the chief. V1's tests need `apps/api/app/features/documents/dependencies.py` (the card assembler provider, I7), `apps/api/app/features/documents/repository.py` (`DocumentRepository.aliases_of`), and `apps/api/tests/test_document_jurisdiction_path.py` (the `DocumentService` constructor). All three are added to V1's `touches` in the chapter and in the rollout matrix. V2 also owns `dependencies.py`, and V2 starts only after V1 is integrated, so the file is sequenced, not shared in one batch.
- V1 OpenAPI snapshot regenerated by the chief on `feat/document-view-v1` (O-5), with `uv run python scripts/export_openapi.py`. The change is additive: 68 insertions and 0 deletions.
- V1 aliases come from the document's own `document_alias` rows, not from a group. Group rows carry no alias rows, so the chapter's "aliases of its group" wording does not fit the data. The wire shape is a list of `{text, text_locale}`. Accepted for now. **Owner accepted V1 and this decision on 2026-12-09.**
- V1 description and categories now come from the card: the representative and the member union. The title still comes from the document row. This matches D-3.
- V1 observed follow-ups, outside V1: the list provider and the detail provider each build the card assembler, which duplicates construction in `dependencies.py`. The card read's inner join on completeness can drop a member, which can leave a detail with no members while `representative_candidate_id` names one. This is pre-existing in the list path.

## Run log

- 2026-12-09. Package converted from the approved plan. Written on the branch `docs/document-view-work-package`, from `origin/main` at `b38c2daf`. Proposed to `main` as a docs pull request. The work package checker reported no findings.
- 2026-12-09. Chief of staff dispatch on `@.plans/document-view/`. `work-package-check` reported no findings. Preflight passed: origin is GitHub, `gh auth status` and `gh repo view` succeed, `ci.sh` is present, Docker and uv are available. Loop bootstrap ran: `feat/document-view` was created from `origin/main` at `49bb1659`, `apps/api` was synced, and the baselines above were recorded.
- 2026-12-09 10:41 UTC. Batch 1 stopped. Both implementers ended on the account's 5-hour usage limit. It resets at 13:10 Europe/Berlin. No chapter is integrated, and no gate has run on a chapter branch.
  - V1 (`feat/document-view-v1`, worktree `document-view-v1`): six commits after the bootstrap, with red and green for the detail fields, the group and aliases, and a refactor. The layout owner-pattern green is uncommitted in `apps/api/tests/layout_ast.py`. Three committed files are outside the chapter's `touches`: `apps/api/app/features/documents/repository.py`, `apps/api/app/features/documents/dependencies.py` (V2's territory), and `apps/api/tests/test_document_jurisdiction_path.py`. V1 must move them out or get them declared before it integrates. Its gate has not run.
  - L1 (`feat/document-view-l1`, worktree `document-view-l1`): no commits. A 42-line deletion in `apps/web/package-lock.json` was reverted with `git checkout --` (I8). L1 starts again from its bootstrap commit.
  - Resume plan: after 13:10 Berlin, send each agent a message to continue. Do not start new agents until the limit is cleared. Then V1 fixes its boundary, runs its gate, and returns. L1 starts from the beginning.
- 2026-12-09 12:00 Berlin (approx.). V1 is integrated into `feat/document-view` as `82117153`, with `--no-ff`. Before integration, the chief regenerated the OpenAPI snapshot on the chapter branch (`fd858106`, additive), amended V1's touches, and merged the loop into V1 (`29348f71`). The local gate passed on the chapter branch and on the loop branch, both with exit 0. The owner accepted V1 and the alias decision.
- L1 is integrated into `feat/document-view` as `f8ab9322`, with `--no-ff`. Its gate passed at `f37cd8b1`. The chief merged the loop into L1 (`a79f2ce1`), ran the gate with exit 0, and then integrated. The loop gate after the merge also exited 0. Two private databases were created for L1's tests, `redtape_l1_pytest` and `redtape_l1_migrations`. They were dropped at chapter close.
- 2026-12-09 22:03 Berlin (system clock). Batch 1 resumed after the second usage limit. V1 and L1 integrated. K3 integrated as `4baa4607`, out of order, with its loop gate at exit 0. V4 reported partial: its gate passes, but five items are unmet and four decisions are open for the owner. V4 is not merged. Its worktree `document-view-v4` is kept for the resume.
