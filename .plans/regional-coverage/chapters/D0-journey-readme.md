---
name: Chapter D0 - Journey README
overview: "A README that follows one service description to its page, with diagrams and two worked examples."
id: D0
depends_on: []
touches: [docs/document-journey/]
execution: chapter-implementer
isProject: false
---

# D0 - Journey README

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`docs/document-journey/README.md` tells the owner and the implementers how one service description becomes a page. It
is the contract for D1, D2, D3a, D3b and D4, and each of them updates it.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants, Decided, Data model, Machine routes and Cutover. If this
  chapter and the architecture disagree, the architecture wins.
- [D2](D2-linking-worker.md), Fixed rules of the linker. [D3a](D3a-page-api.md), Contracts.
- [probes/linking/README.md](../probes/linking/README.md).
- `apps/discovery-ingest/discovery_ingest/`: `pvog/client.py`, `operations/catalogue.py`, `harvest/`.

## Coordination scope

**Add:**

- `docs/document-journey/README.md`

**Edit:**

- None.

**Do not edit:**

- All code, all other files in `docs/`, and `.plans/`.

## Work items

Docs only, so there is no red test. Each step has a happy and a negative document check. The commands are in
Verification. Write for a reader who does not know this package.

### 1. Purpose and status table

Open with two sentences: what a page is, and that the README is the contract. State the rule: a chapter that changes
a step changes its section and its status row on the same branch. D1 also updates rows 1 and 2 for C2, which does not
own this folder. Then write this table. Check each "today" cell against the branch before you commit.

| Step | Model | Today | Built by |
| --- | --- | --- | --- |
| 1 Crawl | none | federal scope only (`apps/discovery-ingest/discovery_ingest/pvog/client.py`) | states: C2 |
| 2 Store | none | `catalogue_service`, `external_id` `pvog:leika:{key}` or `pvog:lb:{id}` | state ids: C2 |
| 3 Name items | `@cf/openai/gpt-oss-120b` | not built (a probe only) | D1 |
| 4 Store entries | none | not built. A later task runs the harvester (`apps/discovery-ingest/discovery_ingest/harvest/`), which writes candidates | D1 |
| 5 Link: retrieve, find, confirm | `@cf/baai/bge-m3`, `@cf/deepseek-ai/deepseek-v4.1-flash-1214`, `@cf/zai-org/glm-5.3` | not built | D2 |
| Second list proposal | `@cf/openai/gpt-oss-120b`, then the owner | not built | D2 |
| 6 Describe | `@cf/openai/gpt-oss-120b` | not built | D3a |
| 7 Translate | not chosen. The translate drain defaults to `azure-translator` | item pages do not exist | D4 |
| 8 Search | `EMBEDDING_MODEL`, default `@cf/qwen/qwen3-embedding-0.6b` | searches the old documents only | D4 |
| 9 Page | none when a user reads it | no item page. Item routes (`apps/api/app/features/items/`) not built | D3a, D3b |

- Happy: each of the nine steps has one row with a model or "none". Negative: each `apps/` path that the README names
  exists, except the one that it marks as not built.
- Refactor: state each model in this table only. Other sections name the step.

### 2. Flow diagram

```mermaid
flowchart TD
    crawl["1 Crawl service descriptions"] --> store["2 Store: catalogue_service"]
    store --> name["3 Name items from service keys (model)"]
    name -- "general word" --> reject(["No item, no page"])
    name -- "specific name" --> items[("Items: document, document_service_key")]
    store --> entries["4 Store entries with the crawl: service_requirement (rules)"]
    entries --> split["5 Split at 'oder' (rule)"]
    split --> retrieve["5 Ten nearest document items (embedding)"]
    items --> retrieve
    retrieve --> find["5 Find (model)"]
    find -- "link named" --> confirm["5 Confirm (second model)"]
    find -- "nothing" --> plain["Plain line: German text stays"]
    confirm -- "both agree" --> link["entry_link"]
    confirm -- "not confirmed" --> plain
    plain -. "model proposes, owner approves" .-> second["Second list: item with no keys"]
    second -.-> items
    items --> describe["6 Describe the item (model)"]
    describe --> translate["7 Translate the whole page"]
    link --> translate
    plain --> translate
    translate --> search["8 Search returns items only"]
    search --> page["9 Page"]
```

Below the diagram, state these facts:

- The finder reads the whole entry. A link is the intersection of the two answers. Only `item_kind = 'document'` items
  are candidates, so a required task stays plain.
