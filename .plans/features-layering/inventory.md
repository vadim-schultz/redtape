# Features layering inventory

Chapter C1 output. One row for each of the 417 Python modules under `apps/api/app/features`. Paths in this file are relative to that folder. Rows are sorted by module path.

## Rules

- Layer: decided by what the module does (00-architecture.md). A module with litestar imports is a controller, guard or query provider. A module that builds SQL is a repository. A module that calls an external client is an adapter. A pure value or rule is `domain`. The rest is `service`.
- Units: a layer with two or more units in one folder becomes a plural package (D2). A single unit keeps the singular module. `domain/` and `adapters/` are always packages (00-architecture.md).
- Names: a unit inside a plural package drops its layer suffix, for example `candidate_service.py` becomes `services/candidate.py`. A unit named only by its layer takes the feature name.
- Owner: the feature chapter (D18). Discovery splits over F11 to F14: repositories to F11, controllers and `dependencies.py` to F12, services to F13, the rest and `flow/` to F14. `features/__init__.py` belongs to no feature; F14 owns it.
- Over 100 lines: the O2 default applies. A module splits when it mixes layers or holds more than one independent type, and the split is in the table below. Otherwise it stays, with the reason.

## Modules

| Module | Layer | Target | Owner | Lines | Over 100 |
| --- | --- | --- | --- | --- | --- |
| `__init__.py` | init | `__init__.py` | F14 | 1 | no |
| `auth/__init__.py` | init | `auth/__init__.py` | F04 | 1 | no |
| `auth/controllers/auth.py` | controller | `auth/controllers/auth.py` | F04 | 20 | no |
| `auth/dependencies.py` | dependencies | `auth/dependencies.py`, `auth/services/principal.py` | F04 | 137 | yes |
| `auth/controllers/guard_session.py` | controller | `auth/controllers/guard_session.py` | F04 | 47 | no |
| `auth/controllers/guards.py` | controller | `auth/controllers/guards.py` | F04 | 33 | no |
| `auth/domain/claims.py` | domain | `auth/domain/claims.py`, `auth/adapters/jwt.py` | F04 | 62 | no |
| `auth/domain/principal.py` | domain | `auth/domain/principal.py` | F04 | 45 | no |
| `auth/repository.py` | repository | `auth/repository.py` | F04 | 73 | no |
| `auth/router.py` | router | `auth/router.py` | F04 | 15 | no |
| `auth/services/users.py` | service | `auth/services/users.py`, `auth/services/api_keys.py` | F04 | 59 | no |
| `candidates/__init__.py` | init | `candidates/__init__.py` | F08 | 1 | no |
| `candidates/domain/card_builder.py` | domain | `candidates/domain/card_builder.py` | F08 | 78 | no |
| `candidates/controller.py` | controller | `candidates/controller.py` | F08 | 125 | yes |
| `candidates/dependencies.py` | dependencies | `candidates/dependencies.py` | F08 | 86 | no |
| `candidates/domain/detail.py` | domain | `candidates/domain/detail.py` | F08 | 60 | no |
| `candidates/domain/errors.py` | domain | `candidates/domain/errors.py` | F08 | 13 | no |
| `candidates/domain/etag.py` | domain | `candidates/domain/etag.py` | F08 | 21 | no |
| `candidates/domain/links.py` | domain | `candidates/domain/links.py` | F08 | 88 | no |
| `candidates/domain/list_query.py` | domain | `candidates/domain/list_query.py` | F08 | 64 | no |
| `candidates/domain/localize.py` | domain | `candidates/domain/localize.py` | F08 | 11 | no |
| `candidates/domain/rating.py` | domain | `candidates/domain/rating.py` | F08 | 7 | no |
| `candidates/repositories/__init__.py` | init | `candidates/repositories/__init__.py` | F08 | 21 | no |
| `candidates/repositories/card_repository.py` | repository | `candidates/repositories/card_repository.py` | F08 | 38 | no |
| `candidates/repositories/card_search.py` | repository | `candidates/repositories/card_search.py` | F08 | 96 | no |
| `candidates/repositories/cards.py` | repository | `candidates/repositories/cards.py` | F08 | 101 | yes |
| `candidates/repositories/composite.py` | repository | `candidates/repositories/composite.py` | F08 | 23 | no |
| `candidates/repositories/descriptions.py` | repository | `candidates/repositories/descriptions.py` | F08 | 51 | no |
| `candidates/repositories/public_filter.py` | repository | `candidates/repositories/public_filter.py` | F08 | 58 | no |
| `candidates/repositories/public_order.py` | repository | `candidates/repositories/public_order.py` | F08 | 93 | no |
| `candidates/repositories/public_scores.py` | repository | `candidates/repositories/public_scores.py` | F08 | 28 | no |
| `candidates/repositories/screenshots.py` | repository | `candidates/repositories/screenshots.py` | F08 | 41 | no |
| `candidates/repositories/tag_scores.py` | repository | `candidates/repositories/tag_scores.py` | F08 | 36 | no |
| `candidates/repositories/translations.py` | repository | `candidates/repositories/translations.py` | F08 | 47 | no |
| `candidates/domain/roles.py` | domain | `candidates/domain/roles.py` | F08 | 20 | no |
| `candidates/router.py` | router | `candidates/router.py` | F08 | 26 | no |
| `candidates/services/screenshot.py` | service | `candidates/services/screenshot.py` | F08 | 72 | no |
| `candidates/domain/search_plan.py` | domain | `candidates/domain/search_plan.py` | F08 | 79 | no |
| `candidates/services/candidates.py` | service | `candidates/services/candidates.py` | F08 | 111 | yes |
| `candidates/services/card_context.py` | service | `candidates/services/card_context.py` | D8 | 34 | no |
| `candidates/domain/translation_summary.py` | domain | `candidates/domain/translation_summary.py` | F08 | 14 | no |
| `discovery/__init__.py` | init | `discovery/__init__.py` | F14 | 1 | no |
| `discovery/controllers/admin.py` | controller | `discovery/controllers/admin.py` | F12 | 21 | no |
| `discovery/controllers/artifact_machine.py` | controller | `discovery/controllers/artifact_machine.py` | F12 | 98 | no |
| `discovery/domain/artifact_policy.py` | domain | `discovery/domain/artifact_policy.py` | F14 | 62 | no |
| `discovery/services/artifact_read.py` | service | `discovery/services/artifact_read.py`, `discovery/domain/latest_snapshot.py` | F13 | 73 | no |
| `discovery/services/artifact_upload.py` | service | `discovery/services/artifact_upload.py`, `discovery/domain/artifact_upload.py` | F13 | 85 | no |
| `discovery/services/candidate_admin.py` | service | `discovery/services/candidate_admin.py` | F13 | 52 | no |
| `discovery/services/candidate_codes.py` | service | `discovery/services/candidate_codes.py` | F14 | 41 | no |
| `discovery/services/candidate_emit.py` | service | `discovery/services/candidate_emit.py` | F13 | 102 | yes |
| `discovery/domain/calibrated_threshold.py` | domain | `discovery/domain/calibrated_threshold.py` | K4 | 18 | no |
| `discovery/domain/candidate_emit_payload.py` | domain | `discovery/domain/candidate_emit_payload.py` | F14 | 42 | no |
| `discovery/domain/candidate_emit_request.py` | domain | `discovery/domain/candidate_emit_request.py` | F14 | 47 | no |
| `discovery/domain/candidate_emit_results.py` | domain | `discovery/domain/candidate_emit_results.py` | F14 | 29 | no |
| `discovery/domain/candidate_emit_skip.py` | domain | `discovery/domain/candidate_emit_skip.py` | F14 | 18 | no |
| `discovery/domain/candidate_key.py` | domain | `discovery/domain/candidate_key.py` | F14 | 14 | no |
| `discovery/services/candidate_list_items.py` | service | `discovery/services/candidate_list_items.py` | F14 | 34 | no |
| `discovery/controllers/candidate_machine.py` | controller | `discovery/controllers/candidate_machine.py` | F12 | 126 | yes |
| `discovery/services/candidate.py` | service | `discovery/services/candidate.py`, `discovery/domain/mention_outcome.py` | F13 | 121 | yes |
| `discovery/domain/candidate_tags.py` | domain | `discovery/domain/candidate_tags.py` | F14 | 26 | no |
| `discovery/services/catalogue_upsert.py` | service | `discovery/services/catalogue_upsert.py` | F13 | 77 | no |
| `discovery/domain/claim_fingerprint.py` | domain | `discovery/domain/claim_fingerprint.py` | F14 | 19 | no |
| `discovery/services/claim_ingest.py` | service | `discovery/services/claim_ingest.py` | F13 | 71 | no |
| `discovery/services/claim.py` | service | `discovery/services/claim.py` | F13 | 88 | no |
| `discovery/services/claim_blob.py` | service | `discovery/services/claim_blob.py` | F13 | 36 | no |
| `discovery/services/claim_drafts.py` | service | `discovery/services/claim_drafts.py` | F13 | 54 | no |
| `discovery/domain/consensus_ceiling.py` | domain | `discovery/domain/consensus_ceiling.py` | F14 | 71 | no |
| `discovery/repositories/db_errors.py` | repository | `discovery/repositories/db_errors.py` | F11 | 24 | no |
| `discovery/dependencies.py` | dependencies | `discovery/dependencies.py`, `discovery/services/dependency_helpers.py` | F12 | 255 | yes |
| `discovery/domain/edge_rows.py` | domain | `discovery/domain/edge_rows.py` | F14 | 29 | no |
| `discovery/services/edge.py` | service | `discovery/services/edge.py` | F13 | 87 | no |
| `discovery/services/emit.py` | service | `discovery/services/emit.py` | F13 | 117 | yes |
| `discovery/domain/emit_preview.py` | domain | `discovery/domain/emit_preview.py` | F14 | 56 | no |
| `discovery/services/emit_submit.py` | service | `discovery/services/emit_submit.py` | F13 | 43 | no |
| `discovery/services/excerpt_bundle.py` | service | `discovery/services/excerpt_bundle.py` | F13 | 75 | no |
| `discovery/services/excerpt_stored.py` | service | `discovery/services/excerpt_stored.py` | F13 | 35 | no |
| `discovery/services/excerpt_targets.py` | service | `discovery/services/excerpt_targets.py` | F13 | 89 | no |
| `discovery/domain/errors.py` | domain | `discovery/domain/errors.py` | F14 | 101 | yes |
| `discovery/domain/excerpt_bundle.py` | domain | `discovery/domain/excerpt_bundle.py` | F14 | 68 | no |
| `discovery/services/fanout.py` | service | `discovery/services/fanout.py` | F14 | 92 | no |
| `discovery/flow/__init__.py` | init | `discovery/flow/__init__.py` | F14 | 1 | no |
| `discovery/flow/domain/context.py` | domain | `discovery/flow/domain/context.py` | F14 | 38 | no |
| `discovery/flow/domain/facts.py` | domain | `discovery/flow/domain/facts.py` | F14 | 81 | no |
| `discovery/flow/repositories/failure_reads.py` | repository | `discovery/flow/repositories/failure_reads.py` | F14 | 36 | no |
| `discovery/flow/domain/present.py` | domain | `discovery/flow/domain/present.py` | F14 | 119 | yes |
| `discovery/flow/repositories/queues.py` | repository | `discovery/flow/repositories/queues.py` | F14 | 29 | no |
| `discovery/flow/repositories/reads.py` | repository | `discovery/flow/repositories/reads.py` | F14 | 99 | no |
| `discovery/flow/service.py` | service | `discovery/flow/service.py` | F14 | 95 | no |
| `discovery/flow/domain/stage.py` | domain | `discovery/flow/domain/stage.py` | F14 | 39 | no |
| `discovery/flow/domain/state.py` | domain | `discovery/flow/domain/state.py` | F14 | 124 | yes |
| `discovery/flow/domain/summary.py` | domain | `discovery/flow/domain/summary.py` | F14 | 62 | no |
| `discovery/flow/repositories/task_reads.py` | repository | `discovery/flow/repositories/task_reads.py` | F14 | 31 | no |
| `discovery/flow/domain/thresholds.py` | domain | `discovery/flow/domain/thresholds.py` | F14 | 20 | no |
| `discovery/flow/domain/topology.py` | domain | `discovery/flow/domain/topology.py` | F14 | 99 | no |
| `discovery/flow/domain/translation.py` | domain | `discovery/flow/domain/translation.py` | F14 | 63 | no |
| `discovery/controllers/guards.py` | controller | `discovery/controllers/guards.py` | F12 | 39 | no |
| `discovery/services/lookups.py` | service | `discovery/services/lookups.py` | F13 | 61 | no |
| `discovery/controllers/machine_ingest.py` | controller | `discovery/controllers/machine_ingest.py`, `discovery/controllers/machine_tasks.py`, `discovery/controllers/machine_reads.py` | F12 | 102 | yes |
| `discovery/services/mention_rows.py` | service | `discovery/services/mention_rows.py` | F14 | 61 | no |
| `discovery/services/page_reads.py` | service | `discovery/services/page_reads.py` | F13 | 44 | no |
| `discovery/services/procedure_categories.py` | service | `discovery/services/procedure_categories.py` | K1 | 46 | no |
| `discovery/domain/pipeline.py` | domain | `discovery/domain/pipeline.py` | F14 | 89 | no |
| `discovery/domain/read_mappers.py` | domain | `discovery/domain/read_mappers.py` | F14 | 46 | no |
| `discovery/domain/render_gate.py` | domain | `discovery/domain/render_gate.py` | F14 | 61 | no |
| `discovery/repositories/__init__.py` | init | `discovery/repositories/__init__.py` | F11 | 74 | no |
| `discovery/repositories/activity.py` | repository | `discovery/repositories/activity.py` | F11 | 96 | no |
| `discovery/repositories/artifact_listing.py` | repository | `discovery/repositories/artifact_listing.py`, `discovery/domain/artifact_filter.py` | F11 | 118 | yes |
| `discovery/repositories/artifacts.py` | repository | `discovery/repositories/artifacts.py`, `discovery/domain/artifact_values.py` | F11 | 113 | yes |
| `discovery/repositories/base.py` | repository | `discovery/repositories/base.py` | F11 | 26 | no |
| `discovery/repositories/candidate_category_support.py` | repository | `discovery/repositories/candidate_category_support.py` | F11 | 62 | no |
| `discovery/repositories/candidate_completeness.py` | repository | `discovery/repositories/candidate_completeness.py` | F11 | 70 | no |
| `discovery/repositories/candidate_completeness_flags.py` | repository | `discovery/repositories/candidate_completeness_flags.py` | F11 | 53 | no |
| `discovery/repositories/candidate_completeness_repository.py` | repository | `discovery/repositories/candidate_completeness_repository.py` | F11 | 28 | no |
| `discovery/repositories/candidate_completeness_tags.py` | repository | `discovery/repositories/candidate_completeness_tags.py` | F11 | 139 | yes |
| `discovery/repositories/candidate_filter.py` | repository | `discovery/repositories/candidate_filter.py` | F11 | 99 | no |
| `discovery/repositories/candidate_filter_flags.py` | repository | `discovery/repositories/candidate_filter_flags.py` | F11 | 47 | no |
| `discovery/repositories/candidate_inherited_categories.py` | repository | `discovery/repositories/candidate_inherited_categories.py` | K1 | 46 | no |
| `discovery/repositories/candidate_leaf_codes.py` | repository | `discovery/repositories/candidate_leaf_codes.py` | F11 | 31 | no |
| `discovery/repositories/candidate_listing.py` | repository | `discovery/repositories/candidate_listing.py` | F11 | 82 | no |
| `discovery/repositories/candidate_relations.py` | repository | `discovery/repositories/candidate_relations.py` | F11 | 71 | no |
| `discovery/repositories/candidate_sort.py` | repository | `discovery/repositories/candidate_sort.py` | F11 | 94 | no |
| `discovery/repositories/candidate_sort_expressions.py` | repository | `discovery/repositories/candidate_sort_expressions.py` | F11 | 23 | no |
| `discovery/repositories/candidate_source_filter.py` | repository | `discovery/repositories/candidate_source_filter.py` | F11 | 37 | no |
| `discovery/repositories/candidate_sources.py` | repository | `discovery/repositories/candidate_sources.py` | F11 | 83 | no |
| `discovery/repositories/candidate_tag_scores.py` | repository | `discovery/repositories/candidate_tag_scores.py` | F11 | 55 | no |
| `discovery/repositories/candidates.py` | repository | `discovery/repositories/candidates.py` | F11 | 65 | no |
| `discovery/repositories/catalogue.py` | repository | `discovery/repositories/catalogue.py` | F11 | 43 | no |
| `discovery/repositories/claims.py` | repository | `discovery/repositories/claims.py` | F11 | 59 | no |
| `discovery/repositories/composite.py` | repository | `discovery/repositories/composite.py` | F11 | 45 | no |
| `discovery/repositories/coverage.py` | repository | `discovery/repositories/coverage.py` | F11 | 96 | no |
| `discovery/repositories/edges.py` | repository | `discovery/repositories/edges.py` | F11 | 57 | no |
| `discovery/repositories/entities.py` | repository | `discovery/repositories/entities.py` | F11 | 53 | no |
| `discovery/repositories/procedure_categories.py` | repository | `discovery/repositories/procedure_categories.py` | K1 | 41 | no |
| `discovery/repositories/llm_outcomes.py` | repository | `discovery/repositories/llm_outcomes.py` | F11 | 51 | no |
| `discovery/repositories/queue_metrics.py` | repository | `discovery/repositories/queue_metrics.py`, `discovery/domain/task_summary.py` | F11 | 120 | yes |
| `discovery/repositories/retention.py` | repository | `discovery/repositories/retention.py` | F11 | 74 | no |
| `discovery/repositories/runs.py` | repository | `discovery/repositories/runs.py` | F11 | 99 | no |
| `discovery/repositories/stale_fetches.py` | repository | `discovery/repositories/stale_fetches.py` | F11 | 84 | no |
| `discovery/repositories/task_clauses.py` | repository | `discovery/repositories/task_clauses.py` | F11 | 154 | yes |
| `discovery/repositories/task_listing.py` | repository | `discovery/repositories/task_listing.py` | F11 | 30 | no |
| `discovery/repositories/task_page_completeness.py` | repository | `discovery/repositories/task_page_completeness.py` | F11 | 68 | no |
| `discovery/domain/task_target.py` | domain | `discovery/domain/task_target.py` | F11 | 44 | no |
| `discovery/repositories/tasks.py` | tasks | `discovery/repositories/tasks.py` | F11 | 160 | yes |
| `discovery/services/retention.py` | service | `discovery/services/retention.py` | F13 | 40 | no |
| `discovery/router.py` | router | `discovery/router.py` | F14 | 97 | no |
| `discovery/services/run.py` | service | `discovery/services/run.py` | F13 | 57 | no |
| `discovery/services/machine.py` | service | `discovery/services/machine.py`, `discovery/services/machine_claims.py`, `discovery/domain/machine_views.py` | F13 | 198 | yes |
| `discovery/services/stage_sync.py` | service | `discovery/services/stage_sync.py` | F13 | 30 | no |
| `discovery/domain/steckbrief_key.py` | domain | `discovery/domain/steckbrief_key.py` | F14 | 35 | no |
| `discovery/domain/tags.py` | domain | `discovery/domain/tags.py` | F14 | 54 | no |
| `discovery/services/task_enqueue.py` | service | `discovery/services/task_enqueue.py` | F13 | 54 | no |
| `discovery/domain/task_lease.py` | domain | `discovery/domain/task_lease.py` | F14 | 54 | no |
| `discovery/services/task_queue.py` | service | `discovery/services/task_queue.py`, `discovery/domain/superseded_result.py` | F13 | 150 | yes |
| `discovery/domain/task_retry.py` | domain | `discovery/domain/task_retry.py` | F14 | 60 | no |
| `discovery/controllers/taxonomy_machine.py` | controller | `discovery/controllers/taxonomy_machine.py` | F12 | 21 | no |
| `discovery/domain/url_normalize.py` | domain | `discovery/domain/url_normalize.py` | F14 | 11 | no |
| `documents/__init__.py` | init | `documents/__init__.py` | F06 | 1 | no |
| `documents/controllers/documents.py` | controller | `documents/controllers/documents.py` | F06 | 50 | no |
| `documents/dependencies.py` | dependencies | `documents/dependencies.py` | F06 | 160 | yes |
| `documents/services/document_read.py` | service | `documents/services/document_read.py` | F06 | 94 | no |
| `documents/services/item_search.py` | service | `documents/services/item_search.py` | D4b | 32 | no |
| `documents/services/promotion.py` | service | `documents/services/promotion.py` | F06 | 159 | yes |
| `documents/controllers/query.py` | controller | `documents/controllers/query.py` | F06 | 56 | no |
| `documents/repository.py` | repository | `documents/repository.py` | F06 | 697 | yes |
| `documents/router.py` | router | `documents/router.py` | F06 | 15 | no |
| `documents/services/documents.py` | service | `documents/services/documents.py` | F06 | 46 | no |
| `documents/services/document_cards.py` | service | `documents/services/document_cards.py` | D8 | 98 | no |
| `documents/services/document_language.py` | service | `documents/services/document_language.py` | S1d | 37 | no |
| `documents/services/document_page.py` | service | `documents/services/document_page.py` | S1d | 42 | no |
| `documents/services/document_page_reader.py` | service | `documents/services/document_page_reader.py` | S1d | 76 | no |
| `documents/services/document_lists.py` | service | `documents/services/document_lists.py` | D8 | 64 | no |
| `documents/services/document_search.py` | service | `documents/services/document_search.py` | D10 | 34 | no |
| `documents/services/member_translations.py` | service | `documents/services/member_translations.py` | S16 | 39 | no |
| `documents/services/static_text.py` | service | `documents/services/static_text.py` | S14 | 46 | no |
| `documents/domain/__init__.py` | init | `documents/domain/__init__.py` | D8 | 1 | no |
| `documents/domain/card.py` | domain | `documents/domain/card.py` | D8 | 94 | no |
| `documents/domain/card_builder.py` | domain | `documents/domain/card_builder.py` | S1d | 108 | yes |
| `documents/domain/card_standing.py` | domain | `documents/domain/card_standing.py` | S1d | 51 | no |
| `documents/domain/card_categories.py` | domain | `documents/domain/card_categories.py` | S1d | 51 | no |
| `documents/domain/list_options.py` | domain | `documents/domain/list_options.py` | D8 | 49 | no |
| `documents/domain/item_page_port.py` | domain | `documents/domain/item_page_port.py` | D3a | 20 | no |
| `documents/domain/neighbours.py` | domain | `documents/domain/neighbours.py` | D9 | 54 | no |
| `documents/domain/ranking.py` | domain | `documents/domain/ranking.py` | D10 | 23 | no |
| `documents/domain/search_port.py` | domain | `documents/domain/search_port.py` | D10 | 15 | no |
| `documents/domain/sentence.py` | domain | `documents/domain/sentence.py` | S1e | 67 | no |
| `documents/domain/summary_verbs.py` | domain | `documents/domain/summary_verbs.py` | S1d | 66 | no |
| `documents/domain/summary.py` | domain | `documents/domain/summary.py` | S1 | 90 | no |
| `documents/domain/summary_overlap.py` | domain | `documents/domain/summary_overlap.py` | S1d | 31 | no |
| `documents/domain/summary_text.py` | domain | `documents/domain/summary_text.py` | S1d | 62 | no |
| `documents/services/document_links.py` | service | `documents/services/document_links.py` | D9 | 53 | no |
| `documents/services/document_related.py` | service | `documents/services/document_related.py` | V3 | 66 | no |
| `events/__init__.py` | init | `events/__init__.py` | F05 | 1 | no |
| `events/dependencies.py` | dependencies | `events/dependencies.py` | F05 | 25 | no |
| `events/domain/__init__.py` | init | `events/domain/__init__.py` | F05 | 1 | no |
| `events/domain/event_draft.py` | domain | `events/domain/event_draft.py` | F05 | 24 | no |
| `events/repository.py` | repository | `events/repository.py` | F05 | 33 | no |
| `events/service.py` | service | `events/service.py` | F05 | 41 | no |
| `fair_selection/__init__.py` | init | `fair_selection/__init__.py` | F03 | 12 | no |
| `fair_selection/repositories/audit.py` | repository | `fair_selection/repositories/audit.py`, `fair_selection/domain/audit_report.py` | F03 | 100 | no |
| `fair_selection/domain/pipelines.py` | domain | `fair_selection/domain/pipelines.py` | F03 | 23 | no |
| `fair_selection/domain/state_machine.py` | domain | `fair_selection/domain/state_machine.py`, `fair_selection/domain/phase_coverage.py`, `fair_selection/repositories/fair_selection_state.py` | F03 | 109 | yes |
| `items/__init__.py` | init | `items/__init__.py` | D1 | 1 | no |
| `items/controller.py` | controller | `items/controller.py` | D1 | 46 | no |
| `items/dependencies.py` | dependencies | `items/dependencies.py` | D1 | 48 | no |
| `items/domain/__init__.py` | init | `items/domain/__init__.py` | D1 | 1 | no |
| `items/domain/categories.py` | domain | `items/domain/categories.py` | D4a | 39 | no |
| `items/domain/decisions.py` | domain | `items/domain/decisions.py` | D2 | 55 | no |
| `items/domain/description.py` | domain | `items/domain/description.py` | D3a | 94 | no |
| `items/domain/entries.py` | domain | `items/domain/entries.py` | D1 | 27 | no |
| `items/domain/errors.py` | domain | `items/domain/errors.py` | D2 | 13 | no |
| `items/domain/item_facts.py` | domain | `items/domain/item_facts.py` | D3a | 67 | no |
| `items/domain/item_lines.py` | domain | `items/domain/item_lines.py` | D3a | 40 | no |
| `items/domain/item_page.py` | domain | `items/domain/item_page.py` | D3a | 70 | no |
| `items/domain/keys.py` | domain | `items/domain/keys.py` | D1 | 31 | no |
| `items/domain/names.py` | domain | `items/domain/names.py` | D1 | 57 | no |
| `items/domain/page_texts.py` | domain | `items/domain/page_texts.py` | D4a | 39 | no |
| `items/domain/page_translation.py` | domain | `items/domain/page_translation.py` | D4a | 52 | no |
| `items/domain/refresh.py` | domain | `items/domain/refresh.py` | D4a | 45 | no |
| `items/domain/registry_plan.py` | domain | `items/domain/registry_plan.py` | D1 | 75 | no |
| `items/domain/source_link.py` | domain | `items/domain/source_link.py` | D3a | 35 | no |
| `items/repositories/__init__.py` | init | `items/repositories/__init__.py` | D1 | 1 | no |
| `items/repositories/categories.py` | repository | `items/repositories/categories.py` | D4a | 80 | no |
| `items/repositories/category_paths.py` | repository | `items/repositories/category_paths.py` | D4a | 54 | no |
| `items/repositories/evidence_translations.py` | repository | `items/repositories/evidence_translations.py` | D4a | 29 | no |
| `items/repositories/decisions.py` | repository | `items/repositories/decisions.py` | D2 | 86 | no |
| `items/repositories/description.py` | repository | `items/repositories/description.py` | D3a | 123 | yes |
| `items/repositories/entries.py` | repository | `items/repositories/entries.py` | D1 | 46 | no |
| `items/repositories/entry_list.py` | repository | `items/repositories/entry_list.py` | D2 | 51 | no |
| `items/repositories/item_page.py` | repository | `items/repositories/item_page.py` | D3a | 87 | no |
| `items/repositories/item_page_uses.py` | repository | `items/repositories/item_page_uses.py` | D3a | 103 | yes |
| `items/repositories/item_page_rows.py` | repository | `items/repositories/item_page_rows.py` | D3a | 56 | no |
| `items/repositories/item_page_mapping.py` | repository | `items/repositories/item_page_mapping.py` | D3a | 74 | no |
| `items/repositories/keys.py` | repository | `items/repositories/keys.py` | D1 | 70 | no |
| `items/repositories/registry.py` | repository | `items/repositories/registry.py` | D1 | 78 | no |
| `items/router.py` | router | `items/router.py` | D1 | 18 | no |
| `items/services/__init__.py` | init | `items/services/__init__.py` | D1 | 1 | no |
| `items/services/decisions.py` | service | `items/services/decisions.py` | D2 | 60 | no |
| `items/services/description.py` | service | `items/services/description.py` | D3a | 150 | yes |
| `items/services/entries.py` | service | `items/services/entries.py` | D1 | 63 | no |
| `items/services/entry_list.py` | service | `items/services/entry_list.py` | D2 | 46 | no |
| `items/services/item_page.py` | service | `items/services/item_page.py` | D3a | 52 | no |
| `items/services/refresh.py` | service | `items/services/refresh.py` | D4a | 30 | no |
| `items/services/refresh_steps.py` | service | `items/services/refresh_steps.py` | D4a | 81 | no |
| `items/services/registry.py` | service | `items/services/registry.py` | D1 | 76 | no |
| `locales/__init__.py` | init | `locales/__init__.py` | F01 | 1 | no |
| `locales/controller.py` | controller | `locales/controller.py` | F01 | 27 | no |
| `locales/dependencies.py` | dependencies | `locales/dependencies.py` | F01 | 25 | no |
| `locales/repository.py` | repository | `locales/repository.py` | F01 | 38 | no |
| `locales/router.py` | router | `locales/router.py` | F01 | 15 | no |
| `locales/service.py` | service | `locales/service.py` | F01 | 38 | no |
| `locations/__init__.py` | init | `locations/__init__.py` | F02 | 1 | no |
| `locations/controller.py` | controller | `locations/controller.py` | F02 | 65 | no |
| `locations/dependencies.py` | dependencies | `locations/dependencies.py` | F02 | 30 | no |
| `locations/adapters/openplz/__init__.py` | init | `locations/adapters/openplz/__init__.py` | F02 | 1 | no |
| `locations/adapters/openplz/client.py` | adapter | `locations/adapters/openplz/client.py`, `locations/adapters/openplz/rate_limit.py`, `locations/adapters/openplz/errors.py` | F02 | 167 | yes |
| `locations/adapters/openplz/models.py` | adapter | `locations/adapters/openplz/models.py` | F02 | 73 | no |
| `locations/repository.py` | repository | `locations/repository.py` | F02 | 56 | no |
| `locations/router.py` | router | `locations/router.py` | F02 | 15 | no |
| `locations/service.py` | service | `locations/service.py` | F02 | 115 | yes |
| `metrics/__init__.py` | init | `metrics/__init__.py` | F03 | 19 | no |
| `metrics/adapters/fair_selection_metrics.py` | adapter | `metrics/adapters/fair_selection_metrics.py` | F03 | 60 | no |
| `metrics/repository.py` | repository | `metrics/repository.py` | F03 | 86 | no |
| `resolution/__init__.py` | init | `resolution/__init__.py` | D2 | 1 | no |
| `resolution/controllers/__init__.py` | init | `resolution/controllers/__init__.py` | D5 | 1 | no |
| `resolution/controllers/machine.py` | controller | `resolution/controllers/machine.py` | D5 | 49 | no |
| `resolution/dependencies.py` | dependencies | `resolution/dependencies.py` | D4 | 48 | no |
| `resolution/domain/__init__.py` | init | `resolution/domain/__init__.py` | D2 | 1 | no |
| `resolution/domain/calibration.py` | domain | `resolution/domain/calibration.py` | D2 | 56 | no |
| `resolution/domain/confidence.py` | domain | `resolution/domain/confidence.py` | D2 | 32 | no |
| `resolution/domain/evidence.py` | domain | `resolution/domain/evidence.py` | D2 | 73 | no |
| `resolution/domain/fragment_words.py` | domain | `resolution/domain/fragment_words.py` | D16 | 68 | no |
| `resolution/domain/fragments.py` | domain | `resolution/domain/fragments.py` | D16 | 61 | no |
| `resolution/domain/groups.py` | domain | `resolution/domain/groups.py` | D12 | 89 | no |
| `resolution/domain/names.py` | domain | `resolution/domain/names.py` | D2 | 94 | no |
| `resolution/domain/seed.py` | domain | `resolution/domain/seed.py` | D2 | 52 | no |
| `resolution/domain/settings.py` | domain | `resolution/domain/settings.py` | D2 | 33 | no |
| `resolution/repositories/__init__.py` | init | `resolution/repositories/__init__.py` | D3 | 1 | no |
| `resolution/repositories/aliases.py` | repository | `resolution/repositories/aliases.py` | D3 | 44 | no |
| `resolution/repositories/edges.py` | repository | `resolution/repositories/edges.py` | D3 | 53 | no |
| `resolution/repositories/groups.py` | repository | `resolution/repositories/groups.py` | D12 | 93 | no |
| `resolution/repositories/neighbours.py` | repository | `resolution/repositories/neighbours.py` | D3 | 75 | no |
| `resolution/repositories/ports.py` | repository | `resolution/repositories/ports.py` | D3 | 14 | no |
| `resolution/repositories/scope.py` | repository | `resolution/repositories/scope.py` | D3 | 73 | no |
| `resolution/router.py` | router | `resolution/router.py` | D5 | 67 | no |
| `resolution/services/__init__.py` | init | `resolution/services/__init__.py` | D4 | 1 | no |
| `resolution/services/apply.py` | service | `resolution/services/apply.py` | D4 | 108 | yes |
| `resolution/services/decide.py` | domain | `resolution/services/decide.py` | D4 | 86 | no |
| `resolution/services/decisions.py` | repository | `resolution/services/decisions.py` | D4 | 80 | no |
| `resolution/services/documents.py` | repository | `resolution/services/documents.py` | D4 | 77 | no |
| `resolution/services/edge_overlap.py` | repository | `resolution/services/edge_overlap.py` | D4 | 65 | no |
| `resolution/services/errors.py` | domain | `resolution/services/errors.py` | D4 | 15 | no |
| `resolution/services/evidence.py` | service | `resolution/services/evidence.py` | D4 | 97 | no |
| `resolution/services/groups.py` | service | `resolution/services/groups.py` | D12 | 42 | no |
| `resolution/services/identity.py` | domain | `resolution/services/identity.py` | D4 | 47 | no |
| `resolution/services/known_links.py` | service | `resolution/services/known_links.py` | D4 | 83 | no |
| `resolution/services/merge.py` | repository | `resolution/services/merge.py` | D4 | 71 | no |
| `resolution/services/outcomes.py` | domain | `resolution/services/outcomes.py` | D4 | 76 | no |
| `resolution/services/packet.py` | domain | `resolution/services/packet.py` | D4 | 32 | no |
| `resolution/services/policy.py` | domain | `resolution/services/policy.py` | D4 | 22 | no |
| `resolution/services/queue.py` | service | `resolution/services/queue.py` | D5 | 355 | yes |
| `resolution/services/representative.py` | repository | `resolution/services/representative.py` | D4 | 47 | no |
| `resolution/services/resolver.py` | service | `resolution/services/resolver.py` | D4 | 91 | no |
| `resolution/services/retrieval.py` | service | `resolution/services/retrieval.py` | D4 | 46 | no |
| `search/__init__.py` | init | `search/__init__.py` | F09 | 1 | no |
| `search/domain/clock.py` | domain | `search/domain/clock.py` | F09 | 13 | no |
| `search/adapters/cloudflare_embedder.py` | adapter | `search/adapters/cloudflare_embedder.py` | F09 | 72 | no |
| `search/domain/item_text.py` | domain | `search/domain/item_text.py` | D4b | 34 | no |
| `search/repositories/item_embeddings.py` | repository | `search/repositories/item_embeddings.py` | D4b | 89 | no |
| `search/repositories/item_keyword.py` | repository | `search/repositories/item_keyword.py` | D4b | 51 | no |
| `search/repositories/item_retrieval.py` | repository | `search/repositories/item_retrieval.py` | D4b | 69 | no |
| `search/repositories/item_search.py` | repository | `search/repositories/item_search.py` | D4b | 102 | yes |
| `search/repositories/item_vector.py` | repository | `search/repositories/item_vector.py` | D4b | 42 | no |
| `search/repositories/text_columns.py` | repository | `search/repositories/text_columns.py` | D4b | 39 | no |
| `search/repositories/text_scores.py` | repository | `search/repositories/text_scores.py` | D4b | 78 | no |
| `search/services/complete.py` | service | `search/services/complete.py` | F09 | 95 | no |
| `search/dependencies.py` | dependencies | `search/dependencies.py` | F09 | 28 | no |
| `search/adapters/embedder_breaker.py` | adapter | `search/adapters/embedder_breaker.py` | F09 | 74 | no |
| `search/adapters/embedder_cache.py` | adapter | `search/adapters/embedder_cache.py` | F09 | 47 | no |
| `search/adapters/embedder_factory.py` | adapter | `search/adapters/embedder_factory.py` | F09 | 32 | no |
| `search/repositories/alias.py` | repository | `search/repositories/alias.py` | D10 | 39 | no |
| `search/repositories/embedding.py` | repository | `search/repositories/embedding.py` | F09 | 103 | yes |
| `search/services/enqueue.py` | service | `search/services/enqueue.py` | F09 | 99 | no |
| `search/domain/errors.py` | domain | `search/domain/errors.py` | F09 | 25 | no |
| `search/repositories/fusion.py` | repository | `search/repositories/fusion.py` | F09 | 40 | no |
| `search/domain/hashing.py` | domain | `search/domain/hashing.py` | F09 | 14 | no |
| `search/repositories/keyword.py` | repository | `search/repositories/keyword.py` | F09 | 88 | no |
| `search/repositories/leased_queue.py` | repository | `search/repositories/leased_queue.py` | F09 | 162 | yes |
| `search/services/item_embeddings.py` | service | `search/services/item_embeddings.py` | D4b | 80 | no |
| `search/services/item_search.py` | service | `search/services/item_search.py` | D4b | 66 | no |
| `search/services/leased_settle.py` | service | `search/services/leased_settle.py` | F09 | 44 | no |
| `search/domain/legs.py` | domain | `search/domain/legs.py` | F09 | 23 | no |
| `search/controllers/machine.py` | controller | `search/controllers/machine.py` | F09 | 69 | no |
| `search/domain/params.py` | domain | `search/domain/params.py` | F09 | 33 | no |
| `search/repositories/phase.py` | repository | `search/repositories/phase.py`, `search/domain/phase_rules.py` | F09 | 132 | yes |
| `search/domain/query.py` | domain | `search/domain/query.py` | F09 | 34 | no |
| `search/domain/query_embedder.py` | domain | `search/domain/query_embedder.py` | F09 | 34 | no |
| `search/services/queue.py` | service | `search/services/queue.py` | F09 | 94 | no |
| `search/services/resolution_subscriber.py` | service | `search/services/resolution_subscriber.py` | D5 | 27 | no |
| `search/controllers/rate_limit.py` | controller | `search/controllers/rate_limit.py` | F09 | 53 | no |
| `search/repositories/search.py` | repository | `search/repositories/search.py` | F09 | 85 | no |
| `search/domain/results.py` | domain | `search/domain/results.py` | F09 | 62 | no |
| `search/repositories/retrieval.py` | repository | `search/repositories/retrieval.py` | F09 | 78 | no |
| `search/router.py` | router | `search/router.py` | F09 | 32 | no |
| `search/domain/scoring.py` | domain | `search/domain/scoring.py` | F09 | 39 | no |
| `search/services/search.py` | service | `search/services/search.py` | F09 | 64 | no |
| `search/domain/similarity.py` | domain | `search/domain/similarity.py` | F09 | 12 | no |
| `search/services/task_settle.py` | service | `search/services/task_settle.py` | F09 | 86 | no |
| `search/domain/task_states.py` | domain | `search/domain/task_states.py` | F09 | 39 | no |
| `search/domain/text.py` | domain | `search/domain/text.py` | F09 | 99 | no |
| `search/services/translation_subscriber.py` | service | `search/services/translation_subscriber.py` | F09 | 21 | no |
| `search/repositories/vector.py` | repository | `search/repositories/vector.py` | F09 | 47 | no |
| `search/repositories/vector_scan.py` | repository | `search/repositories/vector_scan.py` | F09 | 40 | no |
| `suggestions/__init__.py` | init | `suggestions/__init__.py` | F07 | 1 | no |
| `suggestions/controllers/suggestions.py` | controller | `suggestions/controllers/suggestions.py` | F07 | 114 | yes |
| `suggestions/dependencies.py` | dependencies | `suggestions/dependencies.py` | F07 | 47 | no |
| `suggestions/domain/filters.py` | domain | `suggestions/domain/filters.py` | F07 | 19 | no |
| `suggestions/services/suggestion_handlers.py` | service | `suggestions/services/suggestion_handlers.py`, `suggestions/services/kind_dispatch.py`, `suggestions/services/new_document_handler.py`, `suggestions/services/new_requirement_handler.py` | F07 | 21 | no |
| `suggestions/controllers/query.py` | controller | `suggestions/controllers/query.py` | F07 | 34 | no |
| `suggestions/repository.py` | repository | `suggestions/repository.py` | F07 | 122 | yes |
| `suggestions/router.py` | router | `suggestions/router.py` | F07 | 26 | no |
| `suggestions/services/suggestion.py` | service | `suggestions/services/suggestion.py`, `suggestions/domain/suggestion_results.py`, `suggestions/domain/suggestion_errors.py` | F07 | 139 | yes |
| `suggestions/domain/slugs.py` | domain | `suggestions/domain/slugs.py` | F07 | 31 | no |
| `suggestions/controllers/submission.py` | controller | `suggestions/controllers/submission.py` | F07 | 45 | no |
| `suggestions/services/submitter.py` | service | `suggestions/services/submitter.py` | F07 | 21 | no |
| `suggestions/domain/submitter_types.py` | domain | `suggestions/domain/submitter_types.py`, `suggestions/services/submitters.py` | F07 | 45 | no |
| `suggestions/services/transitions.py` | service | `suggestions/services/transitions.py` | F07 | 82 | no |
| `taxonomy/__init__.py` | init | `taxonomy/__init__.py` | F06 | 1 | no |
| `taxonomy/controller.py` | controller | `taxonomy/controller.py` | F06 | 20 | no |
| `taxonomy/domain/crosswalk.py` | domain | `taxonomy/domain/crosswalk.py` | F06 | 52 | no |
| `taxonomy/dependencies.py` | dependencies | `taxonomy/dependencies.py` | F06 | 25 | no |
| `taxonomy/repository.py` | repository | `taxonomy/repository.py` | F06 | 77 | no |
| `taxonomy/router.py` | router | `taxonomy/router.py` | F06 | 15 | no |
| `taxonomy/service.py` | service | `taxonomy/service.py` | F06 | 109 | yes |
| `translation/__init__.py` | init | `translation/__init__.py` | F10 | 1 | no |
| `translation/dependencies.py` | dependencies | `translation/dependencies.py` | F10 | 18 | no |
| `translation/domain/checks.py` | domain | `translation/domain/checks.py` | F10 | 71 | no |
| `translation/services/coverage.py` | service | `translation/services/coverage.py` | F10 | 39 | no |
| `translation/adapters/deferred.py` | adapter | `translation/adapters/deferred.py` | F10 | 46 | no |
| `translation/domain/translation_replies.py` | domain | `translation/domain/translation_replies.py`, `translation/services/document_read.py` | F10 | 30 | no |
| `translation/services/enqueue.py` | service | `translation/services/enqueue.py` | F10 | 81 | no |
| `translation/domain/errors.py` | domain | `translation/domain/errors.py` | F10 | 35 | no |
| `translation/domain/events.py` | domain | `translation/domain/events.py`, `translation/services/events.py` | F10 | 11 | no |
| `translation/controllers/machine.py` | controller | `translation/controllers/machine.py` | F10 | 70 | no |
| `translation/domain/plan.py` | domain | `translation/domain/plan.py` | F10 | 105 | yes |
| `translation/domain/priority.py` | domain | `translation/domain/priority.py` | F10 | 98 | no |
| `translation/services/queue.py` | service | `translation/services/queue.py` | F10 | 105 | yes |
| `translation/services/read.py` | service | `translation/services/read.py` | F10 | 96 | no |
| `translation/services/units.py` | service | `translation/services/units.py` | F10 | 51 | no |
| `translation/domain/translation_index.py` | domain | `translation/domain/translation_index.py`, `translation/repositories/translation.py` | F10 | 33 | no |
| `translation/router.py` | router | `translation/router.py` | F10 | 60 | no |
| `translation/services/translation.py` | service | `translation/services/translation.py` | F10 | 130 | yes |
| `translation/domain/snapshot_checks.py` | domain | `translation/domain/snapshot_checks.py` | F10 | 130 | yes |
| `translation/services/snapshot_completion.py` | service | `translation/services/snapshot_completion.py` | F10 | 81 | no |
| `translation/domain/page_state.py` | domain | `translation/domain/page_state.py`, `translation/repositories/snapshot_enqueue.py`, `translation/services/snapshot_enqueue.py` | F10 | 60 | no |
| `translation/controllers/snapshot_machine.py` | controller | `translation/controllers/snapshot_machine.py` | F10 | 70 | no |
| `translation/services/snapshot_outcomes.py` | service | `translation/services/snapshot_outcomes.py` | F10 | 99 | no |
| `translation/services/snapshot_queue.py` | service | `translation/services/snapshot_queue.py` | F10 | 96 | no |
| `translation/domain/snapshot_rows.py` | domain | `translation/domain/snapshot_rows.py`, `translation/repositories/snapshot.py` | F10 | 48 | no |
| `translation/adapters/snapshot_store.py` | adapter | `translation/adapters/snapshot_store.py` | F10 | 63 | no |
| `translation/repositories/source.py` | repository | `translation/repositories/source.py` | F10 | 113 | yes |
| `translation/domain/source_hash.py` | domain | `translation/domain/source_hash.py` | F10 | 14 | no |
| `translation/domain/translation_payload.py` | domain | `translation/domain/translation_payload.py`, `translation/adapters/translation_store.py` | F10 | 58 | no |
| `translation/repositories/task.py` | repository | `translation/repositories/task.py` | F10 | 113 | yes |
| `translation/domain/text.py` | domain | `translation/domain/text.py` | F10 | 38 | no |
| `translation/domain/unit.py` | domain | `translation/domain/unit.py` | F10 | 37 | no |
| `voting/__init__.py` | init | `voting/__init__.py` | F07 | 1 | no |
| `voting/controller.py` | controller | `voting/controller.py` | F07 | 65 | no |
| `voting/dependencies.py` | dependencies | `voting/dependencies.py` | F07 | 31 | no |
| `voting/repository.py` | repository | `voting/repository.py` | F07 | 75 | no |
| `voting/router.py` | router | `voting/router.py` | F07 | 26 | no |
| `voting/services/vote.py` | service | `voting/services/vote.py`, `voting/domain/vote_results.py` | F07 | 89 | no |
| `voting/domain/thresholds.py` | domain | `voting/domain/thresholds.py` | F07 | 14 | no |
| `fair_selection/domain/audit_report.py` | domain | `fair_selection/domain/audit_report.py` | F03 | 19 | no |
| `fair_selection/domain/phase_coverage.py` | domain | `fair_selection/domain/phase_coverage.py` | F03 | 41 | no |
| `fair_selection/repositories/fair_selection_state.py` | repository | `fair_selection/repositories/fair_selection_state.py` | F03 | 271 | yes |
| `fair_selection/domain/__init__.py` | init | `fair_selection/domain/__init__.py` | F03 | 1 | no |
| `fair_selection/repositories/__init__.py` | init | `fair_selection/repositories/__init__.py` | F03 | 1 | no |
| `metrics/adapters/__init__.py` | init | `metrics/adapters/__init__.py` | F03 | 1 | no |
| `locations/adapters/openplz/rate_limit.py` | adapter | `locations/adapters/openplz/rate_limit.py` | F02 | 24 | no |
| `locations/adapters/openplz/errors.py` | adapter | `locations/adapters/openplz/errors.py` | F02 | 25 | no |
| `locations/adapters/__init__.py` | init | `locations/adapters/__init__.py` | F02 | 1 | no |
| `auth/services/principal.py` | service | `auth/services/principal.py` | F04 | 65 | no |
| `auth/adapters/jwt.py` | adapter | `auth/adapters/jwt.py` | F04 | 64 | no |
| `auth/services/api_keys.py` | service | `auth/services/api_keys.py` | F04 | 67 | no |
| `auth/adapters/__init__.py` | init | `auth/adapters/__init__.py` | F04 | 1 | no |
| `auth/controllers/__init__.py` | init | `auth/controllers/__init__.py` | F04 | 1 | no |
| `auth/domain/__init__.py` | init | `auth/domain/__init__.py` | F04 | 1 | no |
| `auth/services/__init__.py` | init | `auth/services/__init__.py` | F04 | 1 | no |
| `documents/controllers/__init__.py` | init | `documents/controllers/__init__.py` | F06 | 1 | no |
| `documents/services/__init__.py` | init | `documents/services/__init__.py` | F06 | 1 | no |
| `taxonomy/domain/__init__.py` | init | `taxonomy/domain/__init__.py` | F06 | 1 | no |
| `candidates/domain/__init__.py` | init | `candidates/domain/__init__.py` | F08 | 1 | no |
| `candidates/services/__init__.py` | init | `candidates/services/__init__.py` | F08 | 1 | no |
| `search/domain/phase_rules.py` | domain | `search/domain/phase_rules.py` | F09 | 23 | no |
| `search/adapters/__init__.py` | init | `search/adapters/__init__.py` | F09 | 1 | no |
| `search/controllers/__init__.py` | init | `search/controllers/__init__.py` | F09 | 1 | no |
| `search/domain/__init__.py` | init | `search/domain/__init__.py` | F09 | 1 | no |
| `search/repositories/__init__.py` | init | `search/repositories/__init__.py` | F09 | 1 | no |
| `search/services/__init__.py` | init | `search/services/__init__.py` | F09 | 1 | no |
| `translation/services/document_read.py` | service | `translation/services/document_read.py` | F10 | 109 | yes |
| `translation/services/events.py` | service | `translation/services/events.py` | F10 | 39 | no |
| `translation/repositories/translation.py` | repository | `translation/repositories/translation.py` | F10 | 135 | yes |
| `translation/repositories/snapshot_enqueue.py` | repository | `translation/repositories/snapshot_enqueue.py` | F10 | 47 | no |
| `translation/domain/subject.py` | domain | `translation/domain/subject.py` | L3 | 60 | no |
| `translation/repositories/document_source.py` | repository | `translation/repositories/document_source.py` | L3 | 32 | no |
| `translation/repositories/document_translation.py` | repository | `translation/repositories/document_translation.py` | L3 | 67 | no |
| `translation/services/document_completion.py` | service | `translation/services/document_completion.py` | L3 | 54 | no |
| `translation/services/refusal.py` | service | `translation/services/refusal.py` | L3 | 25 | no |
| `translation/services/document_enqueue.py` | service | `translation/services/document_enqueue.py` | L3 | 42 | no |
| `translation/services/snapshot_enqueue.py` | service | `translation/services/snapshot_enqueue.py` | F10 | 83 | no |
| `translation/repositories/snapshot.py` | repository | `translation/repositories/snapshot.py` | F10 | 143 | yes |
| `translation/adapters/translation_store.py` | adapter | `translation/adapters/translation_store.py` | F10 | 46 | no |
| `translation/adapters/__init__.py` | init | `translation/adapters/__init__.py` | F10 | 1 | no |
| `translation/controllers/__init__.py` | init | `translation/controllers/__init__.py` | F10 | 1 | no |
| `translation/domain/__init__.py` | init | `translation/domain/__init__.py` | F10 | 1 | no |
| `translation/repositories/__init__.py` | init | `translation/repositories/__init__.py` | F10 | 1 | no |
| `translation/services/__init__.py` | init | `translation/services/__init__.py` | F10 | 1 | no |
| `discovery/domain/artifact_filter.py` | domain | `discovery/domain/artifact_filter.py` | F11 | 35 | no |
| `discovery/domain/artifact_values.py` | domain | `discovery/domain/artifact_values.py` | F11 | 33 | no |
| `discovery/domain/task_summary.py` | domain | `discovery/domain/task_summary.py` | F11 | 35 | no |
| `discovery/domain/__init__.py` | init | `discovery/domain/__init__.py` | F11 | 1 | no |
| `suggestions/services/kind_dispatch.py` | service | `suggestions/services/kind_dispatch.py` | F07 | 103 | yes |
| `suggestions/services/new_document_handler.py` | service | `suggestions/services/new_document_handler.py` | F07 | 79 | no |
| `suggestions/services/new_requirement_handler.py` | service | `suggestions/services/new_requirement_handler.py` | F07 | 90 | no |
| `suggestions/domain/suggestion_results.py` | domain | `suggestions/domain/suggestion_results.py` | F07 | 25 | no |
| `suggestions/domain/suggestion_errors.py` | domain | `suggestions/domain/suggestion_errors.py` | F07 | 42 | no |
| `suggestions/services/submitters.py` | service | `suggestions/services/submitters.py` | F07 | 77 | no |
| `voting/domain/vote_results.py` | domain | `voting/domain/vote_results.py` | F07 | 29 | no |
| `suggestions/controllers/__init__.py` | init | `suggestions/controllers/__init__.py` | F07 | 1 | no |
| `suggestions/domain/__init__.py` | init | `suggestions/domain/__init__.py` | F07 | 1 | no |
| `suggestions/services/__init__.py` | init | `suggestions/services/__init__.py` | F07 | 1 | no |
| `voting/domain/__init__.py` | init | `voting/domain/__init__.py` | F07 | 1 | no |
| `voting/services/__init__.py` | init | `voting/services/__init__.py` | F07 | 1 | no |
| `discovery/controllers/machine_tasks.py` | controller | `discovery/controllers/machine_tasks.py` | F12 | 119 | yes |
| `discovery/controllers/machine_reads.py` | controller | `discovery/controllers/machine_reads.py` | F12 | 75 | no |
| `discovery/controllers/__init__.py` | init | `discovery/controllers/__init__.py` | F12 | 1 | no |
| `discovery/services/__init__.py` | init | `discovery/services/__init__.py` | F12 | 1 | no |
| `discovery/services/dependency_helpers.py` | service | `discovery/services/dependency_helpers.py` | F12 | 15 | no |
| `discovery/services/machine_lists.py` | service | `discovery/services/machine_lists.py` | F12 | 72 | no |
| `discovery/domain/latest_snapshot.py` | domain | `discovery/domain/latest_snapshot.py` | F13 | 15 | no |
| `discovery/domain/artifact_upload.py` | domain | `discovery/domain/artifact_upload.py` | F13 | 46 | no |
| `discovery/domain/mention_outcome.py` | domain | `discovery/domain/mention_outcome.py` | F13 | 15 | no |
| `discovery/services/machine_claims.py` | service | `discovery/services/machine_claims.py` | F13 | 59 | no |
| `discovery/domain/machine_views.py` | domain | `discovery/domain/machine_views.py` | F13 | 82 | no |
| `discovery/domain/superseded_result.py` | domain | `discovery/domain/superseded_result.py` | F13 | 13 | no |
| `discovery/flow/domain/__init__.py` | init | `discovery/flow/domain/__init__.py` | F14 | 1 | no |
| `discovery/flow/domain/queue_figures.py` | domain | `discovery/flow/domain/queue_figures.py` | F14 | 49 | no |
| `discovery/flow/repositories/__init__.py` | init | `discovery/flow/repositories/__init__.py` | F14 | 1 | no |

