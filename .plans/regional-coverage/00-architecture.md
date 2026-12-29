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
| I4 | A link is written only by a linker version that passed the D2 gate. |
| I5 | A state row never overwrites a federal row. Its external id is `pvog:{state}:lb:{id}`. Test of C2. |
| I6 | The code holds no spend cap and no size cap. Request spacing, `robots.txt`, retries, per-request size limits and the search rate limit stay. |
| I7 | No lock file points at a package registry. Schema changes go through Alembic. |
| I8 | Until X1, API changes are additive, except what N2 removes: the budget routes, and the `allotments` and `unused_headroom` fields of the admin flow response. |

## Decided

- **Documents come from the issuing side.** An item is a distinct name derived from service keys. Services with the
  same name share one item. Required entries link to items. Owner, 2026-12-28.
- **Tasks are items too.** Registering an address has no issuing key, and it still gets a page.
- **A second list** holds common documents that no public service issues. A model proposes names and the owner
  approves each one. Owner, 2026-12-29.
- **Models** (Cloudflare Workers AI): linking finds with `@cf/deepseek-ai/deepseek-v4.1-flash-1214` and confirms with
  `@cf/zai-org/glm-5.3`. Item names, second-list proposals and descriptions use `@cf/openai/gpt-oss-120b`. Linking
  retrieves candidates with `@cf/baai/bge-m3`. Search keeps its configured `EMBEDDING_MODEL`. Each model is a setting.
- **No limits.** Supabase Pro with the spend cap off and Workers Paid replace the caps. Owner, 2026-12-28.

### Data model (D1 owns the migration; D3a and D4 add to it)

| Table | Columns |
| --- | --- |
| `document` (existing) | new enum value `origin = 'registry'`; new `item_kind` (`document` or `task`, NULL for old rows). A registry item is filed under the country jurisdiction `DE`. New column `summary_model` (D3a). |
| `document_service_key` | `leika_key` (primary key), `document_id` |
| `service_requirement` | `id`, `catalogue_service_id`, `position`, `entry_kind` (`requirement` or `form`), `text`, `condition` NULL, `url` NULL, `linker_version` NULL, `linked_at` NULL; unique `(catalogue_service_id, position)` |
| `requirement_link` | `requirement_id`, `document_id`, `finder_model`, `confirmer_model`; primary key `(requirement_id, document_id)` |
| `document_search_text`, `document_embedding` | per locale: the search text pointer and index columns, and the vector of each registry item (D4b) |
| `catalogue_service` (existing) | new `pvog_paths` (JSONB), every life-situation path of the record (D4a) |

A service belongs to an item through `catalogue_service.steckbrief_key` and `document_service_key`.

### Machine routes

The API feature `apps/api/app/features/items/` owns these routes under `/api/v1/discovery/machine/items`. All writes
are idempotent. There are no leases, because one worker runs each step.

| Route | Use |
| --- | --- |
| `GET /keys` | service keys without an item, with their service titles (cursor) |
| `PUT /` | upsert items: `name`, `item_kind`, `keys[]`; an item of the second list has no keys |
| `PUT /requirements/{catalogue_service_id}` | replace the entries of one service |
| `GET /registry` | all items: `id`, `name`, `item_kind` |
| `GET /requirements/unlinked?linker_version=&limit=&cursor=` | entries to link |
| `PUT /requirements/{id}/links` | `linker_version` and `links[]`; an empty list marks the entry as linked |
| `GET /descriptions/due` | items whose service texts or linking entries changed, with those texts and their hash (D3a) |
| `PUT /{id}/description` | the German description, its input hash and its model (D3a) |
| `POST /refresh` | rebuild what follows from the items: categories, search texts, translation tasks (D4a, D4b) |
| `GET /embeddings/due`, `PUT /embeddings` | item search texts without a current vector, and their vectors (D4b) |

### Cutover

The API setting `DOCUMENTS_SOURCE` is `resolved` (default) or `registry`. With `registry`, the public list, search
and detail serve registry items only. L3 sets it after its checks. D3a adds the setting and D4b applies it to search.
The public document detail has a new field `item`.

## Open

O-1 to O-11 are in [gaps-and-decisions.md](gaps-and-decisions.md), with their defaults.
