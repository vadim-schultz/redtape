# Document resolution: plan

Repository: `/mnt/projects/redtape`, base branch `main`. Date: 2026-12-07. Owner: Vadim Schultz.
Loop branch: `feat/document-resolution`. Release branch: `main`. Local gate: `./ci.sh` (it takes no stage argument and starts Docker Compose for the database).
After approval this file becomes `.plans/document-resolution/plan.md`, and `work-package-create` turns it into the work package.

## Context

The public `/documents` list is served by `GET /api/v1/candidates`. A candidate is one document **name** in one jurisdiction, with its mentions, edges and category scores. Different institutions word the same document differently (Reisepass, Passport, Ausweis), so the same document appears many times, once per wording and place.

The goal: the user-facing unit becomes a **document** that entity resolution proposes. Candidates stay as the building blocks behind it. The draft proposal in the request names the right ideas but does not fit this code base. The critique below says where, and the rest of the plan fixes it.

Your decisions of 2026-12-07 hold for the whole plan:

| Question | Decision |
| --- | --- |
| Granularity | **Sibling types under a group.** Reisepass, Personalausweis and Kinderreisepass stay separate documents. True wording variants merge. A group such as "Ausweisdokument" links siblings for navigation. |
| Approval | **Auto-accept everything.** The resolution confidence folds into the existing confidence score. There is no review queue. |
| Review surface | **None yet.** No admin screen and no review chapter. |
| End state | **Shadow, then a flagged cutover.** The public list switches only through a chief-of-staff gate. `/candidates` keeps working. |

## Current state (verified in the code)

- **Two read paths.** `GET /api/v1/candidates` is the public pool (`features/candidates`). `GET /api/v1/documents` reads the `document` table (`features/documents`). That table is **dormant and empty**: the web list never reads it, and `docs/operations/discovery-layer.md` says emit, vote and promote are dormant.
- **Web.** `apps/web/src/features/documents` calls `/api/v1/candidates` for the list. Cards link to `/candidates/:id`. The route `/documents/:id` exists but has no data.
- **Candidate.** `DiscoveryDocumentCandidate` is unique per `(jurisdiction_id, key)`. It has `title_i18n`, mentions (excerpt, role, procedure, category codes), edges (`parent requires required`, per procedure) and tag scores per category.
- **Embeddings.** `candidate_embedding` is `HALFVEC(1024)` with an HNSW cosine index, keyed `(candidate_id, model, locale)`, one row per locale. The text is the title **plus up to four mention excerpts**, at most 1,500 characters (`search/domain/text.py`). The model is `@cf/qwen/qwen3-embedding-0.6b`.
- **Search.** Results are fused by RRF over a keyword leg and a vector leg, and deduplicated by candidate id. `search-first` D9 and §11 name this id as the seam where entity resolution later plugs in.
- **Confidence and rating.** `card.confidence` is the best category score among the selected codes, else overall. `rating_of` blends the four completeness flags, `confidence` and `similarity` (the just-merged `unified-rating` work).
- **Taxonomy.** `Category` is a topic tree (`identity-civil-status` already exists). It answers "which area of life". It does not answer "which document is this".
- **Document model.** `Document` is "a bureaucratic document type in a jurisdiction scope" with `title_i18n`, `description_i18n`, `document_category(confidence)` and `DocumentRequirement` edges. It already has the shape this feature needs.
- **Queues.** `LeasedQueue` is generic over the work-task tables `EmbeddingTask`, `TranslationTask` and `SnapshotTranslationTask`. Workers run in GitHub Actions (`discovery-embed.yml` is the pattern). One shared neuron ledger meters Workers AI.
- **Layout rules.** `features/<feature>/{controllers,services,repositories,domain,adapters}`, enforced by `tests/test_architecture.py` and the features-layering guards. Cross-feature collaborators go through a Litestar DI provider (memory `litestar-di-for-cross-feature-collaborators`).
- **No authoritative document-type vocabulary in the repo.** FIM and LeiKa enrich **procedures**, and `discovery-layer.md` says "a procedure is not a document".

## Critique of the draft, and the fix for each gap

What to keep from the draft: stable ids, not labels, as identity. A registry that is the authority. Embeddings to find candidates, an LLM to judge them. A hierarchy for broader and narrower types.