The split units named below are the seams. The owning chapter keeps each seam and may rename a unit when it moves the code.

## Modules over 100 lines

| Module | Lines | Layer | Outcome |
| --- | --- | --- | --- |
| `auth/dependencies.py` | 164 | dependencies | split: `auth/dependencies.py`, `auth/services/principal.py` |
| `auth/jwt.py` | 119 | adapter | split: `auth/domain/claims.py`, `auth/adapters/jwt.py` |
| `auth/service.py` | 119 | service | split: `auth/services/users.py`, `auth/services/api_keys.py` |
| `candidates/controller.py` | 125 | controller | keep: one controller class, one concern |
| `candidates/repository/cards.py` | 101 | repository | keep: two row types of one query |
| `candidates/service.py` | 103 | service | keep: BestMention is the service's own value type |
| `discovery/artifact_upload.py` | 123 | service | split: `discovery/domain/artifact_upload.py`, `discovery/services/artifact_upload.py` |
| `discovery/candidate_emit.py` | 104 | service | keep: one service class, 104 lines |
| `discovery/candidate_service.py` | 130 | service | split: `discovery/domain/mention_outcome.py`, `discovery/services/candidate.py` |
| `discovery/db_headroom.py` | 101 | controller | split: `discovery/controllers/database_headroom.py`, `discovery/repositories/database_size.py`, `discovery/domain/database_limit.py` |
| `discovery/dependencies.py` | 255 | dependencies | split: `discovery/dependencies.py`, `discovery/services/dependency_helpers.py` |
| `discovery/emit.py` | 116 | service | keep: one service class; _EmitContext is private to it |
| `discovery/errors.py` | 101 | domain | keep: one error family, all subclass DiscoveryError |
| `discovery/flow/present.py` | 119 | domain | keep: one mapping class, one concern |
| `discovery/flow/state.py` | 124 | domain | keep: one pure rule set; its types exist only for it |
| `discovery/machine_controller.py` | 254 | controller | split: `discovery/controllers/machine_ingest.py`, `discovery/controllers/machine_tasks.py`, `discovery/controllers/machine_reads.py` |
| `discovery/repository/artifact_listing.py` | 137 | repository | split: `discovery/domain/artifact_filter.py`, `discovery/repositories/artifact_listing.py` |
| `discovery/repository/artifacts.py` | 137 | repository | split: `discovery/domain/artifact_values.py`, `discovery/repositories/artifacts.py` |
| `discovery/repository/candidate_completeness_tags.py` | 139 | repository | keep: one SQL concern, the completeness tag blocks; the inherited rows live in `discovery/repositories/candidate_inherited_categories.py` |
| `discovery/repository/queue_metrics.py` | 150 | repository | split: `discovery/domain/task_summary.py`, `discovery/repositories/queue_metrics.py` |
| `discovery/repository/task_clauses.py` | 154 | repository | keep: one concern, claim eligibility clauses |
| `discovery/repository/tasks.py` | 160 | repository | keep: one repository class, the task queue persistence |
| `discovery/service.py` | 291 | service | split: `discovery/services/machine.py`, `discovery/services/machine_claims.py`, `discovery/domain/machine_views.py` |
| `discovery/task_queue.py` | 154 | service | split: `discovery/domain/superseded_result.py`, `discovery/services/task_queue.py` |
| `documents/promotion.py` | 151 | service | keep: the port protocol and its one service |
| `documents/repository.py` | 210 | repository | keep: one repository class, one aggregate set |
| `fair_selection/audit.py` | 119 | repository | split: `fair_selection/domain/audit_report.py`, `fair_selection/repositories/audit.py` |
| `fair_selection/state_machine.py` | 379 | domain | split: `fair_selection/domain/state_machine.py`, `fair_selection/domain/phase_coverage.py`, `fair_selection/repositories/fair_selection_state.py` |
| `items/controller.py` | 121 | controller | keep: one controller class; a second class at the feature root breaks I1 |
| `locations/openplz/client.py` | 197 | adapter | split: `locations/adapters/openplz/client.py`, `locations/adapters/openplz/rate_limit.py`, `locations/adapters/openplz/errors.py` |
| `locations/service.py` | 115 | service | keep: one service class, 115 lines |
| `resolution/services/queue.py` | 355 | service | keep: one queue class with its verdict rules; a split needs service files outside the D5 touches |
| `search/embedding_repository.py` | 103 | repository | keep: one repository class |
| `search/leased_queue.py` | 148 | repository | keep: one queue class, claim and reclaim with row locks |
| `search/phase.py` | 149 | repository | split: `search/domain/phase_rules.py`, `search/repositories/phase.py` |
| `search/repositories/item_search.py` | 102 | repository | keep: one repository class, the item text reads and the row upsert |
| `suggestions/controller.py` | 114 | controller | keep: one controller class |
| `suggestions/handlers.py` | 285 | service | split: `suggestions/domain/suggestion_errors.py`, `suggestions/services/suggestion_handlers.py` |
| `suggestions/repository.py` | 122 | repository | keep: one repository class |
| `suggestions/service.py` | 178 | service | split: `suggestions/domain/suggestion_results.py`, `suggestions/services/suggestion.py` |
| `suggestions/submitters.py` | 116 | service | split: `suggestions/domain/submitter_types.py`, `suggestions/services/submitters.py` |
| `taxonomy/service.py` | 109 | service | keep: one error type and one service, one concern |
| `translation/document_read_service.py` | 131 | service | split: `translation/domain/translation_replies.py`, `translation/services/document_read.py` |
| `translation/plan.py` | 105 | domain | keep: pure plan types and their functions |
| `translation/queue.py` | 105 | service | keep: one queue class |
| `translation/repository.py` | 160 | repository | split: `translation/domain/translation_index.py`, `translation/repositories/translation.py` |
| `translation/service.py` | 128 | service | keep: one service class |
| `translation/snapshot_checks.py` | 130 | domain | keep: one ordered check list and its result types |
| `translation/snapshot_enqueue.py` | 156 | service | split: `translation/domain/page_state.py`, `translation/services/snapshot_enqueue.py`, `translation/repositories/snapshot_enqueue.py` |
| `translation/snapshot_repository.py` | 183 | repository | split: `translation/domain/snapshot_rows.py`, `translation/repositories/snapshot.py` |
| `translation/source.py` | 131 | repository | keep: one repository class |
| `translation/store.py` | 105 | adapter | split: `translation/adapters/translation_store.py`, `translation/domain/translation_payload.py` |
| `translation/task_repository.py` | 117 | repository | keep: one repository class |
| `voting/service.py` | 109 | service | split: `voting/domain/vote_results.py`, `voting/services/vote.py` |

