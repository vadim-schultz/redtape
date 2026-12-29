---
name: Chapter L3 - Link and publish
overview: "Name the items, link every required entry in production, and switch the public site to the registry pages."
id: L3
depends_on: [L2]
touches: []
execution: chief-of-staff
isProject: false
---

# L3 - Link and publish

**Depends on:** L2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Production holds named, linked, described and translated items. The public site serves registry pages
(`DOCUMENTS_SOURCE=registry`), the item schedule runs, and the run ledger holds coverage, counts and spend.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I1 to I4, Data model and Cutover. If this chapter and the
  architecture disagree, the architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-9, N-10, N-17, O-1, O-3, O-5, O-9 and O-11.
- [D2](D2-linking-worker.md): the key file, the gate and the commands. [D3a](D3a-page-api.md): descriptions and the
  page. [D4b](D4b-item-search.md): the item workflow. [L1](L1-providers-baseline.md): Command helpers.

## Coordination scope

**Add:**

- None in the repository. The key, the gate report and the TSV go to `~/redtape-probes/regional-coverage/linking/`
  (N-17). Other run files go to `~/redtape-probes/regional-coverage/L3/`.

**Edit:**

- None. The chief of staff records the result in the run ledger.

**Do not edit:**

- Code, workflows, chapter files and `~/.config/redtape/probe.env`.

## Work items

The chief of staff runs every step from the repository root, on a clean checkout of `main` that holds the R2 merge.
The public site shows no registry item before step 11.

Write `~/redtape-probes/regional-coverage/L3/env.sh` and source it in each command block. Copy `pick` and `ro_sql`
from L1 into it, and add:

```bash
RUN="$HOME/redtape-probes/regional-coverage/L3"
LINK="$HOME/redtape-probes/regional-coverage/linking"
ingest() (  # Only these four values leave the probe file. The command runs in apps/discovery-ingest.
  export DISCOVERY_API_URL="$(pick DISCOVERY_API_URL)" DISCOVERY_API_KEY="$(pick DISCOVERY_API_KEY)"
  export CLOUDFLARE_ACCOUNT_ID="$(pick CLOUDFLARE_ACCOUNT_ID)" CLOUDFLARE_AI_API_TOKEN="$(pick CLOUDFLARE_AI_API_TOKEN)"
  cd apps/discovery-ingest && .venv/bin/python -m discovery_ingest "$@"
)
```

Do not use `set -x`. Save the output of each `ingest` command in `$RUN`, and keep its exit code (`set -o pipefail`).

### 1. Preconditions

The L2 row shows `done`. No discovery run is queued or in progress. Create the environments of `apps/api` and
`apps/discovery-ingest` as `CLAUDE.md` states. Run `ingest items --help` and `--help` for each command.

**Expected:** `name`, `sample-key`, `eval`, `link`, `propose-private`, `apply-private`, `describe`, `refresh` and
`embed` exist with the flags below. **Stop** on a difference. **Recovery:** correct this chapter and show the user the change.

### 2. Count, estimate and ask

```bash
ro_sql "SELECT count(*), count(DISTINCT text_sha256), sum(length(text)) FROM service_requirement"
ro_sql "SELECT count(*) FROM catalogue_service WHERE steckbrief_key IS NOT NULL"
ro_sql "SELECT count(*) FROM translation_task WHERE candidate_id IS NOT NULL AND status IN ('pending', 'claimed')"
```

Report the real count of entries and of distinct entry texts first. The linker decides each text once. Then give the
expected spend:

- Linking: USD 11 for each 10,000 texts (probe of 120 entries, wide margin). The second list decides part of them
  again.
- Gate: about USD 0.50 for each run.
- Names, descriptions and embeddings: not measured.
- Translation: entry characters times 6 locales, plus names and descriptions (step 10). The old cap of 1,900,000
  characters each month in `render.yaml` sat under the Azure free allowance.
- Duration: about 1.5 hours for each 10,000 texts at `LINK_CONCURRENCY` 8 (probe latency). Request pacing can add to
  it.

Report the open old candidate translation tasks (the last count). The drain claims them, and pays for them, before
item tasks. Ask whether that is accepted (O-11). Without a yes, stop before step 10.

Ask for a go-ahead (O-5): production writes, the variable and the workflow run of step 10, the spend, the weekly catalogue workflow off until step 12, and the
public cutover (O-1: PVOG terms are not verified). Tell the owner that step 5 needs their check of at least 100 key
rows (O-3).

**Expected:** a clear yes, recorded with the counts and the estimate. **Stop** without it. **Recovery:** none.

Then run `gh workflow disable discovery-catalogue.yml`, because a crawl replaces entries.

### 3. Name the items

