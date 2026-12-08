# Document resolution - gaps and decisions

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| D-1 | The canonical entity is the existing `document` table, extended. | The table was built for this role. It is empty, and its endpoints, web route, categories and requirement edges exist. | D1, D8, D9 |
| D-2 | Documents are sibling types. Groups link them. | The owner decided this. It keeps "driving license is not a passport" correct and merges only high-precision matches. | D2, D4, D12 |
| D-3 | Auto-accept all proposals. There is no review queue. | The owner decided this. The safety nets are listed in gap 14 of the plan. | D4, D6 |
| D-4 | Resolution confidence discounts the card confidence, as the architecture defines. | The owner decided to fold it into the current confidence score. | D2, D8 |
| D-5 | The document scope is the lowest common ancestor (LCA) of its members' jurisdictions. | It fits the existing jurisdiction path and keeps national documents at `DE`. | D3, D4 |
| D-6 | Incremental assignment with hysteresis and tombstone redirects. Never global re-clustering. | Ids stay stable. | D4, D9 |
| D-7 | Retrieval uses the existing German vectors over assigned members. There is no new vector table. | It avoids index growth. Title-only vectors depend on D0 (O-2). | D3, D4 |
| D-8 | Evidence: alias, title cosine, best-member cosine, category agreement, edge Jaccard, jurisdiction and URL overlap. The LLM sees only the ambiguous band, with at most five documents or "none", at temperature 0, with JSON output. | Precision at a bounded cost. | D2, D4, D6 |
| D-9 | The confidence is calibrated against the gold set. It stores `calibration_version`. | A number that means the measured precision. | D2, D7 |
| D-10 | A dedicated leased queue, `resolution_task`, is enqueued on embedding completion and drained by `discovery-resolve.yml`. | It matches the embedding and translation queues. | D5, D6 |
| D-11 | Title, description and translations read through the representative member: best rating, then mentions, then id. | No new translation work. | D8, D9 |
| D-12 | Aliases serve search through their own leg. They never enter embeddings. | This prevents the feedback loop (I4). | D10 |
| D-13 | The public switch is the build variable `VITE_DOCUMENTS_SOURCE`, with the default `candidates`. Rollback sets the same variable. | The switch is instant, and no data is rolled back. | D11, D14 |
| D-14 | Out of scope: knowledge graph, person-level resolution, ontology learning, review interface, changes to `llm_extract`, retiring `/candidates`, and populating `document_requirement`. | The owner's answers and gap 1 of the plan. | All |
| D-15 | Sentence fragments stay candidates only. A fragment (a clause that names no document type) gets no document, and invariant I1 is amended to cover document-like candidates. A classifier chapter (D16) marks fragments. Owner decision, 2026-12-08. | About half the production titles are clauses. Each one would otherwise appear as a document on the public list. | D16, D4, D5, D13, D14 |
| D-16 | Operator entrypoints (D17) run the backfill enqueue and the group pass by hand. Title-only vectors (O-2) stay out of scope. Owner decision, 2026-12-08. | The owner accepted the current retrieval for this release. | D13, D17 |
| C-1 | The D10 touches exclude `apps/api/app/features/search/repositories/leased_queue.py`. D5 owns that file in the same batch. | The plan's batch 4 note splits the two chapters, but the plan's touches list for D10 covers the whole `repositories/` folder. | D5, D10 |
| C-2 | D7 writes `calibration_v1.json` to `apps/api/app/features/resolution/data/`, beside `seed_v1.json`. D12 does not touch `data/`. | The plan names no path. Batch 6 stays disjoint this way. | D4, D7, D12 |
| C-3 | The machine-contract baseline is `apps/api/tests/fixtures/discovery_machine_contract.json`. | The plan names the baseline without a path. The repository holds that fixture, and `apps/api/scripts/export_machine_contract.py` writes it. | D5 |
| C-4 | The web environment typing is `apps/web/src/vite-env.d.ts`. | The plan names the file in general terms. | D11 |
| C-5 | R1 creates no tag. | The repository has no git tags (`git tag --list` is empty). This follows the O-6 default. | R1 |
| C-6 | The `.plans/README.md` index entry is added by D15, not by this conversion. | The conversion writes only work package files. D15 already owns that README. | D15 |
| C-7 | Chapter files are named `<ID>-<slug>.md`, for example `D1-schema-models.md`. | It matches the layout of `.plans/unified-rating/chapters/`. | All |
| C-8 | Refactor candidates that move code are listed in the touches of their chapter, with "refactor only" in the chapter text. Chapters: D4 (shared slug logic), D6 (budget reservation), D8 (shared card pieces). | A touch list that omits a moved file would hide a conflict between batches. | D4, D6, D8 |
| C-9 | D0 is integrated before batch 3, although D4 does not list D0 in `depends_on`. D4 starts its seed from the D0 gold set. | The plan's D4 text needs the gold set. The chief checks this order before batch 3. | D0, D4 |
| C-10 | Where the plan names only a negative test for a loop, the chapter adds a happy-path partner. Each added test is marked "partner added at conversion". | The TDD rule requires one happy and one negative test for each loop. | D1, D2, D3, D4, D5, D6, D8, D12 |
| C-11 | The OpenAPI snapshot `apps/web/src/test/contract/openapi.schemas.json` is in the touches of D5, D8, D9 and D12. It is not in the touches of D10. | `apps/api/scripts/export_openapi.py` writes that file. D5 and D10 share batch 4, so only one of them may own it. | D5, D8, D9, D10, D12 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| O-1 | Confirm about 100 hard pairs of the gold set. With auto-accept, this is the only human check on quality. | Project owner | D14 sign-off | The LLM-labeled set is used and reported as "unverified". D14 asks the owner either way. |
| O-2 | Are title-only vectors needed? | D0 | None | No. They are needed only when recall at k=10 on the gold pairs is below 0.90. Then a follow-up chapter adds a small exact-scan table. |
| O-3 | Populate `document_requirement` from the lifted edges? | Project owner | None | No. Lift the edges at read time only. |
| O-4 | An operator pin or split command for a bad merge. | Project owner | None | Deferred. Revisit if D13 shows misses or users report one. |
| O-5 | Cutover thresholds in D14. | D0 numbers | D14 | The defaults in D14. |
| O-6 | Does R1 tag a release? | Chief of staff | R1 | Follow the repository practice. The repository has no tags, so R1 creates none (C-5). |
| O-7 | Which models does D7 probe? The project memory names two replacement models for the deprecated extraction model that are not evaluated yet: `gemma-4-26b-a4b-it` and `gpt-oss-20b`. | Project owner | D7 | Probe those two models and at least one more model from the live catalog. |
