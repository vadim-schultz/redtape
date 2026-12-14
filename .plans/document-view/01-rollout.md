# Document view - rollout

The chief of staff schedules the chapters by their `depends_on` and `touches`. It integrates each chapter into `feat/document-view` with `git merge --no-ff`, in the integration order below. Batch order is a plan, not a queue: a chapter starts when its dependencies are integrated.

**Loop settings**

- Release branch: `main`. Loop branch: `feat/document-view`. Loop worktree: `/mnt/projects/redtape-wt/document-view`.
- Local gate: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. `ci.sh` takes no argument. It starts Docker Compose for the database. The lock serialises every gate in the repository.
- At most four implementers run at once (O-2, raised from two on 2026-12-11). The workstation is shared with development. The chief of staff records any change in the run ledger.
- Chapters K0, K3L, R1 and P1 run under `execution: chief-of-staff`. L4 has a chief measurement before its implementer starts. K4 and K5 wait for their gold-set steps (C-12).
- Probe environment: `~/.config/redtape/probe.env` is sourced only inside the one command that reads production. Its values are never printed. It never enters `ci.sh` or pytest.
- Package registries: check `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` and `NPM_CONFIG_REGISTRY` before the first install. If a corporate registry is set and does not answer, use the public registry and name the fallback in the ledger.
- Lock files: no chapter changes `apps/api/uv.lock`, `apps/discovery-ingest/uv.lock` or `apps/web/package-lock.json` (I8). A gate that rewrites `apps/web/package-lock.json` is reverted with `git checkout --` before any commit. This happened in document-resolution's baseline gate.

**Loop bootstrap**

The chief of staff runs these steps once, before batch 1.