```bash
ingest items name
ro_sql "SELECT item_kind, count(*) FROM document WHERE origin = 'registry' GROUP BY 1"
```

**Expected:** exit 0, and counts for `document` and `task`. **Stop** on an error or no rows. **Recovery:** run it
again. It reads only keys without an item.

### 4. Check 100 names

```bash
ro_sql "SELECT concat_ws(' | ', d.item_kind, d.title_i18n->>'de', min(s.title_i18n->>'de'))
  FROM document d JOIN document_service_key k ON k.document_id = d.id
  JOIN catalogue_service s ON s.steckbrief_key = k.leika_key
  WHERE d.origin = 'registry' GROUP BY d.id ORDER BY md5(d.id::text) LIMIT 100" > "$RUN/name-sample.txt"
```

A name is correct when it names a paper to receive or a task to do, fits the service title, and is clear without it.
A general word of I2 is wrong. Give a reason for each wrong name.

**Expected:** at least 90 correct. **Stop** below 90. **Recovery:** report the wrong names. `items name` does not
rename, and no route deletes an item. After the fix, and with a second go-ahead, delete all rows of
`document_service_key` and the `document` rows with `origin = 'registry'`. Their links go with them. Then repeat
step 3.

### 5. Make the key and run the gate

```bash
ingest items sample-key --out "$LINK/key.jsonl"
ro_sql "SELECT title_i18n->>'de' FROM document WHERE origin = 'registry' AND item_kind = 'document' ORDER BY 1" \
  > "$LINK/registry-names.txt"
```

1. Label all 400 rows: set `required` and `acceptable` to registry names, by the match rule of the finder prompt. Use
   the whole name list, not only `offered`. Do not use output of the finder or the confirmer.
2. The owner checks at least 100 rows: all rows with a link first, then random others. Set `checked_by_owner` to
   `true` on those rows only.
3. Run the gate:

```bash
ingest items eval --key "$LINK/key.jsonl"
```

**Expected:** exit 0, at most 3 percent wrong links, at least 80 percent found links. It prints the linker version
and writes `$LINK/gate-report.json`. Record the figures. **Stop** without the owner check (O-3), or on exit 1 or 2.
**Recovery:** exit 2 means unlabelled rows or unknown names; correct the key. On a failed gate, report `mistakes`. Do
not change the key to pass. After a change to the pipeline, draw a new key with another `--seed`.

4. After a pass, give the owner the linker version. The owner sets `APPROVED_LINKER_VERSION` to it for `redtape-api`
   on Render and waits for the deploy (I4). Without it, step 6 links nothing.

### 6. Link all entries

`link` reads the approved version from the API and stops on another one. Start no second run.

```bash
ingest items link --max-entries 500
```

The owner reads the Cloudflare spend. **Stop** when it is more than twice the estimate for 500 texts. Then run the
rest in the background:

```bash
ingest items link
ro_sql "SELECT coalesce(d.linker_version, 'open'), coalesce(d.outcome, 'open'), count(*)
  FROM (SELECT DISTINCT text_sha256 FROM service_requirement) r
  LEFT JOIN entry_decision d USING (text_sha256) GROUP BY 1, 2"
```

**Expected:** exit 0. Only the version of step 5 and `open` appear. The `open` and `invalid` rows are the `invalid`,
`failed` and `gone` entries of the report. **Stop** on a quota or authentication error, or on another version.
**Recovery:** run it again; it decides only due entries. Run it twice more for invalid entries, and record what stays
open.

### 7. Add the second list (N-9)

```bash
ingest items propose-private --out "$LINK/private.tsv"
```

The owner writes `yes` or `no` in the `approved` column of each row. Then:

```bash
ingest items apply-private --file "$LINK/private.tsv"
ingest items link
ro_sql "SELECT count(*) FROM document d WHERE origin = 'registry'
  AND NOT EXISTS (SELECT 1 FROM document_service_key k WHERE k.document_id = d.id)"
```

`apply-private` stores the approved items. `link` then finds them as new candidates and decides the affected entries
again.

**Expected:** exit 0, and the count equals the `yes` rows less the refused names. **Stop** without the owner's marks.
`apply-private` refuses a bad row before any write. **Recovery:** run both again; the result is the same. To remove a
wrong item, delete its `document` row, with a go-ahead. Its links go with it.

### 8. Check 100 links

The gate does not cover the second-list items.

```bash
ro_sql "SELECT concat_ws(' | ', r.text, d.title_i18n->>'de')
  FROM entry_link l JOIN (SELECT DISTINCT text_sha256, text FROM service_requirement) r USING (text_sha256)
  JOIN document d ON d.id = l.document_id
  ORDER BY md5(l.text_sha256 || d.id::text) LIMIT 100" > "$RUN/link-sample.txt"
```