| # | Gap in the draft | Why it matters here | Fix in this plan |
| --- | --- | --- | --- |
| 1 | Mixes four problems: concept normalisation, person-level entity resolution, ontology learning, knowledge graph. | Only the first applies. Person records ("Max Mustermann") do not exist here. A knowledge graph already exists in part (candidate edges). | Scope is **document-type resolution only**. The rest is out of scope (D-14). |
| 2 | Clusters "document fragments". | The input is not free text. A candidate is a name with provenance, edges and category scores. | Use all of those as evidence (D-8). Edge-neighbourhood overlap is a strong signal the draft never mentions. |
| 3 | Builds a new concept tree beside the topic taxonomy. | `Category` exists and overlaps (`identity-civil-status`). Two parallel trees confuse users and code. | Keep **topic** (`Category`) and **document identity** (`document`) as separate axes. A document inherits categories by aggregating its members' scores. Groups are for navigation, not topics. |
| 4 | Ignores the dormant `document` table, its endpoints and its web route. | They were built for this role and hold no data. | Reuse `document` as the canonical entity (D-1). A new `concept` table would add a second vocabulary. |
| 5 | Treats embedding similarity as concept equality and proposes HDBSCAN. | Candidate vectors encode title **and excerpts**. Siblings (Geburtsurkunde and Heiratsurkunde, "Antrag auf X" and "Antrag auf Y") sit close. At about 4,000 to 6,000 rows, clustering is not needed. | Embeddings **retrieve** neighbours (recall). Precision comes from exact alias match, category agreement, edge overlap, a cannot-link list and a closed-set LLM check. D0 measures recall at k before any new vector table (O-2). |
| 6 | "Confidence or ambiguity assessment" is undefined. | You asked for auto-accept with the confidence in the score. An uncalibrated number would mislead. | A **calibrated** confidence: raw score mapped to the measured precision on a gold set (D-9). It discounts the card's confidence (D-4). |
| 7 | No identity lifecycle: merge, split, rename, re-run, stability. | Deep links and web routes need ids that never change meaning. | **Incremental assignment** against existing documents, with a hysteresis margin. A merge tombstones the loser (`merged_into_id`) and the API redirects (D-6). |
| 8 | No jurisdiction dimension. | The same document name appears in many places. The `document` table is scoped by jurisdiction. | A document's scope is the **lowest common ancestor** of its members' jurisdictions. A national document sits at `DE` (D-5). |
| 9 | One label and one synonym list. | The product serves seven locales, and translation is already built per candidate. | Title, description and translation **read through** the representative member. Aliases are multilingual and feed search only (D-11, D-12). |
| 10 | Search is not discussed. Putting aliases into embedded text would create a loop (alias, re-embed, re-resolve). | Search dedupes by candidate id today. | A separate **alias leg** at document level, and invariant I4: aliases never enter candidate text or embeddings. |
| 11 | No API, web or contract migration. | `/api/v1/candidates` is public, the web depends on it, and CI tracks the OpenAPI hash. | Additive API, a web source flag that defaults to `candidates`, a parity invariant (I2) and a cutover gate (D14). |
| 12 | No evaluation. | With auto-accept, the gold set is the only evidence of quality. | D0 builds a gold set. D7 and D13 report precision, recall and B-cubed against it. |
| 13 | Ignores operations: queue, neuron ledger, 500 MB database soft limit, shared dev machine. | Translation already showed that LLM cost surprises. | Dedicated leased queue, LLM only for the ambiguous band, budgets recorded per run, at most two implementers at once. |
| 14 | "Human review" with no review surface. | You chose none. | Safety comes from five other things: a merge floor, calibrated confidence in the rating, the cannot-link list, the flag as rollback, and reproducible re-runs. An operator pin is deferred (O-4). |
| 15 | Silent on edges. | The candidate detail page shows ingress, egress and flow. A document page without them is a regression. | Lift edges to document level at read time (D9). |

## Design

### Data model (D1)

All new tables are small. D0 measures the headroom against `DB_SOFT_LIMIT_BYTES`.

