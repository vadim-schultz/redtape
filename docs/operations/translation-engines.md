# Translation engines: Workers AI, usage and engine choice

This runbook covers the translation pipeline on `llm`, the default engine: Cloudflare Workers AI. Three things use it directly: the
card drain (`translate drain`, title and description of each candidate), the snapshot drain (`translate drain --unit
snapshot`, the text of each procedure page) and the interface strings (`i18n translate-ui`). The document unit and the
evidence text share the queue of the card drain, so the same engine setting applies to them. See
[Inline text and the document unit](#inline-text-and-the-document-unit). The figures below are for the default
configuration.

Provider quotas and billing alerts are the only spend stop. No drain holds a neuron or token budget; each one reports what it used.

Related: [scheduled-jobs.md](scheduled-jobs.md) (the workflows and their schedules), [gha-budget.md](gha-budget.md)
(spend and Actions minutes), [deployment-checklist.md](deployment-checklist.md) (the cap table), [locales.md](locales.md)
(enabling interface locales), [discovery-translate.yml](../../.github/workflows/discovery-translate.yml).

## Engines

`TRANSLATION_ENGINE` selects the engine for the card drain, the snapshot drain and `translate-ui`. Unset means `llm`:
`TRANSLATION_ENGINE=llm` is the default. The name must be a registered engine. An unknown name fails at load: the CLI
exits 2 and lists the registered names.

| `TRANSLATION_ENGINE` | Provider | Usage unit | Use |
| --- | --- | --- | --- |
| `llm` (default) | Cloudflare Workers AI. The model is `TRANSLATION_LLM_MODEL` in the workflow. Production: `@cf/mistralai/mistral-small-3.1-24b-instruct` (owner-confirmed 2026-12-14). Without an explicit `LLM_MODEL`, the code uses the same model | neurons | Cards, pages and interface strings |
| `claude-code` | The Claude Code CLI and its login on the machine that runs the drain. The model is `CLAUDE_TRANSLATE_MODEL` | subscription tokens | Set by hand only. The default workflow does not set it |

The snapshot drain takes the engine `TRANSLATION_ENGINE` names, as the card drain does (chapter C8). The engine caps the
calls in flight: `llm` runs one at a time, `claude-code` runs up to four (`--concurrency`).

## Secrets and variables

Secrets are GitHub Actions secrets. The translate jobs run in the `discovery-translate` environment and read them there.
Never commit a value. No step prints a value.

| Secret | Used by | Notes |
| --- | --- | --- |
| `DISCOVERY_API_URL` | every translate job | API host root, without a path |
| `DISCOVERY_API_KEY` | every translate job | The machine key |
| `CLOUDFLARE_ACCOUNT_ID` | `llm` only | |
| `CLOUDFLARE_AI_API_TOKEN` | `llm` only | A token with only the Workers AI permission |

GitHub variables (Settings, Secrets and variables, Actions, Variables):

| Variable | Default | Purpose |
| --- | --- | --- |
| `TRANSLATION_ENGINE` | `llm` | The card drain, snapshot drain and `translate-ui` engine. Set `claude-code` to run it by hand |
| `TRANSLATION_GLOSSARY_MODE` | `strict` | `strict` or `advisory`. Set it from the probe's `recommended_glossary_mode` (see Probe) |
| `DISCOVERY_LLM_MODEL` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | The Workers AI model of the `llm` engine, for cards and pages (the workflow's `LLM_MODEL`). It must be a live model id: the Qwen 30B model is deprecated. The workflow also fixes `LLM_REQUEST_TIMEOUT_SECONDS` to `240`, because a page answer takes about 60 s. It is also the fallback for `TRANSLATION_LLM_MODEL` |
| `TRANSLATION_LLM_MODEL` | Unset: `DISCOVERY_LLM_MODEL`, then a hard-coded llama default | The Workers AI model of the `llm` engine for the translate workflow only (its `LLM_MODEL` in both jobs). Categorisation does not read it. Production value: `@cf/mistralai/mistral-small-3.1-24b-instruct`. The owner confirmed it on 2026-12-14, and it is served on the account. The chief ran no probe (D-18, D-22) |
| `DISCOVERY_TRANSLATE_SCHEDULE` | unset | `enabled` turns on the daily card drain. Manual dispatch works either way |
| `SNAPSHOT_TRANSLATE_SCHEDULE` | unset | `enabled` turns on the snapshot job. Set it after the first inspected drain (see Snapshot schedule) |

API variables on Render (`redtape-api`, set in the dashboard, never in `render.yaml`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `TRANSLATION_TARGET_LOCALES` | `en tr ru uk pl ro` | The target locales of cards and snapshots: the embedding set minus `de`. A test holds it equal to the worker default. Empty switches translation off |
| `TRANSLATION_UNIT_RECIPE_VERSION` | `v1` | Bump it only when the card unit is built differently: every card translation then turns stale |

The worker reads the same names from a local `.env` file in `apps/discovery-ingest`, copied from `apps/discovery-ingest/.env.example`. `TRANSLATION_MODEL` overrides the model of `llm` only.
`CLAUDE_TRANSLATE_MODEL` is read only by the `claude-code` engine, .

## Usage and provider limits

- Each target locale is translated separately, so the neurons of a card or a page grow with the number of target
  locales. The drain reports the neurons its calls used in `neurons_used`.
- The Workers AI daily allocation is the provider's limit. When it is used up, the drain stops `llm_quota` and releases
  its open tasks without consuming an attempt. A later run claims them again.
- `claude-code` reports the tokens its calls used in `tokens_used`. Its limit is the subscription of the machine that runs
  the drain.

Size figures, to estimate the backlog. The rows assume five target locales:

| Quantity | Value | Basis |
| --- | --- | --- |
| Median cleaned page | about 4,300 characters | gold fixtures README, 20 pages |
| One page in 5 target locales | about 21,500 characters | median × 5 |
| Worst-case page at the 30,000 cleaner limit | 150,000 characters across 5 locales | 30,000 × 5 |
| One candidate card in 5 locales | about 2,000 characters | title plus description (cut at 300) × 5 |

The target list has six locales, `en` included. For six locales, a median page is about 25,800 characters and a card about
2,400 characters.

## Inline text and the document unit

### Card text in columns

The API serves a card's translated title and description from the `title` and `description` columns of
`candidate_translation`. The row keeps its `storage_key` for the stored unit object.

- A row with empty columns serves German for both fields.
- `python -m scripts.backfill_candidate_translation_text`, run from `apps/api`, copies the stored text into the
  empty columns. A rerun writes only empty rows. A row whose object is missing or invalid keeps no text and counts
  as skipped. Review the skipped count at P1.
- The card description keeps its cut at 300 characters (decision D-5 of the document-view package). A change
  would make about 20,000 stored translations stale.

### Document unit

Only a summary that the synthesis wrote, rung 2 of the summary ladder, is translated as a document unit. Rung 0 and
rung 1 summaries have no unit. The unit is the German summary text. See
[document-resolution.md](document-resolution.md#summary-ladder).

- The API queues one open task per target locale that lacks a current one
  (`apps/api/app/features/translation/services/document_enqueue.py`). The target locales are
  `TRANSLATION_TARGET_LOCALES`.
- A completed task writes its text to `description_i18n[<locale>]` on the document, and one index row to
  `document_translation`, with the source hash, the source, the engine and the model. The other locales stay as they
  are. This unit writes the description only.

### Evidence text

Evidence text, the source excerpts and the edge conditions, is a third subject kind in the same queue. It is keyed by
the German text's SHA-256 (L4b). The ledger records no evidence drain yet. P1 runs it.

### Deploy order and migration risks for R1

- The release order is the API first, with the route and the nullable schema, then discovery-ingest, then the enqueue
  of document units (D-17, owner-confirmed 2026-12-14). D-13 of the document-view package names discovery-ingest first
  for the same change. The two statements conflict. The chief reconciles them before R1.
- An API build that serves evidence tasks before its worker build stalls the drain, because the old worker refuses a
  claim with no candidate or document. No data is lost. The enqueue of evidence runs last, after the worker deploy.
  Confirm this at R1 (L4b finding F1).
- The migration drops and re-adds the subject check constraint under an exclusive lock. It also builds
  `uq_translation_task_open_evidence` without `CONCURRENTLY`. Measure the `translation_task` row count before R1. If
  the lock window is too long, use `NOT VALID` and `VALIDATE`, and build the index concurrently (L4b finding F6).

## Probe (operator, manual, never in CI)

The probe is the live check of the engine on reviewed text. Until its report is recorded in the run ledger,
`TRANSLATION_GLOSSARY_MODE` stays at `strict`.

1. Record the data-processing decision (see Data processing) in the run ledger first.
2. Export `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN` in the shell only. Do not put them in a file that Git can see.
3. From `apps/discovery-ingest`, with `DISCOVERY_API_URL` exported, run the probe for one locale:

   ```bash
   .venv/bin/python -m discovery_ingest translate probe --engine llm --locale tr --sample 50
   ```

   The probe reads the public candidate list, translates a fixed sample through the production adapter and writes the
   sheet to `translation-probe/<engine>-<locale>.csv`. It stores nothing. The sample size sets the spend.
4. Read the report. For each locale it gives the share of valid units, glossary findings, placeholder and token survival,
   and the usage the engine reported. It also says whether the probe stopped early, and `recommended_glossary_mode`,
   which is `strict` only when the locale reaches 90% valid units.
5. Record the report and the glossary mode in the run ledger. Then set `TRANSLATION_GLOSSARY_MODE` to match.

`TRANSLATION_GLOSSARY_MODE` decides whether a glossary miss on a card fails the card (`strict`) or is logged while the card
is posted (`advisory`). Interface strings stay strict. Documents follow the cards' setting for now.

## Backfill order: cards, then snapshots

Run the card backfill first, then the snapshot backfill. Each queues only the tasks that are missing or stale, so a
re-run changes nothing. Both stop cleanly at the database soft limit and print where to resume.

```bash
cd apps/api
.venv/bin/python -m scripts.backfill_snapshot_translations --dry-run   # counts pages, writes nothing
.venv/bin/python -m scripts.backfill_translations                      # cards: queues missing or stale tasks
.venv/bin/python -m scripts.backfill_snapshot_translations             # pages: queues missing or stale tasks
```

- `backfill_snapshot_translations.py` has `--dry-run`. `backfill_translations.py` has no dry-run flag. To see what it
  queues, read `python -m discovery_ingest translate summary` (from `apps/discovery-ingest`) before and after the run.
- Both accept `--locale` to cover one target locale, `--batch-size` and `--after <id>` to resume after the id a previous run
  printed.
- Record the counts of each run in the run ledger.

## Snapshot schedule

The `snapshot-drain` job of `discovery-translate.yml` runs after the card drain, in the same `discovery-pipeline` group. It
claims at most five pages a claim, 1,000 claims, within 18,000 seconds. It skips without failing when no page is ready.

- The job runs only when `SNAPSHOT_TRANSLATE_SCHEDULE` is `enabled`, including on manual dispatch.
- Before enabling it, run one drain by hand from a laptop, with `DISCOVERY_API_URL`, `DISCOVERY_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`
  and `CLOUDFLARE_AI_API_TOKEN` exported in the shell. Inspect the result on the coverage page, then set the variable:

  ```bash
  cd apps/discovery-ingest
  .venv/bin/python -m discovery_ingest translate drain --unit snapshot --max-tasks 5 --max-batches 1
  ```

- A page is skipped, not translated, when its cleaned text is under 200 characters (an empty shell) or when its language is
  not German. A page longer than 30,000 characters of cleaned text is cut and stored with `truncated` set.
- The stored translation is a list of typed text blocks: headings, paragraphs, list items, table rows and definition terms.
  The web app renders those blocks and never renders markup from the source.

## Rollback

The default engine is `llm`. To run a drain on another registered engine, set `TRANSLATION_ENGINE` to its name. Setting
the variable back to `llm`, or deleting it, returns to Workers AI.

1. Set the repository variable `TRANSLATION_ENGINE`. The card drain and `translate-ui` use that engine. The snapshot job
   follows it too.
2. To stop snapshot translation altogether, set `SNAPSHOT_TRANSLATE_SCHEDULE` to any value other than `enabled`, or delete it.
3. When the Workers AI daily allocation is used up, the drain stops `llm_quota` and releases its tasks without consuming an
   attempt. A later run claims them again.

## Data processing

The text sent to the engine is public procedure page text, and the candidate card titles and descriptions derived from it.
Before the probe, the operator records the data-processing terms under which the text is sent, and the date of the
decision, in the run ledger.

## First production steps (operator)

1. Confirm that the data-processing decision (see Data processing) is recorded in the run ledger.
2. On Render, set `TRANSLATION_TARGET_LOCALES` to `en tr ru uk pl ro` if it differs.
3. Confirm the Workers AI secrets are set in the `discovery-translate` environment.
4. For each of `tr ru uk pl ro`, accept the strings by name and date in the manifest and run `enable_locale.py`. The script
   needs migration `20261112_locale_machine_flag` applied to the target database. See [locales.md](locales.md).
5. Run `backfill_translations.py` for cards, then `backfill_snapshot_translations.py`, as described in Backfill order.
6. Set `SNAPSHOT_TRANSLATE_SCHEDULE=enabled` after one inspected manual snapshot drain (see Snapshot schedule).
7. Check the flow page (`/admin/discovery/flow`, its Translation coverage section and the per-locale figures of its `translation` field) and the
   usage of the Workers AI account for two runs, and record them in the run ledger.