**Expected:** at most 3 wrong. **Stop** above 3, and do not cut over. **Recovery:** report them. A better linker
needs a new version, a new key, a gate run and a link run.

### 9. Describe the items

This step follows step 7, because a second-list item is described from the entries that link to it.

```bash
ingest items describe
ro_sql "SELECT count(*) FROM document d WHERE origin = 'registry' AND description_sha256 IS NULL
  AND (EXISTS (SELECT 1 FROM document_service_key k WHERE k.document_id = d.id)
    OR EXISTS (SELECT 1 FROM entry_link l WHERE l.document_id = d.id))"
```

The description text is in R2, and `document` holds only its pointer. Read it through a local preview API. Ask the
owner for a go-ahead to read the five `OBJECT_STORE_*` values of the probe file. Stop without it. Check the names,
without values: `grep -oE '^(export )?OBJECT_STORE_[A-Z_]+' ~/.config/redtape/probe.env`. Ask the owner for a
missing one.

```bash
# Must print "on". Else stop: the pooler dropped the option, so ask the owner for a read-only database role.
PGOPTIONS='-c default_transaction_read_only=on' DATABASE_URL="$(pick DATABASE_URL)" apps/api/.venv/bin/python -c '
import os, psycopg
url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
print(*psycopg.connect(url).execute("SHOW default_transaction_read_only").fetchone())'

# Local API on production data, in the background. Do not run scripts/start.sh: it migrates and seeds.
( export DATABASE_URL="$(pick DATABASE_URL)" PGOPTIONS='-c default_transaction_read_only=on' DOCUMENTS_SOURCE=registry
  export CLOUDFLARE_ACCOUNT_ID="$(pick CLOUDFLARE_ACCOUNT_ID)" CLOUDFLARE_AI_API_TOKEN="$(pick CLOUDFLARE_AI_API_TOKEN)"
  export OBJECT_STORE_ENDPOINT_URL="$(pick OBJECT_STORE_ENDPOINT_URL)" OBJECT_STORE_REGION="$(pick OBJECT_STORE_REGION)"
  export OBJECT_STORE_BUCKET="$(pick OBJECT_STORE_BUCKET)" OBJECT_STORE_ACCESS_KEY_ID="$(pick OBJECT_STORE_ACCESS_KEY_ID)"
  export OBJECT_STORE_SECRET_ACCESS_KEY="$(pick OBJECT_STORE_SECRET_ACCESS_KEY)"
  cd apps/api && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8765 )
```

Send only GET requests to it, because the storage values can write. Read 10 descriptions against their sources with
`curl -sS "http://127.0.0.1:8765/api/v1/documents/<id>" | jq '{title, description, item}'`. Keep the API for step 11.

**Expected:** exit 0, the count equals the rejected count of the report, and each of the 10 has a description.
**Stop** on a statement that no source makes, a missing description or a higher count. **Recovery:** run
`items describe` again; an unchanged item is skipped. A wrong text needs a prompt change in a new chapter. A 503
means that a storage value is missing or wrong.

### 10. Translate and index (D4a, D4b)

Only `discovery-items.yml` queues item translations and builds item search texts and vectors. It runs `items name`,
`link`, `describe` and `refresh`, then `translate drain`, then `refresh` and `embed`. Its link step needs the approval
of step 5, and no gate report.

```bash
ro_sql "SELECT 6 * sum(length(title_i18n->>'de') + coalesce(description_size_bytes, 0))
  FROM document WHERE origin = 'registry'"   # upper bound: the size is the bytes of the stored German blob
```

If step 5 changed a `LINK_*` model, set the repository variable of the same name with `gh variable set`.

Tell the owner the total with the entry characters of step 2. The owner confirms the engine and the plan. Then
dispatch, and repeat until the checks hold:

```bash
gh workflow run discovery-items.yml -f max_batches=60 -f time_budget_seconds=900
gh run list --workflow discovery-items.yml --limit 1 --json databaseId,status,conclusion
gh run watch <RUN_ID> --exit-status
ingest translate summary
ingest items refresh
ingest items embed
```

**Expected:** the run succeeds, and its summary does not say that the link step was skipped. `pending_ready` is 0.
`items refresh` reports three zero counts. `items embed` finds nothing due and nothing rejected. Do not use
`embed summary`, which does not count item vectors. A sample page is translated, and its German evidence stays.
**Stop** on a failed run or a quota error. **Recovery:** dispatch again. For a quota, the owner raises the plan,
changes `TRANSLATION_ENGINE`, or waits. A linker version error means that a `LINK_*` variable
differs from step 5. Record failed translation tasks: their texts stay German.

### 11. Preview, then cut over

Use the preview API of step 9. Start it again with the same commands if it stopped.