## Allow-list entries

Each entry is one current violation. The owner is the chapter that removes it (D18). The files are `apps/api/tests/feature_layout/<feature>.txt`.

| Module | Rule | Owner |
| --- | --- | --- |
| `auth/guard_session.py` | I1 | F04 |
| `auth/guards.py` | I1 | F04 |
| `auth/jwt.py` | I1 | F04 |
| `auth/principal.py` | I1 | F04 |
| `candidates/card_builder.py` | I1 | F08 |
| `candidates/controller.py` | I2 | F08 |
| `candidates/detail.py` | I1 | F08 |
| `candidates/errors.py` | I1 | F08 |
| `candidates/etag.py` | I1 | F08 |
| `candidates/links.py` | I1 | F08 |
| `candidates/list_query.py` | I1 | F08 |
| `candidates/localize.py` | I1 | F08 |
| `candidates/repository/card_repository.py` | I1 | F08 |
| `candidates/repository/card_search.py` | I1 | F08 |
| `candidates/repository/cards.py` | I1 | F08 |
| `candidates/repository/composite.py` | I1 | F08 |
| `candidates/repository/descriptions.py` | I1 | F08 |
| `candidates/repository/public_filter.py` | I1 | F08 |
| `candidates/repository/public_order.py` | I1 | F08 |
| `candidates/repository/public_scores.py` | I1 | F08 |
| `candidates/repository/screenshots.py` | I1 | F08 |
| `candidates/repository/tag_scores.py` | I1 | F08 |
| `candidates/repository/translations.py` | I1 | F08 |
| `candidates/roles.py` | I1 | F08 |
| `candidates/screenshot_service.py` | I1 | F08 |
| `candidates/search_plan.py` | I1 | F08 |
| `candidates/translation_summary.py` | I1 | F08 |
| `documents/document_read.py` | I1 | F06 |
| `documents/promotion.py` | I1 | F06 |
| `documents/query.py` | I1 | F06 |
| `fair_selection/audit.py` | I1 | F03 |
| `fair_selection/pipelines.py` | I1 | F03 |
| `fair_selection/state_machine.py` | I1 | F03 |
| `locations/openplz/client.py` | I1 | F02 |
| `locations/openplz/models.py` | I1 | F02 |
| `metrics/fair_selection_metrics.py` | I1 | F03 |
| `metrics/fair_selection_registry.py` | I1 | F03 |
| `search/clock.py` | I1 | F09 |
| `search/cloudflare_embedder.py` | I1 | F09 |
| `search/complete.py` | I1 | F09 |
| `search/embedder_breaker.py` | I1 | F09 |
| `search/embedder_budget.py` | I1 | F09 |
| `search/embedder_cache.py` | I1 | F09 |
| `search/embedder_factory.py` | I1 | F09 |
| `search/embedding_repository.py` | I1 | F09 |
| `search/enqueue.py` | I1 | F09 |
| `search/errors.py` | I1 | F09 |
| `search/fusion.py` | I1 | F09 |
| `search/hashing.py` | I1 | F09 |
| `search/keyword.py` | I1 | F09 |
| `search/leased_queue.py` | I1 | F09 |
| `search/leased_settle.py` | I1 | F09 |
| `search/legs.py` | I1 | F09 |
| `search/machine_controller.py` | I1 | F09 |
| `search/params.py` | I1 | F09 |
| `search/phase.py` | I1 | F09 |
| `search/query.py` | I1 | F09 |
| `search/query_embedder.py` | I1 | F09 |
| `search/queue.py` | I1 | F09 |
| `search/rate_limit.py` | I1 | F09 |
| `search/results.py` | I1 | F09 |
| `search/retrieval.py` | I1 | F09 |
| `search/scoring.py` | I1 | F09 |
| `search/similarity.py` | I1 | F09 |
| `search/task_settle.py` | I1 | F09 |
| `search/task_states.py` | I1 | F09 |
| `search/text.py` | I1 | F09 |
| `search/translation_subscriber.py` | I1 | F09 |
| `search/vector.py` | I1 | F09 |
| `search/vector_scan.py` | I1 | F09 |
| `suggestions/filters.py` | I1 | F07 |
| `suggestions/handlers.py` | I1 | F07 |
| `suggestions/query.py` | I1 | F07 |
| `suggestions/slugs.py` | I1 | F07 |
| `suggestions/submission.py` | I1 | F07 |
| `suggestions/submitter.py` | I1 | F07 |
| `suggestions/submitters.py` | I1 | F07 |
| `suggestions/transitions.py` | I1 | F07 |
| `taxonomy/crosswalk.py` | I1 | F06 |
| `translation/checks.py` | I1 | F10 |
| `translation/coverage.py` | I1 | F10 |
| `translation/deferred.py` | I1 | F10 |
| `translation/document_read_service.py` | I1 | F10 |
| `translation/enqueue.py` | I1 | F10 |
| `translation/errors.py` | I1 | F10 |
| `translation/events.py` | I1 | F10 |
| `translation/lanes.py` | I1 | F10 |
| `translation/machine_controller.py` | I1 | F10 |
| `translation/plan.py` | I1 | F10 |
| `translation/priority.py` | I1 | F10 |
| `translation/queue.py` | I1 | F10 |
| `translation/read_service.py` | I1 | F10 |
| `translation/snapshot_checks.py` | I1 | F10 |
| `translation/snapshot_completion.py` | I1 | F10 |
| `translation/snapshot_enqueue.py` | I1 | F10 |
| `translation/snapshot_machine_controller.py` | I1 | F10 |
| `translation/snapshot_outcomes.py` | I1 | F10 |
| `translation/snapshot_queue.py` | I1 | F10 |
| `translation/snapshot_repository.py` | I1 | F10 |
| `translation/snapshot_store.py` | I1 | F10 |
| `translation/source.py` | I1 | F10 |
| `translation/source_hash.py` | I1 | F10 |
| `translation/store.py` | I1 | F10 |
| `translation/task_repository.py` | I1 | F10 |
| `translation/text.py` | I1 | F10 |
| `translation/unit.py` | I1 | F10 |
| `voting/thresholds.py` | I1 | F07 |

