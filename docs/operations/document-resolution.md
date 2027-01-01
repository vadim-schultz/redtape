# Document resolution operations runbook

Document resolution groups candidates into documents. The public list then
shows one entry for each document, not one entry for each wording. This
runbook covers the queue, the worker workflow, the settings, the thresholds
and the rollback.

Design: [00-architecture.md](../../.plans/document-resolution/00-architecture.md).
Decisions and open questions:
[gaps-and-decisions.md](../../.plans/document-resolution/gaps-and-decisions.md).
Run history: the run ledger was deleted from the repository on 2026-12-21.

## Status

Status at the loop head `7de62f59`, 2026-12-14. Nothing in this package is
released yet. The release chapter, R1, brings it to `main`, and P1 runs the
live steps.

| Piece | State |
| --- | --- |
| Public list `/documents` | Build variable `VITE_DOCUMENTS_SOURCE`. Unset means `candidates`. `apps/web/.env.production` sets `resolved`. The live value is open item DV-1. |
| Document detail and related section | In the code. Released with R1. |
| Summary ladder | In the code. Rung 2 synthesis runs only when `RESOLVE_LLM_MODEL` is set. |
| Resolution machine routes | In the code. Released with R1. |
| Embedding hook | Queues each stored `de` candidate for resolution. Released with R1. |
| `discovery-resolve.yml` | In the repository. It runs when you start it by hand. The schedule is off unless the repository variable enables it. |
| `RESOLVE_LLM_MODEL` | A repository variable. Unset or blank means every ambiguous packet abstains and no summary runs. Its live value is not read here. |
| Calibration file | `apps/api/app/features/resolution/data/calibration_v1.json` exists (built 2026-12-08, labels unverified). The API does not read it. See Thresholds. |
| Cutover thresholds | Not set. D14 sets them. |
| `document` table | Empty at the 2026-12-07 baseline. |

## Queue: `resolution_task`

The resolution queue is a leased queue. It works like the embedding and
translation queues. Each candidate that needs a decision has at most one open
task.

### Task rules

- One open task exists for each candidate and kind. A partial unique index
  enforces this for the `pending` and `claimed` states.
- The `kind` column is `candidate` or `group`. Only `candidate` tasks run
  today. The group pass has no caller yet.
- The states are `pending`, `claimed`, `completed` and `failed`.
- A claim leases a task for 15 minutes.
- There is no release route. A stopped batch keeps its leases until they
  expire.
- A claim takes back expired leases first. A task with three or more attempts
  becomes `failed`. The other tasks return to `pending`.
- A verdict on an expired lease is rejected with `lease expired`. A rejected
  item changes nothing.
- A candidate that a completed task resolved at the same text hash is not
  queued again. A changed text hash queues the candidate again.

### How tasks get queued

The embedding completion route queues the candidate of each stored embedding
in the `de` locale. The route is
`POST /api/v1/discovery/machine/embeddings/complete`. The search router wires
the hook.

### Machine routes

Each route needs a discovery machine key in the `X-API-Key` header. While
discovery is off, each route answers 503. Discovery is on when
`DISCOVERY_ADMIN_EMAILS` or `DISCOVERY_MACHINE_OPT_IN` is set.

| Route | Purpose | Guard |
| --- | --- | --- |
| `POST /api/v1/discovery/machine/resolution/claim` | Leases up to `limit` candidates, from 1 to 50. Ambiguous candidates return as packets. The rest settle at once. | Machine key. |
| `POST /api/v1/discovery/machine/resolution/complete` | Posts verdicts. Each item answers `applied` or `rejected`, with a reason. | Machine key. |
| `GET /api/v1/discovery/machine/resolution/summary` | Counts the tasks by status. `ready` counts the pending tasks that a claim can lease now. | Machine key only. |

## Worker workflow: `discovery-resolve.yml`

The workflow runs the resolve worker with
`python -m discovery_ingest.cli.resolve`. The command has two subcommands,
`summary` and `drain`. The job has a 20-minute timeout.

### Triggers

- **Start by hand.** Use `workflow_dispatch` in the Actions tab. The inputs
  have these defaults:

| Input | Default | Meaning |
| --- | --- | --- |
| `max_tasks` | 20 | Packets per claim request, from 1 to 50 |
| `max_batches` | 10 | Maximum claim batches |
| `time_budget_seconds` | 600 | Wall-clock budget for the drain |