| Table | Purpose |
| --- | --- |
| `document` (extended) | New nullable or defaulted columns: `group_id`, `merged_into_id`, `resolution_confidence` (0..1, default 1), `origin` (`suggestion` or `resolved`), `representative_candidate_id`. Existing code keeps working. |
| `document_member` | `candidate_id` is the **primary key**, so a candidate belongs to exactly one document. Also `document_id`, `confidence`, `method`, `run_id`, `decided_at`. |
| `document_alias` | `(document_id, locale, text, normalized_text, source, confidence)`, unique per `(document_id, locale, normalized_text)`. |
| `document_group` | `code` (kebab), `label_i18n`. A group is never empty and never single. |
| `resolution_run` | `algorithm_version`, `calibration_version`, `params`, counts, status. |
| `resolution_decision` | Append-only record per candidate and run: outcome, raw score, confidence, evidence (JSONB), optional adjudication (model, prompt version, verdict). |
| `resolution_task` | Dedicated leased queue, same columns as `EmbeddingTask`, plus `kind` (`candidate` or `group`). Unique open task per `(candidate_id, kind)`. |

### Pipeline (D2 to D6)

```text
candidate (new, or text_hash changed)
  -> normalise name                          domain, pure
  -> retrieve: exact alias hit
               + k nearest assigned members by candidate_embedding (locale de)
  -> evidence per (candidate, document):     alias, title cosine, best-member cosine,
               category agreement, edge-neighbourhood Jaccard, jurisdiction, URL overlap
  -> raw score; cannot-link pairs score 0
  -> band
       >= accept   : join the document            (auto)
       <  floor    : new singleton document       (auto)
       in between  : closed-set LLM check         (worker, <= 5 documents or "none")
  -> calibrate raw score -> assignment confidence
  -> apply: join, create, or merge documents (tombstone + redirect)
  -> recompute document resolution_confidence, scope (LCA), representative, aliases
```

Rules that keep it safe without reviewers:

- **No orphans.** Every candidate ends in exactly one document. A candidate with no match is a singleton document, so nothing disappears from the list.
- **Floor and accept thresholds** come from the gold set (D0, D7). Below the floor the pipeline does not even propose a merge.
- **Hysteresis.** A candidate moves to another document only if the new confidence beats the old one by a margin.
- **Determinism.** The same inputs and `algorithm_version` give the same assignments, and a re-run creates no new rows.
- **No new vector table in v1.** Retrieval uses the existing `candidate_embedding` rows and the HNSW index. `apply_vector_scan` already offers an exact scan for small sets.

### Confidence (D-4, D2, D8)

```text
resolution_confidence(document) = mean of member assignment confidences, weighted by mention_count
                                  (a singleton is 1.0)
document.confidence = best category score over members      (same "selected codes, else overall" rule)
                      x resolution_confidence
```

`score`, ordering and `rating` follow without new weights, so the unified rating keeps working. The discount never raises a confidence. **Parity rule (I2):** a document with one member shows exactly the card its candidate shows today. The members endpoint exposes each member's own confidence, so a wrongly absorbed candidate stays findable.

### API and web (D8 to D11)

- `GET /api/v1/documents` serves cards with the fields the web list uses (rating, confidence, categories, flags, translation summary, `group`). It takes the same list-query contract as candidates (`q`, `sort_by`, `filter[category]`, paging).
- `GET /api/v1/documents/{id}` adds ingress and egress lifted to documents, sources, screenshots (from the representative), aliases and group.
- `GET /api/v1/documents/{id}/members` lists the candidates behind a document with their confidence and method.
- A tombstoned id answers with a redirect to the survivor in one hop.
- `/api/v1/candidates/*` does not change. The web reads documents only when the build variable `VITE_DOCUMENTS_SOURCE=resolved`. The default stays `candidates` until D14.

## Work package outline

### Invariants