1. Confirm that this package is on `main` (O-1).
2. Run `git fetch origin`. Do not switch branches in `/mnt/projects/redtape`. It holds uncommitted work from another session.
3. Run `git worktree add -b feat/document-view /mnt/projects/redtape-wt/document-view origin/main`. Skip this step when the branch exists.
4. In each fresh worktree, run `cd apps/api && uv venv`.
5. Record in the ledger: the SHA-256 of `apps/web/src/test/contract/openapi.schemas.json` at `main`, the database size against `DB_SOFT_LIMIT_BYTES`, and the candidate and document counts. These are the baselines for I2, I5 and I6.

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Touches |
| --- | --- | --- | ---: | --- |
| V1 | [Document detail: parity fields](chapters/V1-document-detail-parity.md) | none | 1 | `apps/api/app/schema/document/`, `apps/api/app/features/documents/services/document_read.py`, `apps/api/app/features/documents/services/documents.py`, `apps/api/tests/features/documents/test_document_detail_parity.py`, `apps/api/tests/layout_ast.py`, `apps/api/tests/test_feature_layout.py`, `apps/api/app/features/documents/dependencies.py`, `apps/api/app/features/documents/repository.py`, `apps/api/tests/test_document_jurisdiction_path.py` |
| V4 | [Shared card kit (moves first)](chapters/V4-shared-card-kit.md) | none | 1 | `apps/web/src/components/data-display/`, `apps/web/src/features/candidates/components/CandidateDetailView/`, `apps/web/src/features/candidates/components/DocumentTranslationSection/`, `apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.tsx`, `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx`, `apps/web/src/features/documents/components/RatingBadgeView/`, `apps/web/src/features/documents/utils/`, `apps/web/src/utils/`, `apps/web/src/architecture.test.ts` |
| L1 | [Card translation text in the database](chapters/L1-card-translation-columns.md) | none | 1 | `apps/api/app/models/translation.py`, `apps/api/alembic/versions/`, `apps/api/app/features/translation/`, `apps/api/scripts/`, `apps/api/tests/features/translation/test_card_translation_columns.py`, `apps/api/tests/scripts/test_backfill_translation_text.py`, `.plans/features-layering/inventory.md` |
| K0 | [Category coverage measurement](chapters/K0-category-measurement.md) | none | 1 | none |
| K3 | [Category gold set tooling](chapters/K3-category-gold-tooling.md) | none | 1 | `apps/discovery-ingest/discovery_ingest/extract/llm/evaluation/`, `apps/discovery-ingest/tests/test_category_gold_metrics.py` |
| V2 | [Document detail: members, sources, captures](chapters/V2-document-members-sources.md) | V1 | 2 | `apps/api/app/features/documents/services/documents.py`, `apps/api/app/features/documents/services/document_links.py`, `apps/api/app/features/documents/dependencies.py`, `apps/api/app/schema/document/`, `apps/api/tests/features/documents/test_document_detail_members.py` |
| V2b | [Document neighbour procedure titles](chapters/V2b-document-neighbour-procedure.md) | V2 | 2 | `apps/api/app/features/documents/repository.py`, `apps/api/app/features/documents/domain/neighbours.py`, `apps/api/app/features/documents/services/document_links.py`, `apps/api/app/schema/document/neighbours.py`, `apps/api/tests/features/documents/test_document_neighbour_procedure.py`, `apps/api/tests/features/documents/test_document_detail_lift.py` |
| S1 | [Summary composer and quality check](chapters/S1-summary-composer.md) | V1 | 2 | `apps/api/app/features/documents/domain/`, `apps/api/app/shared/card/`, `apps/api/tests/features/documents/test_document_summary.py`, `.plans/features-layering/inventory.md` |
| S1b | [Summary card wiring](chapters/S1b-summary-card-wiring.md) | S1 | 3 | `apps/api/app/features/documents/domain/card.py`, `apps/api/app/features/documents/services/document_cards.py`, `apps/api/app/features/documents/repository.py`, `apps/api/app/features/documents/dependencies.py`, `apps/api/tests/features/documents/test_document_summary_wiring.py`, `apps/api/tests/features/documents/test_document_card.py` |
| L5a | [Machine notes out, disclaimer in](chapters/L5a-machine-notes-disclaimer.md) | V4 | 2 | `apps/web/src/i18n/fallback/`, `apps/web/src/components/data-display/TranslationPopover/TranslationBody.tsx`, `apps/web/src/components/data-display/DocumentTranslationSection/DocumentReady.tsx`, `apps/web/src/components/data-display/DocumentTranslationSection/DocumentStateNote.tsx`, `apps/web/src/components/layout/AppLayout.tsx`, `apps/web/src/components/layout/MachineTranslationDisclaimer.tsx`, `apps/api/scripts/seed_data/translations/`, `apps/web/src/components/data-display/DocumentTranslationSection/DocumentTranslationSection.test.tsx`, `apps/web/src/components/data-display/TranslationPopover/TranslationPopover.test.tsx`, `apps/web/src/components/layout/AppLayout.test.tsx` |
| K1 | [Page-level categories](chapters/K1-page-level-categories.md) | K0, L1 | 2 | `apps/discovery-ingest/discovery_ingest/extract/llm/`, `apps/api/app/features/discovery/`, `apps/api/app/models/discovery/`, `apps/api/app/schema/discovery/candidates.py`, `apps/api/alembic/versions/`, `apps/discovery-ingest/discovery_ingest/worker/llm_steps.py`, `apps/discovery-ingest/discovery_ingest/worker/llm_extract.py`, `apps/discovery-ingest/discovery_ingest/client/candidates_api.py`, `apps/discovery-ingest/tests/llm_worker_fakes.py`, `apps/discovery-ingest/discovery_ingest/mentions.py`, `apps/api/tests/features/discovery/test_page_level_categories.py`, `apps/discovery-ingest/tests/test_page_level_categories.py`, `apps/api/tests/fixtures/discovery_machine_contract.json`, `apps/discovery-ingest/tests/test_api_contract.py`, `apps/api/scripts/export_machine_contract.py`, `.plans/features-layering/inventory.md` |
| K2 | [PVOG crosswalk backfill script](chapters/K2-pvog-crosswalk-backfill.md) | K0 | 2 | `apps/api/scripts/`, `apps/discovery-ingest/discovery_ingest/pvog/`, `apps/api/tests/scripts/test_pvog_crosswalk_backfill.py` |
| K3L | [Category gold labels and review](chapters/K3L-category-gold-labels.md) | K3 | 2 | `.plans/document-view/probes/` |
| V3 | [Related documents endpoint](chapters/V3-related-documents.md) | V2 | 3 | `apps/api/app/features/documents/controllers/documents.py`, `apps/api/app/features/documents/services/document_related.py`, `apps/api/app/features/documents/repository.py` (new class `DocumentRelatedRepository` only), `apps/api/app/features/documents/dependencies.py`, `apps/api/app/schema/document/related.py`, `apps/api/tests/features/documents/test_document_related.py`, `apps/api/app/features/resolution/repositories/groups.py` (public rename of `_centroids` only), `.plans/features-layering/inventory.md` |
| L2 | [Inline localized text in the API](chapters/L2-inline-localized-text.md) | L1, V2 | 3 | `apps/api/app/features/candidates/domain/card_builder.py`, `apps/api/app/features/candidates/services/card_context.py`, `apps/api/app/features/documents/services/document_cards.py`, `apps/api/app/features/documents/domain/card.py`, `apps/api/app/schema/document/read.py`, `apps/api/app/schema/candidate/`, `apps/api/tests/features/translation/test_card_localized_text.py`, `apps/api/app/features/candidates/repositories/translations.py`, `apps/api/app/features/documents/services/document_read.py`, `apps/api/tests/test_candidates_translation_api.py`, `apps/web/src/features/candidates/types/index.ts`, `apps/web/src/test/contract/contract.test.ts` |
| K2b | [PVOG path-aware category backfill](chapters/K2b-pvog-path-aware-backfill.md) | K2 | follow-up | `apps/api/scripts/`, `apps/api/tests/scripts/test_pvog_crosswalk_backfill.py` |
| K2c | [Named rollback for the PVOG backfill apply](chapters/K2c-pvog-backfill-rollback.md) | K2b | follow-up | `apps/api/scripts/`, `apps/api/tests/scripts/`, `apps/api/alembic/versions/` |
| K2d | [Match the PVOG parent by its contract prefix](chapters/K2d-pvog-parent-prefix.md) | K2b | follow-up | `apps/api/scripts/pvog_source_path.py`, `apps/api/tests/scripts/test_pvog_source_path.py` (new), `apps/discovery-ingest/discovery_ingest/pvog/category_mapping.py`, `apps/discovery-ingest/tests/test_machine_crosswalk.py` (harvest gate, widened 2026-12-12) |
| L2b | [One language per served pair](chapters/L2b-served-text-pairs.md) | L2, S1b | follow-up | `apps/api/app/features/candidates/domain/card_builder.py`, `apps/api/app/features/candidates/domain/links.py`, `apps/api/app/features/candidates/services/card_context.py`, `apps/api/app/features/candidates/repositories/translations.py`, `apps/api/app/features/documents/domain/card.py`, `apps/api/app/features/documents/services/document_cards.py`, `apps/api/app/features/documents/services/document_read.py`, `apps/api/app/schema/candidate/`, `apps/api/app/schema/document/read.py`, `apps/api/tests/features/translation/test_card_localized_text.py`, `apps/api/tests/test_candidates_public_api.py` |
| L2d | [One language in the document detail and neighbours](chapters/L2d-document-one-language.md) | L2c | follow-up | `apps/api/app/features/documents/services/document_read.py`, `apps/api/app/features/documents/services/document_links.py`, `apps/api/app/features/documents/domain/neighbours.py`, `apps/api/app/schema/document/read.py`, `apps/api/app/schema/document/neighbours.py`, `apps/api/tests/features/documents/test_document_one_language.py`, `apps/api/tests/features/documents/test_document_neighbour_procedure.py` (fixture only) |
| L2e | [One language in the document detail and card](chapters/L2e-document-detail-one-language.md) | L2d | follow-up | `apps/api/app/features/documents/services/document_cards.py`, `apps/api/app/features/documents/domain/card.py`, `apps/api/app/features/documents/services/documents.py`, `apps/api/app/features/documents/services/document_read.py`, `apps/api/app/features/documents/services/document_links.py` (member titles, widened 2026-12-11), `apps/api/app/schema/document/read.py`, `apps/api/tests/features/documents/test_document_one_language.py` |
| L2f | [One language in the document list and the members](chapters/L2f-document-list-and-members-one-language.md) | L2e | follow-up | `apps/api/app/features/documents/services/document_cards.py`, `apps/api/app/features/documents/services/documents.py`, `apps/api/app/features/documents/services/document_read.py`, `apps/api/app/features/documents/services/document_links.py`, `apps/api/app/features/documents/domain/card.py`, `apps/api/app/features/documents/repository.py`, `apps/api/app/schema/document/read.py`, `apps/api/tests/features/documents/test_document_one_language.py`, `apps/api/tests/features/documents/test_document_list_cards.py`, `apps/api/tests/features/documents/test_document_detail_parity.py`, `apps/api/tests/features/documents/test_document_group_filter.py`, `apps/api/app/schema/document/members.py` and `apps/api/tests/features/documents/test_document_detail_members.py` (member `text_locale`, Loop 4, 2026-12-13) |
| L2c | [One language per response](chapters/L2c-one-language-per-response.md) | L2b | follow-up | `apps/api/app/features/candidates/domain/card_builder.py`, `apps/api/app/features/candidates/domain/links.py`, `apps/api/app/features/candidates/services/card_context.py`, `apps/api/app/features/documents/domain/card.py`, `apps/api/app/features/documents/services/document_cards.py`, `apps/api/app/features/documents/services/document_read.py`, `apps/api/app/schema/candidate/`, `apps/api/app/schema/document/read.py`, `apps/api/tests/features/translation/test_card_localized_text.py`, `apps/api/tests/test_candidates_public_api.py` |
| S2 | [LLM summary synthesis](chapters/S2-llm-summary-synthesis.md) | S1, K1 | 3 | `apps/api/app/features/resolution/`, `apps/discovery-ingest/discovery_ingest/resolution/`, `apps/api/alembic/versions/`, `apps/api/tests/features/resolution/test_document_summary_synthesis.py`, `apps/discovery-ingest/tests/test_summary_synthesis.py`, `.plans/features-layering/inventory.md` |
| S2b | [Summary task, store and dispatch](chapters/S2b-summary-api-and-dispatch.md) | S2 | follow-up | `apps/api/app/models/document.py`, `apps/api/app/models/resolution.py`, `apps/api/app/schema/resolution/machine.py`, `apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py`, `apps/api/app/features/resolution/`, `apps/api/alembic/versions/`, `apps/api/tests/features/resolution/test_document_summary_synthesis.py` |
| S2c | [Summary worker dispatch](chapters/S2c-summary-worker-dispatch.md) | S2b | follow-up | `apps/discovery-ingest/discovery_ingest/worker/resolve_batch.py`, `apps/discovery-ingest/discovery_ingest/resolution/models.py`, `apps/discovery-ingest/discovery_ingest/resolution/api.py`, `apps/discovery-ingest/discovery_ingest/resolution/run.py`, `apps/discovery-ingest/tests/test_summary_dispatch.py` |
| V5 | [Document page rebuild](chapters/V5-document-page.md) | V1, V2, V4 | 3 | `apps/web/src/features/documents/components/DocumentDetailView/`, `apps/web/src/features/documents/containers/DocumentDetailPage.tsx`, `apps/web/src/features/documents/types/index.ts`, `apps/web/src/features/documents/services/documentMapper.ts`, `apps/web/src/components/data-display/DocumentTranslationSection/`, `apps/web/src/i18n/fallback/`, `apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailContent.tsx` (widened 2026-12-11, see C-7), `apps/web/src/features/documents/containers/DocumentDetailPage.sections.test.tsx` (new), `apps/api/scripts/seed_data/translations/` (seed mirror, widened 2026-12-12) |
| V6 | [Related documents and aliases UI](chapters/V6-related-aliases-ui.md) | V3, V5 | 4 | `apps/web/src/features/documents/components/DocumentDetailView/RelatedDocumentsSection.tsx`, `apps/web/src/features/documents/components/DocumentDetailView/AliasChips.tsx`, `apps/web/src/features/documents/components/DocumentDetailView/DocumentDetailContent.tsx`, `apps/web/src/features/documents/hooks/useDocumentRelatedQuery.ts`, `apps/web/src/features/documents/services/documentsApi.ts`, `apps/web/src/i18n/fallback/`, `apps/api/scripts/seed_data/translations/` (i18n mirror, 2026-12-13), `apps/web/src/features/documents/types/index.ts` and `apps/web/src/features/documents/services/documentMapper.ts` (aliases on the detail, 2026-12-13) |
| L3 | [Document-level translation](chapters/L3-document-translation.md) | L1, S2 | 4 | `apps/api/app/features/translation/`, `apps/api/app/models/translation.py`, `apps/api/alembic/versions/`, `apps/discovery-ingest/discovery_ingest/translation/`, `apps/api/tests/features/translation/test_document_translation_units.py`, `apps/discovery-ingest/tests/test_translation_document_unit.py`, `.plans/features-layering/inventory.md`, `apps/api/app/schema/translation/machine.py`, `apps/discovery-ingest/discovery_ingest/translation_models.py`, `apps/api/tests/fixtures/discovery_machine_contract.json` (chief regenerates), `apps/api/app/features/resolution/services/queue.py`, `apps/api/app/features/resolution/services/documents.py`, `apps/discovery-ingest/discovery_ingest/worker/translate_group.py`, `apps/discovery-ingest/discovery_ingest/worker/translate_settle.py`, `apps/api/app/features/search/repositories/leased_queue.py` (nullable `candidate_id` type, 2026-12-13), `apps/api/app/features/fair_selection/domain/pipelines.py` (same), `apps/api/tests/test_translation_migration.py` (index pin, 2026-12-13), `apps/api/app/features/metrics/repository.py` (nullable-column annotation, 2026-12-13) (touches widened 2026-12-12) |
| L5b | [Translation button out, inline text in](chapters/L5b-translation-button-inline.md) | L2, V4, L5a | 4 | `apps/web/src/components/data-display/TranslationPopover/`, `apps/web/src/hooks/useTranslations.ts`, `apps/web/src/services/translationsApi.ts`, `apps/web/src/features/candidates/components/CandidateDetailView/CandidateHeader.tsx`, `apps/web/src/features/documents/components/DocumentDetailView/DocumentHeader.tsx`, `apps/web/src/features/documents/components/DocumentDetailView/DocumentSummaryCard.tsx`, `apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx`, `apps/web/src/components/data-display/DocumentTranslationSection/`, `apps/web/src/i18n/fallback/` |
| K4 | [Calibrated per-code confidence](chapters/K4-calibrated-confidence.md) | K1, K3L | 4 | `apps/discovery-ingest/discovery_ingest/extract/llm/`, `apps/api/app/features/discovery/domain/`, `apps/discovery-ingest/tests/test_calibrated_confidence.py`, `apps/api/tests/features/discovery/test_calibrated_threshold.py`, `.plans/features-layering/inventory.md` |
| L4 | [Evidence text translation](chapters/L4-evidence-translation.md) | L2, L3 | 5 | `apps/api/app/features/translation/`, `apps/api/app/features/candidates/domain/links.py`, `apps/api/app/schema/candidate/`, `apps/discovery-ingest/discovery_ingest/translation/`, `apps/api/tests/features/translation/test_evidence_translation.py` |
| L5c | [Contents load by default for non-German readers](chapters/L5c-contents-load-for-non-german.md) | L5b | follow-up | `apps/web/src/features/candidates/components/CandidateDetailView/CandidateDetailContent.tsx`, `apps/web/src/features/candidates/components/CandidateDetailView/CandidateDetailContent.test.tsx`, `apps/web/src/features/candidates/containers/CandidateDetailPage.test.tsx`, `apps/web/src/components/data-display/DocumentTranslationSection/` |
| L5d | [Headers carry the text's language](chapters/L5d-header-text-locale.md) | L5b, V5 | follow-up | `apps/web/src/components/data-display/EntityHeader.tsx`, `apps/web/src/features/candidates/components/CandidateDetailView/CandidateHeader.tsx`, `apps/web/src/features/documents/components/DocumentDetailView/DocumentHeader.tsx`, `apps/web/src/features/documents/components/DocumentDetailView/DocumentSummaryCard.tsx`, `apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx`, `apps/web/src/features/documents/types/index.ts`, `apps/web/src/features/documents/services/documentMapper.ts`, `apps/web/src/features/documents/components/RatingBadgeView/index.ts` (alias deleted, 2026-12-13), and two colocated test files (2026-12-13) |
| L5e | [Remove the popover's i18n keys](chapters/L5e-remove-popover-keys.md) | L5b | follow-up | `apps/web/src/i18n/fallback/`, `apps/api/scripts/seed_data/translations/` |
| L4b | [Evidence write path](chapters/L4b-evidence-write-path.md) | L4 | 5b | `apps/api/app/features/translation/domain/subject.py`, `apps/api/app/features/translation/services/`, `apps/api/app/features/translation/controllers/`, `apps/api/app/features/translation/repositories/`, `apps/api/app/models/translation.py`, `apps/api/alembic/versions/`, `apps/api/app/schema/translation/machine.py`, `apps/discovery-ingest/discovery_ingest/translation/`, `apps/discovery-ingest/discovery_ingest/translation_models.py`, `apps/api/tests/features/translation/test_evidence_write.py`, `apps/discovery-ingest/tests/test_translation_evidence_unit.py`, `apps/api/tests/test_translation_migration.py` (the index pin only) |
| L6 | [Locale-switch completeness](chapters/L6-locale-switch.md) | V5, L5b | 5 | `apps/web/src/app/queryKeys.ts`, `apps/web/src/architecture.test.ts`, `apps/web/src/features/documents/hooks/useDocumentDetailQuery.ts`, `apps/web/src/features/candidates/hooks/`, `apps/web/src/features/auth/hooks/useMe.ts` and `apps/web/src/features/suggestions/hooks/useSuggestionDetailQuery.ts` (locale in their keys, 2026-12-13) |
| K5 | [Prompt or model change (conditional)](chapters/K5-prompt-or-model.md) | K4 | 5 | `apps/discovery-ingest/discovery_ingest/extract/llm/`, `apps/discovery-ingest/tests/test_category_model_choice.py` |
| D1 | [Operations docs](chapters/D1-operations-docs.md) | V5, V6, S2, L4, L4b, L5b, L6, K2, K4, V5b, S1d, O9 | 6 | `docs/operations/candidate-view.md`, `docs/operations/document-resolution.md`, `docs/operations/translation-engines.md`, `docs/operations/locales.md`, `.plans/README.md` |
| N1 | [No hard daily neuron ceiling](chapters/N1-neuron-ceiling.md) | L4b, K4 (starts after L4b and K4 integrate: shared touches in `translation/` and `features/discovery/domain/`) | 6a | see the chapter |
| S1c | [Rung 1 provenance](chapters/S1c-rung-1-provenance.md) | S1b | 6b | `apps/api/app/features/documents/domain/card.py`, `domain/summary.py`, `repository.py`, `tests/features/documents/test_document_card.py`, `test_document_summary.py` |
| S1e | [Sentence fragment rule](chapters/S1e-sentence-fragment-rule.md) | S1b | 6b | `apps/api/app/features/documents/domain/sentence.py` (new), `dependencies.py`, `tests/features/documents/test_document_sentence.py` (new) |
| V5b | [Document header parity](chapters/V5b-document-header-parity.md) | V5 | 6b | `apps/web/src/features/documents/components/DocumentDetailView/`, `containers/DocumentDetailPage.tsx`, `apps/web/src/i18n/fallback/` |
| O9 | [Translation model default](chapters/O9-default-llm-model.md) | none | 6b | `apps/discovery-ingest/discovery_ingest/translation/adapters/cloudflare_llm.py`, `apps/discovery-ingest/discovery_ingest/translation/settings.py`, `apps/discovery-ingest/tests/test_translation_model_default.py` |
| S1d | [Split the size-heavy document modules](chapters/S1d-document-module-split.md) | S1c, S1e | 6c | `apps/api/app/features/documents/domain/`, `services/document_cards.py`, `dependencies.py`, `tests/features/documents/`, inventory |
| R1 | [Release](chapters/R1-release.md) | D1, K5, K2c | 7 | none |
| P1 | [Post-release live steps](chapters/P1-post-release-live.md) | R1 | 8 | none |

Each batch holds chapters whose `Touches` paths do not overlap. Three kinds of shared file are exempt from that check, as C-6 and C-3 state: the inventory, the i18n bundles, and the alembic head chain (which is sequenced by `depends_on`). The disjointness check for each batch is in the next section.

## Parallel batches

- Batch 1: V1, V4, L1, K0, K3. V1 writes the documents service, its test and the layout test. V4 writes the web. L1 writes the translation model, the translation feature and the backfill script. K0 writes nothing. K3 writes the evaluation tree. No path is shared. At most two run at once (C-11).
- Batch 2: V2, V2b, S1, L5a, K1, K2, K3L. V2 writes the document services and schema. V2b writes `repository.py`, the lifted-edge domain type and the neighbour schema, after V2 integrates. S1 writes the documents domain and the shared card. L5a writes the web i18n and the translation body. K1 writes extraction, the discovery feature and the migration. K2 writes the scripts and the PVOG tree. K3L writes the probe folder. The paths are disjoint, except the inventory and the i18n bundles (exempt). Two exceptions: V2b and S1 both touch `documents/domain/`, so S1 starts only after V2b integrates. Concurrency stays at two implementers (O-2), so the rest of batch 2 waits for slots.
- Batch 3: S1b, V3, L2, S2, V5. S1b runs first and alone, after S1 integrates, because it overlaps L2 (`document_cards.py` and `card.py`) and V3 (`dependencies.py`). L2 and V3 start after S1b integrates. V3 writes new files and the documents controller. L2 writes the card builders and `schema/document/read.py`. S2 writes resolution and its migration. V5 writes the web. V3 and L2 split `schema/document/` by file (C-8). No path is shared.
- Batch 4: V6, L3, L5b, K4. V6 writes the document detail content and its new components. L3 writes the translation feature and its migration. L5b writes the headers and removes the popover. K4 writes extraction and the discovery domain. V6 and L5b split the document page by file (C-7). No path is shared.
- Batch 5: L4, L6, K5. L4 writes the translation feature and the candidate links. L6 writes the query keys and the architecture test. K5 writes extraction. No path is shared.
- Batch 6b (added 2026-12-14): S1c, S1e, V5b and O9 touch disjoint paths, and none of them touches the paths of L4 or K4. S1c and V5b start first, because L4 and K4 hold two of the four slots. S1e and O9 start when a slot frees. S1c and S1e both come after S1b, which is integrated.
- Batch 6c (added 2026-12-14): S1d runs alone, after S1c and S1e integrate. It moves the modules they edit. It is a refactor with no new test.
- Batch 6a (N1): starts after L4 and K4 integrate, because its touches overlap theirs. K5 starts once K4 integrates (D-20).
- Batch 6: D1. Runs alone. It writes docs and the README index. D1 also waits for V5b, S1d and O9.
- Batch 7: R1. Runs alone. Chief of staff only.
- Batch 8: P1. Runs alone. Chief of staff only, with live steps.

## Integration order

1. V1 - Document detail: parity fields
2. L1 - Card translation text in the database
3. K0 - Category coverage measurement (chief, read-only)
4. V4 - Shared card kit
5. K3 - Category gold set tooling
6. V2 - Document detail: members, sources, captures
6a. V2b - Document neighbour procedure titles (S1 starts after this)
7. S1 - Summary composer and quality check
7a. S1b - Summary card wiring (before L2 and V3)
8. L5a - Machine notes out, disclaimer in
9. K1 - Page-level categories
10. K2 - PVOG crosswalk backfill script
11. K3L - Category gold labels and review (chief, then owner)
12. V3 - Related documents endpoint
13. L2 - Inline localized text in the API
14. S2 - LLM summary synthesis
15. V5 - Document page rebuild
16. V6 - Related documents and aliases UI
17. L3 - Document-level translation
18. L5b - Translation button out, inline text in
19. K4 - Calibrated per-code confidence
20. L4 - Evidence text translation
21. L6 - Locale-switch completeness
22. K5 - Prompt or model change (only if run)
23. D1 - Operations docs
24. R1 - Release (chief of staff)
25. P1 - Post-release live steps (chief of staff)

Deploy order (K1, data-design finding 4): the API route `POST /candidates/procedure-categories` ships before any ingest worker that posts to it. A 404 from the route fails the task permanently, because only 5xx is retryable. R1 and P1 deploy the API first.

Added 2026-12-14. These chapters integrate before D1, in this order: S1c, S1e, S1d, V5b, O9. Then N1 (after L4 and K4) and K5 (after K4). The owner's answers are in D-19 to D-23 of `gaps-and-decisions.md`.

Integration may be serial even when implementation ran in parallel. The chief of staff merges each chapter with `git merge --no-ff`, runs the loop gate after each merge, and regenerates the OpenAPI snapshot when the merged API changed (C-6, O-5).

## Critical path

V1 -> V2 -> L2 -> L5b -> L6 -> D1 -> R1 -> P1

The category chain runs beside it: K0 -> K1 -> K4 -> K5 -> R1, and K4 also feeds D1 directly. K3 and K3L feed K4. K4 is not on the longest chain by batch count. A slow owner review in K3L can still push K4 past L6, and then K4 sets the start of D1. The chief of staff starts K3L as early as its batch allows, so the owner review runs while the document chain runs.

## Per-chapter gate

A chapter passes the gate when all of the following are true:

1. The red tests are committed and fail for the stated reason. The failure is missing behavior, not a typo or a setup error. For a happy and a negative path, both fail.
2. The narrow verification command in the chapter passes on the chapter branch.
3. The local gate, `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`, passes on the chapter branch with the loop branch merged in.
4. The refactor report is filled in. It states what the pass changed, or it states why no change was needed.
5. The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`. The local gate passes on the loop branch.

Chapters do not push and get no remote CI. The release chapter, R1, runs remote CI once, on the pull request into `main`.

## Final gate

The loop branch must meet these conditions before the release pull request opens.

- Every implementable chapter is integrated into the loop branch. Each one has a recorded result in the run ledger.
- The local gate passes on the loop branch head.
- The OpenAPI diff against the baseline is additive (I6 of the document-resolution rollout). Exception, D-13: the L3 change is not additive. The owner accepted it on 2026-12-14. Discovery-ingest deploys before the API for that change, and the K1 route order still applies. The web default stays `documents`, as PR 480 set it. Rollback sets `VITE_DOCUMENTS_SOURCE` to `candidates`.
- The extraction gold gate holds on the 20 gold pages (I5): the grounded rate and the tag precision do not drop.
- The category gate is recorded: K3L precision and recall, or the "unverified" default in O-3.
- The database size is recorded against `DB_SOFT_LIMIT_BYTES` (I6).

R1 runs this gate once. The chief of staff executes it. No implementer runs it.