- **Schedule.** The cron runs at 06:40 and 18:40 UTC. The job starts only when
  the repository variable `DISCOVERY_RESOLVE_SCHEDULE` equals `enabled`. The
  variable is unset, so the schedule is off.
- **Concurrency.** The workflow uses the `discovery-pipeline` group. A
  scheduled drain does not overlap another discovery drain. Cancellation in
  progress is off.

The command defaults differ from the workflow inputs. Run `drain` by hand with
no options, and it uses one claim batch and no time budget. Pass
`--max-batches` and `--time-budget-seconds` to match the workflow.

### Steps

The job runs these steps in order:

1. Wait until the API answers its health check.
2. Run `summary --require-pending`. The job skips the drain when no packet is
   ready.
3. Run `drain` and save its JSON report.
4. Write the report to the job summary.
5. Fail the job when the report says `succeeded` is false. Only an
   infrastructure error sets it to false.

Step 2 skips the drain on exit code 3. Any other failure fails the job. The job
holds no spend cap: provider quotas and billing alerts are the only spend stop.

### Models and abstain

- With `RESOLVE_LLM_MODEL` unset or blank, every packet gets an abstain
  verdict. The worker calls no model and spends no neurons. The API then makes
  each abstained candidate its own singleton document.
- A run with no model still writes one `document` row for each ambiguous
  candidate that it settles.
- With a model set, `drain` checks the Cloudflare variables before it claims any
  packet, and stops when one is missing. A model without a price row is accepted.
- Summary synthesis (rung 2, see Summary ladder) uses the same model. With no
  model set, no summary task is claimed.

### Stop a run

- The resolve command does not install the SIGTERM handler that the main CLI
  installs for other commands. A SIGTERM ends the process at once, with no
  cleanup step. To stop a run, cancel it in the Actions tab.
- The claimed packets keep their leases for up to 15 minutes. The next claim
  takes them back.

## Variables

Every name is exact. The defaults are the values in the code. A dash means the
variable has no default, and the code fails without it. Never write a secret
value into this document, a log or a ticket.

The API reads its settings from the environment or from a local `.env` file in
`apps/api`, copied from `apps/api/.env.example`. The
worker reads its settings from the environment or from a `.env` file in its
working directory.

### API (`apps/api`)

| Name | Default | Purpose |
| --- | --- | --- |
| `RESOLUTION_ACCEPT` | 0.996189 | Raw score at or above which a candidate joins its best document. The default is the `calibration_v1.json` value (D7b). |
| `RESOLUTION_FLOOR` | 0.50 | Raw score below which a candidate becomes a singleton. Must be below accept. |
| `RESOLUTION_GROUP_THRESHOLD` | 0.80 | Centroid cosine at or above which two documents share a group. Must be below accept. Read by `scripts.resolve_groups`. |
| `RESOLUTION_HYSTERESIS_MARGIN` | 0.10 | Confidence gain that a new document needs before a member moves. |
| `RESOLUTION_WEIGHT_TITLE` | 0.30 | Weight of the title cosine in the pair score. |
| `RESOLUTION_WEIGHT_MEMBER` | 0.25 | Weight of the best-member cosine. |
| `RESOLUTION_WEIGHT_CATEGORY` | 0.15 | Weight of the category agreement. |
| `RESOLUTION_WEIGHT_EDGE` | 0.15 | Weight of the edge-neighborhood Jaccard. |
| `RESOLUTION_WEIGHT_JURISDICTION` | 0.05 | Weight of the jurisdiction overlap. |
| `RESOLUTION_WEIGHT_URL` | 0.10 | Weight of the URL overlap. |
| `EMBEDDING_MODEL` | `@cf/qwen/qwen3-embedding-0.6b` | Model of the vectors that resolution retrieval reads. It must match the stored vectors. |
| `SEARCH_HYBRID_ENABLED` | false | Serves hybrid search in the document and candidate lists. Off keeps keyword search. |
| `DISCOVERY_ADMIN_EMAILS` | empty | Comma-separated admin emails. A value turns discovery on. |
| `DISCOVERY_MACHINE_OPT_IN` | false | Turns discovery on for machine routes when no admin email is set. For development. |
| `DATABASE_URL` | local DSN on `127.0.0.1` | Database connection. Every API route uses it. Use the production form from `.env.example`. |
| `DOCUMENTS_SOURCE` | `resolved` | Rows the public documents routes serve. `resolved` serves the resolved documents. `registry` serves the registry items only. Until search reads the registry items (D4b), do not set `registry` on a public deploy. |