| ID | Invariant | Check |
| --- | --- | --- |
| I1 | Every public candidate is in exactly one live document. | Primary key on `document_member.candidate_id`. D13 counts orphans and expects 0. |
| I2 | A one-member document shows the same card as its candidate. | `test_singleton_document_card_equals_candidate_card` (D8). D13 samples 200 cards. |
| I3 | A document id never changes meaning. A merge tombstones and redirects. | D4 and D9 tests. A merge target must be live, so there are no cycles. |
| I4 | Aliases never enter candidate search text or embeddings. | D10 test: `search/domain/text.build` is unchanged and an alias leaves `content_hash` equal. |
| I5 | `llm_extract` schema, prompt and `DISCOVERY_LLM_MODEL` do not change. | Review gate of every chapter. |
| I6 | The `/api/v1/candidates` contract does not change. The OpenAPI diff is additive. The web default stays `candidates`. | OpenAPI export diff in D8 to D10. D11 default test. |
| I7 | Confidence stays in [0, 1]. The discount never raises it. A singleton discount is identity. | D2 property tests. |
| I8 | LLM calls happen only in the ambiguous band and inside the neuron ledger. No Azure. Each run records neurons. Database growth stays below `DB_SOFT_LIMIT_BYTES` with margin. | D6 budget test. D13 report. |
| I9 | The new feature follows the layer guards. No litestar in services, repositories or domain. `LITESTAR_HUBS` does not grow. Public symbols have docstrings. Types are strict, with no `Any`. A closed outcome set is a discriminated union. | `test_architecture.py`, `ruff check`, `mypy`. |
| I10 | Every chapter passes `./ci.sh` in its own worktree. Chapters never push. No lock file changes. Installs use the public registries. | Per-chapter gate. |
| I11 | Production reads and runs (D0, D7, D13, D14, R1) belong to the chief of staff. The probe env is sourced inside the single command that needs it, and no value is printed. | Chapter scope. |
| I12 | A re-run is idempotent: same inputs, same `algorithm_version`, no new rows. | D4 test. |

### Chapters

Each implementer chapter runs paired red tests first, then the smallest green change, then the refactor gate over the containing method or class. Tests live under `apps/api/tests/features/resolution/` unless the chapter says otherwise. Every happy test has a negative partner.

**D0. Baseline, gold set and measurements** (`chief-of-staff`, no dependencies, read-only)
Touches: `.plans/document-resolution/probes/`, run ledger. Writes no repository code.
- Measure: candidate count, distinct normalised titles, share covered by the top N titles, jurisdictions, mention and edge-degree distribution, embedding coverage, database size against the soft limit, neuron headroom.
- Build a stratified gold sample of about 400 titles with hard negatives (sibling documents, "Antrag auf …"). Pre-label clusters offline.
- Measure recall at k=10 on same-document pairs with the current vectors (settles O-2). Estimate the size of the ambiguous band.
- Check: each metric lists its query and date. Negative check: an unreachable production source records "unreached", never a guess.

**D1. Schema and models** (`chapter-implementer`, no dependencies)
Touches: `apps/api/alembic/versions/20261207_document_resolution.py`, `apps/api/app/models/{document.py,resolution.py,__init__.py}`, `apps/api/tests/test_document_resolution_models.py`.
- Preflight: confirm the layered layout and guards are on `main`.
- Red: `test_resolution_rows_round_trip` (all tables write and read back). `test_candidate_cannot_join_two_documents` (duplicate `candidate_id` raises `IntegrityError`). `test_confidence_outside_unit_interval_is_rejected`. `test_document_cannot_merge_into_itself`. Migration check: single head, upgrade, downgrade then upgrade, no drift.
- Green: migration and models. New `document` columns are nullable or defaulted.
- Refactor candidates: new models go in `models/resolution.py`, not into the 115-line `document.py`. One enum helper (`enum_values`) shared by all new enums.

**D2. Pure domain: names, evidence, scoring, calibration, confidence** (`chapter-implementer`, no dependencies)
Touches: `apps/api/app/features/resolution/{__init__.py,domain/}`, `apps/api/app/config.py` (the `resolution_*` settings), `apps/api/tests/features/resolution/domain/`.
- Loop 1, names. Red happy: `test_procedural_prefix_variants_share_a_name_key` ("Antrag auf Reisepass" and "Reisepass"). Red negative: `test_sibling_types_keep_distinct_keys` (Kinderreisepass and Reisepass, Geburtsurkunde and Heiratsurkunde), `test_unresolvable_title_is_reported`.
- Loop 2, evidence and scoring. Happy: `test_exact_alias_scores_one`. Negative: `test_cannot_link_pair_scores_zero_whatever_the_cosine`, `test_missing_signal_is_neutral_not_zero`.
- Loop 3, calibration. Happy: `test_calibration_maps_score_to_measured_precision`. Negative: `test_non_monotone_table_is_rejected`.
- Loop 4, confidence. Happy: `test_document_confidence_is_mention_weighted_mean`. Negative: `test_discount_never_exceeds_category_confidence`, `test_singleton_discount_is_identity`.
- Green: pure functions and frozen dataclasses (`PairEvidence`, `Calibration`, `ResolutionSettings`). The seed schema (must-link aliases, cannot-link pairs) as a pydantic model.
- Refactor candidates: name normalisation as an ordered list of small rule functions, not an `if` chain. `PairEvidence` carries the signals so no function takes more than three arguments.