Entries per feature and owner:

- `auth`: 4 (F04 4)
- `candidates`: 23 (F08 23)
- `discovery`: 112 (F11 37, F12 14, F13 19, F14 42)
- `documents`: 3 (F06 3)
- `fair_selection`: 3 (F03 3)
- `locations`: 2 (F02 2)
- `metrics`: 2 (F03 2)
- `search`: 33 (F09 33)
- `suggestions`: 8 (F07 8)
- `taxonomy`: 1 (F06 1)
- `translation`: 27 (F10 27)
- `voting`: 1 (F07 1)

## Importers of each feature

Modules outside a feature folder that import it: app code, tests and scripts.

### auth

- app: 11
  - `app/features/discovery/candidate_machine_controller.py`
  - `app/features/discovery/dependencies.py`
  - `app/features/discovery/guards.py`
  - `app/features/discovery/machine_controller.py`
  - `app/features/search/machine_controller.py`
  - `app/features/suggestions/dependencies.py`
  - `app/features/suggestions/submission.py`
  - `app/features/suggestions/submitter.py`
  - `app/features/translation/machine_controller.py`
  - `app/features/translation/snapshot_machine_controller.py`
  - `app/main.py`
- tests: 30
  - `tests/auth_support.py`
  - `tests/discovery_support.py`
  - `tests/test_api_key_service.py`
  - `tests/test_auth_request_resolution.py`
  - `tests/test_current_user.py`
  - `tests/test_discovery_emit.py`
  - `tests/test_discovery_entity_dedup.py`
  - `tests/test_discovery_fanout.py`
  - `tests/test_discovery_flow_aggregates.py`
  - `tests/test_discovery_flow_route.py`
  - `tests/test_discovery_idempotency.py`
  - `tests/test_discovery_machine_api.py`
  - `tests/test_discovery_machine_catalogue_read.py`
  - `tests/test_discovery_machine_entities.py`
  - `tests/test_discovery_run.py`
  - `tests/test_discovery_runs_hygiene.py`
  - `tests/test_discovery_runs_stage.py`
  - `tests/test_discovery_task_requeue.py`
  - `tests/test_guard_session.py`
  - `tests/test_issue_api_key_script.py`
  - `tests/test_jwt_verifier.py`
  - `tests/test_me_endpoint.py`
  - `tests/test_principal.py`
  - `tests/test_role_guards.py`
  - `tests/test_set_user_role.py`
  - `tests/test_suggestion_requirement_kind.py`
  - `tests/test_suggestions_machine_submit.py`
  - `tests/test_suggestions_read.py`
  - `tests/test_suggestions_submit.py`
  - `tests/test_vote_endpoints.py`
