# Regional coverage - gaps and decisions

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| N-1 | Supabase Pro and Cloudflare Workers Paid. The spend cap setting is N-31. | Owner, 2026-12-28. The provider dashboards track spend. | L1, R1 |
| N-2 | Remove every spend cap and size cap. Keep request spacing, `robots.txt`, retries, per-request size limits and the per-user search rate limit. | Owner, 2026-12-28. | N1, N2, N3 |
| N-3 | One item for each distinct issued-document name. The item holds its service keys. | Owner, 2026-12-28: build the list from the issuing side. | D1 |
| N-4 | A required entry is text of its service, with zero or more links to items. It is not a candidate. | Owner, 2026-12-28: what does not match stays plain text. | D1, D2 |
| N-5 | Search vectors stay in all languages. | The reason to drop them was the free tier. | D4b |
| N-6 | State rows fetch their web pages, like federal rows. | Owner: crawl everything. | C2 |
| N-7 | The whole page is translated. The German evidence stays beside the translation. | Approved plan, revision 2. | D4a, D4b |
| N-8 | Tasks with no issued paper get pages. | Approved plan, revision 2. | D1 |
| N-9 | Common documents that no public service issues get pages from a second list. The owner approves each name. | Owner, 2026-12-29. | D1, D2, L3 |
| N-10 | DeepSeek V4.1 Flash finds links and GLM 5.3 confirms them. A link is written only after the gate passes. | Probe of 2026-12-28, 120 entries. | D2, L3 |
| N-11 | The providers are upgraded before the release that removes the caps. | With no cap on a free plan, the database can turn read-only. Planner decision; the owner was not asked. | L1, R1 |
| N-12 | The weekly catalogue workflow is disabled at Release 1 and enabled again in L2. The crawl covers the states only when the repository variable `CATALOGUE_STATES` is `all`. The workflow reads the state ids from the repository variable `STATE_JURISDICTION_IDS`. | A merge must not start a production crawl. Planner decision; the owner was not asked. | R1, C2, L2 |
| N-13 | No version tag for a release. | Owner answer, 2026-12-21: no tags are used. | R1, R2, R3 |
| N-14 | L1 does not wait for the offload backfill, because it changes no data. L2 still waits. | The backfill failed on 2026-12-28, and Release 1 would wait for its fix. Planner decision; the approved plan said L1 to L4 wait. | L1, L2 |
| N-15 | `--max-pages` stays as an optional flag with no default. All default page caps go. | A bound that a caller sets is not a cap, and local checks need it. Planner decision. | N1, C2 |
| N-16 | A required entry links to document items only, not to task items. | The probe measured document names only. A task that requires another task stays plain text. Planner decision. | D2 |
| N-17 | The 400-entry linking key stays outside the repository. | The repository is public. Planner decision. | D2, L3 |
| N-18 | The PVOG client waits 1 second between page requests. | The code has no spacing, and the crawl now runs 17 scopes against a public API. Planner decision. | C2 |
| N-19 | Document items come from the action codes 001, 005, 006, 007, 012 and 016. Task items come from 014, 070, 071, 104, 169 and 261. | These codes issue a paper, or are a register or notify action. Planner decision. | D1 |
| N-20 | `static-content-offload` goes first. R1 waits for its S12, and D1 waits for S12, S14, R2 and S15. | N2 removes the ledger that its backfill scripts use. S14 drops columns that D3a, D4 and L3 would read. Planner decision. | R1, D1 |
| N-21 | The catalogue batch upsert carries the entries and paths of each row. No PVOG harvest task exists. | Audit, 2026-12-29: the harvest is a pure function of the record once it uses no crosswalk. The task design kept wrong entries when a text returned to an earlier version, and needed a drain that L2 can leave paused. Planner decision; the owner was not asked. | D0, D1, D4b, R2, L2 |
| N-22 | A link decision is keyed by the entry text, not by the entry row. | Audit: one changed entry deleted all links of its service, and one prompt was asked again for each condition. Planner decision. | D1, D2, D3a, D4a, L3 |
| N-23 | A decision records its candidate list, and a changed list makes it due. An invalid reply is asked at most 3 times. | Audit: items named later never reached older entries, and an invalid reply was paid for on every run. Planner decision. | D2, D4b, L3 |
| N-24 | A naming decision is stored for each key that goes to the model, also "no item". A key with no kind is not stored, so a later code list (O-10) reaches it. | Audit: a refused key went to the model on every scheduled run. Planner decision. | D1, L3 |
| N-25 | The API setting `APPROVED_LINKER_VERSION` approves the linker. No gate report reaches a workflow. | Audit: only the client enforced I4, and the report lived in a local file and a repository variable. Planner decision. | D2, D4b, R2, L3 |
| N-26 | The API applies the name rules and reports each refused name. | Audit: two packages held the word list, because one bad name refused the whole request. Planner decision. | D1, D2 |
| N-27 | The item page holds 50 "used for" lines and their total. A second route serves the rest. | Audit: the lines grow with the number of services. This is no data cap (N-2). Planner decision. | D3a, D3b, D4a |
| N-28 | The `bytes_cap` fields go in N1, N2 and N3, not in X1. | Audit: only our own clients read them, and they release together. Planner decision. | N1, N2, N3, X1 |
| N-29 | Azure Translator is retired. Cloudflare Workers AI translates. | Owner, 2026-12-29. | N4, L1, R1 |
| N-30 | The `llm` engine claims every translation task. The lanes and the upgrade sweep go. | With `TRANSLATION_ENGINE=llm` the scheduled run of 2026-12-29 found ready tasks and claimed none. Planner decision. | N5 |
| N-31 | The Supabase spend cap stays on. No chapter waits for it. It replaces the "cap off" part of N-1. | Owner, 2026-12-29. With the cap on, the database turns read-only past the included 8 GB; the owner was told. | L1, R1, L2 |
| N-32 | N2 and N3 ship in the same release, R1. N2 is never deployed alone. | Owner, 2026-12-30. The admin flow page reads the `allotments` field that N2 removes. | N2, N3, R1 |
| N-33 | The budget ledger table is dropped in its own release after R1 is live (chapter N6). N2 removes all code that uses the table and keeps the table. | Owner, 2026-12-30, option A (two releases). A rolling deploy can leave an old instance that writes to the table while the new one drops it. This replaces the accepted overlap risk. | N2, N6, R1 |
| N-34 | The removal of the budget routes is accepted. Nothing in this repository calls them. | Owner, 2026-12-30. The owner states that nothing calls the removed routes. | N2 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| O-1 | May the site show PVOG API texts? The GovData dataset is ODbL. The API terms are not verified. | Owner, asks PVOG support | none (public launch) | Load the data. Keep source links. Resolve before a public launch. |
| O-2 | Do state pages go to LLM extraction before X1 retires it? | Owner | none | No. L2 keeps `DISCOVERY_LLM_SCHEDULE` paused. |
| O-3 | Has the owner checked at least 100 entries of the 400-entry linking key? | Owner | L3 | No link is written without the check. |
| O-4 | The S12 backfill of `static-content-offload` failed on 2026-12-28: an excerpt bundle key is longer than `excerpt_bundle_storage_key` allows (255 characters). Who fixes it, and when? | Owner | R1, D1, L2 | R1 does not merge until S12 passes. D1 and L2 do not start until S12, S14, R2 and S15 are done. |
| O-5 | May the chief of staff write to production in L1 to L4? | Owner | L1, L2, L3, L4 | No production write without the go-ahead. |
| O-6 | The public repository will quote 120 PVOG entries in the probe files, and D0 adds 10 sentences to a README. Do they stay? | Owner | none | Yes. |
| O-7 | Are all 10,800 municipalities crawled? | Owner, after E1 | L4 | No. |
| O-8 | The existing `enrich_metadata` drain calls `fimportal.de`, whose `robots.txt` blocks AI crawlers. The package adds no call, but federal rows still queue this task and the enabled schedules process it. Does it stay? | Owner | L2 | L2 runs no manual `enrich_metadata` drain. The existing schedules stay as they are. |
| O-9 | The scheduled item workflow publishes new pages with no name check and no link spot check. Is that acceptable? | Owner | L3 | Yes. The general-word rule (I2) and the linker gate (I4) still apply. |
| O-10 | The task codes of N-19 miss some tasks, for example "Arbeitslos melden" (action 029) and some with action 000, such as the Wohnungsgeberbestätigung key 99115008000000. Which codes are added? | Owner, after L3 shows the pages | none | None are added. |
| O-11 | Old candidate translation tasks are claimed, and paid for, before item tasks. Is that accepted until X1 removes candidates? | Owner | L3 | L3 reports the count and waits for the answer. |
| O-12 | A service joins an item through its first service key only (`steckbrief_key`). Do its other keys count? | Owner, after L3 shows the pages | none | Only the first key counts. |