```bash
searches() {
  for pair in de:Geburt en:birth de:Umzug en:moving; do
    echo "== $pair"
    curl -sS "$1/api/v1/documents?locale=${pair%:*}&q=${pair#*:}&limit=10" | jq '.total, [.items[] | {id, title}]'
  done
}
searches http://127.0.0.1:8765
curl -sS "http://127.0.0.1:8765/api/v1/documents/<id>" | jq '.item'   # 10 items with links
```

**Expected:** registry items only. `Geburt` and `birth` find a birth page. `Umzug` and `moving` find the page for
registering a residence. Each page line has German evidence and a level, and a source link where the service has a
portal URL. **Stop** on an empty result, an old document or a missing field. **Recovery:** report it; production is
unchanged.

Stop the local API. Save the output of `searches "$(pick DISCOVERY_API_URL)"` as the old results. Tell the owner that
the cutover hides suggestions and old documents, and that their links stop working. The owner sets
`DOCUMENTS_SOURCE=registry` for `redtape-api` on Render and waits for the deploy. Then:

```bash
curl -sS "$(pick DISCOVERY_API_URL)/health"
searches "$(pick DISCOVERY_API_URL)"
```

The owner also searches "birth" and "Umzug" in the web app in German and English, and opens two pages.

**Expected:** the results match the preview. **Stop** on a difference, an error or an empty answer. **Recovery
(rollback):** the owner sets `DOCUMENTS_SOURCE=resolved` and waits for the deploy. Compare `searches` with the old
results. The registry data stays.

### 12. Enable the schedule, record and close

Run `gh workflow enable discovery-catalogue.yml`. Then ask the owner for a go-ahead: the schedule names, links,
describes, translates and embeds with no human check (O-9), and it spends money. With a yes:

```bash
gh variable set DISCOVERY_ITEMS_SCHEDULE --body enabled
gh variable list
```

**Expected:** the variable shows `enabled`. **Stop** without a yes, and leave it unset. **Recovery:**
`gh variable set DISCOVERY_ITEMS_SCHEDULE --body disabled`. After a new gate run, the owner sets
`APPROVED_LINKER_VERSION` again.

```bash
ro_sql "SELECT CASE WHEN c.external_id ~ '^pvog:[0-9]{2}:' THEN split_part(c.external_id, ':', 2) ELSE 'DE' END,
  r.entry_kind, count(*), count(*) FILTER (WHERE EXISTS
    (SELECT 1 FROM entry_link l WHERE l.text_sha256 = r.text_sha256))
  FROM service_requirement r JOIN catalogue_service c ON c.id = r.catalogue_service_id GROUP BY 1, 2 ORDER BY 1, 2"
```

Record: the go-aheads, the name score, the key check, the gate figures and linker version, the link score, the
coverage (share of entries with a link, by level and in total), the items by kind and list, open entries, the
database size, the schedule state, and the spend at Cloudflare, Supabase and Azure against the estimate.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Go-ahead | Recorded before the first write | Missing: nothing is written. |
| Names | At least 90 of 100 correct | Fewer: no key and no link run. |
| Gate | Exit 0 with 100 rows checked by the owner | A failure: no link is written. |
| Links | One linker version, at most 3 of 100 wrong | Else: no cutover. |
| Second list | Stored items equal the `yes` rows | A `no` name is not stored. |
| Cutover | Production results match the preview | A difference: set `resolved`, old results return. |
| Item workflow | The step 10 run succeeds with the link step | A skipped link step: stop. |
| Schedule | The variable shows `enabled` | No yes: it stays unset. |

## Review gate

- The ledger holds each go-ahead, the key check and the name approvals before the matching write.
- The gate passed before the approval, with the version that the decisions hold.
- The ledger and the run files hold no secret value and no database URL.
- `git status` shows no key, report or TSV, and no change outside the run ledger.

## Out of scope

- Code, prompt and workflow changes. D1 to D4b own them.
- Retiring the old layers and the `DOCUMENTS_SOURCE` setting (X1). Municipalities and new sources (E1, E3, L4).

## Verification

```bash
# Run from the repository root. Read-only. Source env.sh and define searches first.
ro_sql "SELECT count(DISTINCT linker_version) FROM entry_decision"
curl -sS "$(pick DISCOVERY_API_URL)/health"
searches "$(pick DISCOVERY_API_URL)"
gh variable list
```

Expected: `1`. `/health` answers. Each search returns registry pages. `DISCOVERY_ITEMS_SCHEDULE` matches the ledger.

## Refactor report

_no refactor needed: this chapter changes no code._

## Git workflow

- Create no chapter branch. The chief of staff works from a clean checkout of `main`.
- Commit no code. Record the result in the run ledger only.
- Do not push, and do not open a pull request.