**D3. Resolution repositories** (`chapter-implementer`, depends on D1, D2)
Touches: `apps/api/app/features/resolution/repositories/`, `apps/api/tests/features/resolution/repositories/`.
- Red happy: `test_neighbours_return_documents_of_nearest_assigned_members` (with cosine). `test_alias_lookup_finds_exact_normalised_match`. `test_edge_neighbourhood_maps_far_ends_to_documents`.
- Red negative: `test_neighbours_exclude_the_candidate_itself_and_unassigned_candidates`. `test_missing_embedding_returns_no_neighbours_without_error`. `test_non_canonical_locale_vectors_are_ignored`.
- Green: SQL over `candidate_embedding`, `document_member`, `discovery_candidate_edge`, tag scores and jurisdictions (LCA).
- Refactor candidates: share the vector-scan session setup with `search/repositories/vector_scan.py` through a port, not a copy.

**D4. Resolver service: plan and apply** (`chapter-implementer`, depends on D1, D2, D3)
Touches: `apps/api/app/features/resolution/{services/,dependencies.py,data/seed_v1.json}`, `apps/api/tests/features/resolution/services/`.
- Red happy: `test_close_alias_candidate_joins_existing_document_with_calibrated_confidence`. `test_unmatched_candidate_creates_singleton_document_and_alias`. `test_ambiguous_band_returns_an_adjudication_packet_of_at_most_five_documents`. `test_bridging_candidate_merges_two_documents_and_tombstones_the_loser`.
- Red negative: `test_candidate_below_the_floor_never_merges`. `test_cannot_link_siblings_end_in_two_documents`. `test_reapply_is_idempotent` (I12). `test_candidate_moves_only_when_it_beats_hysteresis`.
- Green: `CandidateResolver.plan` and `.apply`. Stable slug (never recomputed). The seed file starts from the D0 gold set.
- Refactor candidates: outcome handlers chosen by a dispatch map, not an `if` chain (three outcomes). A `ResolutionPlan` DTO. Check slug logic against `suggestions/domain/slugs.py`; share it through `app/shared`, not a cross-feature import.

**D5. Task queue and machine API** (`chapter-implementer`, depends on D4)
Touches: `apps/api/app/features/resolution/{controllers/,router.py,services/queue.py}`, `apps/api/app/schema/resolution/`, `apps/api/app/features/search/repositories/leased_queue.py` (the type variable only), one subscriber hook beside `search/services/translation_subscriber.py`, `apps/api/app/main.py` (router), machine-contract export baseline.
- Red happy: `test_embedding_completion_enqueues_one_open_task`. `test_claim_leases_a_packet`. `test_accept_verdict_applies_membership`. `test_enqueue_all_creates_one_task_per_candidate`.
- Red negative: `test_duplicate_enqueue_is_idempotent`. `test_expired_lease_cannot_complete`. `test_verdict_naming_a_document_outside_the_packet_is_rejected_with_no_state_change`. `test_missing_machine_key_is_forbidden`.
- Green: add `ResolutionTask` to `LeasedQueue`'s type variable. Machine routes `claim`, `complete` and `summary`. The verdict is a discriminated union (`accept`, `new`, `abstain`) validated with `TypeAdapter`.
- Refactor candidates: the settle step shares `task_settle` with the other queues. The subscriber port is defined where it is consumed, and a DI provider wires it.

