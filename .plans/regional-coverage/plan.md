# Regional coverage, revision 2: an exhaustive knowledge base

## Context

The first plan loaded four states within the free tiers. The owner changed it on 2026-12-28:

- Crawl everything we can get. Database size does not restrict the crawl; a paid plan provides the storage.
- Identify documents from the issuing side, by service key. Match required entries against that fixed list. Leave the
  rest as plain text.
- Use a model that is good enough, paid if needed.
- Remove all soft limits. The providers' dashboards track spend.

## What the test showed (120 required entries, 2026-12-28)

Claude wrote the answer key before any model ran. No person has checked it. It holds 25 links, so margins are wide.
Files: `.plans/regional-coverage/probes/linking/`.

| Model (Cloudflare) | Items correct | Wrong links | Links found | USD per 10,000 entries |
| --- | --- | --- | --- | --- |
| glm-5.3 | 97% | 0 | 22 of 25 | 37 |
| qwen3.8-27b | 96% | 1 | 21 of 25 | 18 |
| deepseek-v4.1-flash | 94% | 4 | 22 of 25 | 4 |
| gemma-4-26b | 92% | 7 | 24 of 25 | 3 |
| gpt-oss-120b | 78% | 38 | 25 of 25 | 3 |

- **Choice:** DeepSeek V4.1 Flash finds links, and GLM 5.3 confirms only those. On this sample: 0 wrong, 21 of 25
  found, about USD 11 per 10,000 entries. The pair was chosen after seeing the results, so D2 must confirm it.
- **Old evaluation:** the 2026-12-08 test counted one right answer where the list often held several (68 of 88
  items). Rescored, gpt-oss-20b gets 87%, not 49%.
