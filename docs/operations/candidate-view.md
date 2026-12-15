# Candidate view: operator guide and release smoke checks

The public candidate view lists the staged document candidates of the extraction suite and opens
each one with its dependencies, a flow diagram and a screenshot of the source page. Since the
[document-browse-confidence](../../.plans/document-browse-confidence/00-architecture.md) suite, the
candidate API backs `/documents` by default. A build variable can switch the list to resolved
documents (see [document list source](#document-list-source)). This guide covers the routes, the
browse contract, the deploy order, the screenshot cadence, the hand-completed showcase candidates,
the exposure risk and the release smoke checks. Plans and decisions:
[`.plans/candidate-view/`](../../.plans/candidate-view/00-architecture.md) and
[`.plans/document-browse-confidence/`](../../.plans/document-browse-confidence/gaps-and-decisions.md).

## What it is

The view is public and read-only. Anyone can open it without a login. It shows candidate records,
ranked by category confidence and the internal ranking model. It never emits, votes, moderates or
edits. A candidate is listed whether or not it was ever emitted, voted or promoted: those steps are
dormant (see [discovery-layer.md](discovery-layer.md#emit-vote-and-promote-are-dormant)).

Completeness is an internal four-flag read model. A candidate is `complete` when all four are true.
The flags remain available to the API's operational filtering and ranking paths, but they are not
included in the public card/detail response and are not rendered as a banner, checklist, count, or
other user-facing disclosure. The public confidence circle remains the indirect confidence signal.

| Flag | True when |
| --- | --- |
| `has_category` | At least one canonical category code (the tag consensus, or a `manual` code). |
| `has_edges` | At least one staged edge has the candidate as parent or as required end. |
| `has_snapshot` | A procedure that mentions the candidate has an `html_snapshot`. |
| `has_screenshot` | A procedure that mentions the candidate has a `screenshot`. |

The denominator is these four flags (decision D-R4, 2026-11-06). The earlier five-flag split, with
`has_domain` and `has_situation` as separate checks, is retired and not restored. The
parity test `test_public_order_and_complete_follow_the_four_flag_rule` in
[`apps/api/tests/test_candidate_completeness.py`](../../apps/api/tests/test_candidate_completeness.py)
pins the default order, the `sort_by=completeness` order and `filter[complete]` to this rule.

The full rule, including the manual override of the tag consensus, is section 3 of
[00-architecture.md](../../.plans/candidate-view/00-architecture.md).

## Routes

| Surface | Route | Behavior |
| --- | --- | --- |
| Web | `/documents` | The document list: search, sort, category chips, a confidence circle per card, paging. By default it is served by `GET /api/v1/candidates`. With `VITE_DOCUMENTS_SOURCE=resolved` it is served by `GET /api/v1/documents`. See [document list source](#document-list-source). |
| Web | `/candidates` | Redirects to `/documents`. The old filter params are dropped, not translated. |
| Web | `/candidates/:id` | One candidate: canonical category tags and five accordion sections for ingress, egress, flow, evidence and sources. Ingress, egress and flow open by default; evidence and sources start collapsed. For a reader whose locale is not German, a sixth section, the document contents, is added. It opens by default and loads only while it is open. Cards on `/documents` link here. |
| API | `GET /api/v1/candidates` | `{items, total, offset, limit, search_mode}`. Search, sorts and filters are in the browse contract below. |
| API | `GET /api/v1/candidates/{id}` | The detail with `ingress`, `egress`, `sources` and the `screenshot` reference. |
| API | `GET /api/v1/candidates/{id}/screenshot` | The newest screenshot of the candidate's procedures, streamed from the object store. |
| API | `GET /api/v1/documents` | Document cards. The list reads them when `VITE_DOCUMENTS_SOURCE` is `resolved`. See [document list source](#document-list-source). |
| API | `GET /api/v1/documents/{id}` | The document detail, described in [document-resolution.md](document-resolution.md#document-detail). `/documents/:id` reads it when `VITE_DOCUMENTS_SOURCE` is `resolved`. |

None of these routes has a guard. The screenshot route answers:

- 200 with `Cache-Control: public, max-age=31536000, immutable` and an `ETag`.
- 304 when `If-None-Match` carries the current `ETag`.
- 404 when the candidate has no screenshot or does not exist.
- 503 when the R2 read budget is spent.

The machine route `GET /api/v1/discovery/machine/candidates/sources` feeds `capture requeue`. It
needs the machine key. All machine and admin routes are in the single table in
[discovery-layer.md](discovery-layer.md#machine-and-admin-routes-added-by-the-crawl-layer). The
list query contract is in [list-query-contract.md](list-query-contract.md).

## Shared card kit

The candidate and document views build their cards from one kit in
`apps/web/src/components/data-display/`: `EntityCard` (the card frame),
`EntityHeader` (the page header) and `SectionAccordion` (the collapsible
sections).

Every candidate, document, neighbour, source, member and related item renders
through this kit. No feature builds its own card for these items. The
architecture test `test_features_import_no_sibling_feature_components` enforces
the import rule. Examples are `NeighbourCard` in the candidate detail,
`DocumentCard` on `/documents`, and the member, neighbour and related sections
of the document page.

## Inline text

The API serves the translated title and description of a candidate inline, for
the request locale. The values come from the `title` and `description` columns
of `candidate_translation`. A row with empty columns serves German.

- A response is served in one language. It is the request locale when every
  translated text in the response has a value there. Otherwise every text in
  the response is German. The rule and the `text_locale` field are in
  [locales.md](locales.md#response-language).
- The card has no per-item machine note and no translation popover. One
  disclaimer applies to the whole page. See [locales.md](locales.md#machine-translation-disclaimer).
- Catalogue procedure titles have no English values. English neighbours and
  sources therefore mostly show German. The owner accepted this on 2026-12-11,
  and no chapter is assigned.
- Stored card text reaches the columns through
  `python -m scripts.backfill_candidate_translation_text`, run from `apps/api`.
  It fills only empty rows, so a second run writes nothing. A row whose stored
  object is missing or invalid is skipped. P1 reviews the skipped count.
- The card description stays cut at 300 characters (decision D-5 of the
  document-view package). A change would make about 20,000 stored translations
  stale.

## Document list source

The web build selects the list source with `VITE_DOCUMENTS_SOURCE`:

- `candidates` (the default, also when the variable is unset): `/documents` reads
  `GET /api/v1/candidates`, as this guide describes.
- `resolved`: `/documents` reads `GET /api/v1/documents`, which returns one card for each
  resolved document. `/documents/:id` reads the document detail. The production
  build file, `apps/web/.env.production`, sets this value. Whether the live site
  serves it is open item DV-1 in
  [document-resolution.md](document-resolution.md#open-items).

Vite reads the variable at build time. A change needs a new web build. To roll back, set the
variable to `candidates` and build again. The runbook lists the affected pages:
[document-resolution.md](document-resolution.md#rollback).

## Browse contract of `GET /api/v1/candidates`

The list-query parser is the shared one (`apps/api/app/shared/list_query/`). An unknown filter or an
invalid value answers 422 and names each bad parameter.

| Parameter | Behavior |
| --- | --- |
| `q` | Search text, 1 to 200 characters. With `SEARCH_HYBRID_ENABLED=true` it runs hybrid retrieval (see [Search](#search-with-q)); off, the legacy case-insensitive title match over all locales, no index. |
| `sort_by` | `combined` (the default), `confidence`, `completeness`, `mentions`, `title`, `created_at`. |
| `sort_order` | `asc` or `desc`. Needs `sort_by`; alone it answers 422. |
| `filter[category]` | CSV of canonical category codes (`a,b,c`), at most 20 codes. A candidate matches when it carries **any** of them, with **any** score; roots include active descendants. |
| `filter[complete]` | `yes` or `no`, the four completeness flags. Kept for the API; the web list does not expose it. |
| `offset`, `limit` | Paging; `limit` 1 to 100. |

- Without `q` the order is as below. With `q`, the default order is the combined score
  `(1 - w) * relevance + w * confidence` with `w = SEARCH_CONFIDENCE_WEIGHT` (default 0.3; 0 is pure relevance,
  1 is confidence first within the pool), then relevance, then confidence, then the deterministic tie-break.
  Relevance is the fused RRF score normalised to 0..1 (single-leg in keyword mode). Every card carries `score`,
  the combined score to four decimals (equal to `confidence` without a search). An explicit `sort_by` still wins.
  `total` is the size of the relevance pool (at most `SEARCH_FUSED_TOP_K`); a high-confidence candidate outside
  the pool never appears, the weight only reorders within it.
- Category codes combine with OR. More than 20 codes, a code longer than 64 characters, or an unknown
  taxonomy code answers 422 (per code).
- Without `q` and `sort_by` (or with `sort_by=combined`) the order is confidence descending, then completeness descending, then mentions
  descending, then a deterministic tie-break. With `sort_by` the key is applied and the same
  tie-break follows.
- **There is no 0.05 floor on this path.** A chip matches by the presence of a code, whatever its score.
  `MIN_SUGGESTED_SCORE` (0.05) still applies to the dormant emit payload and to the completeness flags
  `has_category` (open seam S2): a candidate whose only tag scores below it shows a
  tag but no `has_*` flag.
- `confidence` is a float in `[0, 1]` on every tag (`CandidateTag`) and on every card
  (`CandidateCard`). The card value is the maximum tag score among the selected category
  codes, or among all of its tags when no chip is selected. The sort uses the same SQL expression, so
  the number on a card never disagrees with the order.
- A card's `categories` list every canonical code with a score, most confident first.
- The score is computed from the mentions on every request (grouped `best_scores` relation, three
  times per list request; seam S3 in [gaps-and-decisions.md](../../.plans/document-browse-confidence/gaps-and-decisions.md)).
  It mirrors the Python scorer: a manual mention replaces the consensus for its category at `1.0`;
  otherwise the LLM evidence curve and any direct-source confidence combine by noisy-OR.
- The document card and header show the rating in a `RatingBadge`. Its band comes
  from `ratingBand` in `apps/web/src/utils/ratingBand.ts`: poor below 0.25, weak up to 0.5,
  fair up to 0.75, good above that, painted red, orange, yellow and green. The file that
  once held the candidate cut-offs of 0.4 and 0.7 (`confidenceBand.ts`) no longer exists.
  The candidate list's band cut-offs are therefore not verified here. The browser check
  below confirms them.

## Search with `q`

`GET /api/v1/candidates?q=...` retrieves with two legs and fuses them in one SQL statement
(`apps/api/app/features/search/repositories/retrieval.py`: the legs are in `keyword.py` and `vector.py`, the fusion in `fusion.py`). The keyword leg is Postgres full text over `candidate_search_text`
(the request locale's configuration, `german` on the German row, `simple` + `unaccent` on every row of
both) plus the old title match. The vector leg is a cosine search over `candidate_embedding` (HNSW with
`SET LOCAL hnsw.iterative_scan = relaxed_order` so category filters do not starve it; at this corpus size the planner
may prefer an exact scan, which is just as fast) cut off below `SEARCH_MIN_SIMILARITY`. Reciprocal Rank Fusion (`RRF_K`) combines them; both legs apply the same
`filter[category]` and `filter[complete]`. The response carries `search_mode` and a `similarity`
(0 to 1, `null` without a vector hit) on each card.

| `search_mode` | When |
| --- | --- |
| `browse` | No `q` (or a blank one). Unchanged. |
| `hybrid` | `SEARCH_HYBRID_ENABLED=true` and the query was embedded. |
| `keyword` | Flag off (legacy title match), or flag on but the embedder returned nothing: a timeout, an error, no Workers AI credentials or an exhausted neuron budget. Never a 5xx for an embedder problem. |

- **Query embedding** runs at request time (decision D1): the instruction-prefixed query goes to Workers AI with a
  `QUERY_EMBED_TIMEOUT_S` timeout, results are cached in process by model and normalised query
  (`QUERY_EMBED_CACHE_SIZE`), and each uncached call reserves `QUERY_EMBED_NEURONS` on the shared neuron ledger in a
  short transaction of its own. A circuit breaker skips the provider for `QUERY_EMBED_BREAKER_COOLDOWN_S` after
  `QUERY_EMBED_BREAKER_FAILURES` misses in a row (an outage costs each search no timeout and no reservation). It needs `CLOUDFLARE_ACCOUNT_ID` and a
  Workers-AI-scoped `CLOUDFLARE_AI_API_TOKEN` on the API host; without them search stays keyword-only.
- **Rate limit**: a list request with `q` counts against `SEARCH_RATE_LIMIT_PER_MINUTE` per client address and answers
  429 beyond it. The client is the `X-Forwarded-For` entry `TRUSTED_PROXY_HOPS` places from the right (default 1: the
  entry the proxy in front of the API appended, so a client-sent prefix cannot reset its allowance). The counter is
  per process (one API instance on Render today). Operator check after the first deploy: send a request with a fake
  `X-Forwarded-For` and confirm the limit still applies per real address; raise the hops if another proxy
  (for example a CDN) sits in front of Render, set it to 0 when the API is reached directly.
- `SEARCH_VECTOR_INDEX_ENABLED=false` forces an exact vector scan, for diagnosis only.
- An older pgvector (before 0.8) has no iterative scan: the vector leg then falls back to an exact scan and logs a warning.

## Deploy order

1. Deploy the API first. The candidate view itself had no migration. The document-browse-confidence
   release carries one data migration that deletes the four seeded sample documents by id (see
   [deployment-checklist.md](deployment-checklist.md)).
2. Deploy the web second. The web build reads `VITE_DOCUMENTS_SOURCE` at build time. See
   [document list source](#document-list-source).

The public pages need both. The web alone shows a failed list. The API alone has no page. After
the API deploy, `GET /api/v1/candidates?limit=1` answers 200 without a key, and the machine
sources route answers 200 with the machine key.

## Screenshot cadence

Production had no screenshot on 2026-10-30. `llm_extract` queues a `capture_screenshot` task after
it posts mentions. `discovery-screenshot.yml` drains that kind on its own daily schedule (see scheduled-jobs.md). A laptop drain, within one UTC
day's 570 browser seconds. Cloudflare allows one request every 10 seconds and the worker waits 11,
so about 55 to 65 pages fit in 900 seconds.

```bash
python -m discovery_ingest capture requeue --limit 60 --dry-run
python -m discovery_ingest capture requeue --limit 60
python -m discovery_ingest worker drain --kinds capture_screenshot \
  --max-tasks 5 --max-batches 20 --time-budget-seconds 900 --browser-budget-seconds 570
```

Repeat on the next UTC day until `GET /machine/candidates/sources?missing=screenshot&limit=1`
reports no page. Full steps: [02-live-runs.md](../../.plans/candidate-view/02-live-runs.md) (LR1)
and [discovery-online.md](discovery-online.md).

Recorded result of the first drain (2026-10-30, run
`d3e046e5-bf97-41a7-92dd-546f4db958b5`, `--max-tasks 5 --max-batches 4`):

| Measure | Value |
| --- | --- |
| Tasks claimed, completed, failed | 17, 16, 1 |
| Screenshots before, after | 0, 16 |
| Browser seconds | 43.6 in the drain report; 67.1 of 570 in the budget ledger for that day |
| Artifact bytes used | 6,051,076 before, 18,018,387 after |
| Bytes per screenshot | about 0.75 MB |
| Failed page | one `bundesarchiv.de` page failed before the browser; it is retried later |

A screenshot is a full-page JPEG, 1280 px wide. It weighs about 0.75 MB, more than the 60 to 300 KB
the runbook first assumed. The 9.5 GB artifact cap still holds about 12,000 screenshots. Two
captures were viewed: both show the procedure page. The `arbeitsagentur.de` pages carry a
cookie-consent dialog over the header. The content below it is legible.

## Showcase candidates

Five of the highest-ranking candidates were completed by hand on 2026-10-30, so the pages can be
checked against fully populated data. All five are complete in production (four of four flags).
Four rehabilitation procedures share one page of the Bundesagentur für Arbeit, so one page backs
several candidates.

| Candidate | Role | Categories | Manual edges | Path |
| --- | --- | --- | --- | --- |
| Antrag auf Leistungen zur Teilhabe | ingress only (4 ingress) | work-and-employment, illness-and-care | 2 | `/candidates/2cabe381-6b75-49b1-ae31-c5e1668fe024` |
| Nachweis über den Grad der Behinderung (GdB) | ingress and egress (1 and 2) | health-and-care, work-and-employment, illness-and-care | 1 | `/candidates/ee051d87-5cac-4884-8469-cd274d61a267` |
| Bescheide eines anderen Rehabilitations- oder Sozialversicherungs-Trägers | long title (73 characters), egress only (3) | social-benefits, work-and-employment, illness-and-care | 1 | `/candidates/2bea6edf-0e21-407b-87d9-8db3c2dcaa76` |
| Bestätigung der Ferienbeschäftigung | four categories, 3 ingress | work-and-employment, residence-and-migration, new-job, immigration | 2 | `/candidates/443381cd-85d8-425c-bb45-e0d8560c2f8d` |
| Vollmacht des Betriebes | egress only, untagged before | law-and-justice, new-job | 1 | `/candidates/603cdee2-aeeb-4b7f-9e4b-cc1187d26134` |

The 12-neighbour cap of the diagram is not exercised by real data: the largest side has 4. Unit
tests cover the cap.

The curation file is
[`docs/operations/candidate-curation/showcase.json`](candidate-curation/showcase.json). It was
applied with `candidates curate`, which printed:

```text
mentions_created=5 mentions_updated=0 edges_created=4 edges_updated=3 edges_skipped=0 unknown_codes=0 dry_run=false
```

Three of the edges already existed from extraction and were updated to `manual`.

What `manual` means:

- A mention with `extractor = 'manual'` and codes is authoritative for its category.
  It replaces the extracted consensus, and one procedure suffices.
- An edge with `extractor = 'manual'` was written by a curator from a verbatim sentence of the
  page. It is auditable and removable. Nothing is emitted.
- The description of a candidate is the best mention excerpt. Its source can be a procedure title
  that differs from the candidate, for example GdB shows "Prüfung der beruflichen Eignung von
  Menschen mit Behinderungen beantragen". This is by design.

To undo the curation, run this as the database owner. Count first, then delete in this order:

```sql
SELECT count(*) FROM discovery_candidate_edge WHERE extractor = 'manual';
DELETE FROM discovery_candidate_edge WHERE extractor = 'manual';

SELECT count(*) FROM discovery_candidate_mention WHERE extractor = 'manual';
DELETE FROM discovery_candidate_mention WHERE extractor = 'manual';

SELECT count(*) FROM discovery_document_candidate c WHERE c.status = 'staged'
  AND NOT EXISTS (SELECT 1 FROM discovery_candidate_mention m WHERE m.candidate_id = c.id);
DELETE FROM discovery_document_candidate c WHERE c.status = 'staged'
  AND NOT EXISTS (SELECT 1 FROM discovery_candidate_mention m WHERE m.candidate_id = c.id);
```

The command, its checks and the file schema are in the
[ingest README](../../apps/discovery-ingest/README.md#curate-candidates-by-hand).

## Exposure and the open curation seam

The candidates are unreviewed model output. The 2026-10-30 drain judged 10 to 17 of 58 names to be
false positives, for example `Bescheid`, `Kontaktformular` and annex names. The owner chose to
show them all (decision D1 in [gaps-and-decisions.md](../../.plans/candidate-view/gaps-and-decisions.md)).

- The public item page does not expose staging/completeness internals: there is no "staged and
  unreviewed" banner or completeness checklist. The `/documents` list and detail page retain the
  confidence circle and canonical category links.
- Ranking by confidence, then completeness, pushes sparse and weakly tagged candidates down. Chips
  match by presence, so a weak candidate still appears under a chip; its red circle says so.
- The open seam is a curation gate or a hide list. A hide list is the first follow-up. Until it
  exists, the only way to remove a false positive from the view is a database change.

## Release smoke checks

A person with a browser performs these checks against the deployed stack. The automated suites
cannot judge layout, colour or visible focus. Automated implementation agents had no browser, so
none of these checks is done. Change a status line to the date, the person and the result when
you tick a box.

- [ ] **Showcase candidates.** The five candidates named above are on `/documents` (search each
      title if the default order has pushed it down). Each card shows tags and a confidence circle
      and opens `/candidates/:id` with canonical category tags, ingress and egress cards as designed, the
      diagram and a screenshot. The roles are covered: both-sided, ingress-only, egress-only, a
      long title (tooltip), and many neighbours or the cap note (only unit tests cover this one).  
      Status: not yet performed.
- [ ] **List.** `/documents` lists candidates, the most confident first. Each card shows a
      confidence circle in its band colour, with the percentage. The band cut-offs are not
      verified (see Browse contract); confirm them here. Search (submit-applied), the sort (confidence, title, newest, each
      ascending or descending), the category chips and paging work.
      Every change returns to page one, and a reload or a shared URL restores the same view. A
      root chip is solid swiss red, a subcategory chip uses a lighter red. The empty and
      error states are readable. `/candidates` redirects to `/documents`.  
      Status: not yet performed.
- [ ] **Detail.** `/candidates/:id` shows the title, the description with its source attribution,
      canonical category links, and five accordion sections: ingress, egress, flow, evidence and
      sources. The first three are expanded by default; evidence and sources start collapsed.
      A candidate without edges shows the "no dependencies staged" note. A reload of the
      screenshot answers 304.
      Status: not yet performed.
- [ ] **Light, dark and narrow.** Check light mode, dark mode and a narrow layout (below `md`).
      The flow accordion remains present below `md`; its diagram may use a responsive fallback, but
      the section is not removed. Focus rings, link names and the text alternative of the diagram
      are present.
      Status: not yet performed.
- [ ] **Menu.** The menu has no Candidates and no Suggest link. Home is centred. The menu closes
      after Home, a Documents link, the language flag or Sign out, and stays open when the colour
      mode is switched.  
      Status: not yet performed.
- [ ] **Admin flow page.** On `/admin/discovery/flow` every stage card and the translation coverage show their figures.
      A stage with failed tasks lists at most 20 of them, newest first.
      Status: not yet performed.
- [ ] **Admin catalogue chips.** The catalogue chips on `/admin/discovery/flow` show the totals of the whole catalogue
      (total, source and stage).
      Status: not yet performed.
- [ ] **Candidate header, with and without tags.** On `/candidates/:id`, the header
      shows the title and the confidence circle with and without category tags, and the
      spacing reads the same in both cases. The owner checks this in a browser before the
      release (document-view run ledger, 2026-12-10). Status: not yet performed.

## Candidate view polish smoke checks

Added once the `candidate-view-polish` suite's five chapters landed on
`feat/plans-candidate-view-polish`; plan and decisions:
[`.plans/candidate-view-polish/`](../../.plans/candidate-view-polish/00-architecture.md). As with
the checks above, a person with a browser performs these; no automated implementation agent in
this suite had one.

- [ ] **Body panel boundary.** `/candidates/:id` shows a visible `surface`/`border`/shadow panel
      around the page body, distinct from the `bg.canvas` page background behind it. The same
      boundary appears on `/documents`, and at least one admin page (for example
      `/admin/discovery/flow`), in both light and dark mode. No page looks broken or
      edge-to-edge-clipped by the new panel, including a wide table page.  
      Status: not yet performed.
- [ ] **Scrollable, unbannered screenshot.** On a candidate detail page backed by a source known
      to show a cookie-consent banner, the evidence screenshot shows no banner across the top, and
      the full captured page is reachable by scrolling vertically inside the screenshot frame
      (not cropped to the first viewport).  
      Status: not yet performed.
- [ ] **Plain-language ingress/egress headings.** On `/candidates/:id`, the two neighbour section
      headings read "Documents you need first" and "Documents that need this one" (German:
      "Dokumente, die du zuerst brauchst" / "Dokumente, die dieses benötigen"), not "Ingress" /
      "Egress", and there is no separate subtitle line repeating the same text underneath.  
      Status: not yet performed.
- [ ] **Collapsed sources accordion.** On `/candidates/:id`, the Sources section is collapsed by
      default on first load and expands to show the procedure list (title, portal link, role
      badge, excerpt) on click.  
      Status: not yet performed.