**D6. Worker, LLM adapter and workflow** (`chapter-implementer`, depends on D5)
Touches: `apps/discovery-ingest/discovery_ingest/{resolution/,worker/resolve_batch.py,cli/resolve/}`, `apps/discovery-ingest/tests/`, `.github/workflows/discovery-resolve.yml`.
- Red happy: `test_batch_claims_packet_prompts_and_posts_accept_verdict`. `test_prompt_is_closed_set_and_versioned`.
- Red negative: `test_invalid_json_posts_abstain_and_changes_nothing`. `test_unknown_document_id_in_reply_posts_abstain`. `test_exhausted_neuron_budget_stops_before_the_next_claim`.
- Green: mirror `worker/embed_batch.py` and `discovery-embed.yml`. The schedule runs only when `DISCOVERY_RESOLVE_SCHEDULE=enabled`. The model comes from `RESOLVE_LLM_MODEL`. With it unset the worker abstains, and ambiguous candidates stay singletons.
- Refactor candidates: share budget reservation with the embed worker. One prompt builder per task kind through a registry (two kinds today, group added in D12).

**D7. Adjudicator probe** (`chief-of-staff`, depends on D0, D6)
Touches: probes folder, run ledger. Live, spends neurons inside the ledger cap.
- Run the probe on the gold set for at least two candidate models (the translation probe showed JSON validity varies a lot by model). Record valid-JSON rate, agreement with the gold labels, neurons per call and the projected neurons for the D0 band.
- Gate: pick a model only with valid JSON of at least 0.95 and agreement of at least 0.90. Otherwise leave `RESOLVE_LLM_MODEL` unset (abstain-only) and report.
- Set the floor and accept thresholds and write `calibration_v1.json` from the same data.

**D8. Document list cards and confidence discount** (`chapter-implementer`, depends on D1, D2)
Touches: `apps/api/app/features/documents/{controllers/,services/,repositories/,dependencies.py}`, `apps/api/app/schema/document/read.py`, `apps/api/tests/features/documents/`.
- Red happy: `test_two_member_document_shows_max_member_confidence_times_resolution_confidence`. `test_document_categories_are_the_union_of_member_scores`. `test_list_supports_category_filter_sort_and_paging`.
- Red negative: `test_singleton_document_card_equals_candidate_card` (I2). `test_discount_never_raises_confidence`. `test_tombstoned_and_memberless_documents_are_not_listed`.
- Green: aggregate over `document_member` joined to the existing completeness, tag-score and translation relations. Update the "only document write path" docstring in `documents/services/promotion.py`.
- Refactor candidates: do not copy `card_for`. Extract the shared card pieces into one module both features use, through the guards.

**D9. Document detail, members and redirects** (`chapter-implementer`, depends on D8)
Touches: `apps/api/app/features/documents/**`, `apps/api/app/schema/document/`, tests.
- Red happy: `test_detail_lifts_ingress_and_egress_to_documents_and_merges_duplicates`. `test_members_endpoint_lists_candidates_with_confidence_and_method`. `test_tombstoned_id_redirects_to_survivor_in_one_hop`.
- Red negative: `test_edge_between_two_members_of_one_document_is_not_a_self_requirement`. `test_unknown_id_is_404`. `test_merge_target_must_be_live`.
- Green: read-time lift from `discovery_candidate_edge` through `document_member`. `document_requirement` stays unpopulated (O-3).
- Refactor candidates: one neighbour-merge helper shared by ingress and egress.

**D10. Document search** (`chapter-implementer`, depends on D9)
Touches: `apps/api/app/features/search/{repositories/,domain/}`, `apps/api/app/features/documents/**`, `apps/api/tests/features/search/`.
- Red happy: `test_query_passport_finds_the_reisepass_document_through_the_alias_leg`. `test_two_matching_members_return_their_document_once`.
- Red negative: `test_adding_an_alias_leaves_candidate_text_hash_unchanged` (I4). `test_search_mode_and_cutoffs_match_the_candidate_search`.
- Green: member-level retrieval through the existing fused relation, grouped by document (best member wins), plus a lexical alias leg over `document_alias`.
- Refactor candidates: the documents feature takes the search planner through its own port and a DI provider, not by importing `candidates`.

**D11. Web: flagged resolved read path** (`chapter-implementer`, depends on D10)
Touches: `apps/web/src/features/documents/**`, web environment typing, `apps/web/src/features/candidates/` (only if the detail link needs it).
- Red happy: `renders cards from /api/v1/documents and links to /documents/:id when the source is resolved`. `shows group and variants on the detail page`.
- Red negative: `still calls /api/v1/candidates when the flag is unset` (regression guard). `rejects an unknown VITE_DOCUMENTS_SOURCE value at config parse`.
- Green: `documentsApi.ts` and `documentMapper.ts` pick the source from the flag. The rating badge uses the discounted confidence.
- Refactor candidates: remove the flag branching from components into one source selector.

