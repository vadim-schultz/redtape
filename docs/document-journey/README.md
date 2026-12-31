# Document journey

A page describes one thing that a person must take care of: a document to get, or
a task to do. This README is the contract for how one service description becomes
such a page.

## How to use this README

The chapters D1, D2, D3a, D3b, D4a and D4b of the
[regional coverage work package](../../.plans/regional-coverage/00-architecture.md)
build the steps below. A chapter that changes a step must change the section of
that step and its status row on the same branch. D1 must also update rows 1 and 2
for C2, because C2 does not own this folder.

The diagrams and the word "will" describe the target. The
[status table](#steps-and-status) says what exists today.

| Term | Meaning |
| --- | --- |
| Service description | One public service record from PVOG, the service search that the crawler reads |
| Entry | One required-document line or one form of a service description |
| Item | A named document or task. Each item will get one page |
| Level | `DE` for the federal level, or a state code from `01` to `16` |
| I1, I2, I4 | Rules in the Invariants table of the [architecture](../../.plans/regional-coverage/00-architecture.md) |
| Second list | Documents that no public service issues. The owner approves each name |

## Steps and status

| Step | Model | Today | Built by |
| --- | --- | --- | --- |
| 1 Crawl | none | federal scope only (`apps/discovery-ingest/discovery_ingest/operations/catalogue.py`) | states: C2 |
| 2 Store | none | `catalogue_service`, `external_id` `pvog:leika:{key}` or `pvog:lb:{id}` | state ids: C2 |
| 3 Name items | `@cf/openai/gpt-oss-120b` | built: `python -m discovery_ingest items name` names the undecided service keys and puts the items through `PUT /items` | D1 |
| 4 Store entries | none | built with the crawl: each PVOG row stores its entries (`service_requirement`, kinds `requirement` and `form`) and its complete paths (`pvog_paths`). No harvest task runs | D1 |
| 5 Link: retrieve, find, confirm | `@cf/baai/bge-m3`, `@cf/deepseek-ai/deepseek-v4.1-flash-1214`, `@cf/zai-org/glm-5.3` | built: `items link` decides the due entries once the owner approves a linker version (I4). No version is approved yet | D2 |
| Second list proposal | `@cf/openai/gpt-oss-120b`, then the owner | built: `items propose-private` writes a TSV of names for the owner to review; `items apply-private` puts the approved names as document items. Real data runs are owner steps | D2 |
| 6 Describe | `@cf/openai/gpt-oss-120b` | built: `python -m discovery_ingest items describe` writes the German description of each due item through `PUT /api/v1/discovery/machine/items/{id}/description`. See [Description](#description) | D3a |
| 7 Categories and translate | Workers AI for the translations: `TRANSLATION_ENGINE`, default `llm` (N4). Categories use no model | built: `items refresh` assigns the life-situation categories and queues the page texts of each item. The translate drain (`python -m discovery_ingest translate drain`) translates them, and the item page shows each translation beside its German text. See [Item page](#item-page) | D4a, and the workflow in D4b |
| 8 Search | `EMBEDDING_MODEL`, default `@cf/qwen/qwen3-embedding-0.6b` | built: with `DOCUMENTS_SOURCE=registry`, search returns registry items, by keyword and by meaning. `items refresh` writes the search texts and `items embed` the vectors. With `resolved`, search returns the old documents. See [Search](#search) | D4b |
| 9 Page | none when a user reads it | built: `GET /api/v1/documents/{id}` sets `item` for a registry document, and the web page `/documents/:id` shows it. The API serves registry items when `DOCUMENTS_SOURCE` is `registry`. See [Item page](#item-page) | D3a, D3b |

GovData rows also go to `catalogue_service`. This README follows the PVOG rows,
because only their rows carry entries today.

The linker commands, the labelled key, the gate and the approval steps are in
[docs/operations/linking.md](../operations/linking.md).

## Flow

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
    describe --> translate["7 Categories and translations (refresh, translate drain)"]
    link --> translate
    plain --> translate
    translate --> search["8 Search returns items only (keyword and vector)"]
    search --> page["9 Page"]
```

- The finder will read the whole entry. A link is the intersection of the answers
  of the finder and the confirmer.
- Only items with `item_kind = 'document'` will be candidates, so a required task
  will stay a plain line.
- No link will be written unless the gate passed for this linker version. The
  gate needs at least 400 entries, and the owner must check at least 100 of them.
  It allows at most 3 wrong links for each 100 entries, and it requires at least
  80 percent of the links to be found. The API will accept only the approved
  version (I4).
- One decision will exist for each distinct entry text. A new item will make the
  affected decisions due again.
- A description comes from the service texts of the item. A second-list item has
  no service text, so its description uses the entries that link to it.
- The `discovery-items.yml` workflow runs steps 3, 5 and 6 in its build job, step 7
  in its translate job and step 8 in its index job. It runs once a day, when
  `DISCOVERY_ITEMS_SCHEDULE` is `enabled`. See
  [Scheduled jobs](../operations/scheduled-jobs.md).

## Search

With `DOCUMENTS_SOURCE=registry`, document search returns registry items, one hit
for each item. It never returns an entry text. With `resolved`, it returns the old
documents.

- The search text of an item holds its German name, its German description, the
  distinct German titles of its services and the stored translation of each other
  locale. Each locale has its own row.
- The keyword leg matches the query against the search texts of the query's locale
  and of German. It also matches an item title in any locale. The vector leg
  compares the query with the vectors whose text hash equals the hash of the
  current search text. An old vector does not count.
- The text is a blob in the static content store. The row holds its pointer, and
  the blob is written before the row.
- `items refresh` writes the search texts of the items that changed. `items embed`
  embeds the texts that are due. A name, a description or a translation change makes
  the text due again.
- Search runs the keyword leg only when the hybrid setting is off, or when the query
  gets no vector.

## A line that does not match

A line with no link will stay in `service_requirement`. The page will show it as
plain German text with its translation, level and source link. It will create no
item and no page. There are three cases:

1. **No link found.** The decision of the text will hold no link. The second list
   proposal will read these lines.
2. **Not decided.** No linker version is approved, or the model reply was
   invalid. The text has no decision, or an `invalid` one. A later run will ask
   again. It will ask at most 3 times for an invalid reply.
3. **Dropped before storage.** Such a line will reach no page. The PVOG crawl drops
   only a fragment that is blank or a stock phrase in `STOP_LIST`, for example
   "siehe unten" (`apps/discovery-ingest/discovery_ingest/harvest/noise.py`). It keeps
   every other fragment, whatever its length or ending, and keeps one copy of a
   fragment that repeats within one module. The mapper cuts one text at 10,000
   characters and sends at most 1,000 entries of a row
   (`apps/discovery-ingest/discovery_ingest/pvog/mapping.py`).

   The `condition` of an entry holds the text that frames it. A leaf of a nested list
   takes the own text of its enclosing item, for example "eID-Mittel zur
   Identifizierung". A top-level list takes the paragraph before it when that ends with
   `:`, without the colon, for example "mindestens ein Identitätsnachweis". Otherwise the
   `condition` is empty. Without the condition, a choice of identity papers reads like a
   list of duties.

## A general word never becomes a page

A general word alone must never be an item name (I2). These are the 14 words:

- Formular
- Erlaubnis
- Anerkennung
- Bescheinigung
- Genehmigung
- Zulassung
- Nachweis
- Bescheid
- Auskunft
- Anzeige
- Urkunde
- Zeugnis
- Antrag
- Unterlagen

"Erlaubnis" names no paper that a person can get. The name list of the probe held
"Erlaubnis" and "Bescheinigung"
([`items.json`](../../.plans/regional-coverage/probes/linking/items.json),
entry 1). The API will refuse such a name (D1), and the second list proposal will
drop it (D2).

A text snippet must never become a page either (I1). A page needs a name from a
service key, or a name that the owner approved.

## Data model

```mermaid
erDiagram
    catalogue_service ||--o{ service_requirement : "has entries"
    entry_decision |o..o{ service_requirement : "text_sha256"
    entry_decision ||--o{ entry_link : "has links"
    document ||--o{ entry_link : "is linked from"
    document |o--o{ document_service_key : "holds keys"
    document ||--o{ document_search_text : "has search texts"
    document ||--o{ document_embedding : "has vectors"
    document_service_key |o..o{ catalogue_service : "leika_key = steckbrief_key"

    catalogue_service {
        uuid id PK
        string steckbrief_key "first service key"
        jsonb pvog_paths "new"
    }
    document {
        uuid id PK
        enum origin "new value: registry"
        enum item_kind "new: document or task"
        string summary_model "new"
    }
    document_service_key {
        string leika_key PK
        uuid document_id FK "empty when the key has no item"
    }
    document_search_text {
        uuid document_id PK, FK
        string locale PK
        tsvector tsv_native
        tsvector tsv_simple
        string content_hash
        string text_storage_key "pointer to the search text blob"
        string text_content_sha256
        int text_size_bytes
    }
    document_embedding {
        uuid document_id PK, FK
        string model PK
        string locale PK
        int dim
        string text_hash
        halfvec embedding "1024 dimensions"
    }
    service_requirement {
        uuid id PK
        uuid catalogue_service_id FK
        int position
        enum entry_kind "requirement or form"
        string text
        string text_sha256
        string condition "optional"
        string url "optional"
    }
    entry_decision {
        string text_sha256 PK
        string linker_version
        string candidates_sha256
        enum outcome "decided or invalid"
        int attempts
        timestamp decided_at
    }
    entry_link {
        string text_sha256 PK, FK
        uuid document_id PK, FK
        string finder_model
        string confirmer_model
    }
```

Today the `catalogue_service` and `document` tables exist. D1 will add the other
four tables, and D3a will add `summary_model`. D4b adds the
`document_search_text` and `document_embedding` tables. The diagram shows them.

- A registry item will be filed under `DE`.
- The existing `document_requirement` table is a different, older link between
  two documents.
- `steckbrief_key` holds only the **first** key of a service, so a service with
  several keys will join only one item.

## Description

The description step gives each registry item a German text of at most 280
characters. The step is built. `items describe` runs it.

- The inputs of an item are the descriptions of its services. Each input is an
  excerpt of at most 300 characters. The API accepts at most 8 excerpts for each
  item.
- A second-list item has no service text. Its inputs are the texts of the entries
  that link to it. An item with no input is not due.
- The excerpts start with the `DE` level. They continue by state code, then by
  `external_id`.
- The input hash is the SHA-256 of `item-description-v1`, the name and the sorted
  input digests. An item is due when its input hash differs from the stored hash.
- The model is set by `ITEM_DESCRIBE_MODEL`. A reply that the guard rejects is not
  stored.
- The API answers `stored`, `unchanged` or `stale`. It answers `stale` when the
  request holds an old input hash. It then writes nothing.

The run prints a JSON report of its counts. A missing model credential stops the
run with status 2, before the first request.

## Item page

`GET /api/v1/documents/{id}` returns `item` for a registry document. For any other
document it returns `null`. The item page has three lists.

| List | Content | Limit |
| --- | --- | --- |
| Needs | The entries of the services of the item. Linked entries come first. Each group is sorted by title | All lines |
| Used for | The lines of other items that link to this item | The first 50 lines and their total. `GET /api/v1/documents/{id}/used-for?offset=&limit=` serves the rest, at most 100 lines for each request |
| Services | The catalogue services of the item, each with its level and its source link | All services |

Each line shows:

- The German text of each piece of evidence, with `lang="de"`.
- The translation of that text into the site locale, below the German text, when
  one is stored.
- The condition of the evidence, when it has one.
- The level. `DE` is the federal level. `01` to `16` are the states, and the page
  shows their official German names.
- The source link, when the service has a public `http` or `https` address. A
  placeholder address gives no link. The line still shows.
- The form link, under the same rule.
- The link to its item, when it has one, and the number of services that hold the
  entry.

A link from an item to itself stays a plain line in `needs`. It does not appear in
`used for`. The web page reads the detail when the web build sets
`VITE_DOCUMENTS_SOURCE` to `resolved`.

## Worked examples

The quoted lines are the output of the current harvester for sample PVOG records
of 2026-12-28.

| Mark | Meaning |
| --- | --- |
| Expected | No linker has run on these lines. The result is **expected, not measured** |
| Plain line | The German text stays on the page, with no link |

The source link of each line is the service page of its record. The site will
show `portal_url`, which takes the online service link first
(`apps/discovery-ingest/discovery_ingest/pvog/models.py`). For two of the records
here, that is a different page:

- For the record of lines 1 to 3, the site link will be
  <https://wohnsitzanmeldung.gov.de/>, a page without the quoted lines.
- For the record of line 10, the site link will be an online service link.

### Move house

The task page "Wohnsitz anmelden" has the key `99115005104000` (action code 104,
a task code). The lines come from the Saxon record
`L100009.LB.6007623-99115005104000`, level `14`,
<https://amt24.sachsen.de/leistung/-/sbw/id-6007623-leistung-0>. The record of
North Rhine-Westphalia `L100002.LB.121407320` has the title "Wohnsitz anmelden".

Line 1, level `14`,
[source](https://amt24.sachsen.de/leistung/-/sbw/id-6007623-leistung-0):

> Personalausweis

Line 2, level `14`,
[source](https://amt24.sachsen.de/leistung/-/sbw/id-6007623-leistung-0):

> Ausgefüllter Meldeschein

Line 3, level `14`,
[source](https://amt24.sachsen.de/leistung/-/sbw/id-6007623-leistung-0):

> bei Bezug eines Mietobjekts: Wohnungsgeberbestätigung oder entsprechendes Zuordnungsmerkmal

Expected result:

```mermaid
flowchart LR
    task["Page (task): Wohnsitz anmelden"] --> l1["Line 1: Personalausweis"]
    task --> l2["Line 2: Ausgefüllter Meldeschein"]
    task --> l3["Line 3: Wohnungsgeberbestätigung oder ..."]
    l1 -- "link" --> pa["Page (document): Personalausweis"]
    l2 -- "application form" --> plain["Plain line"]
    l3 -. "after the owner approves the name" .-> wg["Page (document): Wohnungsgeberbestätigung"]
```

A landlord issues the Wohnungsgeberbestätigung. Its page will come from the
second list, and line 3 will stay a plain line until the owner approves the name.
A service with the key `99115008000000` describes the document. The planned task
and document codes do not include its action code 000. D1 will state whether that
key makes an item, and will update this example.

Line 3 will travel from the crawl to the page as follows:

1. **Crawl.** The crawler will read the Saxon record. This needs C2, because the
   crawl reads only the federal scope today.
2. **Store.** The record will become one `catalogue_service` row. C2 will give a
   state row the external id `pvog:{state}:lb:{id}`.
3. **Name items.** The key `99115005104000` will give the task item. "Wohnsitz
   anmelden" is the expected name.
4. **Store entries.** Line 3 will become one `service_requirement` row of that
   service.
5. **Link.** The linker will split the line at "oder" and get the nearest
   document items for each part. Before the owner approves the name, the expected
   result is no link. The approval adds a candidate, so the linker will decide
   the text again.
6. **Describe.** This step will describe items, not lines.
7. **Categories and translate.** `items refresh` will assign the categories of the
   services of "Wohnsitz anmelden" and queue its page texts. The translate drain
   will translate line 3. The German text will stay beside the translation.
8. **Search.** Search will return the item "Wohnsitz anmelden", not the line. The
   vector leg will also find the item for a query in other words, because
   `items embed` embeds its search text.
9. **Page.** The page will list line 3 under what you need, with its German text,
   level `14` and source link.

### The page of Wohnsitz anmelden

The page of the task "Wohnsitz anmelden" has the needs below. The layout is the
expected result, not a measured one, as in the rest of this example. The page has
no used-for lines, because a required entry links to document items only.

| Group | Line | Kind | Level | Source link | Item link |
| --- | --- | --- | --- | --- | --- |
| Needs, linked first | Personalausweis | requirement | `14` | <https://amt24.sachsen.de/leistung/-/sbw/id-6007623-leistung-0> | The Personalausweis page, when the linker links line 1 |
| Needs, plain | Ausgefüllter Meldeschein | form | `14` | <https://amt24.sachsen.de/leistung/-/sbw/id-6007623-leistung-0> | None |
| Needs, plain | Wohnungsgeberbestätigung oder entsprechendes Zuordnungsmerkmal | requirement | `14` | <https://amt24.sachsen.de/leistung/-/sbw/id-6007623-leistung-0> | None until the owner approves the name |

Each line shows its German text beside its level and its source link. The
linked line comes first. The plain lines follow, sorted by title.

### A birth

| Page | Key | Lines, record, level, source link |
| --- | --- | --- |
| Geburt melden (task) | `99027006261000` | line 4: `L100108.LB.L100108_318957`, `11`, <https://service.berlin.de/dienstleistung/318957/>. Lines 5 to 7: `L100009.LB.6000891-99027006261000`, `14`, <https://amt24.sachsen.de/leistung/-/sbw/id-6000891-leistung-0> |
| Geburtsurkunde (document) | `99027002012000` | line 8: `L100002.LB.121332951`, `05`, <https://service.duesseldorf.de/suche/-/vr-bis-detail/dienstleistung/1958902/show>. Line 10: `L100108.LB.L100108_318960`, `11`, <https://service.berlin.de/dienstleistung/318960/> |
| Personalausweis (document) | `99008001012001` | line 9: `L100002.LB.121300545`, `05`, <https://service.duesseldorf.de/suche/-/vr-bis-detail/dienstleistung/220/show> |

Line 4:

> oder die Eltern übermitteln die Geburtsbescheinigung innerhalb einer Woche (bei Hausgeburten)

Line 5:

> Bescheinigung der Hebamme / des Entbindungspflegers oder des Arztes oder der Ärztin über die Geburt

Line 6:

> Personalausweis oder Reisepass der Eltern (oder anerkannter Passersatz)

Line 7:

> Geburtsurkunde der Mutter

Line 8:

> Ihren Personalausweis, Reisepass oder eID (bei schriftlicher Beantragung: beglaubigte Kopie)

Line 9:

> wenn kein Ausweisdokument vorhanden ist: Geburtsurkunde

Line 10:

> Die Online-Antragstellung ist nur möglich, wenn Sie das zuständige Standesamt angeben können

Expected result:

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

- Each link will also work in the other direction. Line 7 will make "Geburt
  melden" appear under "used for" on the Geburtsurkunde page.
- Line 9 will make the Personalausweis page appear there too.
- Line 6 shows the split at "oder". One line will link to two items.
- Line 10 is a note and not a document, so it will stay a plain line.
- D1 will choose the name of the task, because the service titles differ:
  "Geburt eines Kindes melden", "Geburtsanzeige bei einer Hausgeburt" and
  "Geburt; Anzeige".
- A search for "birth" will return the item "Geburt melden", not its lines. The
  search text of the item holds its German name and description and its stored
  translations, so the English word finds it.
- `items refresh` will give "Geburt melden" the categories of its services, so a
  category filter lists it.