### Worker (`apps/discovery-ingest`)

| Name | Default | Purpose |
| --- | --- | --- |
| `DISCOVERY_API_URL` | - | API host root, without the `/api/...` suffix. |
| `DISCOVERY_API_KEY` | - | Secret. The machine key for the `X-API-Key` header. |
| `RESOLVE_LLM_MODEL` | empty | Workers AI model for ambiguous packets. Unset or blank means abstain. The model needs a price row in `discovery_ingest/extract/llm/prices.py`. |
| `CLOUDFLARE_ACCOUNT_ID` | - | Account for the Workers AI calls. Needed only when a model is set. |
| `CLOUDFLARE_AI_API_TOKEN` | - | Secret. A token with only the Workers AI permission. Needed only when a model is set. |
| `LLM_REQUEST_TIMEOUT_SECONDS` | 60.0 | Timeout of one model call. Used only when a model is set. |
| `ITEM_DESCRIBE_MODEL` | `@cf/openai/gpt-oss-120b` | Workers AI model of `items describe`, which writes the German description of each registry item. Needs `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN`. |

### GitHub Actions

| Name | Default | Purpose |
| --- | --- | --- |
| `DISCOVERY_RESOLVE_SCHEDULE` | unset | Repository variable. `enabled` turns on the cron schedule. Any other value keeps it off. |

The workflow reads the repository secrets `DISCOVERY_API_URL`,
`DISCOVERY_API_KEY`, `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN`. It
maps each one to the worker variable of the same name. It also reads the
repository variable `RESOLVE_LLM_MODEL` and passes it to the worker.

### Web (`apps/web`)

| Name | Default | Purpose |
| --- | --- | --- |
| `VITE_DOCUMENTS_SOURCE` | `candidates` | Build variable. The values are `candidates` and `resolved`. Unset or empty means `candidates`. An unknown value makes the module that reads it throw when it loads. |

### Not in the table

- The workflow passes `MAX_TASKS`, `MAX_BATCHES`, `TIME_BUDGET_SECONDS` and
  `NEURON_BUDGET` to its shell steps. These are workflow inputs. The worker
  reads them only as command options.
- `BOT_CONTACT_URL` sets the user agent of the probe and browser code. The
  resolve path does not read it.

The tables cover 27 names. Eighteen are API names, seven are worker names, one is
a GitHub Actions variable and one is a web build variable.

## Document detail

`GET /api/v1/documents/{id}` returns `DocumentDetail`. The page reads these
fields:

| Field | Content |
| --- | --- |
| `title`, `description`, `description_source`, `text_locale` | The document's text, the procedure that its description comes from, and the locale both are written in. |
| `categories`, `flags`, `rating`, `confidence`, `mention_count` | The category codes, the four completeness flags and the rating. |
| `ingress`, `egress` | Neighbour cards. Their texts share one language. |
| `members`, `members_truncated` | The member candidates, at most 50 (`MEMBER_CAP`). `members_truncated` is true when more exist. |
| `sources` | The procedures that state the text. Each carries its own `text_locale`. |
| `group`, `aliases` | The group label and the document's own aliases. Each carries its own `text_locale`. |
| `representative_candidate_id`, `screenshots`, `official_url`, `jurisdiction_path` | As on the candidate page. |
| `item` | The item page of a registry document, or `null` for any other document. The lists and their limits are in [Item page](../document-journey/README.md#item-page). The used-for lines past the first 50 come from `GET /api/v1/documents/{id}/used-for`. |

A singleton document's detail equals its candidate's detail on the shared
fields. The description differs only when rung 1 or 2 of the summary ladder
applies (invariant I2, as amended by the document-view package).

The API still returns `requirements`, because the additive rule keeps it. The
page does not read it (document-view decision D-11). The table behind it is not
populated (O-3).

The list card, the detail and the member list decide their response language
through one function. See [locales.md](locales.md#response-language).

## Item descriptions (`items describe`)

From `apps/discovery-ingest`, run:

```bash
python -m discovery_ingest items describe
```

The command reads the due items from `GET /api/v1/discovery/machine/items/descriptions/due`.
It asks the model `ITEM_DESCRIBE_MODEL` for each one and posts the accepted text
to `PUT /api/v1/discovery/machine/items/{id}/description`. It prints the counts
as JSON. A missing Workers AI credential stops the command with status 2, before
the first request. The rules of the description step are in
[the journey README](../document-journey/README.md#description).

The command does not change the public list. Set `DOCUMENTS_SOURCE` to `registry`
on the API to serve the items.

## Related documents

`GET /api/v1/documents/{id}/related` returns `DocumentRelatedResponse`:

- `limit` is from 1 to 50. The default is 6.
- `items` are the siblings of the document in its group, as document cards,
  most similar first. Similarity is the centroid cosine.
- `group_total` counts the live members of the group, the document itself
  included. A document with no group has no items and a `group_total` of 0.
- A tombstone, a document that was merged into another, redirects to its
  survivor. An unknown id answers 404.

The page shows the items in `RelatedDocumentsSection`, built on the shared card
kit.

Groups come from the group pass. It links sibling documents whose centroids
score at or above `RESOLUTION_GROUP_THRESHOLD`. The pass changes no membership
and merges no document. An operator runs it by hand, from `apps/api`:

```bash
python -m scripts.resolve_groups
```

The script reads `DATABASE_URL`, prints counts only, and exits 1 when the
embedding model has no canonical vectors. The document-view run ledger records
no run. The document-resolution ledger says the pass has no scheduled caller
yet (D12, item f). Until a group exists, the related section stays empty
(DV-3).

## Summary ladder

`apps/api/app/features/documents/domain/summary.py` composes the summary of a
document from the first rung that applies (decision D-4):

| Rung | Summary | When it applies |
| --- | --- | --- |
| 0 | The representative's description | It passes the fragment check, and the document has fewer than two distinct sources. |
| 1 | The first usable member excerpt, in role order, trimmed at a sentence end or at a word break | Rung 0 does not apply, and an excerpt is usable. |
| 2 | A German summary that the worker's model writes from the excerpts, checked by a guard | No excerpt is usable. The representative's text stays until synthesis. |

Rules that the code enforces:

- Excerpts that overlap by 0.8 or more in tokens count as one text
  (`apps/api/app/features/documents/domain/summary_overlap.py`).
- The worker synthesises rung 2 only, with the model in `RESOLVE_LLM_MODEL`.
  When the output is unreadable or breaks the guard, the task is posted as
  blocked, and no synthesised text is stored. A failed call posts nothing, and
  its lease runs out.
- A rung 1 summary takes its procedure title in German, because the excerpt is
  German. The card shows no translation for it.
- Summary fragments use their own finite-verb list, in the documents domain
  (`apps/api/app/features/documents/domain/summary_verbs.py`). The title rule
  and the resolution list do not change (D-29).
- Only a rung 2 summary is translated, as a document unit. Rungs 0 and 1 have no
  unit. See [translation-engines.md](translation-engines.md#document-unit).

## Page-level categories and calibration

### Procedure categories

The extraction posts the category codes that each procedure page states to
`POST /api/v1/discovery/machine/candidates/procedure-categories`. The route
needs the machine key. A page that states no codes clears its stored codes,
including list and login pages. A candidate inherits the codes of its
procedures at read time.

The API route must deploy before the ingest worker that posts to it (D-17).

### PVOG crosswalk backfill

The backfill maps each PVOG mention by its stored source path. A leaf matches
only when the path's parent is a source parent of the leaf's categories. The
owner decided on 2026-12-11 to compare the parent by its first three digits
(chapter K2d). The chief accepted that decision. Run the scripts from
`apps/api`:

```bash
python -m scripts.backfill_pvog_category_codes                             # dry run: plans, writes nothing
python -m scripts.backfill_pvog_category_codes --apply                     # writes, with one backup row per changed mention
python -m scripts.backfill_pvog_category_rollback --run-id <run-id>        # dry run
python -m scripts.backfill_pvog_category_rollback --run-id <run-id> --apply  # restores the prior values
```

- The backup table is in schema `pvog_backfill`. Its migration is
  `20261211_pvog_category_backup`.
- A schema downgrade refuses while backup rows exist. Delete the rows by hand
  first. The owner accepted this on 2026-12-11.
- No apply has run in production. P1 runs it (DV-12).

### Calibration

The per-level thresholds for the extraction come from
`apps/discovery-ingest/discovery_ingest/extract/llm/calibration.json` (extractor
`ext-7`).

- The leaf threshold is 0.4, and the top-level threshold is 0.3 (D-28). Each
  is the raw value whose page pass-through is closest to 0.80. A tie goes to
  the higher value (D-24).
- The 0.80 target is unreachable on this census. 94 of 191 judged pages get no
  code. The shortfall is an accepted risk (DV-10).
- The threshold applies during extraction. The API wire carries codes only, not
  per-code confidence (D-26).
- The I5 gate moved precision from 0.64 to 0.63. The owner accepted it (D-25).
  The grounded rate and the tag agreement did not drop.
- The file still reads `census_labels: unverified (O-3)`. The owner approved
  the labels on 2026-12-14 (D-27). The file has not been updated (DV-9).

## Thresholds

`RESOLUTION_ACCEPT` defaults to 0.996189. The `config.py` description says it is
the lowest score whose gold-pair precision is at least 0.97 in
`apps/api/app/features/resolution/data/calibration_v1.json` (D7b). The labels in
that file are unverified (DV-2), and the API does not read the file. The API
uses an identity calibration, which maps each raw score to itself. The
calibration version is `uncalibrated`
(`apps/api/app/features/resolution/router.py`).

`RESOLUTION_FLOOR` (0.50) is a placeholder. The document-resolution ledger
leaves `RESOLUTION_GROUP_THRESHOLD` (0.80) to be calibrated in D13 (D12, item
g). Its run ledger was deleted from the repository on 2026-12-21.

Each band acts as follows:

| Band | Raw score | Action | Model call |
| --- | --- | --- | --- |
| Accept | At or above `RESOLUTION_ACCEPT` (0.996189 by default) | Joins the best document. | No |
| Ambiguous | From `RESOLUTION_FLOOR` (0.50) up to accept | Closed-set check: one of at most five documents, or none. | Only with a model. Without a model, the candidate becomes a singleton. |
| Floor | Below `RESOLUTION_FLOOR` (0.50) | Becomes a singleton document. | No |

A candidate moves to another document only when the new confidence beats the
old one by `RESOLUTION_HYSTERESIS_MARGIN` (0.10).

Each threshold and weight must be from 0 to 1. The API does not start when
`RESOLUTION_FLOOR` is not below `RESOLUTION_ACCEPT`.

These values are constants, not settings. They are in
`apps/api/app/features/resolution/dependencies.py`:

- The neighbor limit is 10.
- The algorithm version is `document-resolution-v1`.
- The calibration version is `uncalibrated`.

The cutover thresholds are not set. D14 sets them from the baseline numbers and
the shadow run in D13. Until D14 passes, the public list stays on `candidates`.

## Rollback

The rollback restores the public list. It does not remove data. This follows
decision D-13.

1. Set `VITE_DOCUMENTS_SOURCE` to `candidates` in the web build variables, or
   unset it.
2. Start a new web build and deploy it. Vite reads the variable at build time,
   so a change alone does nothing.
3. Open `/documents`. The list calls `GET /api/v1/candidates`.

The rollback affects these pages:

| Page | Effect |
| --- | --- |
| `/documents` | Reads candidates again. |
| `/documents/:id` | Sends no request and shows no document data. |
| `/candidates` and `/candidates/:id` | No change. `/candidates` redirects to `/documents`. |

The API does not change. `GET /api/v1/documents` stays available. The rollback
does not delete documents, members or aliases.

To stop new writes, keep `DISCOVERY_RESOLVE_SCHEDULE` off and do not start
`discovery-resolve.yml`.

## Data baseline (2026-12-07)

These values are the baseline from 2026-12-07. They are not current values.
Measure again before you use them for a decision.

| Measure | Baseline value | Source |
| --- | --- | --- |
| Candidates | 4,918, all staged, in one jurisdiction | [baseline_probe.py](../../.plans/document-resolution/probes/baseline_probe.py) writes [baseline-2026-12-07.json](../../.plans/document-resolution/probes/out/baseline-2026-12-07.json) |
| Database size | 264,686,739 bytes | Same file |
| Soft limit | 475,000,000 bytes | Same file |
| Headroom | 210,313,261 bytes (about 210 MB) | Same file |
| Neurons used on 2026-12-07 | 5,952.51 | Same file, budget ledger |
| Default daily neuron cap | Unset (no cap), per D-16 | Former API setting, removed in N2. No cap applies. |
| Live neuron cap | Unset by decision (D-16). The live value was not read, so the cap in force is not verified. Earlier days used more than 9,500 neurons. | Run ledger |
| Recall at 10 on gold pairs | 0.235 against a target of 0.90 | [recall_probe.py](../../.plans/document-resolution/probes/recall_probe.py) writes [recall-2026-12-07.json](../../.plans/document-resolution/probes/out/recall-2026-12-07.json) |
| Recall at 30 on gold pairs | 0.479 | Same file |
| Fragment-like titles | 2,479 of 4,902 German titles (50.6 percent, by a heuristic that no one has checked by hand) | Same file |

## Open items

| ID | Open item | Owner |
| --- | --- | --- |
| O-1 | The 100-pair human check of the gold set is not done. The gold labels are unverified. D14 sign-off depends on it. | Project owner |
| O-2 | Recall at 10 is 0.235 against 0.90, so title-only vectors are needed. Not started. The follow-up adds a small table and Workers AI spend. | Project owner, by decision Q-1 |
| O-3 | `document_requirement` is not populated. The edges lift at read time. The API keeps `requirements`, and the page does not read it (document-view D-11). | Project owner |
| O-4 | No operator pin or split command exists for a bad merge. Deferred. | Project owner |
| O-5 | The cutover thresholds are not set. D14 sets them from the D0 numbers. | D14 |
| O-6 | No release tag. The repository has no tags, so R1 creates none. | Chief of staff |
| D10 | Fused document search, behind `SEARCH_HYBRID_ENABLED`, does not return suggestion documents with no members. The legacy title match did. Decide before the D14 flip. | Project owner |
| D11 | The keyword hint never shows on resolved search, because the API sends no search mode. This is a D14 item. | Not assigned |
| D12b | Group labels stay empty while no model is set. Group tasks do not run through the worker. The closed-set check is not shared with candidate adjudication. | Not assigned |
| Fragments | About half of the production titles look like sentence fragments (50.6 percent, by a heuristic that no one has checked by hand). The owner must decide how fragments show on the list before any shadow run. | Project owner |
| OpenAPI | The OpenAPI snapshot drops the `DocumentListResponse` schema. The additive-only rule (I6) does not hold for this change. The owner must confirm it. | Project owner |
| DV-1 | `apps/web/.env.production` sets `VITE_DOCUMENTS_SOURCE=resolved` (commit `01267c48`, 2026-12-08). The architecture says the public list reads resolved documents since 2026-12-08. This file said `candidates` until now. Confirm the live value before P1. | Project owner |
| DV-2 | `calibration_v1.json` has unverified labels, and the 100-pair human check (O-1) is not done. `RESOLUTION_ACCEPT` takes its default from this file, which the API does not read. | Project owner |
| DV-3 | No run of the group pass is recorded. The related section stays empty until one runs. The group threshold (0.80) is a placeholder until D13. | Project owner |
| DV-4 | D-4 says "two or more distinct sources". The composer counts texts that overlap by 0.8 as one source. The owner has not confirmed which reading applies (S1 review, 2026-12-10). | Project owner |
| DV-5 | Rung 2 feeds synthesis, so the production rung mix must be measured before release (S1e, residual 1). | Chief of staff |
| DV-6 | 90% of the 100 sampled summaries must be faithful before synthesis runs at scale (O-7, P1). | Project owner |
| DV-7 | The closed summary verb list flags some complete sentences as fragments (S1e, residual 2). | Project owner |
| DV-8 | The Workers AI summary call has no retry, backoff or breaker. A mid-call error leaves the task claimed until its lease expires (S2c, DD26). | Chief of staff |
| DV-9 | `calibration.json` in discovery-ingest still reads `census_labels: unverified (O-3)`. The owner approved the labels on 2026-12-14 (D-27). | Chief of staff |
| DV-10 | The 0.80 pass-through target is unreachable: 94 of 191 judged pages get no code. Thresholds 0.4 (leaf) and 0.3 (top) are accepted (D-28). | Accepted risk |
| DV-11 | The gold eval does not score page-level codes, so the page-level effect of K1 is not measured (K1 review, 2026-12-10). | Project owner |
| DV-12 | The PVOG apply has not run, and P1 runs it. The three-digit parent rule (2026-12-11) can be reversed by the owner. The rollback is the backup table and the rollback script. | Project owner |

## Related

- [candidate-view.md](candidate-view.md): the public list and its routes.
- [discovery-layer.md](discovery-layer.md): the discovery machine routes.
- [scheduled-jobs.md](scheduled-jobs.md): drain workflows and schedule variables.
- [deployment-checklist.md](deployment-checklist.md): the API and web deploy order.