**D12. Document groups** (`chapter-implementer`, depends on D6, D9)
Touches: `apps/api/app/features/resolution/**`, `apps/api/app/features/documents/**` (the group field), `apps/api/app/schema/document/`, `apps/discovery-ingest/discovery_ingest/resolution/group_prompt.py`, tests.
- Red happy: `test_three_identity_documents_land_in_one_group`. `test_cards_and_filter_expose_the_group`.
- Red negative: `test_dissimilar_document_stays_ungrouped`. `test_grouping_never_changes_membership`. `test_single_document_group_is_dissolved`.
- Green: groups from document centroids (mean of member vectors, exact scan over a few hundred documents) at a looser threshold than merging, with an LLM-proposed label through the `group` task kind. Auto-accepted with a confidence.
- Refactor candidates: share the closed-set check between candidate and group adjudication.

**D13. Shadow backfill and metrics** (`chief-of-staff`, depends on D7, D12)
Touches: probes folder, run ledger. Live.
- Enqueue every candidate, drain with capped workflow runs, then group. Report: pairwise precision and recall and B-cubed against the gold set, singleton share, orphans (I1, expect 0), the parity sample (I2), group coverage, neurons spent, database growth, list latency before and after.
- Stop rules: ledger cap, `DB_SOFT_LIMIT_BYTES`, `./ci.sh` untouched.

**D14. Cutover gate** (`chief-of-staff`, depends on D11, D13)
Touches: run ledger. Flips one build variable.
- Default thresholds (confirm after D0, O-5): gold-set merge precision at least 0.97, zero orphans, parity 100% on the sample, list latency within 20% of today.
- On pass, **ask you before the flip**, because it changes the public site. Then set `VITE_DOCUMENTS_SOURCE=resolved`, smoke-test the list, detail, search, the tombstone redirect and old `/candidates/:id` links. Rollback: set the variable back.
- On fail: leave `candidates`, report the misses, and stop.

**D15. Docs** (`chapter-implementer`, depends on D11, D12)
Touches: `docs/operations/document-resolution.md` (new runbook: queue, workflow, variables, thresholds, rollback), `docs/operations/candidate-view.md`, `docs/operations/discovery-layer.md`, `.plans/README.md`.
- Document checks: the runbook lists every variable the code reads. Negative: a link check fails on a dead link. No TDD, per the docs-only rule.

**R1. Release** (`chief-of-staff`, depends on D14, D15). Release chapter from the template: local gate on the loop head, push, one pull request into `main`, remote checks, merge. Tag only if the repository tags releases (O-6).

### Schedule

| ID | Chapter | Depends on | Batch | Execution |
| --- | --- | --- | ---: | --- |
| D0 | Baseline and gold set | none | 1 | chief |
| D1 | Schema and models | none | 1 | implementer |
| D2 | Pure domain | none | 1 | implementer |
| D3 | Repositories | D1, D2 | 2 | implementer |
| D8 | Document list cards | D1, D2 | 2 | implementer |
| D4 | Resolver service | D3 | 3 | implementer |
| D9 | Document detail | D8 | 3 | implementer |
| D5 | Queue and machine API | D4 | 4 | implementer |
| D10 | Document search | D9 | 4 | implementer |
| D6 | Worker and workflow | D5 | 5 | implementer |
| D11 | Web flagged path | D10 | 5 | implementer |
| D7 | Adjudicator probe | D0, D6 | 6 | chief |
| D12 | Groups | D6, D9 | 6 | implementer |
| D13 | Shadow backfill | D7, D12 | 7 | chief |
| D15 | Docs | D11, D12 | 7 | implementer |
| D14 | Cutover gate | D11, D13 | 8 | chief |
| R1 | Release | D14, D15 | 9 | chief |

- At most two implementers run at once. The workstation is shared with development, so the chief keeps compute capped and records that reason in the ledger.
- Disjoint paths per batch: B2 splits `features/resolution/repositories/` from `features/documents/`. B3 splits `features/resolution/services/` from `features/documents/`. B4 splits `features/resolution/` plus one line in `search/repositories/leased_queue.py` from `features/search/{repositories/retrieval,fusion,domain}`. B5 splits `apps/discovery-ingest` and the workflow from `apps/web`. B6 holds one code chapter and one live probe.
- Integration order follows the batch table. Critical path: D1, D3, D4, D5, D6, D7, D13, D14, R1.

