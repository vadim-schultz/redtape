# Document resolution operations runbook

Document resolution groups candidates into documents. The public list then
shows one entry for each document, not one entry for each wording. This
runbook covers the queue, the worker workflow, the settings, the thresholds
and the rollback.

Design: [00-architecture.md](../../.plans/document-resolution/00-architecture.md).
Decisions and open questions:
[gaps-and-decisions.md](../../.plans/document-resolution/gaps-and-decisions.md).
Run history: [run-ledger.md](../../.plans/document-resolution/run-ledger.md).

## Status

Status as of 2026-12-08. Nothing in this suite runs in production yet. The
release chapter, R1, brings it to production.

| Piece | State |
| --- | --- |
| Public list `/documents` | Reads candidates. It reads documents only when `VITE_DOCUMENTS_SOURCE` is `resolved`. The default is `candidates`. |
| Resolution machine routes | In the code. Released with R1. |
| Embedding hook | Queues each stored `de` candidate for resolution. Released with R1. |
| `discovery-resolve.yml` | In the repository. It runs when you start it by hand. The schedule is off. |
| `RESOLVE_LLM_MODEL` | Not set. Every ambiguous packet gets an abstain verdict. |
| Calibration file | Not written. The thresholds are placeholders until D7 writes it. |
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
| `POST /api/v1/discovery/machine/resolution/claim` | Leases up to `limit` candidates, from 1 to 50. Ambiguous candidates return as packets. The rest settle at once. | Machine key, and database headroom. Answers 507 above `DB_SOFT_LIMIT_BYTES`. |
| `POST /api/v1/discovery/machine/resolution/complete` | Posts verdicts. Each item answers `applied` or `rejected`, with a reason. | Machine key, and database headroom. |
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
| `neuron_budget` | 1000 | Workers AI neurons that the run may spend |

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

1. Check the neuron budget. The job skips the drain when fewer than 100 neurons
   remain today.
2. Wait until the API answers its health check.
3. Run `summary --require-pending`. The job skips the drain when no packet is
   ready.
4. Run `drain` and save its JSON report.
5. Write the report to the job summary.
6. Fail the job when the report says `succeeded` is false. Only an
   infrastructure error sets it to false.
7. Record the Actions minutes in the budget ledger.

Steps 1 and 3 skip the drain on exit code 3. Any other failure fails the job.

### Models and abstain

- With `RESOLVE_LLM_MODEL` unset or blank, every packet gets an abstain
  verdict. The worker calls no model and spends no neurons. The API then makes
  each abstained candidate its own singleton document.
- A run with no model still writes one `document` row for each ambiguous
  candidate that it settles.
- With a model set, `drain` checks the model before it claims any packet. It
  stops when the model has no price row, when a Cloudflare variable is missing,
  or when the neuron ledger cannot be read.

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

The API reads its settings from the environment or from `apps/api/.env`. The
worker reads its settings from the environment or from a `.env` file in its
working directory.

### API (`apps/api`)

| Name | Default | Purpose |
| --- | --- | --- |
| `RESOLUTION_ACCEPT` | 0.80 | Raw score at or above which a candidate joins its best document. |
| `RESOLUTION_FLOOR` | 0.50 | Raw score below which a candidate becomes a singleton. Must be below accept. |
| `RESOLUTION_HYSTERESIS_MARGIN` | 0.10 | Confidence gain that a new document needs before a member moves. |
| `RESOLUTION_WEIGHT_TITLE` | 0.30 | Weight of the title cosine in the pair score. |
| `RESOLUTION_WEIGHT_MEMBER` | 0.25 | Weight of the best-member cosine. |
| `RESOLUTION_WEIGHT_CATEGORY` | 0.15 | Weight of the category agreement. |
| `RESOLUTION_WEIGHT_EDGE` | 0.15 | Weight of the edge-neighborhood Jaccard. |
| `RESOLUTION_WEIGHT_JURISDICTION` | 0.05 | Weight of the jurisdiction overlap. |
| `RESOLUTION_WEIGHT_URL` | 0.10 | Weight of the URL overlap. |
| `EMBEDDING_MODEL` | `@cf/qwen/qwen3-embedding-0.6b` | Model of the vectors that resolution retrieval reads. It must match the stored vectors. |
| `SEARCH_HYBRID_ENABLED` | false | Serves hybrid search in the document and candidate lists. Off keeps keyword search. |
| `DB_SOFT_LIMIT_BYTES` | 475000000 | Database size above which the claim and complete routes answer 507. |
| `BUDGET_NEURONS_DAILY` | 9500 | Daily neuron cap in the budget ledger that the worker reads. |
| `DISCOVERY_ADMIN_EMAILS` | empty | Comma-separated admin emails. A value turns discovery on. |
| `DISCOVERY_MACHINE_OPT_IN` | false | Turns discovery on for machine routes when no admin email is set. For development. |
| `DATABASE_URL` | local DSN on `127.0.0.1` | Database connection. Every API route uses it. Use the production form from `.env.example`. |