- scripts: 2
  - `scripts/issue_api_key.py`
  - `scripts/set_user_role.py`

### candidates

- app: 4
  - `app/features/translation/document_read_service.py`
  - `app/features/translation/read_service.py`
  - `app/features/translation/source.py`
  - `app/main.py`
- tests: 2
  - `tests/test_candidate_completeness_tags.py`
  - `tests/test_candidates_browse.py`
- scripts: 0

### discovery

- app: 45
  - `app/features/candidates/controller.py`
  - `app/features/candidates/dependencies.py`
  - `app/features/candidates/detail.py`
  - `app/features/candidates/errors.py`
  - `app/features/candidates/links.py`
  - `app/features/candidates/repository/card_repository.py`
  - `app/features/candidates/repository/cards.py`
  - `app/features/candidates/repository/composite.py`
  - `app/features/candidates/repository/descriptions.py`
  - `app/features/candidates/repository/public_filter.py`
  - `app/features/candidates/repository/public_order.py`
  - `app/features/candidates/repository/screenshots.py`
  - `app/features/candidates/repository/tag_scores.py`
  - `app/features/candidates/repository/translations.py`
  - `app/features/candidates/router.py`
  - `app/features/candidates/screenshot_service.py`
  - `app/features/candidates/service.py`
  - `app/features/search/complete.py`
  - `app/features/search/embedder_budget.py`
  - `app/features/search/embedding_repository.py`
  - `app/features/search/enqueue.py`
  - `app/features/search/errors.py`
  - `app/features/search/keyword.py`
  - `app/features/search/leased_queue.py`
  - `app/features/search/leased_settle.py`
  - `app/features/search/machine_controller.py`
  - `app/features/search/queue.py`
  - `app/features/search/repository.py`
  - `app/features/search/task_settle.py`
  - `app/features/translation/document_read_service.py`
  - `app/features/translation/errors.py`
  - `app/features/translation/machine_controller.py`
  - `app/features/translation/queue.py`
  - `app/features/translation/repository.py`
  - `app/features/translation/router.py`
  - `app/features/translation/service.py`
  - `app/features/translation/snapshot_checks.py`
  - `app/features/translation/snapshot_completion.py`
  - `app/features/translation/snapshot_enqueue.py`
  - `app/features/translation/snapshot_machine_controller.py`
  - `app/features/translation/snapshot_queue.py`
  - `app/features/translation/snapshot_repository.py`
  - `app/features/translation/source.py`
  - `app/features/translation/task_repository.py`
  - `app/main.py`
