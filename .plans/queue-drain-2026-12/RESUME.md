# Queue drain to full coverage: resume notes

Written 2026-12-03 at about 15:20 UTC. Read this file first, then [run-ledger.md](run-ledger.md) for every run, and then [plan.md](plan.md) for the rules.

## Where the work is

- Repository branch to resume from: `docs/queue-drain-2026-12-resume` (this file is on it). `main` already includes the code and workflow changes listed below.
- Code merged to `main` today:
  - PR 466, commit `303f0ad3`: the card stage of the daily pipeline uses the `llm` engine. The embedding stage asks for 20 texts, not 50.
  - PR 467, commit `e187f269`: the daily pipeline sets `TRANSLATION_MODEL` from `TRANSLATION_LLM_MODEL`. Card and page translation use Mistral Small 3.1.
  - PR 468, commit `298e4520`: a temporary one-shot enqueue. Its workflow and script are still on `main` (see Clean-up).
- Earlier chapters: C1 (merge 050a2706), C2 (merge 65bbea52) and R1 (PR 465, commit `0bc3828a`) are integrated.

## Done

| Step | Result | Run or reference |
| --- | --- | --- |
| C3 gate | en 0.90, ru 0.98, pl 0.96, ro 1.00 pass. tr 0.88 and uk 0.86 fail. The user keeps all six locales in the tail (D3). | Ledger, C3 gate results |
| Priority | `TRANSLATION_TAIL_PRIORITY_MIN` is 0 on Render. The plan aligned to 0 (D3, amended). | gaps-and-decisions.md, plan.md, C3, C5 |
| C4 step 6, the 153-row enqueue | 153 queued, 0 failed, key `llm:9b658cbd` | Run 47088469135 |
| C5 confirmation run | Passed. Cards claimed 50, snapshots 30. The tail routes. | Run 47063157833 |
| C5 full loop 1 | Cards 200 claimed. Snapshots 180 claimed, 2 failed. | Run 47065441337 |
| C5 full loop 2 | Cards 180 claimed. Snapshots 190 claimed, 3 failed. | Run 47081764761 |
| C5 full loop 3 | Cards 190 claimed, 7 failed. Snapshots 115 claimed, 13 failed. Stopped. | Run 47099852927 |
| C4 drain 1 | 153 claimed, 151 completed, 2 failed. Queue empty. | Run 47098717071 |
| C4 drain 2 | 2 claimed, 1 completed, 1 failed. Queue empty. | Run 47128108033 |

## Current state (15:20 UTC, 2026-12-03)

| Queue | Pending | Notes |
| --- | --- | --- |
| Cards | 3,753 | en 904, tr 68, ru 907, uk 68, pl 903, ro 903 |
| Snapshots | 1,443 | en 240, tr 239, ru 241, uk 241, pl 241, ro 241 |
| `llm_extract` | 1 ready, 0 claimed, 0 delayed | Not yet dispatched |

- Neurons used today: 103,618 of 300,000 in the production cap. The free allowance is 10,000 a day, so about 93,600 neurons are above it. At list price that is about $1.03 (Workers AI, $0.011 per 1,000 neurons).
- Browser Run seconds used today: 0.
- Spend as reported by the user: 0 today. The user watches Cloudflare alerts at 10, 20 and 30 USD. The user asked not to be asked about spend again today.
- No Actions run is in progress.

## Decision needed before the translation loop continues

Full loop 3's snapshot job breaks two stop rules: its failure share is 11.3% (13 of 115), and its valid share is 87.4% (90 of 103). The job report does not name a locale. The cumulative failed counts changed by at most one per locale between the two probes.

Options:

1. Keep looping and accept the failures.
2. Stop and investigate first. Read the per-locale failures on the admin page for the run, or run the snapshot status probe on each locale.
3. Remove a locale from `TRANSLATION_TAIL_LOCALES` on Render. Only the user can change that variable.

## Next steps, in order

1. Get the user's decision on the translation loop (above).
2. C4: one task is ready. Dispatch drain 3 with the same inputs as drains 1 and 2. Wait for it, record it, and read the open count. Stop if the rules say so.
3. C5: if the user chooses to continue, dispatch full loop 4 with the same inputs. Repeat until cards and snapshots both show 0 pending and 0 claimed for all six locales (plan C5 step 2.8).
4. C6 (screenshot drain) and C7 (embedding drain) start only after C5 is done. Read their chapter files first. Each chapter states its own gate.
5. C8 coverage verification, then the final ledger.

