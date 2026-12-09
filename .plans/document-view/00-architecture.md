# Document view - architecture

This package makes the documents view read like the candidate view: one card kit, a document page that mirrors the candidate page, text in the reader's language, and category coverage that moves the document rating.

## Purpose

The public documents list reads resolved documents since PRs 478 to 480 (2026-12-08). Three problems remain.

- The document detail page is thin. It shows a title card, a requirements section and the official source link. The API sends `ingress` and `egress`, but the web type drops them.
- The score is low. `rating = 0.5 × (steps done / 4) + 0.5 × category confidence`. A card with no category scores at most 0.375. 3,643 of 3,894 documents (93.6%) have no category. Read-only counts, 2026-12-09.
- Text is not in the reader's language. Translation covers the title and the description only. Evidence stays German. Four locales (en, pl, ro, ru) cover about 32% of candidates.

Intended outcome: one visual language, a document page in candidate order with document fields, a real summary, content in the reader's language without extra steps, and category coverage that moves the score.

### In scope

- API: document detail fields, members, sources, captures, related documents, aliases, summary ladder, inline translated text, evidence translation.
- Web: shared card kit, document page, related and alias sections, locale handling, one disclaimer.
- Discovery: page-level categories, PVOG crosswalk backfill, category gold set, calibrated confidence, prompt or model change if the gold set needs it.
- Docs under `docs/operations/`, the release, and the post-release live steps.

### Out of scope

- Group labels (D12b), a "suggest a category" prompt, a printable checklist from `ingress`, list latency, re-trimming candidate descriptions (D-5).
- Person-level resolution, retiring `/candidates`, populating `document_requirement` (D-11).

## Stack and paths

- API: `apps/api`, Litestar, SQLAlchemy 2 with psycopg 3, Alembic, Pydantic v2.
- Web: `apps/web`, React with Vite and TanStack Query. `apps/web/CLAUDE.md` sets the layer rules.
- Discovery: `apps/discovery-ingest`, the extraction and translation workers.
- Docs: `docs/operations/`.

## Structure

- A document is a set of candidates (its members). Its detail is built from the members by `DocumentCardAssembler`. It no longer reads an empty table.
- Summary ladder (D-4): rung 0 is the representative's description. Rung 1 is a composed extractive text. Rung 2 is a guarded German synthesis stored on the document. Rungs 1 and 2 apply only when rung 0 fails the quality check or when two or more distinct sources exist.
- Translation: card text moves into `candidate_translation` columns (L1). The API serves it inline for the request locale (L2). A document summary at rung 1 or 2 is translated as a document unit (L3). Evidence text is translated after a measurement (L4).
- Categories: a page keeps its codes even without a grounded document (K1). A PVOG leaf maps to codes through a reviewed crosswalk (K2). Confidence per code is calibrated against a gold set (K4).

## Invariants

| ID | Invariant | Enforced by |
| --- | --- | --- |
| I1 | Every candidate, document, neighbour, source, member and related item renders through the shared card kit. No feature builds its own card for these. | Architecture test `test_features_import_no_sibling_feature_components` (V4). |
| I2 | A singleton document's detail equals its candidate's detail on the shared fields. The description may differ only when rung 1 or 2 applies. This amends document-resolution I2. | Test `test_singleton_document_detail_matches_candidate_detail` (V1). Parity script over 200 documents after R1 (R1, P1). |
| I3 | Every localized response field says which language it holds (`text_locale`). Every query whose service sends a locale has the locale in its key. | Tests `test_card_falls_back_to_german_without_a_translation` (L2) and `test_architecture_fails_when_a_locale_query_key_omits_the_locale` (L6). |
| I4 | No per-item machine or stale label exists. The one disclaimer lives in one component. | Test `test_no_machine_note_renders_in_the_translation_body` (L5a). Grep check in the chapter gate. |
| I5 | An extraction change must not lower the grounded rate or the tag precision on the 20 gold pages. This package replaces document-resolution I5 with an extraction gold gate. | Gold gate run by K1 and K4 on the 20 gold pages, recorded in the ledger. |
| I6 | The database stays under `DB_SOFT_LIMIT_BYTES` with margin. The document-resolution baseline left 210 MB of headroom. | Size probe at R1 and at each P1 step. Counts only. |
| I7 | Services, repositories and domain do not import Litestar. Cross-feature collaborators come through a Litestar DI provider. Web import direction: container to components and hooks to services to types. | `apps/api/tests/test_feature_layout.py` and `apps/web/src/architecture.test.ts`. |
| I8 | Chapters never push and never change lock files. Installs use the public registries. | Chief of staff checks `git diff --name-only` before each integration. Gate reverts any lock change. |

## Decided

- The decisions D-1 to D-12 and the conversion decisions C-1 to C-13 are in [gaps-and-decisions.md](gaps-and-decisions.md). Do not re-decide them during implementation.
- The API changes are additive (document-resolution rule). New fields are nullable or have defaults. `requirements` stays in the API. The page stops reading it (D-11).
- The public switch is still the build variable `VITE_DOCUMENTS_SOURCE`. Setting it to `candidates` rolls the list back. No data changes on rollback.
- Translated title and description move into database columns (D-6). This amends document-resolution D17 for these two fields only. Card descriptions keep the `excerpt[:300]` trim (D-5).

## Open

The open questions are in [gaps-and-decisions.md](gaps-and-decisions.md) (O-1 to O-8). Each has a default that applies when nobody answers. The release does not wait for the open items unless their table says so.