- tests: 68
  - `tests/completeness_world.py`
  - `tests/machine_support.py`
  - `tests/test_backfill_search.py`
  - `tests/test_backfill_search_locale.py`
  - `tests/test_backfill_translations.py`
  - `tests/test_c4_category_contract.py`
  - `tests/test_candidate_completeness.py`
  - `tests/test_candidate_completeness_tags.py`
  - `tests/test_candidate_tag_scores.py`
  - `tests/test_candidates_public_api.py`
  - `tests/test_consensus_ceiling.py`
  - `tests/test_db_headroom.py`
  - `tests/test_discovery_artifacts_api.py`
  - `tests/test_discovery_budgets.py`
  - `tests/test_discovery_candidate_emit.py`
  - `tests/test_discovery_candidate_emit_payload.py`
  - `tests/test_discovery_candidate_key.py`
  - `tests/test_discovery_candidate_tags.py`
  - `tests/test_discovery_catalogue_refresh.py`
  - `tests/test_discovery_claim_lock.py`
  - `tests/test_discovery_emit_service.py`
  - `tests/test_discovery_enqueue_artifact.py`
  - `tests/test_discovery_entity_dedup.py`
  - `tests/test_discovery_fanout.py`
  - `tests/test_discovery_flow_aggregates.py`
  - `tests/test_discovery_flow_route.py`
  - `tests/test_discovery_flow_stage_removed.py`
  - `tests/test_discovery_flow_state.py`
  - `tests/test_discovery_flow_topology.py`
  - `tests/test_discovery_idempotency.py`
  - `tests/test_discovery_list_providers.py`
  - `tests/test_discovery_machine_api.py`
  - `tests/test_discovery_machine_collaborators.py`
  - `tests/test_discovery_operations_runbook.py`
  - `tests/test_discovery_phase_aware_claim_order.py`
  - `tests/test_discovery_pipeline.py`
  - `tests/test_discovery_queue_summary.py`
  - `tests/test_discovery_render_epoch.py`
  - `tests/test_discovery_render_gate.py`
  - `tests/test_discovery_repository_characterization.py`
  - `tests/test_discovery_repository_split.py`
  - `tests/test_discovery_retention.py`
  - `tests/test_discovery_run.py`
  - `tests/test_discovery_runs_hygiene.py`
  - `tests/test_discovery_runs_stage.py`
  - `tests/test_discovery_service_errors.py`
  - `tests/test_discovery_stage_sync.py`
  - `tests/test_discovery_tags.py`
  - `tests/test_discovery_task_queue.py`
  - `tests/test_discovery_task_requeue.py`
  - `tests/test_discovery_task_superseded.py`
  - `tests/test_discovery_text_extracted.py`
  - `tests/test_embedding_machine_api.py`
  - `tests/test_embedding_queue.py`
  - `tests/test_extraction_docs.py`
  - `tests/test_guard_session.py`
  - `tests/test_object_store_metered.py`
  - `tests/test_query_embedder.py`
  - `tests/test_search_fallback.py`
  - `tests/test_shared_paging_locale.py`
  - `tests/test_snapshot_enqueue_backfill.py`
  - `tests/test_snapshot_enqueue_upload.py`
  - `tests/test_snapshot_queue.py`
  - `tests/test_task_page_completeness.py`
  - `tests/test_translation_machine_api.py`
  - `tests/test_translation_queue.py`
  - `tests/test_upgrade_tail_translations.py`
  - `tests/translation_read_support.py`
