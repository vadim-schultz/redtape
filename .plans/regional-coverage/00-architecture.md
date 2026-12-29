# Regional coverage - architecture

This work package crawls every public service description and turns it into one page for each thing a person must
take care of.

## Purpose

The site lists text snippets as documents, and it holds mostly federal data. After this package, a search for "birth"
or "Umzug" in any language returns a short list of named pages. Each page is a document to get or a task to do. It
shows what you need, what it is used for, and the German evidence for each line.

Out of scope: new sources before their survey (E3), municipalities before their measurement (E1), and any call to
`fimportal.de`.

## Invariants

| ID | Invariant |
| --- | --- |
| I1 | A page exists only for a name from a service key, or for a name that the owner approved. A text snippet never becomes a page. Tests of D1 and D2. |
| I2 | A general word alone ("Formular", "Erlaubnis", "Anerkennung", "Bescheinigung", "Genehmigung", "Zulassung", "Nachweis", "Bescheid", "Auskunft", "Anzeige", "Urkunde", "Zeugnis", "Antrag", "Unterlagen") is never an item name. Test of D1. |
| I3 | Each line on a page has its German source text, its level, and its source link where the service has one. A level is `DE` or a state code `01` to `16`. Tests of D3. |
| I4 | A link is written only by the approved linker version, which passed the D2 gate. The API refuses every other version. Test of D2. |
| I5 | A state row never overwrites a federal row. Its external id is `pvog:{state}:lb:{id}`. Test of C2. |
| I6 | The code holds no spend cap and no size cap. Request spacing, `robots.txt`, retries, per-request size limits and the search rate limit stay. |
| I7 | No lock file points at a package registry. Schema changes go through Alembic. |
| I8 | Until X1, API changes are additive, except what N2 removes: the budget routes, the `allotments` and `unused_headroom` fields of the admin flow response, and the `bytes_cap` fields. |
| I9 | A service row, its entries and its paths are stored in one transaction. No task and no second request carries them. Test of D1. |
| I10 | A change to the entries of a service deletes no link decision. Test of D1. |

## Decided

- **Documents come from the issuing side.** An item is a distinct name derived from service keys. Services with the
  same name share one item. Required entries link to items. Owner, 2026-12-28.
- **Tasks are items too.** Registering an address has no issuing key, and it still gets a page.
- **A second list** holds common documents that no public service issues. A model proposes names and the owner
  approves each one. Owner, 2026-12-29.
- **Models** (Cloudflare Workers AI): linking finds with `@cf/deepseek-ai/deepseek-v4.1-flash-1214` and confirms with
  `@cf/zai-org/glm-5.3`. Item names, second-list proposals and descriptions use `@cf/openai/gpt-oss-120b`. Linking
  retrieves candidates with `@cf/baai/bge-m3`. Search keeps its configured `EMBEDDING_MODEL`. Each model is a setting.
- **Translation runs on Cloudflare.** Azure Translator is retired, and the `llm` engine claims every task. Owner,
  2026-12-29 (N-29, N-30).
- **No limits.** Supabase Pro and Workers Paid replace the caps of the code. Owner, 2026-12-28. The Supabase spend
  cap stays on (N-31).
- **Entries arrive with the crawl.** The mapper reads them from the record, and the catalogue batch upsert stores them
  with the row. There is no PVOG harvest task. A parser change takes effect at the next crawl (N-21).
- **One link decision for each distinct entry text.** The model prompt holds the text only. A decision is keyed by the
  SHA-256 of the text, as `evidence_translation` is (N-22).
- **A decision is due** when there is none, the linker version or the candidate list differs, or the reply was invalid
  fewer than 3 times. So a new item reaches older entries (N-23).
- **A naming decision is stored for each key that the model named or left unnamed,** also "no item". A later run
  does not ask again. A key whose action code has no kind is not stored (N-24).
- **The API owns the name rules and the linker approval.** No client holds a copy (N-25, N-26).