- **Coverage:** only 21 of 120 entries name a document that a service issues. 66 name other evidence (power of
  attorney, photo, employer's certificate), 9 name application forms and 24 are fragments. The common ones among
  the 66 get pages through the approved second list (N-9). The rest stays text.
- OpenAI and DeepSeek direct were not tested. No key is configured, and Cloudflare already passes the bar.

## The unit the user works with

One **page** for each item a person must take care of. An item is a document you get (Personalausweis,
Geburtsurkunde) or a task you must do (Wohnsitz anmelden, Geburt melden). Both come from service keys, never from a
text snippet. A page holds:

- a clear name, and a short description written by a model from the grouped service texts;
- what you need (incoming) and what it is used for (outgoing), each with federal or state labels;
- the evidence: the German source sentence and its link for every line;
- all of the above translated into the site's languages;
- links to every service description behind it.

Search ("birth", "Umzug", any language) returns these pages only.

A name that is only a general word ("Formular", "Erlaubnis", "Anerkennung", "Bescheinigung") never becomes a page.
The test list above held such names.

## Decisions

| ID | Decision |
| --- | --- |
| N-1 | Supabase Pro with the spend cap off. Cloudflare Workers Paid. |
| N-2 | Remove every spend and size cap. Keep request spacing toward crawled sites, `robots.txt`, retries, per-request size limits and the per-user search rate limit. |
| N-3 | One document for each distinct issued-document name, holding its service keys. Name it from the service title by model (601 documents from 1,234 keys in the test). No call to `fimportal.de`. |
| N-4 | A required entry is text of its service, with zero or more links to documents. It is no longer a candidate. |
| N-5 | Drop German-only vectors (old C1). Its reason was the free tier. |
| N-6 | State rows fetch their web pages, like federal rows (reverses D-9). |
| N-7 | The whole page is translated. The German evidence stays beside the translation. |
| N-8 | Tasks without an issued paper (register, notify) get pages too. "Wohnsitz anmelden" has action code 104, which the issuing codes miss. |
| N-9 | Common documents that no public service issues (Wohnungsgeberbestätigung, Vollmacht, employer's certificate) get pages from a second list. A model proposes names from unmatched lines, and the owner approves each one. Owner answer, 2026-12-29. |

## Chapters

TDD per chapter: each names a happy and a negative test, then the refactor pass.

### Release 1: remove the limits, crawl all states

- **N1 Ingest limits** (`apps/discovery-ingest`): remove budget meters, neuron budgets and options, page caps and
  `db_limit`/budget stop paths; drop `--neuron-budget` from the workflows. Provider 429 and quota errors still stop a
  drain.
- **N2 API limits** (`apps/api`, after N1): remove the budget ledger, its routes, the 507 headroom guard
  (`features/discovery/controllers/database_headroom.py`), the `budget_*` and `db_soft_limit_bytes` settings and the
  search embedder budget; the table stays in this release, and N6 drops it in its own release (N-33).
- **N3 Dashboard** (`apps/web`, with N2): remove allotment and headroom meters and their strings.
- **C2 All states** (old C2): federal and all 16 states, no page cap, state rows fetch pages.
- About 200 source files and 160 test files mention limits. N1 to N3 need their own file inventory first.

### Release 2: documents

- **D0 Journey README** (first, before D1): `docs/document-journey/README.md` follows one service description to its
  page, with Mermaid diagrams (flow, data model, one worked example for moving and one for a birth). It is the
  contract for D1 to D3, and each of them updates it.
- **D1 Registry and entries** (replaces old C3): derive item names (documents and tasks) from service keys; reject
  general words; store items with their keys; hold the approved second list (N-9), proposed from unmatched lines
  after the first linking run, which is then repeated for those lines;
  store each required entry per service (new tables); the harvest stops creating candidates from required entries.
  Reuse the `document` table and `harvest/pvog.py`, `harvest/modules.py`.
- **D2 Linking worker**: retrieve the nearest documents (`bge-m3`), split "A or B" entries first, find with DeepSeek,
  confirm with GLM; models are settings. **Gate:** on 400 entries with an owner-checked sample of the key, wrong
  links at most 3%, found links at least 80%. Below the gate, no link is written.
- **D3 Pages** (absorbs old C4): name, written description, "what you need" (linked entries and plain text), "used
  for", evidence and source links, federal or state labels.
- **D4 Translation and search:** translate pages, embed them, and let search and life-situation browsing return
  pages only.

### Release 3: everything else

- **E1 Municipal services:** first measure what district-level crawls (about 400) add, then decide on all 10,800
  municipalities. Deduplicate by record id, keep the request spacing, and ask PVOG support about bulk access.
- **E2 Linked content:** forms, information sheets, legal-basis pages and online-service pages, stored in R2.
- **E3 Source survey:** FIM, XRepository, state law portals, open-data portals, municipal statutes, sector
  registers. For each: terms and `robots.txt` first. Each accepted source then gets its own chapter.
- **X1 Retire the old layers:** the resolution queue, adjudicator, calibration and requirement candidates, after the
  new pages are live.

### Live chapters (chief of staff, each with a go-ahead)

- **L1 Prepare:** owner upgrades Supabase, turns the spend cap off and sets billing alerts; deploy; migrate.
- **L2 Load** federal and all 16 states; record size, rows and spend.
- **L3 Link:** run D2 over all entries; report link coverage and a spot check.
- **L4 Extend:** municipalities and new sources, as E1 and E3 decide.

L1 to L4 wait for the running `static-content-offload` backfill to finish.

## Sizes and costs

| Item | Figure | Basis |
| --- | --- | --- |
| Raw records, 16 states and federal | about 0.3 GB | 14 KB per record in the sample files |
| Required entries | 14,620 distinct in federal plus 4 states | sample crawls |
| Linking all 16 states | tens of USD | USD 11 per 10,000 entries |
| Database | Pro includes 8 GB; then USD 0.125 per GB each month | Supabase docs |

## Risks and owner actions

- **No cap means no stop.** A faulty loop, or heavy use of public search, bills until someone sees it. Set billing
  alerts at Cloudflare and Supabase.
- **Municipal crawl load:** all municipalities could mean hundreds of thousands of requests to a public API.
- **Public repository and reuse terms:** PVOG terms are not verified, and the test files quote 120 entries.
- **Model deprecation:** Cloudflare retired one DeepSeek version on 2026-12-28. D2 keeps the test so that a
  replacement can be checked.

## After approval

Rebuild `.plans/regional-coverage/` with `/work-package-create` from this plan. Its current chapters are out of date.
No chapter runs before a further confirmation.

## Verification

- Per chapter: `./ci.sh`.
- D2: the gate above, re-run on every model change.
- End to end on a local stack: crawl one state, harvest, link; a document page shows linked and plain entries with
  state labels.
- Production: the L2 and L3 reports.