### Decided

| ID | Decision | Reason |
| --- | --- | --- |
| D-1 | The canonical entity is the existing `document` table, extended. | It was built for this role, it is empty, and its endpoints, web route, categories and requirement edges exist. |
| D-2 | Documents are sibling types. Groups link them. | Your answer. Keeps "driving licence is not a passport" correct and merges high-precision. |
| D-3 | Auto-accept all proposals. No review queue. | Your answer. Safety nets are in gap 14. |
| D-4 | Resolution confidence discounts the card confidence as defined above. | Your answer: integrate into the current confidence score. |
| D-5 | Document scope is the LCA jurisdiction of its members. | Fits the existing jurisdiction path and keeps national documents at `DE`. |
| D-6 | Incremental assignment with hysteresis and tombstone redirects, never global re-clustering. | Stable ids. |
| D-7 | Retrieval uses existing German vectors over assigned members. No new vector table. | Avoids index bloat. Title-only vectors depend on D0 (O-2). |
| D-8 | Evidence: alias, title cosine, best-member cosine, category agreement, edge Jaccard, jurisdiction, URL overlap. The LLM sees only the ambiguous band, with at most five documents or "none", temperature 0, JSON output. | Precision with a bounded cost. |
| D-9 | The confidence is calibrated against the gold set and stores `calibration_version`. | A number that means the measured precision. |
| D-10 | Dedicated leased queue `resolution_task`, enqueued on embedding completion, drained by `discovery-resolve.yml`. | Matches the embedding and translation queues. |
| D-11 | Title, description and translations read through the representative member (best rating, then mentions, then id). | No new translation work. |
| D-12 | Aliases serve search through their own leg and never enter embeddings. | Prevents the feedback loop (I4). |
| D-13 | The public switch is the build variable `VITE_DOCUMENTS_SOURCE`, default `candidates`. Rollback is the same variable. | Instant, no data rollback. |
| D-14 | Out of scope: knowledge graph, person-level resolution, ontology learning, review UI, changes to `llm_extract`, retiring `/candidates`, populating `document_requirement`. | Your answers and gap 1. |

### Open

| ID | Question | Owner | Blocks | Default |
| --- | --- | --- | --- | --- |
| O-1 | Confirm about 100 hard pairs of the gold set. With auto-accept, this is the only human check on quality. | You | D14 sign-off | LLM-pre-labelled set, reported as "unverified". D14 asks you either way. |
| O-2 | Are title-only vectors needed? | D0 | none | No. Needed only if recall at k=10 on gold pairs is below 0.90. Then a follow-up chapter adds a small exact-scan table. |
| O-3 | Populate `document_requirement` from lifted edges? | You | none | No. Read-time lift only. |
| O-4 | An operator pin or split command for a bad merge. | You | none | Deferred. Revisit if D13 shows misses or users report one. |
| O-5 | Cutover thresholds in D14. | D0 numbers | D14 | The defaults in D14. |
| O-6 | Does R1 tag a release? | Chief | R1 | Follow repository practice. |

## Verification

- Per chapter: the narrow pytest or vitest command for its new tests, then `./ci.sh` on the chapter branch with the loop merged in. Ruff, mypy, the migration round trip and the layering guards run inside it.
- Red phase: run both new tests and confirm both fail for the stated reason before any production code.
- After D8 to D10: export OpenAPI and check the diff is additive (I6). Then `GET /api/v1/documents?q=passport` on a seeded database returns the Reisepass document once.
- D13 and D14 produce the end-to-end evidence: metrics against the gold set, orphan count, parity sample, and the smoke test of the flipped site.

## After approval

1. Save this file as `.plans/document-resolution/plan.md`. Plan-only docs may go straight to `main` under the existing note. Confirm before committing.
2. Run `work-package-create` on it. It writes `00-architecture.md`, `01-rollout.md`, `gaps-and-decisions.md`, `run-ledger.md` and `chapters/` and stops for your confirmation. No chapter runs before that.
3. Run the package with `/chief-of-staff @.plans/document-resolution`.