## Commands

Set the environment for a status read inside one command only. Never print the values.

```bash
(set -a; . ~/.config/redtape/probe.env; set +a; curl -sS -m 30 -H "X-API-Key: $DISCOVERY_API_KEY" "$DISCOVERY_API_URL/api/v1/discovery/machine/translations/summary")
```

Dispatch a translation loop run. Use the chapter's inputs exactly:

```bash
gh workflow run discovery-translate.yml --repo vadim-schultz/redtape --ref main -f max_tasks=10 -f max_batches=200 -f time_budget_seconds=720 -f neuron_budget=20000
```

Dispatch a categorisation run. Always pass the model explicitly. The workflow default is a different model:

```bash
gh workflow run discovery-llm.yml --repo vadim-schultz/redtape --ref main -f llm_model='@cf/meta/llama-3.3-70b-instruct-fp8-fast' -f kinds=llm_extract -f max_tasks=5 -f max_batches=120 -f time_budget_seconds=720 -f neuron_budget=120000 -f concurrency=8
```

Wait for a run. `gh run watch --exit-status` returned before the job ended, so poll the status instead:

```bash
while [ "$(gh run view RUN_ID --repo vadim-schultz/redtape --json status --jq .status)" != "completed" ]; do sleep 60; done
```

Each job prints a JSON drain report. Read `stop_reason`, `claimed`, `completed`, `failed`, `remaining` and `neurons_used` from the job log. `gh api repos/vadim-schultz/redtape/actions/jobs/JOB_ID/logs` returns the log text.

## Stop rules (from C4 and C5)

- Translation, after each run: the conclusion is not success; the valid share (completed over completed plus failed) is below 0.90; a locale's failure share is above 10%; or claims are 0 while cards are still pending.
- Categorisation, after each run: the conclusion is failure or cancelled; the stop reason is `error`; a failure note says the model is deprecated; the stop reason is `llm_quota` or `llm_budget`; or ready and claimed are 0 while delayed is above 0. The delayed rule means: wait, and do not dispatch.
- Any run: cumulative spend above $30. The user reports spend, and the alerts cover the rest.
- Run ends on `time_budget`, `batch_limit`, `llm_budget` or `queue_empty` are normal. Record them and continue.

## Known issues and clean-up

- **One-shot enqueue files are on `main`.** `.github/workflows/oneshot-enqueue-153.yml` and `.github/oneshot/enqueue_153.py` came from PR 468. The workflow is dispatch-only and uses the `DATABASE_URL` secret. They are not needed again. A removal PR is not open. Merge needs the user's approval.
- **Failure notes are not on the machine API.** The categorisation failure reasons, and the translation failure reasons, appear only on the admin page (`/admin/discovery/flow`). The machine key cannot read them.
- **Merges can be denied.** The auto-mode permission check denied one merge of PR 467 and one of PR 468. Both were then approved by the user and merged. A new session may hit the same check. Ask the user before merging.
- **Plan rule P2.** The plan says the chief of staff dispatches and waits in the session, with no background loop. Background waits were used inside the session. Keep runs visible in the ledger.
- **Session scratch files are not durable.** The drain driver and the journals lived in the session scratchpad. They are not in the repository. The ledger holds every run that matters.
- **Local workers are dropped.** `.plans/local-queue-drain/` (C0 to C10) was not executed. Its run ledger records the decision. This folder is superseded by `queue-drain-2026-12`.

## Credentials and machine setup

- The probe credentials are in `~/.config/redtape/probe.env` on the original machine. The file is not in git. Copy it to a new machine by a secure route, and never commit it. The file holds a machine API key and Cloudflare tokens. The probe token cannot read billing (HTTP 403).
- The Actions secrets are in the repository. `DATABASE_URL` is available only to Actions runs.
- The drains need no local Python environment. Dispatch and status reads need `gh` (authenticated), `curl`, and `python3`.
- Each `apps/discovery-ingest/.venv` is machine-specific. It is not needed for these drains.
