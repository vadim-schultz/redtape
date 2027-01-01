# Discovery layer operations runbook

GovData and PVOG catalogue ingest, FIM/LeiKa enrich, the queue-based crawl layer (PVOG entries at crawl time, Cloudflare
rendered snapshots, screenshots, document candidates), the admin flow page, and machine emit to `pending`
suggestions. Canon URLs, ingest vs enrich roles, and staging contract pointers:
[`government-data-sources.md`](../discovery/government-data-sources.md).
Manual operator steps that unlock the live gates: [crawlers-operator-checklist.md](crawlers-operator-checklist.md).

## Emit, vote and promote are dormant

Since the [document-browse-confidence](../../.plans/document-browse-confidence/00-architecture.md) suite,
emit -> vote -> promote is **dormant**. Tag confidence replaced the accept/reject gate, so publishing a
document through it is moot: the public `/documents` list reads the staged candidates directly by default
([candidate-view.md](candidate-view.md)), whether or not they were emitted. Nothing in the browse flow
emits, votes or promotes a candidate.

| Piece | State |
| --- | --- |
| Machine emit routes, `candidates emit` and the machine emit preview | Kept and working. They create `pending` suggestions; no schedule calls them. |
| Suggestion API, voting (`PUT`/`DELETE /api/v1/suggestions/{id}/vote`) and promotion at +3 votes | Kept and unchanged. Nobody is directed to them. |
| Web `/suggest` (submit form) and its menu link | Removed. `/suggestions` and `/suggestions/:id` remain. |

Decisions D1, D3 and the open seam S5 are in
[gaps-and-decisions.md](../../.plans/document-browse-confidence/gaps-and-decisions.md). The sections below
still describe the machine routes and commands accurately; read them as maintenance procedures, not as the
publishing path.

## Document resolution (not released)

The resolution pipeline groups the staged candidates into documents. The public list then shows one
card for each document. The pipeline is in the code on the loop branch and is not released. R1 releases
it. The operator runbook is [document-resolution.md](document-resolution.md).

| Piece | State |
| --- | --- |
| Resolution machine routes (`/machine/resolution/*`) | In the code. Released with R1. |
| Embedding hook | Queues each stored `de` candidate for resolution. Released with R1. |
| `discovery-resolve.yml` | Runs by hand only. Its schedule is off until the repository variable `DISCOVERY_RESOLVE_SCHEDULE` is `enabled`. |
| Model (`RESOLVE_LLM_MODEL`) | Not set. Ambiguous candidates get an abstain verdict and become singleton documents. |
| Calibration (`calibration_v1.json`) | Not written. The thresholds are placeholders until D7 writes it. |
| Public list | Reads candidates by default. It reads resolved documents only when `VITE_DOCUMENTS_SOURCE` is `resolved`. |
| Cutover (D14) | Not set. |

## Production — scheduled ingest (primary)

**Operators should use GitHub Actions**, not a laptop, for recurring catalogue refetch and worker drain
against production Render.

| Topic | Doc |
| --- | --- |
| Discovery online runbook (dispatch, secrets, triage, idempotency) | [discovery-online.md](discovery-online.md) |
| Monthly OpenPLZ / discovery schedule and secrets | [scheduled-jobs.md](scheduled-jobs.md) |
| Drains (HTTP kinds, browser kinds), kind filter, retry, provider limits | [discovery-online.md](discovery-online.md) § Bounded drain |
| Drain workflows, schedule variables, spend | [scheduled-jobs.md](scheduled-jobs.md) |
| Workflow | [platform-maintenance.yml](../../.github/workflows/platform-maintenance.yml) |

Scheduled runs update **staging only** — no automatic emit to suggestions. Emit stays manual (§
Machine emit and § Manual candidate emit below).

## Laptop debugging (secondary)

The sections below describe a **local** stack for fixtures, enrich CLIs, admin smoke, and manual emit.

**Chief-of-staff orchestration** (chapter order, loop branch, release) is documented separately in
[`loops/discovery-layer.md`](loops/discovery-layer.md).

External portals and proxy notes:
[`docs/discovery/government-data-sources.md`](../discovery/government-data-sources.md).

## Prerequisites

- Local stack per [`local-development.md`](local-development.md) (Postgres, API on port 8000, web on 5173).
- Discovery staging migration applied: `cd apps/api && alembic upgrade head`.
- Germany country jurisdiction available for federal ingest — the MVP seed includes
  `11111111-1111-1111-1111-111111111101` (`python -m scripts.seed_jurisdictions` after migrations).

## Environment variables