### Worker (`apps/discovery-ingest`)

| Name | Default | Purpose |
| --- | --- | --- |
| `DISCOVERY_API_URL` | - | API host root, without the `/api/...` suffix. |
| `DISCOVERY_API_KEY` | - | Secret. The machine key for the `X-API-Key` header. |
| `RESOLVE_LLM_MODEL` | empty | Workers AI model for ambiguous packets. Unset or blank means abstain. The model needs a price row in `discovery_ingest/extract/llm/prices.py`. |
| `CLOUDFLARE_ACCOUNT_ID` | - | Account for the Workers AI calls. Needed only when a model is set. |
| `CLOUDFLARE_AI_API_TOKEN` | - | Secret. A token with only the Workers AI permission. Needed only when a model is set. |
| `LLM_REQUEST_TIMEOUT_SECONDS` | 60.0 | Timeout of one model call. Used only when a model is set. |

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

The tables cover 24 names. Sixteen are API names, six are worker names, one is
a GitHub Actions variable and one is a web build variable.

## Thresholds

The thresholds are placeholders. D7 sets them from the gold set. D7 writes the
calibration file `apps/api/app/features/resolution/data/calibration_v1.json`.
That file does not exist yet, because D7 has not run.

Until D7 writes the file, the API uses an identity calibration. The
calibration maps each raw score to itself. The calibration version is
`uncalibrated`.

Each band acts as follows:

| Band | Raw score | Action | Model call |
| --- | --- | --- | --- |
| Accept | At or above `RESOLUTION_ACCEPT` (0.80) | Joins the best document. | No |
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
| Default daily neuron cap | 9,500 | `BUDGET_NEURONS_DAILY` default |
| Live neuron cap | Not read. The probe could not read it. Earlier days used more than 9,500 neurons, so the cap in force is not confirmed. | Run ledger |
| Recall at 10 on gold pairs | 0.235 against a target of 0.90 | [recall_probe.py](../../.plans/document-resolution/probes/recall_probe.py) writes [recall-2026-12-07.json](../../.plans/document-resolution/probes/out/recall-2026-12-07.json) |
| Recall at 30 on gold pairs | 0.479 | Same file |
| Fragment-like titles | 2,479 of 4,902 German titles (50.6 percent, by a heuristic that no one has checked by hand) | Same file |

## Open items

| ID | Open item | Owner |
| --- | --- | --- |
| O-1 | The 100-pair human check of the gold set is not done. The gold labels are unverified. D14 sign-off depends on it. | Project owner |
| O-2 | Recall at 10 is 0.235 against 0.90, so title-only vectors are needed. Not started. The follow-up adds a small table and Workers AI spend. | Project owner, by decision Q-1 |
| O-3 | `document_requirement` is not populated. The edges lift at read time. | Project owner |
| O-4 | No operator pin or split command exists for a bad merge. Deferred. | Project owner |
| O-5 | The cutover thresholds are not set. D14 sets them from the D0 numbers. | D14 |
| O-6 | No release tag. The repository has no tags, so R1 creates none. | Chief of staff |
| D10 | Fused document search, behind `SEARCH_HYBRID_ENABLED`, does not return suggestion documents with no members. The legacy title match did. Decide before the D14 flip. | Project owner |
| D11b | The detail page shows no group or aliases. The API does not serve them yet. The locale keys and the alias shape are not agreed. | Not assigned |
| D11 | Translation for resolved cards needs an API field. The translation popover stays hidden on resolved cards. This is a D14 item. | Not assigned |
| D11 | The keyword hint never shows on resolved search, because the API sends no search mode. This is a D14 item. | Not assigned |
| D12b | Group labels stay empty while no model is set. Group tasks do not run through the worker. The closed-set check is not shared with candidate adjudication. | Not assigned |
| Fragments | About half of the production titles look like sentence fragments (50.6 percent, by a heuristic that no one has checked by hand). The owner must decide how fragments show on the list before any shadow run. | Project owner |
| OpenAPI | The OpenAPI snapshot drops the `DocumentListResponse` schema. The additive-only rule (I6) does not hold for this change. The owner must confirm it. | Project owner |

## Related

- [candidate-view.md](candidate-view.md): the public list and its routes.
- [discovery-layer.md](discovery-layer.md): the discovery machine routes.
- [scheduled-jobs.md](scheduled-jobs.md): drain workflows and schedule variables.
- [deployment-checklist.md](deployment-checklist.md): the API and web deploy order.