- scripts: 7
  - `scripts/backfill_common.py`
  - `scripts/backfill_search.py`
  - `scripts/backfill_snapshot_translations.py`
  - `scripts/backfill_translations.py`
  - `scripts/consensus_ceiling_report.py`
  - `scripts/export_machine_contract.py`
  - `scripts/upgrade_tail_translations.py`

### documents

- app: 6
  - `app/features/discovery/dependencies.py`
  - `app/features/suggestions/dependencies.py`
  - `app/features/suggestions/handlers.py`
  - `app/features/suggestions/service.py`
  - `app/features/taxonomy/router.py`
  - `app/main.py`
- tests: 17
  - `tests/suggestion_support.py`
  - `tests/test_discovery_candidate_emit.py`
  - `tests/test_discovery_emit_service.py`
  - `tests/test_document_category_repository.py`
  - `tests/test_document_conflict_query.py`
  - `tests/test_document_jurisdiction_path.py`
  - `tests/test_document_promotion_port.py`
  - `tests/test_document_repository.py`
  - `tests/test_document_service.py`
  - `tests/test_promote_new_document.py`
  - `tests/test_promote_requirement_edge.py`
  - `tests/test_shared_paging_locale.py`
  - `tests/test_suggestion_duplicates.py`
  - `tests/test_suggestion_list_filters.py`
  - `tests/test_suggestion_service.py`
  - `tests/test_suggestion_transitions.py`
  - `tests/test_vote_service.py`
- scripts: 0

### events

- app: 6
  - `app/features/discovery/dependencies.py`
  - `app/features/suggestions/dependencies.py`
  - `app/features/suggestions/service.py`
  - `app/features/suggestions/transitions.py`
  - `app/features/voting/dependencies.py`
  - `app/features/voting/service.py`
- tests: 11
  - `tests/suggestion_support.py`
  - `tests/test_discovery_candidate_emit.py`
  - `tests/test_discovery_emit_service.py`
  - `tests/test_promote_new_document.py`
  - `tests/test_promote_requirement_edge.py`
  - `tests/test_suggestion_duplicates.py`
  - `tests/test_suggestion_event_log.py`
  - `tests/test_suggestion_list_filters.py`
  - `tests/test_suggestion_service.py`
  - `tests/test_suggestion_transitions.py`
  - `tests/test_vote_service.py`
- scripts: 0

### fair_selection

- app: 1
  - `app/features/metrics/fair_selection_registry.py`
- tests: 5
  - `tests/features/fair_selection/test_snapshot_pipeline_key.py`
  - `tests/features/fair_selection/test_state_transitions.py`
  - `tests/integration/fair_selection/test_coverage_tracking.py`
  - `tests/integration/fair_selection/test_phase_transitions.py`
  - `tests/test_fair_selection_state_machine.py`
- scripts: 0

### locales

- app: 1
  - `app/main.py`
- tests: 1
  - `tests/test_seed_i18n.py`
- scripts: 1
  - `scripts/enable_locale.py`

### locations

- app: 1
  - `app/main.py`
- tests: 4
  - `tests/test_import_openplz_incremental.py`
  - `tests/test_locations_repository.py`
  - `tests/test_openplz_client.py`
  - `tests/test_shared_paging_locale.py`
- scripts: 1
  - `scripts/import_openplz_locations.py`

### metrics

- app: 1
  - `app/features/fair_selection/state_machine.py`
- tests: 1
  - `tests/features/metrics/test_fair_selection_metrics.py`
- scripts: 0

### search

- app: 21
  - `app/features/candidates/card_builder.py`
  - `app/features/candidates/controller.py`
  - `app/features/candidates/dependencies.py`
  - `app/features/candidates/repository/card_search.py`
  - `app/features/candidates/repository/cards.py`
  - `app/features/candidates/repository/public_filter.py`
  - `app/features/candidates/search_plan.py`
  - `app/features/discovery/candidate_service.py`
  - `app/features/discovery/dependencies.py`
  - `app/features/discovery/flow/queues.py`
  - `app/features/discovery/flow/service.py`
  - `app/features/discovery/router.py`
  - `app/features/translation/queue.py`
  - `app/features/translation/repository.py`
  - `app/features/translation/router.py`
  - `app/features/translation/service.py`
  - `app/features/translation/snapshot_completion.py`
  - `app/features/translation/snapshot_outcomes.py`
  - `app/features/translation/snapshot_queue.py`
  - `app/features/translation/snapshot_repository.py`
  - `app/features/translation/task_repository.py`