### Data flow

```text
crawl            -> catalogue batch upsert: service row, entries, paths (one transaction)
items name       -> GET /keys, PUT /               : items, keys, keys with no item
items link       -> GET /entries, PUT /entries/{hash}/decision
items describe   -> GET /descriptions/due, PUT /{id}/description
items refresh    -> categories, search texts, translation tasks
translate drain  -> the existing queue, then items refresh and items embed
public read      -> GET /api/v1/documents, /documents/{id}, /documents/{id}/used-for
```

### Data model (D1 owns the migration; D3a and D4 add to it)

| Table | Columns |
| --- | --- |
| `document` (existing) | new enum value `origin = 'registry'`; new `item_kind` (`document` or `task`, NULL for old rows). A registry item is filed under the country jurisdiction `DE`. New column `summary_model` (D3a). |
| `document_service_key` | `leika_key` (primary key), `document_id` NULL. NULL records that the key has no item |
| `service_requirement` | `id`, `catalogue_service_id`, `position`, `entry_kind` (`requirement` or `form`), `text`, `text_sha256` (indexed), `condition` NULL, `url` NULL; unique `(catalogue_service_id, position)` |
| `entry_decision` | `text_sha256` (primary key), `linker_version`, `candidates_sha256`, `outcome` (`decided` or `invalid`), `attempts`, `decided_at` |
| `entry_link` | `text_sha256`, `document_id`, `finder_model`, `confirmer_model`; primary key `(text_sha256, document_id)` |
| `document_search_text`, `document_embedding` | per locale: the search text pointer and index columns, and the vector of each registry item (D4b) |
| `catalogue_service` (existing) | new `pvog_paths` (JSONB), every life-situation path of the record (D1) |

A service belongs to an item through `catalogue_service.steckbrief_key` and `document_service_key`. An entry belongs
to its links through `text_sha256`.

### Machine routes

The catalogue batch upsert takes two new optional fields for each row: `entries` and `source_paths` (D1). Null means
that the source cannot supply the field, and the stored values stay. PVOG always sends both lists.

The API feature `apps/api/app/features/items/` owns these routes under `/api/v1/discovery/machine/items`. All writes
are idempotent. There are no leases, because one worker runs each step. A second run costs money but gives the same
state.

| Route | Use |
| --- | --- |
| `GET /keys` | service keys with no naming decision, with their service titles (cursor) |
| `PUT /` | `items[]` (`name`, `item_kind`, `keys[]`) and `unnamed_keys[]`; a refused name is reported for that item only |
| `GET /registry` | all items: `id`, `name`, `item_kind` |
| `GET /entries?limit=&cursor=` | each distinct entry text with its service count and its decision, and the approved linker version |
| `PUT /entries/{text_sha256}/decision` | linker version, candidate hash, outcome, attempts and links; 409 for a version that is not approved |
| `GET /descriptions/due` | items whose service texts or linking entries changed, with those texts and their hash (D3a) |
| `PUT /{id}/description` | the German description, its input hash and its model (D3a) |
| `POST /refresh` | rebuild what follows from the items: categories, search texts, translation tasks (D4a, D4b) |
| `GET /embeddings/due`, `PUT /embeddings` | item search texts without a current vector, and their vectors (D4b) |

### Public page

The document detail has a new field `item`. It holds the first 50 `used_for` lines and their total.
`GET /api/v1/documents/{id}/used-for?offset=&limit=` serves the rest (D3a, N-27).

### Cutover

The API setting `DOCUMENTS_SOURCE` is `resolved` (default) or `registry`. With `registry`, the public list, search
and detail serve registry items only. L3 sets it after its checks. D3a adds the setting and D4b applies it to search.

The API setting `APPROVED_LINKER_VERSION` is unset by default, and then no link decision is stored. L3 sets it after
the gate passes (D2).

## Open

O-1 to O-12 are in [gaps-and-decisions.md](gaps-and-decisions.md), with their defaults.