- No link is written unless the gate passed for this linker version: 400 entries, 100 of them checked by the owner, at
  most 3 percent wrong links, at least 80 percent of links found. The API accepts only the approved version (I4).
- One decision exists for each distinct entry text. A new item makes the affected decisions due again.
- A description comes from the service texts of the item. A second-list item has none, so it uses the entries that
  link to it.

- Happy: the renderer draws the diagram. Negative: the renderer exits 1 for a broken block.
- Refactor: keep model names out of the node labels. The status table holds them.

### 3. A line that does not match, and a general word

Write two short sections.

**A line that does not match** stays in `service_requirement`. The page shows it as plain German text with its
translation, level and source link. It creates no item and no page. State the three cases:

1. No link found: the decision of the text holds no link. The second list proposal reads these.
2. Not decided (no approved version, or an invalid model reply): no decision, or an `invalid` one. A later run asks
   again, at most 3 times for an invalid reply.
3. Dropped before storage: today the harvester drops a line that is longer than 200 characters, ends with `.` or `:`,
   or is a stock phrase (`harvest/noise.py`). It also drops the headings of nested lists and, when a list exists, the
   paragraphs between the lists. Such a line reaches no page. D1 decides what to keep and states it here.

Say what case 3 costs: "mindestens ein Identitätsnachweis:" and "wenn die Mutter ledig ist:" are lost, so a choice
reads like a list of duties. `condition` must hold such text, and D1 states how.

**A general word never becomes a page** (I2). List all 14 words of I2. Give the reason: "Erlaubnis" names no paper
that a person can get. The probe's name list held "Erlaubnis" and "Bescheinigung" (`items.json`, entry 1). D1 rejects
such names, and the second list proposal drops them. A text snippet never becomes a page either (I1).

- Happy: the README lists all 14 words. Negative: no page node in any diagram has a general word as its whole name.
- Refactor: merge repeated statements of I1 and I2 into this section.

### 4. Data model diagram

```mermaid
erDiagram
    catalogue_service ||--o{ service_requirement : "has entries"
    entry_decision |o..o{ service_requirement : "text_sha256"
    entry_decision ||--o{ entry_link : "has links"
    document ||--o{ entry_link : "is linked from"
    document |o--o{ document_service_key : "holds keys"
    document_service_key |o..o{ catalogue_service : "leika_key = steckbrief_key"
```

Add one attribute block for each of the six tables, with every column of the architecture and `catalogue_service.id`
and `steckbrief_key`. Mark the `origin` value, `item_kind`, `summary_model` and `pvog_paths` as new.

Add three sentences: a registry item is filed under `DE`; the existing `document_requirement` table is a different,
older link between two documents; `steckbrief_key` holds only the **first** key of a service, so a service with
several keys joins one item.

- Happy: the diagram draws and holds every column of the architecture. Negative: it holds no other table.
- Refactor: no column list in the text beside the diagram.

### 5. Worked example: moving house

The source lines below are the current harvester's output for sample PVOG records of 2026-12-28. This block is the
copy of record, because the crawl files are not committed. Quote each line in the README as `> line`, verbatim. Use
`> ` for nothing else.

```text source-lines
Personalausweis
Ausgefüllter Meldeschein
bei Bezug eines Mietobjekts: Wohnungsgeberbestätigung oder entsprechendes Zuordnungsmerkmal
oder die Eltern übermitteln die Geburtsbescheinigung innerhalb einer Woche (bei Hausgeburten)
Bescheinigung der Hebamme / des Entbindungspflegers oder des Arztes oder der Ärztin über die Geburt
Personalausweis oder Reisepass der Eltern (oder anerkannter Passersatz)
Geburtsurkunde der Mutter
Ihren Personalausweis, Reisepass oder eID (bei schriftlicher Beantragung: beglaubigte Kopie)
wenn kein Ausweisdokument vorhanden ist: Geburtsurkunde
Die Online-Antragstellung ist nur möglich, wenn Sie das zuständige Standesamt angeben können
```

The task page "Wohnsitz anmelden" has key `99115005104000` (action code 104, N-8). The lines are lines 1 to 3, from
the Saxon record `L100009.LB.6007623-99115005104000`, level `14`,
<https://amt24.sachsen.de/leistung/-/sbw/id-6007623-leistung-0>. The record of North Rhine-Westphalia
`L100002.LB.121407320` has the title "Wohnsitz anmelden".