- tests: 27
  - `tests/features/search/test_leased_queue_phase_grouping.py`
  - `tests/integration/fair_selection/conftest.py`
  - `tests/integration/fair_selection/test_rollback.py`
  - `tests/integration/fair_selection/test_stress.py`
  - `tests/query_embedder_support.py`
  - `tests/search_locale_support.py`
  - `tests/search_query_world.py`
  - `tests/search_support.py`
  - `tests/test_embedding_complete.py`
  - `tests/test_embedding_phase.py`
  - `tests/test_embedding_queue.py`
  - `tests/test_query_embedder.py`
  - `tests/test_search_enqueue.py`
  - `tests/test_search_fallback.py`
  - `tests/test_search_fusion.py`
  - `tests/test_search_hashing.py`
  - `tests/test_search_locale_enqueue.py`
  - `tests/test_search_locale_text.py`
  - `tests/test_search_query.py`
  - `tests/test_search_rate_limit.py`
  - `tests/test_search_scoring.py`
  - `tests/test_search_service.py`
  - `tests/test_search_text.py`
  - `tests/test_search_translated_retrieval.py`
  - `tests/test_snapshot_queue.py`
  - `tests/test_translation_queue.py`
  - `tests/test_vector_scan.py`
- scripts: 4
  - `scripts/backfill_search.py`
  - `scripts/backfill_search_locale.py`
  - `scripts/backfill_translations.py`
  - `scripts/upgrade_tail_translations.py`

### suggestions

- app: 10
  - `app/features/discovery/candidate_emit.py`
  - `app/features/discovery/candidate_emit_skip.py`
  - `app/features/discovery/candidate_key.py`
  - `app/features/discovery/dependencies.py`
  - `app/features/discovery/emit.py`
  - `app/features/discovery/emit_submit.py`
  - `app/features/voting/controller.py`
  - `app/features/voting/dependencies.py`
  - `app/features/voting/service.py`
  - `app/main.py`
- tests: 19
  - `tests/suggestion_support.py`
  - `tests/test_discovery_candidate_emit.py`
  - `tests/test_discovery_candidate_key.py`
  - `tests/test_discovery_emit_service.py`
  - `tests/test_guard_session.py`
  - `tests/test_promote_new_document.py`
  - `tests/test_promote_requirement_edge.py`
  - `tests/test_shared_paging_locale.py`
  - `tests/test_suggestion_core_structure.py`
  - `tests/test_suggestion_duplicates.py`
  - `tests/test_suggestion_list_filters.py`
  - `tests/test_suggestion_requirement_kind.py`
  - `tests/test_suggestion_service.py`
  - `tests/test_suggestion_slugs.py`
  - `tests/test_suggestion_submitters.py`
  - `tests/test_suggestion_transitions.py`
  - `tests/test_suggestions_machine_submit.py`
  - `tests/test_vote_endpoints.py`
  - `tests/test_vote_service.py`
- scripts: 0

### taxonomy

- app: 15
  - `app/features/candidates/dependencies.py`
  - `app/features/candidates/service.py`
  - `app/features/discovery/candidate_admin_service.py`
  - `app/features/discovery/candidate_codes.py`
  - `app/features/discovery/candidate_list_items.py`
  - `app/features/discovery/candidate_service.py`
  - `app/features/discovery/dependencies.py`
  - `app/features/discovery/taxonomy_machine_controller.py`
  - `app/features/documents/controller.py`
  - `app/features/documents/dependencies.py`
  - `app/features/documents/document_read.py`
  - `app/features/documents/service.py`
  - `app/features/suggestions/dependencies.py`
  - `app/features/suggestions/handlers.py`
  - `app/main.py`
- tests: 16
  - `tests/suggestion_support.py`
  - `tests/test_c4_category_contract.py`
  - `tests/test_discovery_candidate_emit.py`
  - `tests/test_discovery_emit_service.py`
  - `tests/test_document_jurisdiction_path.py`
  - `tests/test_document_service.py`
  - `tests/test_promote_new_document.py`
  - `tests/test_promote_requirement_edge.py`
  - `tests/test_shared_paging_locale.py`
  - `tests/test_suggestion_duplicates.py`
  - `tests/test_suggestion_list_filters.py`
  - `tests/test_suggestion_service.py`
  - `tests/test_suggestion_transitions.py`
  - `tests/test_taxonomy_repository.py`
  - `tests/test_taxonomy_service.py`
  - `tests/test_vote_service.py`
- scripts: 1
  - `scripts/export_machine_contract.py`

### translation

- app: 12
  - `app/features/candidates/card_builder.py`
  - `app/features/candidates/controller.py`
  - `app/features/candidates/dependencies.py`
  - `app/features/candidates/router.py`
  - `app/features/candidates/translation_summary.py`
  - `app/features/discovery/candidate_service.py`
  - `app/features/discovery/dependencies.py`
  - `app/features/discovery/flow/queues.py`
  - `app/features/discovery/flow/translation.py`
  - `app/features/discovery/router.py`
  - `app/features/search/service.py`
  - `app/features/search/translation_subscriber.py`
- tests: 19
  - `tests/features/translation/test_fair_selection_priority.py`
  - `tests/features/translation/test_priority_bands.py`
  - `tests/search_locale_support.py`
  - `tests/snapshot_machine_support.py`
  - `tests/test_document_translation_api.py`
  - `tests/test_search_locale_text.py`
  - `tests/test_snapshot_enqueue_layering.py`
  - `tests/test_snapshot_enqueue_mentions.py`
  - `tests/test_snapshot_machine_api.py`
  - `tests/test_snapshot_machine_store.py`
  - `tests/test_snapshot_phase_priority.py`
  - `tests/test_snapshot_priority.py`
  - `tests/test_snapshot_upsert.py`
  - `tests/test_translation_complete.py`
  - `tests/test_translation_enqueue.py`
  - `tests/test_translation_queue.py`
  - `tests/test_translation_source_hash.py`
  - `tests/test_translation_store.py`
  - `tests/translation_support.py`
- scripts: 4
  - `scripts/backfill_search_locale.py`
  - `scripts/backfill_snapshot_translations.py`
  - `scripts/backfill_translations.py`
  - `scripts/upgrade_tail_translations.py`

### voting

- app: 3
  - `app/features/suggestions/controller.py`
  - `app/features/suggestions/router.py`
  - `app/main.py`
- tests: 3
  - `tests/test_thresholds.py`
  - `tests/test_vote_service.py`
  - `tests/test_vote_tally.py`
- scripts: 0

## String-literal module paths (D19)

| Location | String | Kind | Action |
| --- | --- | --- | --- |
| `tests/features/fair_selection/test_state_transitions.py:367` | `app.features.fair_selection.state_machine.transition_phase` | mock.patch target | F03: rewrite to the unit that holds the symbol (domain/state_machine.py, domain/phase_coverage.py or repositories/fair_selection_state.py) |
| `tests/features/fair_selection/test_state_transitions.py:460` | `app.features.fair_selection.state_machine.increment_phase_transition` | mock.patch target | F03: same as line 367 |
| `tests/features/fair_selection/test_state_transitions.py:497` | `app.features.fair_selection.state_machine.phase_transition_blocked` | mock.patch target | F03: same as line 367 |
| `tests/search_api_fixtures.py:36` | `app.features.search.dependencies.get_query_embedder` | monkeypatch target | none: dependencies.py keeps its path (D5) |
| `tests/test_auth_request_resolution.py:123` | `app.features.auth.dependencies` | importlib.import_module target | none: dependencies.py keeps its path; F04 moves helpers, not the module |
| `tests/test_suggestion_core_structure.py:47` | `app.features.suggestions.filters` | __module__ string | F07: rewrite to app.features.suggestions.domain.filters |
| `tests/test_candidate_completeness.py:305` | `app.features.candidates` | package string | none: the package keeps its path |
| `tests/test_snapshot_enqueue_layering.py:32` | `app.features.discovery.repository` | guard prefix (not a patch target) | F11: the guard prefix changes to app.features.discovery.repositories with the package rename |
| `tests/test_snapshot_enqueue_layering.py:23` | `app.features.translation. and repository` | guard prefix (not a patch target) | C1 loop 1 widens the match to the plural name; no path change |
| `tests/test_snapshot_enqueue_layering.py:49` | `app.features.translation.snapshot_repository (synthetic source)` | synthetic source for a guard test | none: the guard test input is synthetic; F10 keeps it or updates it with the module |
| `tests/test_snapshot_enqueue_layering.py:52` | `app.features.translation.snapshot_repository.SnapshotRepository` | expected dotted name in a guard test | none: synthetic; F10 decides with the module |
| `tests/test_architecture.py:143` | `app.features. (prefix)` | guard prefix (not a patch target) | none |
| `tests/test_architecture.py:144` | `app.features. (prefix)` | guard prefix (not a patch target) | none |
| `tests/test_document_translation_api.py:319` | `app.features. (prefix)` | guard prefix (not a patch target) | none |
| `tests/test_document_translation_api.py:321` | `app.features.translation. (prefix)` | guard prefix (not a patch target) | none |
| `app/schema/discovery/flow.py:33` | `app.features.discovery.flow.state.StageState` | docstring name | F14: docstring to app.features.discovery.flow.domain.state.StageState |
| `app/schema/discovery/flow.py:43` | `app.features.discovery.budget_resources.BudgetResource` | docstring name | F14: docstring to app.features.discovery.domain.budget_resources.BudgetResource |


The decisions file (D19) records 13 string targets. This scan finds 7 strings that name a module at run time (three mock.patch targets, one monkeypatch target, one importlib target, one __module__ check and one package path). It finds 2 docstring names and 8 guard strings or prefixes that need no rewrite. The owners confirm the count with the chief of staff.

## Import cycles

| Cycle | Features | Edges (import lines, app code) |
| --- | --- | --- |
| K1 | candidates, discovery, search, translation | candidates to discovery 27, candidates to search 13, candidates to translation 10, discovery to search 7, discovery to translation 7, search to discovery 16, search to translation 3, translation to candidates 7, translation to discovery 20, translation to search 20 (import lines, app code) |
| K2 | documents, taxonomy | documents to taxonomy 5, taxonomy to documents 1 |
| K3 | suggestions, voting | suggestions to voting 2, voting to suggestions 4 |
| K4 | fair_selection, metrics | fair_selection to metrics 1, metrics to fair_selection 1 |

## Legacy paths for Z1

| Live doc location | Legacy path | After the move |
| --- | --- | --- |
| `docs/operations/discovery-layer.md:477` | `app/features/discovery/emit_preview.py` | discovery/domain/emit_preview.py (F14) |
| `docs/operations/candidate-view.md:108` | `app/features/search/` | folder stays; modules move (F09) |
| `docs/planning/STATUS.md:12` | `app/features/documents/` | folder stays; modules move (F06) |
| `docs/planning/STATUS.md:13` | `app/features/locations/` | folder stays; modules move (F02) |
| `docs/planning/STATUS.md:18` | `app/features/auth/` | folder stays; modules move (F04) |
| `docs/planning/STATUS.md:19` | `app/features/discovery/ and app/features/suggestions/` | folders stay; modules move (F11 to F14, F07) |
| `docs/planning/directions/backend-api/03-auth-and-roles.md:59` | `app/features/auth/` | folder stays; modules move (F04) |
| `docs/planning/directions/data-model-migrations/04-openplz-location-import.md:23` | `app/features/locations/` | folder stays; the openplz package moves to adapters/openplz/ (F02) |

