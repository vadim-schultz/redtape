# discovery-ingest

CLI workers that upsert discovery catalogue rows, drain the crawl task queue and emit reviewed document candidates via
the RedTape machine API (`X-API-Key`). The workers use HTTP only: they never receive `DATABASE_URL`.
There is no browser in this package. Rendering and screenshots are HTTP calls to Cloudflare Browser Run.

## Commands

Run `python -m discovery_ingest <command> --help` for every flag.

| Command | Purpose |
| --- | --- |
| `govdata run`, `govdata fetch`, `pvog run` | Catalogue ingest into staging |
| `fim enrich`, `leika enrich` | Upsert entity and claims from a saved steckbrief or stammtext |
| `fim probe --keys K1,K2` | Report status and top-level keys of live steckbriefe; exit 1 when the gate fails, 2 for a malformed key |
| `worker drain` | Claim, process and settle tasks; see below |
| `candidates emit` | Emit staged document candidates as pending suggestions; see below |
| `candidates page`, `candidates curate` | Read the source pages of a candidate; complete candidates by hand from a reviewed file; see [Curate candidates by hand](#curate-candidates-by-hand) |
| `browser probe` | Call every Cloudflare quick action the worker uses and print a table |
| `llm probe --model <id> --fixture <html>` | Send one cleaned page to each Workers AI model and print envelope, usage, cost and quality tables |
| `llm eval --model <id>` | Run the gold set through the cleaner, a model and grounding; print precision, recall, quote-grounded rate, kept rate, category tag agreement and neurons per page |
| `llm requeue [--host H] [--limit N] [--dry-run]` | Queue `llm_extract` for the latest snapshot of each catalogue row under the current model, prompt and cleaner versions |
| `embed probe`, `embed drain`, `embed summary` | Probe the Workers AI embedding model; drain the embedding queue (claim text, embed, post vectors); print the queue counts; see [Drain embeddings](#drain-embeddings) |
| `translate probe`, `translate drain`, `translate summary` | Cost a translation engine on a sample of real cards; drain the translation queue (claim German units, translate, validate, repair once, post the text); print the queue counts; see [Drain translations](#drain-translations) |
| `i18n translate-ui` | Translate the interface strings and category labels into `tr`, `ru`, `uk`, `pl` or `ro` (resumable, reports the neurons it used, status `machine` until reviewed); see [docs/operations/locales.md](../../docs/operations/locales.md) |
| `artifacts list`, `artifacts download` | List stored snapshots of a host and write one to a file |
| `items sample-key`, `items eval`, `items link`, `items propose-private`, `items apply-private` | Draw the labelling key; run the linker gate; decide the due entries; propose and apply private document names; see [Link entries](#link-entries) |

### Drain tasks

```bash
python -m discovery_ingest worker drain --kinds fetch_url,enrich_metadata --max-tasks 50 --max-batches 5 \
  --time-budget-seconds 300
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `--kinds` | `fetch_url,enrich_metadata` | Task kinds to claim; an unknown or retired kind exits 2 before any claim |
| `--max-tasks` | 50 (5 for `llm_extract`) | Tasks per claim request (1–50) |
| `--max-batches` | 1 | Maximum batches |
| `--time-budget-seconds` | none | Wall-clock budget for the whole drain |

The command prints one JSON report with `stop_reason`, `remaining`, `released`, `browser_seconds_used`, `neurons_used`
and `llm_calls`. Kinds, retry rules, stop reasons and the provider limits are in
[`docs/operations/discovery-online.md`](../../docs/operations/discovery-online.md).

No command holds a spend cap. The drains and the probes count what they use and report it. Provider quotas and billing
alerts are the only spend stop.

### Name items

`python -m discovery_ingest items name` names the undecided service keys (LeiKa keys). It reads every page of
`GET /api/v1/discovery/machine/items/keys`, skips a key whose action code names no kind, and asks the naming model for
the other titles, forty at a time for each kind. It then puts the items and the unnamed keys of each batch with
`PUT /api/v1/discovery/machine/items`. A repeated run changes nothing that is already named. Run it by hand; no workflow
runs it yet.

| Variable | Default | Meaning |
| --- | --- | --- |
| `ITEM_NAME_MODEL` | `@cf/openai/gpt-oss-120b` | The naming model |
| `ITEM_NAME_TIMEOUT_SECONDS` | `240` | The timeout of one model call |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_API_TOKEN` | none | Workers AI credentials; the command exits 2 when one is missing |

`--max-keys N` reads at most N keys. The command prints one JSON report with the keys `keys_seen`,
`keys_without_kind`, `keys_unnamed`, `names_refused`, `conflicts`, `items_sent` and `batches_failed`. It exits 1 when a
batch failed or a quota or auth error stopped the run.

### Link entries

`python -m discovery_ingest items link` decides the due entries of the registry. An entry is due when it has no
decision, or when its decision used another linker version or another candidate list. The finder model proposes the
documents of an entry. A link is kept only when the confirmer model names the same document. The run decides nothing
until the owner approves a linker version with `APPROVED_LINKER_VERSION` in the API. Without an approved version, it
prints `skipped: no approved linker version` and exits 0.

The owner draws and checks the key with `items sample-key` and `items eval`. The owner also proposes and applies private
document names with `items propose-private` and `items apply-private`. The gate, the key format, the due rule and the approval steps are in
[docs/operations/linking.md](../../docs/operations/linking.md).

| Variable | Default | Meaning |
| --- | --- | --- |
| `LINK_FINDER_MODEL` | `@cf/deepseek-ai/deepseek-v4.1-flash-1214` | The model that proposes links |
| `LINK_CONFIRM_MODEL` | `@cf/zai-org/glm-5.3` | The model that confirms a proposed link |
| `LINK_EMBEDDING_MODEL` | `@cf/baai/bge-m3` | The embedding model that retrieves candidate documents |
| `LINK_CONCURRENCY` | `8` | Entries decided at the same time; `--concurrency` overrides it |
| `LINK_REQUEST_TIMEOUT_SECONDS` | `240` | The timeout of one model call |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_API_TOKEN` | none | Workers AI credentials; the command exits 2 when one is missing |

`--max-entries N` decides at most N entries. The command prints one JSON report with the keys `entries`, `due`,
`decided`, `links`, `invalid`, `failed`, `gone` and `stop_reason`. It exits 0 when the run completes, reaches the
cap or is skipped. It exits 1 on a stop error (`quota exceeded`, `auth refused`, `model request failed`,
`approval changed`) and when the approved version differs from the code. Rerun the command to continue.

### Emit document candidates

```bash
python -m discovery_ingest candidates emit --all-staged --min-mentions 3 --limit 5 --dry-run
python -m discovery_ingest candidates emit --id <candidate-uuid>
```

`--dry-run` calls the read-only preview and writes nothing. `--limit` is 1–50 (default 10). Emit is manual and
idempotent per candidate. See [`docs/operations/discovery-layer.md`](../../docs/operations/discovery-layer.md)
§ Manual candidate emit.

### Curate candidates by hand

A curator reads the source page of a candidate and writes a curation file: manual category codes, and
`requires` and `required_by` edges with a verbatim excerpt. The command sends the file through the existing machine
mention and edge routes, marked `extractor = "manual"`. It adds no route and deletes nothing. It needs only
`DISCOVERY_API_URL` and `DISCOVERY_API_KEY`.

```bash
python -m discovery_ingest candidates page --candidate-id <uuid> --out pages/   # procedures and cleaned page text
python -m discovery_ingest candidates curate --file docs/operations/candidate-curation/showcase.json --dry-run
python -m discovery_ingest candidates curate --file docs/operations/candidate-curation/showcase.json
```

`candidates page` is read-only. It prints `catalogue_service_id`, `source_url`, `host` and `has_screenshot` for each
procedure of the candidate and, with `--out`, writes the cleaned text of the newest `html_snapshot` as
`<catalogue_service_id>.txt`. That is the text the grounding check compares with.

The file is JSON with `version`, `curator` and at most 8 `candidates` (at most 60 edges in all). Each candidate has
`candidate_id`, `catalogue_service_id`, `title_de`, `category_codes` (at most 5),
`tag_note` (why these codes) and the edge lists `requires` and `required_by`. An edge has `title_de`, `excerpt`,
`condition`, `is_optional` and `create`. Unknown keys are refused.

`candidates curate` checks the whole file before it writes anything, and exits 2 with one line per fault:

1. Every code is in `GET /machine/taxonomy`.
2. Every title is the title of a staged candidate. A typo is refused with the closest staged title. A neighbour that
   does not exist yet needs `"create": true`.
3. The `catalogue_service_id` is a procedure the candidate is mentioned on.
4. Every excerpt is on the cleaned page text of the procedure. `--no-check-pages` skips this and prints a warning.
5. No edge points at itself or appears twice.

It posts the mentions first (one `manual:tags` mention per candidate and one `manual:neighbour` mention per created
neighbour), then the edges. It prints `<title> tags=<n> edges=<n>` for each candidate and a final line with
`mentions_created`, `mentions_updated`, `edges_created`, `edges_updated`, `edges_skipped`, `unknown_codes` and
`dry_run`. `--dry-run` makes no write call. A second run updates and creates nothing. The exit code is 1 when the API
skips an edge or drops a code.

There is no machine delete. To undo a curation, run this as the database owner, in this order:

```sql
DELETE FROM discovery_candidate_edge WHERE extractor = 'manual';
DELETE FROM discovery_candidate_mention WHERE extractor = 'manual';
DELETE FROM discovery_document_candidate c WHERE c.status = 'staged'
  AND NOT EXISTS (SELECT 1 FROM discovery_candidate_mention m WHERE m.candidate_id = c.id);
```

## CLI notes

The command line is a Typer app (`discovery_ingest/cli/`, one sub-app per command group). Command names, flags,
defaults, exit codes and the stdout formats the workflows read are unchanged. What differs:

- `--help` uses Typer's layout (`Usage:` and option panels); each option's wording is kept. Do not parse help text.
- Invalid values print Typer's message on stderr (for example `Invalid value for '--jurisdiction-id': ...`); the exit code stays 2.
- Long options must be spelled out: `--max-t` is no longer accepted for `--max-tasks` (exit 2).
- A group run alone (for example `worker`) prints that group's help and exits 2; it used to print the top-level help.
- When the API refuses `govdata run`, `pvog run`, `fim enrich` or `leika enrich`, stderr now starts with
  `<label> command failed: ...` (exit 1, stdout unchanged).
- Shell completion options (`--install-completion`, `--show-completion`) are not exposed.
- `python -m discovery_ingest` remains the only entry point. The one new runtime dependency is `typer>=0.12`.

## Environment

`DISCOVERY_API_URL` is the **API host root** — not the machine path. The client appends
`/api/v1/discovery/machine/...` (see [`client/`](discovery_ingest/client/)).

| Variable | Required | Example |
| --- | --- | --- |
| `DISCOVERY_API_URL` | yes | `http://localhost:8000` or `https://redtape-api.onrender.com` |
| `DISCOVERY_API_KEY` | yes | `rt_…` from `python -m scripts.issue_api_key` in `apps/api` |
| `GOVDATA_CKAN_BASE_URL` | no | Default in [`config.py`](discovery_ingest/config.py) |
| `PVOG_API_BASE_URL` | no | Default in `config.py` |
| `PVOG_REQUEST_INTERVAL_SECONDS` | no | Seconds between two PVOG requests of a run; default `1.0`, `0` turns the wait off |
| `STATE_JURISDICTION_IDS` | only for `pvog run --land` | JSON object from state code to jurisdiction id, for example `{"09": "<uuid>"}`; see [PVOG Suchdienst](#pvog-suchdienst) |
| `FIM_PORTAL_BASE_URL` | no | Default in `config.py` |
| `BOT_CONTACT_URL` | no | Contact URL in the `RedtapeBot/1.0 (+<url>)` User-Agent; defaults to the repository URL |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_BROWSER_API_TOKEN` | only for browser kinds and `browser probe` | Cloudflare account and a custom token with only "Browser Run - Edit". Never a Render variable; never commit them |
| `CLOUDFLARE_AI_API_TOKEN` | only for `llm probe` and `llm_extract` | A custom token with only the Workers AI permission, next to `CLOUDFLARE_ACCOUNT_ID`. Never a Render variable; never commit it |
| `LLM_MODEL` | for `llm_extract`, `llm requeue` and `LLM_ENQUEUE` | A Workers AI model id. Without a price row in `prices.py`, unreported neurons count as 0. Defaults to `@cf/qwen/qwen3-30b-a3b-fp8`, the choice of decision X16 (decided 2026-10-30); set `LLM_MODEL` to override, and an empty `LLM_MODEL=` means no model (exit 2) |
| `LLM_ENQUEUE`, `LLM_MAX_TOKENS`, `LLM_INPUT_CHARS`, `LLM_REQUEST_TIMEOUT_SECONDS` | no | Render-time `llm_extract` enqueue switch (`false`; needs `LLM_MODEL`), output limit (4000 tokens), page characters sent (30000, the cleaner's cap) and per-call timeout (60 s) |
| `BROWSER_MIN_INTERVAL_SECONDS`, `BROWSER_REQUEST_TIMEOUT_SECONDS` | no | Seconds between the end of one Cloudflare call and the start of the next (default 11) and the per-call timeout (default 60) |

Copy [`.env.example`](.env.example) to `.env` for local runs.

### Issue a machine API key

From `apps/api` (venv active, migrations applied):

```bash
python -m scripts.issue_api_key --name discovery-ingest-local
```

GitHub Actions scheduled discovery uses `discovery-scheduled-gha` — store the printed key in the
`DISCOVERY_API_KEY` repository secret. See [`docs/operations/scheduled-jobs.md`](../../docs/operations/scheduled-jobs.md).

## GovData OZG

```bash
export DISCOVERY_API_URL=http://localhost:8000
export DISCOVERY_API_KEY=rt_<your-key>
python -m discovery_ingest govdata run \
  --input path/to/ozg-export.json \
  --jurisdiction-id 11111111-1111-1111-1111-111111111101
```

Federal rows (`ars` `000000000000`) use `--jurisdiction-id` as the Germany country jurisdiction UUID.

Operations runbook: [`docs/operations/discovery-layer.md`](../../docs/operations/discovery-layer.md).

## PVOG Suchdienst

`pvog run` posts PVOG Suchdienst services to the catalogue. Choose one scope per run:

| Option | Scope | Rows posted |
| --- | --- | --- |
| `--jurisdiction-id <uuid>` | Federal (ARS `000000000000`) | Every row that the walk returns |
| `--land <code>` | One state, by its abbreviation, for example `BY` | Rows whose record lists that state alone (`arsFederalstate` is `["09"]`) |
| `--land all` | The sixteen states, one crawl after another | As for `--land`, for each state |

A state crawl walks the services of one municipality in that state, for example Munich (`091620000000`) for BY. A state
ARS returns only federal services, so the state's own services come through a municipality. The federal rows that the
walk also returns are not posted by a state run. The table of state ARS values is in
[`catalogue_scope.py`](discovery_ingest/catalogue_scope.py).

`--land` takes the state jurisdiction ids from `--state-ids`, or from the environment variable `STATE_JURISDICTION_IDS`.
The value is a JSON object from the two-digit state code to the UUID of that state's `REGION` row:

```json
{"01": "<uuid>", "02": "<uuid>", "03": "<uuid>", "...": "...", "16": "<uuid>"}
```

`--land all` needs all sixteen codes. `--land BY` needs only `09`. The run does not check that an id belongs to the named
state. Print the map with `python -m scripts.print_jurisdiction_id all` in `apps/api`.

To run one state again after it failed:

```bash
export STATE_JURISDICTION_IDS='{"09": "<uuid>"}'
python -m discovery_ingest pvog run --land BY
```

### Crawl settings

- **Page cap.** None by default. `--max-pages N` is optional. It counts every Suchdienst GET of the run, the bootstrap
  request included.
- **Request interval.** The client waits `PVOG_REQUEST_INTERVAL_SECONDS` before each request, except the first request
  of the run. The default is 1.0 second. `0` turns the wait off. The wait also applies between the states of `--land all`.
- **Retry.** A connection error or a timeout of 60 seconds retries the request. A request gets up to three attempts, with
  waits of 2 seconds, then 4 seconds, between them. An HTTP error status fails the crawl at once.
- **Portal URL.** A row keeps the first of its links that has at most 500 characters, an `http` or `https` scheme and a
  host. The host is a public IP address or a name with a dot. Without such a link, the row has no portal URL.

### Report line

Each crawl prints one line on stdout:

```text
pvog run: scope=BY status=ok pages_fetched=2 rows_posted=1 rows_skipped=0 truncated=false
```

`status=failed` replaces the row counts when a crawl stops on an error. `truncated=true` means that `--max-pages` stopped
the walk. A failed crawl prints its error on stderr. `--land all` runs every state before it exits. It exits 1 when any
crawl failed. Check that every line of a full run shows `truncated=false`.

## Render pages through Cloudflare Browser Run

`render_page` and `capture_screenshot` tasks spend Cloudflare browser time, so they are never in the default kinds. The
free plan allows 10 browser minutes a day and one request every 10 seconds. The worker holds no browser-time budget:
when Cloudflare answers 429, the drain releases its tasks and stops with `browser_quota`.

```bash
# Check the quick actions and the credentials (prints a table, never the token; needs only the two Cloudflare variables):
python -m discovery_ingest browser probe --url https://example.com --variant content

# Drain the render queue; fails before claiming without the Cloudflare variables or artifact storage:
python -m discovery_ingest worker drain --kinds render_page --max-tasks 5 --max-batches 40 \
  --time-budget-seconds 900
```

`capture requeue` queues `capture_screenshot` for each page that carries candidate mentions and has no screenshot. It
needs only `DISCOVERY_API_URL` and `DISCOVERY_API_KEY` (no Cloudflare variables; the drain checks those):

```bash
# Count first, then queue; a repeated run reports already_queued and never duplicates (identity: row, kind, URL, shot@1):
python -m discovery_ingest capture requeue --limit 50 --dry-run
python -m discovery_ingest capture requeue --limit 50 [--host verwaltung.bund.de] [--service-id UUID ...]
```

It prints `pages=N queued=N already_queued=N failed=N` (and `dry_run=true`) and exits 1 when `failed` is not zero.
`--limit` is 1 to 200 (default 50); `--service-id` is repeatable, at most 20.

`browser probe` takes `--url` (repeatable), `--error-url` and `--variant` (repeatable). It has no browser-time cap and
stops on 401, 403 or 429. It exits 2 when a Cloudflare variable is missing and 1 when Cloudflare refused.

### Probe Workers AI

The free plan allows 10,000 neurons a day. `llm probe` sends one cleaned page to each model and prints a table per
model: the response envelope, token usage, whether `response_format` is accepted, the cost in neurons by the price
table and the neurons the API reported, a grounded sample of the answer and the cleaner against `toMarkdown`. It never prints the token and needs only
`CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN`.

```bash
python -m discovery_ingest llm probe --model @cf/meta/llama-3.3-70b-instruct-fp8-fast \
  --model @cf/meta/llama-3.1-8b-instruct --fixture tests/fixtures/pages/table_page.html
```

The probe sends every model and page: it has no neuron cap. It exits 2 when a variable, the fixture or a model is
missing and 1 when Cloudflare rejected the token or the daily allowance is gone. The manual workflow
`discovery-llm-probe.yml` runs the same command.

### Evaluate a model on the gold set

`llm eval` measures one model and prompt version on the 20 real pages of `tests/fixtures/gold/` (see its README: the
labels are drafted and need a human review). Each page is cleaned, sent to the model and grounded, and the table shows
the pooled precision and recall of documents, the same for edges, the **quote-grounded rate** (the share of raw model
items whose quote is on the page; target 0.95) and the **kept rate** (the share of raw model items the pipeline kept,
with no target), the category tag agreement (one code axis, with a verdict against its target), the cleaner recall, the neurons per page and the pages per day that follows from it. Both rates are always printed: a guard drop (`data_field`, `generic_name`, `duplicate`, `noise`, a dependency
whose endpoint was lost) lowers the kept rate only, while a `quote` or `dependency_quote` drop lowers both. The table
header and the JSON (`metric_version`) say `grounded_rate=quote`; the JSON `grounded_rate` is the quote-grounded rate
and `kept_rate` is the old figure. Next to each other metric the table prints the starting target of decision X16.

```bash
python -m discovery_ingest llm eval --model @cf/meta/llama-3.1-8b-instruct --out /tmp/eval-1.json
```

It needs `DISCOVERY_API_URL` and `DISCOVERY_API_KEY` (for `GET /machine/taxonomy`) next to the two Cloudflare
variables, and it never prints the token. It holds no neuron cap. A provider quota error or a rejected token ends the
run: the pages done so far are printed and written, and the exit code is 1.

- `--limit N` runs the first N pages by name. `--prompt-version` must match the checkout (`PROMPT_VERSION` in
  `extract/llm/prompt.py`, currently `ext-7`; `CLEAN_VERSION` is `clean-4`); the option names the version a result
  belongs to, it does not select a wording and the default is the checkout's. Exit 2 means a missing variable, another
  prompt version, a refused taxonomy request or a gold label outside the taxonomy.
- `--out FILE` writes the per-page results and, for every item grounding dropped, its reason (`quote`, `duplicate`,
  `noise`, `data_field`, `generic_name`, `dependency_endpoint`, `dependency_quote`, `dependency_duplicate`, or `page_kind` for a login page).
- Answers are cached in `--cache-dir` (default `.llm-eval-cache/`, ignored by git) by model, prompt version, cleaner
  version, vocabulary and page text, so a re-run of an unchanged page costs nothing. The cached cost is still reported.
- A page whose cleaned text is empty (a client-side shell) is not sent and scores as nothing found.
- Before grounding, a name, quote or condition with two or more percent sequences (`Erkl%C3%A4rung`) is decoded as
  UTF-8 when the result is valid; the number of repaired items is `repaired` in the grounding diagnostics. URLs are
  never decoded.

### Drain `llm_extract`

`llm_extract` reads a stored snapshot, cleans it, asks the model for documents, dependencies and tags, grounds the
answer against the page and stages mentions, then edges. It is never in the default kinds. Name it explicitly:

```bash
python -m discovery_ingest worker drain --kinds llm_extract --max-tasks 5 --max-batches 1
```

The drain exits before claiming anything when a requirement is missing: exit 2 for `CLOUDFLARE_ACCOUNT_ID`,
`CLOUDFLARE_AI_API_TOKEN` or an empty `LLM_MODEL`; exit 1 when artifact storage or the taxonomy
(`GET /machine/taxonomy`) cannot be read. An llm drain claims 5 tasks per batch unless `--max-tasks` says otherwise.

The drain holds no neuron budget. It counts the neurons that the API reports for each call (the priced token usage when
it reports none) in `neurons_used`, and the calls in `llm_calls`. Cloudflare's free allocation of 10,000 neurons a day
counts all Workers AI use on the account. A provider `429` with code 4006 stops the drain `llm_quota` and releases its
tasks; wait for 00:00 UTC.

A page whose cleaned text is under 200 characters (a client-side shell) completes as `no_content` without a call. Other
completion notes are `login_wall`, `no_documents` and the counts of a posted page, for example `docs=7 edges=5
dropped=2`. An unusable model answer is retried once, then the task fails permanently.

A provider quota error (`llm_quota`) and unavailable storage (`storage_unavailable`) release the in-flight and unstarted
tasks and end the run successfully. A rejected token ends it as `error` (exit 1).

Two things queue `llm_extract`; neither runs on its own. A render drain with `LLM_ENQUEUE=true` (default `false`, needs a
non-empty `LLM_MODEL`) enqueues one task per stored snapshot at priority 200; a failed enqueue is logged and counted as
`llm_enqueue_failed` in the report. `llm requeue` queues the latest snapshot of each catalogue row, for the backlog and
after a model, prompt or cleaner change:

```bash
python -m discovery_ingest llm requeue --limit 20 --dry-run   # counts only, no enqueue call
python -m discovery_ingest llm requeue --host verwaltung.bund.de --limit 50
```

The task key is `llm:` plus eight hex digits of the model, `PROMPT_VERSION` and `CLEAN_VERSION`, so a page already
queued, running or done under the current versions is counted as `already_queued` and a bump queues it again. `--limit`
defaults to 50 and is refused above 200. A page that staged mentions then gets one `capture_screenshot` task (priority
300). The workflow `discovery-llm.yml` drains the kind with an `llm_model` input (default the X16 model); a scheduled
run (`DISCOVERY_LLM_SCHEDULE=enabled`) takes the model from the repository variable `DISCOVERY_LLM_MODEL`. It skips
itself when the model is missing. The render workflow does not set `LLM_ENQUEUE` or `LLM_MODEL`: to queue after scheduled renders add both to the `env` of its
job. The operator steps are in
[`docs/operations/extraction-operator-checklist.md`](../../docs/operations/extraction-operator-checklist.md).

### Drain embeddings

`embed drain` computes the document embeddings that hybrid search reads. It is a sibling of `worker drain`: the
embedding queue is not a `discovery_task` kind, and the worker never touches the database. Each batch is claimed
(`POST /machine/embeddings/claim`), embedded raw (no instruction prefix; that is for queries) on Workers AI with
`EMBEDDING_MODEL` (default `@cf/qwen/qwen3-embedding-0.6b`, 1024 dimensions) and posted back
(`POST /machine/embeddings/complete`). `--max-tasks` (1-50, default 50) is both the claim size and the embedding batch.

```bash
python -m discovery_ingest embed summary                  # queue counts as JSON; --require-pending exits 3 when none is ready
python -m discovery_ingest embed drain --max-tasks 50 --max-batches 60 --time-budget-seconds 600
```

The command prints one `DrainReport` JSON (the same shape as `worker drain`, plus `stale`) and exits 1 only when
`succeeded` is false. It exits 2 for a missing `CLOUDFLARE_ACCOUNT_ID` or `CLOUDFLARE_AI_API_TOKEN` or an out-of-range
bound. `EMBEDDING_MODEL` must equal the API's setting: a different model has an empty queue, which looks like
`queue_empty`.

The drain holds no neuron budget: it counts the neurons that the API reports (the priced token count when it reports
none). A provider quota error (`llm_quota`) **releases** the batch in hand, so no attempt is consumed. A rejected
Workers AI token, or a refused or unreachable machine API, ends the run as `error` (exit 1) and releases the batch. A
provider `5xx` or `429` without the quota code fails the batch's tasks retryably; any other provider rejection, or an
answer with fewer vectors than texts, is a failure of the batch, never of single silently dropped texts. Per posted
vector the API answers `stored`, `stale` (the text changed meanwhile; the API queued the new text, counted in
`completed` and `stale`) or `rejected` (logged with its reason, counted in `failed`; a replayed `complete` answers
`rejected` for a finished task).

The workflow `discovery-embed.yml` runs the drain twice a day when the repository variable `DISCOVERY_EMBED_SCHEDULE` is
`enabled`; see [`docs/operations/scheduled-jobs.md`](../../docs/operations/scheduled-jobs.md).

### Drain translations

`translate drain` translates the card (title and description) of each candidate into the target locales that the API
queues (`TRANSLATION_TARGET_LOCALES` on the API scopes the claim; an empty list claims nothing). It is a sibling of
`embed drain`: the worker never touches the database and holds no object-store credential. Each batch is claimed
(`POST /machine/translations/claim`, `--max-tasks` 1-50, default 10), **grouped by locale (one prompt per locale and
batch)**, translated by the engine that `TRANSLATION_ENGINE` selects from the registry (default `llm`, Workers AI; `TRANSLATION_MODEL` overrides its model; see
[`docs/operations/translation-engines.md`](../../docs/operations/translation-engines.md)), checked by the core validators and posted back
(`POST /machine/translations/complete`) with the engine's name and model. The drain names no provider.

```bash
python -m discovery_ingest translate summary                 # counts per locale and pending_ready; --require-pending exits 3 when none is ready
python -m discovery_ingest translate drain --max-tasks 10 --max-batches 60 --time-budget-seconds 600
```

The command prints one `DrainReport` JSON (the shape of `embed drain`, plus `rejected`, `unavailable`, `repaired` and
`invalid`) and exits 1 only when `succeeded` is false. It exits 2 for an unknown `TRANSLATION_ENGINE`, an engine that
cannot start (a missing `CLOUDFLARE_ACCOUNT_ID` or `CLOUDFLARE_AI_API_TOKEN` for `llm`) or an out-of-range bound.

- **Validation and repair.** A translated unit that fails a validator (numbers, dates, URLs, citations, placeholders,
  glossary, length, markup, unchanged copy) is asked for **once more** with the rules it broke. Units that pass are
  posted at once; a unit that still fails is failed **non-retryably** with its reasons (`failed` and `invalid` in the
  report) and never stored. `repaired` counts units that passed after the second request, so the validator failure rate
  is `(repaired + invalid) / units`. An answer with fewer results than units fails the batch retryably.
- **No spend cap.** The drain holds no character, token or neuron budget. It reports `characters_used`, `tokens_used`
  and `neurons_used`.
- **Stops.** `llm_quota` (the provider's quota) and `storage_unavailable` **release** the tasks nobody has settled, so no
  attempt is consumed. A rejected token or an unreachable or failing machine API ends the run as `error` (exit 1) and
  releases them. A provider `5xx` fails the batch retryably (the API retries with a backoff and a cap of three
  attempts).
- **Per posted item** the API answers `stored`, `stale` (the German text changed meanwhile; counted in `completed` and
  `stale`), `rejected` (logged with its reason; counted in `failed` and `rejected`; a replayed `complete` and a human
  translation answer this) or `unavailable` (the object store is not configured or its cap is reached: the API has
  handed the task back, so the drain stops with `storage_unavailable` instead of retrying in a loop). Confirm the API's
  R2 variables before enabling the schedule: without them every run wastes the neurons of its first locale group.
- **Order.** Tasks arrive highest-confidence candidate first, all locales of a candidate together, so a run that stops
  early leaves the best candidates complete.

The workflow `discovery-translate.yml` runs the drain once a day when the repository variable
`DISCOVERY_TRANSLATE_SCHEDULE` is `enabled`; see [`docs/operations/scheduled-jobs.md`](../../docs/operations/scheduled-jobs.md).

### Run a browser drain on your machine

This costs no GitHub Actions minutes. Export `DISCOVERY_API_URL`, `DISCOVERY_API_KEY`, `CLOUDFLARE_ACCOUNT_ID` and
`CLOUDFLARE_BROWSER_API_TOKEN`, then run the drain above. The worker needs artifact storage on the API: it exits 1
before claiming when `GET /machine/artifacts/status` shows `storage_enabled: false`, and 2 when a Cloudflare variable is
missing. Run it at most once a day. The pace is about 4 pages a minute, because the worker leaves 11 seconds between
calls (`BROWSER_MIN_INTERVAL_SECONDS`).

The browser quota (`browser_quota`) or unavailable storage (`storage_unavailable`) releases the in-flight and unstarted
tasks and ends the run successfully. Only a rejected token or an API failure fails it. The manual workflows are `discovery-browser-probe.yml` and `discovery-render.yml`.

The extract stage (`extract_page`) was removed in discovery stabilisation C1: no host extractor was ever registered. The
LLM pass, `llm_extract`, extracts documents from stored snapshots.

## Screenshots after extraction

When an extraction posts at least one mention, the worker queues a `capture_screenshot` task for the page (priority 300,
`input_key` `shot@1`, so a later re-extraction never queues a second capture).

Real markup for extractor tests comes from the stored snapshots:

```bash
python -m discovery_ingest artifacts list --host verwaltung.bund.de --limit 5
python -m discovery_ingest artifacts download --id <artifact-id> --out tests/fixtures/verwaltung/page.html
# Or without credentials on a laptop: run the manual workflow, then fetch its files.
gh workflow run discovery-fixture-capture.yml -f host=verwaltung.bund.de -f limit=5
gh run download <run-id> --name snapshot-fixtures
```