```mermaid
flowchart LR
    task["Page (task): Wohnsitz anmelden"] --> l1["Line 1: Personalausweis"]
    task --> l2["Line 2: Ausgefüllter Meldeschein"]
    task --> l3["Line 3: Wohnungsgeberbestätigung oder ..."]
    l1 -- "link" --> pa["Page (document): Personalausweis"]
    l2 -- "application form" --> plain["Plain line"]
    l3 -. "after the owner approves the name" .-> wg["Page (document): Wohnungsgeberbestätigung"]
```

Say that these results are **expected, not measured**: no linker has run on these lines. Say that a landlord issues
the Wohnungsgeberbestätigung, so it comes from the second list and is plain text until the owner approves it. Add that
a service with key `99115008000000` describes it. D1 states whether that key makes an item, and updates this example.

State one limit of the source link. The site shows `portal_url`, which takes the online service link first
(`pvog/models.py`). For this record that is <https://wohnsitzanmeldung.gov.de/>, a page without the quoted lines.

- Happy: lines 1 to 3 are quoted with level and source link. Negative: no quoted line differs from the block above.
- Refactor: keep only the lines that show a different result.

### 6. Worked example: a birth

| Page | Key | Lines, record, level, source link |
| --- | --- | --- |
| Geburt melden (task) | `99027006261000` | line 4: `L100108.LB.L100108_318957`, `11`, <https://service.berlin.de/dienstleistung/318957/>. Lines 5 to 7: `L100009.LB.6000891-99027006261000`, `14`, <https://amt24.sachsen.de/leistung/-/sbw/id-6000891-leistung-0> |
| Geburtsurkunde (document) | `99027002012000` | line 8: `L100002.LB.121332951`, `05`, <https://service.duesseldorf.de/suche/-/vr-bis-detail/dienstleistung/1958902/show>. Line 10: `L100108.LB.L100108_318960`, `11`, <https://service.berlin.de/dienstleistung/318960/> |
| Personalausweis (document) | `99008001012001` | line 9: `L100002.LB.121300545`, `05`, <https://service.duesseldorf.de/suche/-/vr-bis-detail/dienstleistung/220/show> |

```mermaid
flowchart LR
    birth["Page (task): Geburt melden"] -- "needs: line 7" --> gu["Page (document): Geburtsurkunde"]
    birth -- "needs: line 6" --> pa["Page (document): Personalausweis"]
    birth -- "needs: line 6" --> rp["Page (document): Reisepass"]
    birth -- "needs: lines 4 and 5" --> plain["Plain lines"]
    gu -- "needs: line 8" --> pa
    gu -- "needs: line 8" --> rp
    pa -- "needs: line 9" --> gu
```

Explain both directions: line 7 makes "Geburt melden" appear under "used for" on the Geburtsurkunde page. Line 9
makes the Personalausweis page appear there too. Line 6 shows the split at "oder". Line 10 is a note and not a
document, so it stays plain. The results are expected, not measured. The task name is D1's choice, because the service
titles differ: "Geburt eines Kindes melden", "Geburtsanzeige bei einer Hausgeburt", "Geburt; Anzeige".

- Happy: the renderer draws both example diagrams. Negative: no quoted line is missing from the block in step 5.
- Refactor: share one legend for "expected" and "plain line" between the two examples.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Render | `render_draws_four_diagrams` | `render_fails_on_a_broken_block` |
| Status table | `status_table_has_all_nine_steps` | `no_named_code_path_is_missing` |
| Models | `models_match_the_architecture` | `no_other_model_id_appears` |
| General words | `all_fourteen_words_are_listed` | `no_page_is_a_general_word` |
| Data model | `every_column_is_in_the_diagram` | `no_other_table_is_in_the_diagram` |
| Source lines | `every_source_line_is_quoted` | `no_quoted_line_is_invented` |
| Links | `relative_links_resolve` | `a_broken_relative_link_is_reported` |

## Review gate

- A reader can follow line 3 from the crawl to the page without opening the plan.
- Each step says whether its code exists. No sentence presents D1 to D4 behaviour as present.
- The diagrams and the data model agree with the architecture on the loop branch head.
- The example results are marked as expected, not measured.

## Out of scope

- Code, routes, migrations and settings (C2, D1, D2, D3a, D3b, D4).
- The worked page and the page contract (D3b adds them). The linking runbook (D2).

## Verification

