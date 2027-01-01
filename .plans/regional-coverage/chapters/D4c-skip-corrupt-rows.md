---
name: Chapter D4c - Skip corrupt item rows
overview: "A corrupt search-text or description blob skips its row in the due list and in items embed, and is counted, so the run goes on."
id: D4c
depends_on: [D4b]
touches: ["apps/api/app/features/search/", "apps/api/app/features/items/", "apps/api/app/schema/items/", "apps/api/tests/", "apps/api/scripts/export_machine_contract.py", "apps/api/tests/fixtures/discovery_machine_contract.json", "apps/web/src/test/contract/openapi.schemas.json", "apps/discovery-ingest/discovery_ingest/items/", "apps/discovery-ingest/discovery_ingest/client/items_api.py", "apps/discovery-ingest/tests/", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# D4c - Skip corrupt item rows

**Depends on:** D4b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`GET /api/v1/discovery/machine/items/embeddings/due` answers 500 when one stored text blob is corrupt, because the
read raises `StaticContentInvalidError` and no error mapping catches it. `items embed` then cannot pass that row, and
no later row is embedded. After this chapter, a corrupt blob skips its row, the page counts it in `skipped_corrupt`,
and the cursor moves on. `items embed` reports the count and posts the vectors of the other rows. A missing blob and a
store outage still answer 503 and write nothing.

## Read first

- [D4b-item-search.md](D4b-item-search.md): the due route, `items embed` and the two embedding routes.
- `apps/api/app/shared/static_content/store.py`: `get_bytes` raises `StaticContentInvalidError` on a hash or size
  mismatch. Missing objects raise the store's missing-object error.
- D-43 and D-54 of the static package: a missing or corrupt object answers 503 on a public route. A machine route may
  skip a corrupt row only when the skip is counted, so the run stays visible.

## Coordination scope

**Edit:**

- `apps/api/app/features/search/repositories/item_embeddings.py` and its service in `apps/api/app/features/items/`
- `apps/api/app/schema/items/embeddings.py`: `skipped_corrupt: int = 0` on the due response (additive)
- `apps/api/scripts/export_machine_contract.py`, the generated contract files, and
  `apps/web/src/test/contract/openapi.schemas.json`
- `apps/discovery-ingest/discovery_ingest/items/embed.py`, `items/models.py`, `client/items_api.py` and their tests
- `.plans/features-layering/inventory.md`, only if a module is added

**Do not edit:**

- `discovery-drain.yml`, `discovery-embed.yml`, `discovery-translate.yml`, `discovery-items.yml` (the schedule stays as
  D4b wrote it)
- The write routes (`PUT /embeddings`), the blob sweep, and the search planner
- The linking code of D2, and the description step of D3a

## Work items

Work in order. For each step, write the tests, see them fail, make them pass, then refactor the whole containing
function or class.

### 1. The due page skips a corrupt text

- **Red, happy:**
  - `test_due_page_skips_a_corrupt_text_and_counts_it`: two due texts; the store returns a corrupt object for one.
    The page holds the other row and `skipped_corrupt == 1`.
  - `test_a_page_of_corrupt_rows_still_returns_the_next_cursor`: every row on the page is corrupt. The page holds no
    item, and `next_cursor` is set when more rows follow. The run must not stop on an empty page.
- **Red, negative:**
  - `test_a_missing_text_blob_still_answers_503_and_writes_nothing`: a missing object answers 503. Nothing is skipped
    and no vector is written.
  - `test_a_skipped_row_gets_no_vector`: after a page with a skipped row, no vector exists for that text.
- **Green:** the read of each text catches `StaticContentInvalidError` in one place, counts it, and moves to the next row.
  The cursor follows the last row read, whether or not it was returned.
- **Refactor:** the due page has one unit that reads a text, one that maps a row to an item, and one that builds the
  page. No branch on the error type in the controller.

### 2. `items embed` reports the skipped rows

- **Red, happy:** `test_embed_counts_skipped_rows_and_posts_the_rest`: the API page reports `skipped_corrupt` of 1. The
  run report holds `skipped_corrupt` of 1, and the other rows are embedded and posted.
- **Red, negative:** `test_embed_stops_on_a_503_and_posts_nothing_more`: a 503 from the due route stops the run with a
  non-zero exit and no further `PUT`. (Guard if it already passes.)
- **Green:** the report gains `skipped_corrupt`. The command prints it on its last line, and the workflow's job summary
  shows it. The exit code stays 0 when rows were skipped, because a corrupt row is a data fault the run cannot fix.
- **Refactor:** the report tally is one function, as `_tallied` is.

### 3. Contract

- The due response gains `skipped_corrupt` (default 0). Regenerate the machine contract fixture and the web OpenAPI
  snapshot. Run each export twice; the second run must change nothing.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Due page | `test_due_page_skips_a_corrupt_text_and_counts_it` | `test_a_missing_text_blob_still_answers_503_and_writes_nothing` |
| Cursor | `test_a_page_of_corrupt_rows_still_returns_the_next_cursor` | `test_a_skipped_row_gets_no_vector` |
| Embed run | `test_embed_counts_skipped_rows_and_posts_the_rest` | `test_embed_stops_on_a_503_and_posts_nothing_more` |

## Review gate

- [ ] A missing blob and a store outage still answer 503 and write nothing.
- [ ] A corrupt blob is counted on every run until its row is fixed. The count appears in the job summary.
- [ ] The cursor advances past skipped rows. No run stops on a page with no items.
- [ ] The contract files are regenerated, and the second export run changes nothing.
- [ ] Data-design review scan over the diff, recorded in the refactor report (integrity, timeliness, operability).
- [ ] The refactor report is filled in.

## Out of scope

- A time budget for `items embed` (F4 of D4b). A reconcile or repair of corrupt blobs. The sweep.
- Changing the D4b schedule or its variables.

## Verification

```bash
# Run from the repository root. Follow the registry rule in CLAUDE.md first.
(cd apps/discovery-ingest && .venv/bin/pytest tests/test_items_embed.py tests/test_api_contract.py)
(cd apps/api && PYTHONPATH=. REQUIRE_DB=0 .venv/bin/pytest tests/features/items tests/features/search -q)
git status --short
# Run the gate alone: it drops and recreates redtape_pytest and redtape_migrations.
./ci.sh
```

Expected: every command exits 0. `git status --short` shows no lock file. `./ci.sh` ends with "All CI checks passed!".

## Refactor report

_To be filled in by the implementer._

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d4c`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