Set these in `apps/api/.env` (API + admin) and export the same `DISCOVERY_API_*` values for
`apps/discovery-ingest` CLI runs. See also [`apps/api/.env.example`](../../apps/api/.env.example).

| Variable | Where | Purpose |
| --- | --- | --- |
| `DISCOVERY_ADMIN_EMAILS` | API | Comma-separated emails allowed to call `/api/v1/discovery/admin/*` and open `/admin/discovery/*` in the web app |
| `DISCOVERY_API_URL` | Ingest CLIs | API **host root** (no `/api/...` suffix). Local: `http://localhost:8000`. Production: `https://redtape-api.onrender.com`. `discovery-ingest` appends `/api/v1/discovery/machine/...`. |
| `DISCOVERY_API_KEY` | Ingest CLIs | Plaintext crawler key (`X-API-Key`) with access to discovery machine routes |
| `FEDERAL_JURISDICTION_ID` | Ingest CLIs (optional) | Germany country UUID for federal rows; default seed `11111111-1111-1111-1111-111111111101` |
| `DISCOVERY_MACHINE_OPT_IN` | API (optional) | When `1`, enables machine routes even if `DISCOVERY_ADMIN_EMAILS` is empty (dev only) |

The variables that document resolution reads are in [document-resolution.md](document-resolution.md#variables).

### Issue a discovery machine API key

There is no HTTP endpoint for key issuance. From `apps/api`:

```bash
python -m scripts.issue_api_key --name discovery-ingest-local
```

For scheduled GitHub Actions discovery runs, issue a separate key:

```bash
python -m scripts.issue_api_key --name discovery-scheduled-gha
```

Store the printed `rt_…` in `DISCOVERY_API_KEY` (local shell or GitHub repository secret — see
[`scheduled-jobs.md`](scheduled-jobs.md)). Revocation and rotation follow
[`auth-setup.md` §7](auth-setup.md#7-issue-and-revoke-crawler-keys).

### Admin allowlist

Add operator emails to `DISCOVERY_ADMIN_EMAILS` (lowercase is normalized). Sign in to the web app with
Supabase using one of those addresses before visiting admin routes.

## Web admin route surface

The discovery admin UI is available only after the server admin probe succeeds. The server remains the
authorization boundary; the browser does not contain an email allowlist.

| Web route | Behavior |
| --- | --- |
| `/admin/discovery` | Redirects to the flow page. |
| `/admin/discovery/flow` | The only discovery admin page. It shows the pipeline stages, their state and their task counts. It shows the recent failed tasks and the edges between stages. It also shows the catalogue, candidate, source, task, LLM outcome, artifact and translation figures. |
| `/admin/discovery/unknown` | Shows the explicit Page not found fallback; it must not leave an empty outlet. |

The flow page has no row-level pages. It shows totals per stage and at most 20 recent failed tasks per stage. Its release smoke checks are in [section 5](#5-admin-review-smoke).

The staged candidates also have a **public** read-only view, outside this admin surface and without a guard:

| Web route | Behavior |
| --- | --- |
| `/documents` | Lists every staged candidate as a document card with a confidence circle (search, sort, category chips, paging). `/candidates` redirects here. With `VITE_DOCUMENTS_SOURCE=resolved`, the list shows resolved documents instead. See [document-resolution.md](document-resolution.md). |
| `/candidates/<candidate-id>` | Shows one candidate: tags, ingress and egress cards, the flow diagram, the screenshot and the sources. |

The public API routes, the deploy order, the screenshot cadence, the showcase candidates and the
release smoke checks are in [candidate-view.md](candidate-view.md).

The emit preview is a machine route, not an admin page. Every discovery page has
visible loading, success, empty, and error feedback. A `401` sends the session to login, a `403` shows
the forbidden view, a `503` explains that discovery is disabled, and network/API failures offer the
existing retry action.

## Taxonomy and public presentation

The canonical category tree is the only product browse taxonomy. Search is primary and category
browsing is secondary. Discovery mentions may retain source evidence, PVOG leaf/path
metadata, confidence, and internal completeness flags, but those technical fields are not rendered
on the public `/documents` list or candidate detail page. Public category chips use canonical
category codes and link to the same category-filtered list as the front-page browse control.

PVOG identifiers are external source classifications, not category chips. A missing or stale
category mapping is reported for review; it is not converted into a guessed product category.
Embeddings and entity identification remain separate future capabilities.

If the probe fails with `503`, a 5xx status, or a network error, the app retries it twice. If it still
fails, the menu shows a muted **Discovery unavailable** hint instead of the links. A `401` or `403`
shows no hint, because that case looks the same as a non-admin session.

After the admin probe returns `200`, an allowlisted user sees one discovery link, **Flow**, which opens `/admin/discovery/flow`. The probe calls `GET /api/v1/discovery/admin/flow`. The link is a config entry rendered through `MenuIconLink`, and it keeps a translated `aria-label` and a title. Non-admin and anonymous sessions do not see it, and direct navigation remains guarded. The menu also keeps these application links:

| Menu action | Route and behavior |
| --- | --- |
| **Home** | Full-width link to `/`. |
| **Browse Documents** | Icon-only, labelled link to `/documents`. |

## Staging vocabulary and the T4 handoff

Four kinds of state exist. Do not mix them up.

| State | Where it lives | Meaning |
| --- | --- | --- |
| Catalogue state | `catalogue_service`, keyed by `(source, external_id)` | Current imported row. It is not a canonical document. |
| Task history | `discovery_task` and `discovery_fetch_log` | Durable queue work (pending, claimed, completed, failed) and append-only fetch attempts. |
| Claims | `discovery_entity` and `discovery_claim` | Staged assertions that can become suggestions. |
| Canonical documents | the document tables | Written by the document resolution pipeline once it is released. Empty at the 2026-12-07 baseline. See [document-resolution.md](document-resolution.md). |

Each catalogue row has one pipeline stage. The flow page counts the rows per stage:

| Stage | Meaning |
| --- | --- |
| T0 | Row imported, no portal task. |
| T1 | Row has a portal task. |
| T2 | At least one fetch attempt is logged. |
| T3 | Entities and claims exist. |
| T4 | Claims are eligible for emit. |

T4 is an emit-readiness milestone, not a canonical-document state. The handoff stops at a pending
suggestion:

```text
T4 -> preview the emit payload -> manual machine emit -> pending suggestion
```

This process does not vote, promote, attach evidence to suggestions, or emit automatically. Snapshots and
screenshots stay staging artifacts (§ Artifacts and evidence).

### Representative smoke status

The chapter 1 smoke of the discovery-operations suite is **partial**. It covered T0, T1, and T2 plus
fixture-backed downstream contract tests. It did **not** verify a persisted T4 row or a manual emit
against a running API: the fixture row has no `fim_id`, and no authorized API session was available.
Treat the full row-to-pending-suggestion path as unverified until an operator runs it with a row
that has a `fim_id`. Evidence and gaps:
[`.plans/discovery-operations/chapters/01-representative-row-smoke.md`](../../.plans/discovery-operations/chapters/01-representative-row-smoke.md).

## Task kinds and the crawl flow

`discovery_task.kind` selects the worker handler. The worker sends a **kind filter** (`kinds`) with each claim.
Without one the API serves only the two legacy kinds, `fetch_url` and `enrich_metadata`.

| Kind | Input | Output |
| --- | --- | --- |
| `fetch_url` | catalogue `portal_url` | fetch log; a follow-up `render_page` for a 200 HTML page that is not a login URL |
| `enrich_metadata` | FIM steckbrief URL | entity and claims |
| `harvest_payload` | retired (D1) | none. The crawl stores the entries with the row; no drain claims this kind |
| `render_page` | page URL, Cloudflare Browser Run | `html_snapshot` artifact |
| `capture_screenshot` | page URL, Cloudflare Browser Run | `screenshot` artifact |
| `llm_extract` | stored HTML snapshot, Cloudflare Workers AI (spends neurons, never in the default kinds) | document mentions with conditions and tag codes, staged edges |

```text
catalogue row (crawl) -> entries stored with the row: no task, no mention, no candidate
snapshot -> llm_extract -> mentions, staged edges, tag codes -> candidates (at least one mention: capture_screenshot)
candidates -> dry run -> manual emit -> pending new_document suggestion
```

Only `llm_extract` queues a capture, and only after it posts mentions. A page that was extracted earlier has none.
`capture requeue` queues `capture_screenshot` for each page that carries candidate mentions and has no screenshot (it
reads them from `GET /machine/candidates/sources`). Its identity is the catalogue row, the kind, the URL and `shot@1`, so
a repeated run reports `already_queued` and never duplicates. Then drain `capture_screenshot` on a laptop
([discovery-online.md](discovery-online.md) § Run a browser drain on a laptop).

`extract_page` is retired (discovery stabilisation C1): no host extractor was ever registered, so the stage and its drain
were removed. The enum keeps the value for historical rows, and no drain claims it.

The default drain handles `fetch_url` and `enrich_metadata`. The browser kinds are
drained only by `discovery-render.yml` or an explicit `--kinds`. Flags, retry rules, stop
reasons and limits: [discovery-online.md](discovery-online.md) § Bounded drain and § Browser kinds.

## Document candidates and mentions

The crawl layer is **document-first**: it builds document nodes before any edge between documents.

| Term | Meaning |
| --- | --- |
| Procedure | A catalogue service (a Leistung, for example "Anmeldung einer Wohnung"). Staging context, never a document node |
| Candidate | A deduplicated document name harvested from one or more sources, not yet emitted. Status `staged`, then `emitted` |
| Mention | One occurrence of a candidate in a procedure: role (`required`, `form` or `issued`), excerpt, source field, extractor and version, optional artifact; extracted mentions also carry a condition, an optional flag and the page's canonical category codes |
| Edge | A staged `parent requires required` link between two candidates, with the procedure as provenance, a condition and an optional flag. Staged only (see below) |
| Key | `slugify(pick_title(title_i18n))`, the same rule promotion uses, so two candidates never collide at promotion without colliding as candidates |

**A procedure is not a document.** Service-level `new_document` claims that FIM enrichment writes for a procedure's
own title stay staged and are excluded from the document-first path. Only what a procedure requires or provides
(forms, documents to bring) is stored as an entry. An entry is not a candidate, and the
item linker (D2) decides whether it names an item.

Sources today: the PVOG crawl stores the entries of modules `08` (required documents, kind `requirement`) and
`14` (forms, kind `form`) with the catalogue row. A required entry is neither a candidate nor a mention; the item
linker (D2) will link it to an item. `llm_extract` reads the free text of a stored snapshot (next section).
Hand-written page extractors are a framework (`discovery_ingest/extract`); none is registered yet.

## Extracted documents, edges and tags (`llm_extract`)

`llm_extract` is the general reader for pages that carry no structured payload. It runs one model call per stored
snapshot and stages the result; it emits nothing. Architecture, decisions and the chapter ledger:
[`.plans/extraction/`](../../.plans/extraction/00-architecture.md). Drain commands and flags:
[`apps/discovery-ingest/README.md`](../../apps/discovery-ingest/README.md) and
[discovery-online.md](discovery-online.md) § LLM kind. Operator steps: [extraction-operator-checklist.md](extraction-operator-checklist.md).

- **Neuron kind.** `llm_extract` spends Cloudflare Workers AI neurons (the Workers Paid plan includes 10,000 a day and bills the rest). It is never
  in the default kinds and is drained only with an explicit `--kinds llm_extract`. The worker holds no neuron budget:
  provider quotas and billing alerts are the only spend stop. A limit releases tasks; it never fails a page.
- **Grounding rule.** The page is cleaned first (`CLEAN_VERSION`, at most 30,000 characters). The model answers in JSON
  mode with a name, a role and a verbatim quote for each document. An item whose quote, after the shared
  normalisation (case, whitespace, list bullets, quote marks, dashes, markdown markers and link targets folded on both
  sides), is not on the page is dropped. A URL that is not a link of the page is cleared. A code outside the taxonomy is
  dropped. Names that are data fields (an address, a number) or generic words (a leaflet, a device) are dropped too.
  Percent-encoded text the model sometimes returns is decoded before the check.
- **Role `issued`.** The document a procedure results in. When a page has exactly one `issued` document, every
  `required` document of the page gets a `derived_single_issued` edge from it; the model's own `dependencies` become
  `explicit` edges. Edges live in `discovery_candidate_edge` and are shown on
  the candidate page, `/candidates/<candidate-id>`. **Edges are staged, not emitted**: no route or schedule turns them into
  requirements, and candidate emit (above) still carries documents only.
- **Conditions.** A mention keeps the page's condition ("bei Zuzug aus dem Ausland") and an optional flag. Names stay
  German and verbatim; no translation is made.
- **Taxonomy route.** `GET /machine/taxonomy` returns the closed vocabulary of canonical category codes, with German
  and English names, that the worker puts in the prompt. The model tags the page, not each document; the page's
  codes are copied onto its mentions.
- **Tag confidence score.** Every code of a candidate has a combined confidence score — the noisy-OR of its
  LLM-evidence curve and any direct-source confidence (a PVOG leaf, a curator's manual override). The public
  list and its chip filters use **every** score, with no floor: the score only orders and colours
  ([candidate-view.md](candidate-view.md)). The floor `MIN_SUGGESTED_SCORE` (0.05), a noise floor and not a
  precision claim, applies now only to the emit payload (the codes a `new_document` suggestion carries) and to the
  completeness flag `has_category`. Nothing is written to a document automatically.
- **Re-extraction is deliberate.** The task key is `llm:` plus eight hex digits of the model, `PROMPT_VERSION`
  (`ext-7`) and `CLEAN_VERSION` (`clean-4`). The identity of a task is the catalogue row, the kind, the target URL and
  that key, so a re-render under the same versions queues no second task; only `llm requeue` after a model, prompt or
  cleaner change queues one. LLM mentions use a fixed `source_field`, so a re-run updates them in place.

## Item names (`items name`)

The item registry names each undecided service key (LeiKa key) with the naming model. The command and its variables
are in [discovery-ingest README](../../apps/discovery-ingest/README.md#name-items). It skips a key whose action code
names no kind, and stores nothing for it, so a code that is added later still reaches the key. The items it puts are
document items or task items; a required entry is not an item.

## Manual candidate emit

Emit turns reviewed candidates into **pending** `new_document` suggestions. It is a deliberate operator action: no
schedule calls it. It is **dormant** in the browse flow: a candidate is listed on `/documents` without it.

```bash
python -m discovery_ingest candidates emit --all-staged --min-mentions 3 --limit 5 --dry-run
python -m discovery_ingest candidates emit --all-staged --min-mentions 3 --limit 5
python -m discovery_ingest candidates emit --id <candidate-uuid> --id <candidate-uuid>
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `--id` | none | Candidate to emit; repeatable. Mutually exclusive with `--all-staged` |
| `--all-staged` | off | The most mentioned staged candidates |
| `--min-mentions` | 0 | With `--all-staged`: minimum mention count |
| `--limit` | 10 | Maximum candidates, 1–50 |
| `--dry-run` | off | Preview only; nothing is written |

The command prints `created <candidate> <suggestion>`, `replayed …` or `skipped <candidate> <reason>`. Skip reasons:
`not_found`, `no_mentions`, `no_source_url`, `invalid_payload`, `duplicate`, `already_emitted` (preview only). The
suggestion's `source_url` is the `portal_url` of the first mention's procedure. Emit is idempotent per candidate and
records the suggestion on the candidate. `official_url` is optional on `new_document`, so a candidate without a URL
conflicts on its slug only ([suggestion-api.md](suggestion-api.md)). Review five, then widen; never bulk-emit before the
first five are checked.

## Artifacts and evidence

Snapshots and screenshots are stored in an S3-compatible object store (Cloudflare R2 in production); Postgres holds only
metadata rows in `discovery_artifact`. The API proxies uploads and mints five-minute presigned URLs for reads, so
storage credentials live only in Render ([deployment-checklist.md](deployment-checklist.md)). HTML is never rendered
inline in the web app: it is a download. The screenshot is the visual.

The flow page shows artifact counts and bytes only (`artifacts.by_kind` and `artifacts.total_bytes`). It reads no artifact links.

## Machine and admin routes added by the crawl layer

All machine routes take `X-API-Key` and live under `/api/v1/discovery/machine`. Admin routes take a session token for
an allowlisted email and live under `/api/v1/discovery/admin`.

| Route | Purpose |
| --- | --- |
| `GET /machine/tasks/summary` (repeated `kinds`) | Queue counts for the drained kinds: `pending_ready`, `pending_delayed`, `claimed`, `claimed_stale`, `completed`, `failed` |
| `POST /machine/tasks` | Enqueue a follow-up task (`kind`, `target_url`, `priority`, `input_key`, `artifact_id`) |
| `POST /machine/tasks/{id}/release` | Return a claimed task to `pending`, give the attempt back; 409 if not claimed |
| `POST /machine/tasks/{id}/fail` | Fail with `retryable`; a retryable failure re-pends with backoff |
| `POST /machine/tasks/{id}/complete` | Complete, with an optional result `note` |
| `POST /machine/tasks/{id}/artifacts` | Upload a snapshot or screenshot (multipart): 415, 413, 503 |
| `GET /machine/artifacts`, `…/{id}/content`, `…/status` | List (`kind`, `host`), read bytes, and check `storage_enabled` and the byte accounting |
| `GET /machine/candidates/sources` | Catalogue rows with at least one candidate mention and the newest `html_snapshot` url of each (`missing=screenshot`, `host`, `candidate_id`, repeated `catalogue_service_id` up to 20, `offset`, `limit`); read-only; the input of `capture requeue`; see [candidate-view.md](candidate-view.md#screenshot-cadence) |
| `POST /machine/candidates/mentions` | Post mentions for a candidate (role, condition, optional flag, tag codes; the response counts `unknown_codes`) |
| `POST /machine/candidates/edges` | Post staged edges: answers `{edges_created, edges_updated, edges_skipped, skipped}` |
| `GET /machine/taxonomy` | The closed vocabulary of canonical category codes the prompt uses |
| `GET /machine/candidates`, `GET …/{id}/emit-preview`, `POST /machine/candidates/emit` | Select, preview and emit candidates (50 per call) |
| `POST /machine/resolution/claim` | Leases up to 50 candidates for document resolution. Ambiguous candidates return as packets. Not released. |
| `POST /machine/resolution/complete` | Posts resolution verdicts. Each item answers `applied` or `rejected`. Not released. |
| `GET /machine/resolution/summary` | Resolution queue counts by status, and `ready`. Not released. |
| `GET /admin/flow` | The flow page's one read: stages, edges, and the figures that the removed admin views showed. It writes nothing. |

## Corporate network (ingest only)

GovData CKAN, PVOG, and FIM/LeiKa calls from your laptop usually need the corporate HTTP proxy.
The local Redtape API stays direct via `NO_PROXY`.

Export before live ingest or `curl` checks (values from
[corporate-build-env.md](../../.cursor/skills/chief-of-staff/corporate-build-env.md)):

```bash
export HTTP_PROXY=http://185.46.212.88:9480/
export HTTPS_PROXY=http://185.46.212.88:9480/
export NO_PROXY=localhost,127.0.0.1,.rsint.net,.rsext.net
```

CI and unit tests use fixtures only — they do not call GovData, FITKO, or `fimportal.de`.

## Manual sequence (local)

Run steps in order for a full local pass. Fixture paths and field names:
[`government-data-sources.md`](../discovery/government-data-sources.md).

### 1. Migrate and seed

```bash
docker compose up -d --wait db
cd apps/api
source .venv/bin/activate
alembic upgrade head
python -m scripts.seed_jurisdictions   # if jurisdictions are not already present
```

### 2. GovData OZG ingest (fixture or export file)

From `apps/discovery-ingest` with venv and deps installed (`uv pip install -e ".[dev]"`):

```bash
export DISCOVERY_API_URL=http://localhost:8000
export DISCOVERY_API_KEY=rt_<your-key>

python -m discovery_ingest govdata run \
  --input path/to/ozg-leistungen-page.json \
  --jurisdiction-id 11111111-1111-1111-1111-111111111101
```

Live CKAN export: see canon § GovData; verify connectivity with proxy env set.

### 3. PVOG Suchdienst ingest

```bash
python -m discovery_ingest pvog run \
  --jurisdiction-id 11111111-1111-1111-1111-111111111101
```

Uses `PVOG_API_BASE_URL` when overridden; default host is in
[`discovery_ingest/config.py`](../../apps/discovery-ingest/discovery_ingest/config.py).

Scopes: `--jurisdiction-id` crawls the federal scope. `--land BY` crawls one state, and `--land all` crawls the sixteen
states. A state run reads the state jurisdiction ids from `STATE_JURISDICTION_IDS`. The script that prints them reads
`DATABASE_URL`, so set it first:

```bash
export STATE_JURISDICTION_IDS="$(cd apps/api && python -m scripts.print_jurisdiction_id all)"
python -m discovery_ingest pvog run --land all
```

Each crawl prints one report line. `truncated=false` means that the walk was complete. The settings, the report line and
the portal URL rules are in [PVOG Suchdienst](../../apps/discovery-ingest/README.md#pvog-suchdienst).

### 4. FIM / LeiKa enrich

Save a catalogue JSON snapshot (an array of catalogue rows, or a test fixture under
`apps/discovery-ingest/tests/fixtures/`). Then:

```bash
python -m discovery_ingest fim enrich \
  --catalogue-service-id <uuid> \
  --catalogue-export path/to/catalogue_export.json \
  --input path/to/steckbrief.json

python -m discovery_ingest leika enrich \
  --catalogue-service-id <uuid> \
  --catalogue-export path/to/catalogue_export.json \
  --input path/to/stammtext.json
```

To check live keys without saving a snapshot, probe the public FIM portal through the hardened fetcher:

```bash
python -m discovery_ingest fim probe --keys 99154021000000,99070016261000
```

It prints each status and the top-level keys, and exits 1 when the decision gate fails (a key did not return
`leistungsschluessel`). The manual workflow is [`discovery-fim-probe.yml`](../../.github/workflows/discovery-fim-probe.yml).

**Steckbrief key.** Fanout enqueues `enrich_metadata` for GovData and PVOG rows, except PVOG state rows
(`pvog:{state}:lb:{id}`), which get no enrich task. The key is the first 14-digit value of
`fim_id`, `leistungsschluessel`, `leika_key`, `leikakeys[0]`. The probe of ten live keys passed on 2026-10-26.

**Label and claims.** The real steckbrief has top-level `title`, `title_en`, `leistungsbezeichnung`,
`leistungsschluessel`, `rechtsgrundlagen`, `klassifizierung`, `leistung_stammtexte` and others, but no `titel`, no
`kurztext` and no document or form field. The entity label is the first non-blank of `title`, `titel` (the legacy
shape of the early fixtures) and `leistungsbezeichnung`; with none of them the entity is still created without a label.
The `metadata` claim (`kurztext`) is written only when a response carries a real `kurztext`, which the steckbrief does
not, so enriched entities get a label and the staged service-level `new_document` claim, and no `metadata` claim. No
other field stands in for `kurztext`, and the `new_document` title still comes from the catalogue row. Stammtext
references (`leistung_stammtexte`) are not fetched.

### 5. Admin review (smoke)

Unit tests are not a live smoke. They show that the route tree and the guard outcomes work in a test
renderer; they do not show that the deployed API, auth configuration, and web proxy work. Run the
sequence below against the target environment and record each result.

1. **Worker-origin check.** Send `GET /api/v1/discovery/admin/flow` with a valid bearer token
   to the web origin. Expect `200` for an allowlisted user. Compare with the direct API origin if the
   status differs (see section 7). Do not paste or commit the token.
2. **Sign-in check.** Sign in with an email that is on `DISCOVERY_ADMIN_EMAILS`. Open the menu and
   confirm that the **Flow** link appears. A muted
   **Discovery unavailable** hint means the probe failed with 503, 5xx, or a network error.
3. **Page checks.** Open `/admin/discovery/flow` and confirm content or a deliberate loading, empty, or error state.
   The browser console must show no `No routes matched location` warning.

| Surface | URL / route |
| --- | --- |
| Discovery admin root | Web: [`/admin/discovery`](http://localhost:5173/admin/discovery), redirects to the flow page |
| Pipeline flow (stages, failed tasks, catalogue, candidate, translation and artifact figures) | Web: [`/admin/discovery/flow`](http://localhost:5173/admin/discovery/flow) |

Also confirm that an unknown discovery route shows **Page not found**, that a non-allowlisted user sees
no discovery links and the forbidden view on direct navigation, and that Home and Browse Documents
keep their menu routes (there is no Suggest link). Locally, use `./scripts/dev-up.sh` or a manual API and web start.

Admin JSON API (session JWT, allowlisted email): prefix
`http://localhost:8000/api/v1/discovery/admin` — e.g. `GET …/flow`.

### 6. Machine emit to suggestions

This section emits **catalogue claims**. To emit reviewed **document candidates**, see § Manual candidate emit.

Emit is a machine API operation. It creates **`pending`** suggestions only (no voting or promotion):

```text
POST /api/v1/discovery/machine/catalogue/<catalogue-service-id>/emit
```

```bash
curl -s -X POST \
  "http://localhost:8000/api/v1/discovery/machine/catalogue/<catalogue-service-id>/emit" \
  -H "X-API-Key: rt_<your-key>" | python -m json.tool
```

The machine emit preview (`GET /machine/candidates/{id}/emit-preview`) is read-only and does not
emit. Use it first; mapping code is in
[`emit_preview.py`](../../apps/api/app/features/discovery/domain/emit_preview.py).

| Claim kind | Emit behavior |
| --- | --- |
| `new_document` | Eligible only when the title and official URL fields are present. |
| `metadata` | Preview-only (`metadata_not_emitted`); not emitted. |
| `new_requirement` | Skipped (`unresolved_requirement_documents`) until both document UUIDs resolve. |

Emit is idempotent by claim identity. A replay returns the existing suggestion and creates no
duplicate. The suggestion stays `pending` until a vote or a moderator acts on it, which the browse flow no longer
needs (dormant).

**Emit one verified row first.** Pick one catalogue row at stage T4. The flow page counts the rows per stage. Emit that single
row. Check the response counts (`created_count`, `skipped_count`, `replayed_count`) and the
suggestion ID. Do not bulk emit until that smoke is clean. Verify in
`GET /api/v1/suggestions` (public list).

### 7. Admin probe triage (blank admin page or missing menu links)

A blank admin page body with the shell visible, and the browser console warning
`No routes matched location "/admin/discovery/..."`, means a route-nesting defect (fixed by relative
child paths under the `/admin/discovery/*` mount). Missing menu links mean the probe below did not
return `200`.

The menu shows the discovery admin links only when
`GET /api/v1/discovery/admin/flow` succeeds for the signed-in user. Read the HTTP status
of that request (browser devtools, then curl against the web origin and
`https://redtape-api.onrender.com`; never paste or commit tokens) and use this table.

| Probe status | Cause | Fix |
| --- | --- | --- |
| 200 | Probe works | Inspect the deployed bundle and menu code |
| 401 | No or invalid bearer token, or `auth_enabled` is false. A curl request without a token always returns 401 | Send a fresh bearer token; if a valid token still gets 401, check both Supabase variables on Render |
| 403 | Email not on `DISCOVERY_ADMIN_EMAILS` (compared lowercase) | Add the exact login email on Render |
| 503 | Discovery disabled, or cold start / proxy 503 (menu shows **Discovery unavailable** after two retries) | Enable discovery; repeat after `/health` is warm |
| 500 | Authenticated, but the guard or handler crashed. `/api/v1/me` 200 with `/discovery/admin/*` 500 is a code fault, not config: read the traceback in Render logs (e.g. `DetachedInstanceError`) | Check Render logs; see "Logging gap" below |
| 5xx / timeout | Cold start or API fault (menu shows **Discovery unavailable** after two retries) | Check Render logs |

Triage record (operator-reported, 2026-10):

- Probe returned **401** `{"status_code":401,"detail":"Not authenticated"}` while signed in. Whether
  this was browser or curl, and which origin, is **unconfirmed**.
- Render: `DISCOVERY_ADMIN_EMAILS` holds the operator email, so 403 is ruled out;
  `DISCOVERY_MACHINE_OPT_IN` is false (irrelevant to admin routes). Auth-enabled state was not reported.
- Admin pages render blank in the browser, consistent with the route-nesting defect; whether the
  `No routes matched location` console warning appears was not reported.
- Cloudflare serves deployment `59339dfc-06e3-4470-bbf8-0cd27e6e8dce` (not yet verified against `main`).

Correction (2026-10-22): the earlier theory that Supabase variables were unset on Render was wrong. The
401 came from a request that carried no bearer token. Verified facts:

- `/api/v1/me` returned 200, so JWT auth and the Supabase variables work.
- The admin read routes (tasks, coverage and catalogue, since removed) returned 500 every time.
- Alembic was at head (`20261015_claim_fingerprint`), all six discovery tables, the
  `payload_fingerprint` column and five enum types existed, and 1413 catalogue rows were present.
- Root cause: `require_discovery_admin_allowlist` read `user.email` after its session closed
  (`DetachedInstanceError`). Fixed by reading the email inside the session block.

### Verifying the schema

Run these in the Supabase SQL editor when triaging a 5xx:

```sql
select version_num from alembic_version;
select table_name from information_schema.tables
  where table_schema = 'public' and (table_name like '%discovery%' or table_name like 'catalogue%');
select column_name from information_schema.columns where column_name = 'payload_fingerprint';
select typname from pg_type where typtype = 'e' order by typname;
```

### Logging gap

Render logs showed only access lines for the 500s, with no traceback. The Litestar app in
`apps/api/app/main.py` sets no `logging_config`, and Litestar logs unhandled exceptions only in debug
mode by default. Until that is changed (follow-up), reproduce locally to see the traceback.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Admin page blank, console warns `No routes matched location` | Section 7; confirm the deployed build includes the relative-route fix |
| Discovery links missing but `/me` is 200 | Check the probe status (section 7); on 500 read the Render logs traceback |
| Admin UI forbidden | `DISCOVERY_ADMIN_EMAILS` includes your signed-in email; discovery feature enabled |
| Machine routes 401 | Valid `DISCOVERY_API_KEY`; or `DISCOVERY_MACHINE_OPT_IN=1` for local dev |
| Ingest TLS timeout / reset | Corporate `HTTP_PROXY` / `HTTPS_PROXY`; `NO_PROXY` includes `localhost` |
| GovData/PVOG CLI exits 1 | API logs; machine batch errors; jurisdiction UUID exists |
| Drain of a browser kind exits 2 | `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_BROWSER_API_TOKEN` are exported ([discovery-online.md](discovery-online.md) § Browser kinds) |
| Drain of a browser kind exits 1 before claiming | `GET …/machine/artifacts/status` shows `storage_enabled: false`; set the Render `OBJECT_STORE_*` variables |
| Artifact routes answer 503 | Storage is unset or refuses the call ([deployment-checklist.md](deployment-checklist.md)) |

Scheduled GitHub Actions ingest uses the same host-root `DISCOVERY_API_URL` and repository secrets
documented in [`scheduled-jobs.md`](scheduled-jobs.md).