The repository holds no Mermaid tool. `npx` fetches `@mermaid-js/mermaid-cli` and a browser on the first run (tested
with 11.17.1, about 2 minutes). Follow the registry rules of `CLAUDE.md`. If no registry answers, preview the file in
an editor that draws Mermaid, and record in the refactor report that the renderer did not run.

```bash
# Run from the repository root. Each block is independent.
R=docs/document-journey/README.md
C=.plans/regional-coverage/chapters/D0-journey-readme.md
out=$(mktemp -d)
mmdc() { npx -y -p @mermaid-js/mermaid-cli@11 mmdc "$@"; }
mmdc -i "$R" -o "$out/journey.md"; ls "$out"/*.svg | wc -l
printf '```mermaid\nflowchart TD\n  a --> b[x\n```\n' > "$out/bad.md"
mmdc -i "$out/bad.md" -o "$out/bad-out.md"; echo "bad exit=$?"

for s in Crawl Store "Name items" "Store entries" Link Describe Translate Search Page; do
  grep -qE "^\| [1-9] $s" "$R" || echo "no row: $s"; done
grep -oE 'apps/[A-Za-z0-9_./-]+' "$R" | sed 's/[./]*$//' | sort -u | while read -r p; do test -e "$p" || echo "missing $p"; done
grep -oE '@cf/[A-Za-z0-9._/-]+' "$R" | sed 's/[.]*$//' | sort -u

for w in Formular Erlaubnis Anerkennung Bescheinigung Genehmigung Zulassung Nachweis Bescheid Auskunft Anzeige \
         Urkunde Zeugnis Antrag Unterlagen; do grep -qw "$w" "$R" || echo "word not listed: $w"; done
grep -nE 'Page[^":]*: (Formular|Erlaubnis|Anerkennung|Bescheinigung|Genehmigung|Zulassung|Nachweis|Bescheid|Auskunft|Anzeige|Urkunde|Zeugnis|Antrag|Unterlagen)"' "$R"

er=$(sed -n '/^erDiagram/,/^```/p' "$R")
for c in steckbrief_key pvog_paths origin item_kind summary_model leika_key document_id catalogue_service_id position \
         entry_kind text text_sha256 condition url linker_version candidates_sha256 outcome attempts decided_at \
         finder_model confirmer_model; do
  grep -qw "$c" <<<"$er" || echo "no column: $c"; done
grep -oE '^ *[a-z_]+ \{' <<<"$er" | awk '{print $1}' | sort

diff <(sed -n '/^```text source-lines$/,/^```$/p' "$C" | sed '1d;$d' | sort) <(sed -n 's/^> //p' "$R" | sort -u)

grep -oE '\]\([^)]+' "$R" | cut -c3- | grep -v '://' | sed 's/#.*//' | grep . |
  while read -r l; do test -e "docs/document-journey/$l" || echo "broken: $l"; done

git diff --stat feat/regional-coverage
./ci.sh
```

Expected, in order: `4`; `bad exit=1`; no `no row` line; only `missing apps/api/app/features/items`; exactly five model
ids (`bge-m3`, `deepseek-v4.1-flash-1214`, `glm-5.3`, `gpt-oss-120b`, `qwen3-embedding-0.6b`); no word output; no
column output and the six tables `catalogue_service`, `document`, `document_service_key`, `entry_decision`,
`entry_link`, `service_requirement`; an empty `diff`; no `broken` line; only the README changed; `./ci.sh` exits 0.

## Refactor report

Containing entity: `docs/document-journey/README.md`, the whole file.

- Duplicated statement: case 3 of "A line that does not match" said twice that the harvester drops lines. The two parts
  are one list item now.
- Target behavior in the present tense: several sentences presented D1 to D4 behavior as present. They use "will" or
  "must" now.
- Wrong summary: a first draft called each source link a source portal page. Line 9 comes from an online service link.
  The text says "service page" now.
- Checked, no change: model ids are only in the status table, node labels hold no model name, I1 and I2 are stated in
  one section, no column list is beside the data model diagram, lines 1 to 3 each show a different result, and one
  legend serves both examples.

The renderer ran (`@mermaid-js/mermaid-cli@11`): four diagrams drew, and the broken block exited 1.

After the refactor pass, row 7 of the status table changed. The architecture on the loop branch head now decides that
Cloudflare translates (N-29), so the row no longer says "not chosen" as the table in work item 1 does.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d0`.
- Commit the README with a `docs:` subject. There are no red tests.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch with `git merge --no-ff`.
