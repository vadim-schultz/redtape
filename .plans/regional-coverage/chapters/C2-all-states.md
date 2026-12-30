---
name: Chapter C2 - All states
overview: "Crawl the PVOG services of all 16 states with `pvog run --land`, without changing any federal row."
id: C2
depends_on: [N2]
touches: ["apps/discovery-ingest/", "apps/api/app/features/discovery/", "apps/api/tests/", "apps/api/scripts/print_jurisdiction_id.py", ".github/workflows/discovery-catalogue.yml", "docs/operations/", "docs/discovery/government-data-sources.md"]
execution: chapter-implementer
isProject: false
---

# C2 - All states

**Depends on:** N2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`pvog run --land all` posts the own services of all 16 states, each filed under its state jurisdiction. A run without
`--land` stays the federal crawl. Each crawl prints whether a page limit cut it short.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I3, I5, I6 and I7, and Decided. If this chapter and the
  architecture disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): Prerequisites, the scheduling matrix and the per-chapter gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-2, N-6, N-12, N-15, N-18 and O-2.

Facts (code at `78ee5793`, probe of 2026-12-28). N1 and N2 change this code first, so read it again before you start.

- A state ARS returns only federal services. A municipality ARS returns federal services and the services of its state.
  So each state is crawled through one municipality.
- `arsFederalstate` is a list of strings in each row: `["00"]` federal, `["09"]` Bavaria. No code reads it today.
  In the BY, NW, BE and SN crawls, each row was federal or of the crawled state.
- Own rows: BY 1,175, NW 1,078, BE 768, SN 1,121. Each state crawl also returns about 1,285 federal rows.
- Several rows of one state can share a LeiKa key. The federal id `pvog:leika:{key}` would merge them.
- One Berlin row has a portal URL of 510 characters. `CatalogueBatchItem.portal_url` allows 500, and nothing catches
  the `ValidationError`.
- `PvogClient` sends each request once, with no pause between requests. `PvogSource` walks every page before its one
  post.
- `PvogRecord.portal_url` takes the first link with no check. In the NW crawl, 1,030 of 4,496 link URIs have a host with
  no dot, for example `http://portal/deeplink` or `http://Nein`.
- The walk in `pvog/client.py` skips a record id that it saw before. So a record under several leaf codes (life
  situations) keeps the first path only. L2 is the load that fixes the data, and D4 browses by life situation.
- `_fim_enrich_spec` in `fanout.py` queues a task that calls `fimportal.de`. This package adds no such call (N-3 and
  "Out of scope" in the architecture). So state rows get no `enrich_metadata` task.

## Coordination scope

**Add:**

- `apps/discovery-ingest/discovery_ingest/pvog/`: `errors.py`, `transport.py`, `targets.py`, `mapping.py`, `meter.py`,
  `links.py`
- `apps/discovery-ingest/discovery_ingest/operations/pvog_source.py`
- `apps/discovery-ingest/discovery_ingest/cli/pvog/`: `selection.py`, `crawls.py`
- `apps/discovery-ingest/tests/test_state_scopes.py`, `tests/fixtures/pvog/v7_page_state_mixed.json`
- `apps/api/scripts/print_jurisdiction_id.py`, `apps/api/tests/test_print_jurisdiction_id.py`

**Edit:**

- `apps/discovery-ingest/discovery_ingest/`: `catalogue_scope.py`, `pvog/client.py`, `pvog/models.py`,
  `cli/pvog/commands.py`, `operations/catalogue.py`, `config.py`, the docstring in `harvest/pvog.py`
- `apps/discovery-ingest/.env.example`
- `apps/discovery-ingest/tests/`: the PVOG, payload, operations, page-cap, workflow and CLI tests, `cli_contract.py`,
  `cli_invocations.py`, `golden/help/pvog-run.txt`
- `apps/discovery-ingest/README.md`
- `apps/api/app/features/discovery/services/fanout.py`, `apps/api/tests/test_discovery_fanout.py`
- `.github/workflows/discovery-catalogue.yml`
- `docs/operations/discovery-layer.md`, `docs/operations/discovery-online.md`,
  `docs/discovery/government-data-sources.md`

**Do not edit:**

- `apps/web/` (N3 runs in the same batch).
- `services/task_queue.py`: state rows fetch their pages like federal rows (N-6).
- `PVOG_HARVESTER_VERSION` and the harvest logic (D1).
- Every `uv.lock` and `package-lock.json`.

## Work items

Run the items in order. Each item is one red, green and refactor loop. Commit the red tests before the green change.
No test calls PVOG. A "guard" passes before the change; the other test of its pair must be red. Add no module under
`apps/api/app/features/`.

### 1. State table

- Red happy, `test_state_scopes_name_the_sixteen_states` in `test_state_scopes.py`: the table equals the one below.
  Each ARS has 12 digits and starts with the state code.
- Red negative, `test_an_unknown_land_has_no_state_scope`: `Land("XX")` raises `ValueError`.
- Green, `catalogue_scope.py`: `Land(StrEnum)`, the frozen dataclass `StateScope(land, code, ars)` and
  `STATE_SCOPES: Mapping[Land, StateScope]` in code order.
- Refactor: the table is the only place with a representative ARS. Fix the module docstring.

| Land | Code | ARS | Land | Code | ARS |
| --- | --- | --- | --- | --- | --- |
| SH | 01 | 010020000000 | BY | 09 | 091620000000 |
| HH | 02 | 020000000000 | SL | 10 | 100410100100 |
| NI | 03 | 032410001001 | BE | 11 | 110000000000 |
| HB | 04 | 040110000000 | BB | 12 | 120540000000 |
| NW | 05 | 051110000000 | MV | 13 | 130040000000 |
| HE | 06 | 064140000000 | SN | 14 | 146120000000 |
| RP | 07 | 073150000000 | ST | 15 | 150030000000 |
| BW | 08 | 081110000000 | TH | 16 | 160510000000 |

Only the ARS of BY, NW, BE and SN were probed. A wrong ARS gives no state row, so that crawl fails visibly.

### 2. Retry and request spacing

Loop A, retry:

- Red happy, `test_pvog_client_retries_a_connect_timeout_and_returns_the_rows`: the first send raises
  `httpx.ConnectTimeout`. The walk yields the rows, and the recorded waits are `[2.0]`.
- Red negative, `test_pvog_client_gives_up_after_three_transport_errors`: `PvogClientError` names `ReadTimeout` after
  three sends and the waits `[2.0, 4.0]`. Guard: an HTTP 500 is sent once.
- Green: `PvogClient(..., pacing)`, where `pacing` is a frozen dataclass with `interval_seconds` (default `1.0`) and
  `sleep: Callable[[float], None] | None`; `None` means `time.sleep` at call time. The retry tests use interval `0`,
  which never calls `sleep`. Retry only `httpx.TransportError`. Give the two existing connection-failure tests
  a no-op sleep.
- Refactor (all of `PvogClient`): move send, retry and error wrapping to `transport.py`, and the two exceptions to
  `errors.py`. Split the four nesting levels of `iter_records`. Build the bootstrap URL in one place.

Loop B, spacing (N-18, I6):

- Red happy, `test_pvog_client_waits_the_interval_between_page_requests`: a walk of three requests records
  `[1.0, 1.0]`, with no wait before the first one.
- Red negative, `test_a_negative_pvog_request_interval_is_rejected`: `PVOG_REQUEST_INTERVAL_SECONDS=-1` raises
  `ValidationError`.
- Green: `IngestSettings.pvog_request_interval_seconds` (`ge=0`, default `1.0`), passed by both `pvog` commands. One
  client serves all crawls of a run, so the pause also holds between two states. A retry waits its backoff only. The
  CLI tests set the variable to `0`. Add it to `.env.example`.
- Refactor: the pause lives in `transport.py`, in one place.

### 3. Unusable portal URL

Loop A, length:

- Red happy, `test_portal_url_takes_the_next_link_when_the_first_exceeds_500_characters`.
- Red negative, `test_map_pvog_record_omits_a_portal_url_when_every_link_is_too_long`: `portal_url` is `None`, and the
  raw payload keeps the links.
- Green, `pvog/models.py`: `PvogRecord.portal_url` returns the first non-blank link of at most 500 characters.
- Refactor: name the limit as a constant.

Loop B, placeholder links:

- Red happy, `test_portal_url_skips_a_placeholder_host_and_takes_the_next_link`: `http://portal/deeplink` comes before
  a good link, and the good link wins.
- Red negative, `test_portal_url_is_none_when_every_link_is_a_placeholder`: `http://Nein`, `ftp://files.example.de`
  and `http://10.0.0.1` give `None`.
- Green, `pvog/links.py`: `is_usable_link(uri)` holds the length limit and these rules. The scheme is `http` or
  `https`. An IP address is public (`is_public_address` in `worker/addresses.py`). Any other host has a dot. A URI that
  does not parse is unusable. The check resolves no name.
- Refactor: `portal_url` only picks the first usable link.

### 4. Row targets, external ids and paths

Loop A, targets and ids (I5):

- Red happy, `test_map_pvog_record_gives_state_rows_distinct_ids_when_they_share_a_leika_key`: the ids are
  `pvog:09:lb:{id}`.
- Red negative, `test_map_pvog_record_rejects_a_state_row_without_a_record_id`: `PvogMappingError`, and no fallback to
  the LeiKa id.
- Green, `targets.py`: the protocol `RowTarget` (`label`, `jurisdiction_id`, `ars`, `keeps`, `external_id`).
  `FederalTarget` keeps every row, builds today's ids and has label `DE`. `StateTarget` keeps a row only when
  `arsFederalstate == [code]`, builds `pvog:{code}:lb:{id}` and has the abbreviation as label.
  `map_pvog_record(record, *, target, stash)`.
- Refactor: move the mapper and `PvogStash` to `mapping.py`, so `client.py` holds the walk only. Fix the old path in
  the `harvest/pvog.py` docstring.

Loop B, every path of a record (D1 sends the list on the batch item):

- Red happy, `test_pvog_walk_keeps_every_path_of_a_record_under_two_codes`: the walk yields the record once.
  `record.source_paths` holds both paths, and `_pvog_source_path` of the payload holds the first one, as today.
- Red negative, `test_a_record_has_one_path_for_one_code_and_none_without_a_bootstrap_path`.
- Green: the walk collects the paths per record id over all leaf codes, and only then yields each record once, with
  its first code. When `--max-pages` stops the walk, it yields what it collected. `PvogRecord.attach_source_path` adds
  a path once, `source_paths` returns all of them, and `source_path` returns the first. The payload gets no new key.
- Refactor: the collecting step is one helper of the walk.

### 5. State rows in the source

The new fixture holds one federal row, two Bavarian rows with one LeiKa key, one NRW row, one `["09", "05"]` row and
one row without `arsFederalstate`.

- Red happy, `test_pvog_state_source_posts_only_that_states_rows`: the walk gets `091620000000`, and the batch holds
  the two Bavarian rows under the state jurisdiction. The skip list is empty.
- Red negative, `test_pvog_state_source_posts_nothing_when_no_row_is_that_states`: `NothingToIngest`, and no post.
- Green: `PvogSource(walk, target, settings)` walks `target.ars` and drops what `target.keeps` refuses. A dropped row
  is not a skip. `settings` is a frozen dataclass with the page cap and the mapping version.
- Refactor: move `PvogSource` and `PvogRecordWalk` to `operations/pvog_source.py`. Extract the mapping of one row.
  Add the new module to the no-output-library test.

### 6. Report truncation

- Red happy, `test_pvog_cli_run_reports_a_complete_crawl`: stdout is
  `pvog run: scope=DE status=ok pages_fetched=2 rows_posted=1 rows_skipped=0 truncated=false`.
- Red negative, `test_pvog_cli_run_reports_truncated_when_max_pages_stops_the_walk`: two leaf codes, `--max-pages 2`,
  exit 0, `truncated=true`. Also `test_pvog_cli_failed_crawl_reports_status_failed`: a PVOG 500 on the first request
  prints `pvog run: scope=DE status=failed pages_fetched=0 truncated=false`, exit 1, and today's message on stderr.
- Green, `meter.py`: `CrawlMeter(max_pages: int | None = None)` with `may_fetch()`, `record_page()`, `pages_fetched`
  and `truncated`. `may_fetch` sets `truncated` when it refuses a page that the walk wants. The meter replaces the page
  cap argument that N1 left on `iter_records`. A retry does not count. A walk that ends on its last allowed page is
  complete. Add no default cap (N-15). `crawls.py` runs one crawl and prints its line.
- Refactor: one function builds each report line. If N1 left a page counter that only PVOG used, remove it.

### 7. One state: `--land BY`

- Red happy, `test_pvog_cli_land_by_crawls_munich_and_posts_state_ids`: it reads only `.../091620000000` and reports
  `scope=BY`.
- Red negative, `test_pvog_cli_unknown_land_exits_2_and_sends_no_request`: stderr lists the valid values, with `BY`
  and `all`. Guard: a run without `--jurisdiction-id` and without `--land all` exits 2.
- Green, `selection.py`: a frozen dataclass `CrawlSelection(land, jurisdiction_id, state_ids)` and
  `select_targets(selection) -> tuple[RowTarget, ...]`. `--land` is new, and `--jurisdiction-id` becomes optional in
  the parser. Select the targets before the command loads settings or sends a request.
- Refactor: one function for each variant (federal, one state). `pvog vocabulary` stays federal.

### 8. All states: `--land all`

`--land all` means the 16 states, not the federal level. It takes `--state-ids` (environment variable
`STATE_JURISDICTION_IDS`): a JSON object from state code to jurisdiction id. It rejects `--jurisdiction-id`.

- Red happy, `test_pvog_cli_land_all_posts_each_state_under_its_jurisdiction`: the fake returns one row of the state
  that `ars[:2]` names. There are 16 posts, 16 jurisdiction ids and 16 report lines, and exit 0.
- Red negative, `test_pvog_cli_land_all_goes_on_after_a_state_fails_and_exits_1`: one state gets a PVOG 500 and one
  post raises `httpx.ReadTimeout`. Both lines say `status=failed`, 14 states are posted, and exit 1.
  Also `test_pvog_cli_land_all_with_a_missing_state_id_exits_2_and_sends_no_request`.
- Green: validate the JSON with a Pydantic `TypeAdapter` and require exactly the 16 codes. Fetch the crosswalk once.
  `crawls.py` runs each target, catches `PvogClientError`, `NothingToIngest`, `DiscoveryMachineApiError` and
  `httpx.TransportError`, and exits 1 after the last one when any failed. Keep today's error messages.
- Refactor: the three variants of the selection are a factory, with no chain in `pvog_run`. Update `cli_contract.py`,
  `cli_invocations.py` and `golden/help/pvog-run.txt`.

### 9. No FIM task for state rows

- Red happy, `test_batch_upsert_of_a_pvog_state_row_queues_a_page_fetch_and_a_harvest_task`: a row `pvog:09:lb:LB-1`
  with a portal URL, `details` and `leikakeys` gets `FETCH_URL` and `HARVEST_PAYLOAD`, and nothing else (N-6).
- Red negative, `test_pvog_state_row_gets_no_enrich_task`. Guards: `test_pvog_federal_row_ids_still_get_an_enrich_task`
  for `pvog:leika:...` and `pvog:lb:...`, and
  `test_batch_upsert_of_a_state_row_leaves_the_federal_row_with_the_same_leika_key_unchanged` (I5).
- Green, `fanout.py`: `_fim_enrich_spec` returns `None` for a PVOG row whose external id matches `^pvog:\d{2}:lb:`.
  Add a comment that names `pvog/targets.py` as the writer of this format.
- Refactor (all of `fanout.py`): keep it at about 100 lines.

### 10. Jurisdiction id of a state

- Red happy, `test_print_jurisdiction_id_prints_the_region_id_for_a_state_code` and `..._prints_a_json_map_for_all`.
- Red negative, `..._exits_1_when_no_region_has_the_code`, `..._all_exits_1_and_names_the_missing_codes`, and
  `..._rejects_a_district_code` (`09162`, exit 2). No failing case prints an id.
- Green: `python -m scripts.print_jurisdiction_id 09` prints the id of the `REGION` row with code `09`. The argument
  `all` prints `{"01": "<id>", ..., "16": "<id>"}`. Follow `test_print_federal_jurisdiction_id.py`.
- Refactor: separate parsing, query and output.

### 11. Catalogue workflow

- Red happy, `test_the_weekly_workflow_crawls_all_states_when_catalogue_states_is_all`: one step runs
  `pvog run --land all` with `if: vars.CATALOGUE_STATES == 'all'` and the step env
  `STATE_JURISDICTION_IDS: ${{ vars.STATE_JURISDICTION_IDS }}`. The job has `timeout-minutes: 360`.
- Red negative, `test_an_unset_variable_leaves_only_the_federal_crawl`: exactly one PVOG step has a condition. The
  other one has none and no `--land`. No state step passes `--max-pages`.
- Green: add the step after the federal PVOG step and before the refresh step. Set the job timeout to 360 minutes, the
  maximum of a hosted job. The probe walked four states in about 8 minutes. The 1 second spacing adds one second per
  request. The time to post the rows is not measured.
- Refactor: no refactor expected.

### 12. Documentation

Text only; the link tests in Verification cover it.

- Ingest README and `discovery-layer.md`: `--land`, `--state-ids`, the state id format, the retry, the request interval, the
  report line, the portal URL rules and the command for one failed state. `--land BY` does not check
  that the given id is Bavaria's.
- `discovery-online.md`: the variables `CATALOGUE_STATES` and `STATE_JURISDICTION_IDS`, how to set the second from
  `print_jurisdiction_id all`, and `truncated=false` as the check.
- `government-data-sources.md`, PVOG ingest: add "State ingest" with the municipality rule. Correct the old workflow
  name and page cap under "Federal ingest".

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| State table | `test_state_scopes_name_the_sixteen_states` | `test_an_unknown_land_has_no_state_scope` |
| Retry | `..._retries_a_connect_timeout_and_returns_the_rows` | `..._gives_up_after_three_transport_errors` |
| Spacing | `..._waits_the_interval_between_page_requests` | `test_a_negative_pvog_request_interval_is_rejected` |
| Placeholder link | `..._skips_a_placeholder_host_and_takes_the_next_link` | `..._is_none_when_every_link_is_a_placeholder` |
| Portal URL | `..._takes_the_next_link_when_the_first_exceeds_500_characters` | `..._omits_a_portal_url_when_every_link_is_too_long` |
| External id | `..._gives_state_rows_distinct_ids_when_they_share_a_leika_key` | `..._rejects_a_state_row_without_a_record_id` |
| All paths | `..._keeps_every_path_of_a_record_under_two_codes` | `..._has_one_path_for_one_code_and_none_without_a_bootstrap_path` |
| State source | `test_pvog_state_source_posts_only_that_states_rows` | `..._posts_nothing_when_no_row_is_that_states` |
| Report | `test_pvog_cli_run_reports_a_complete_crawl` | `..._reports_truncated_when_max_pages_stops_the_walk` |
| One state | `..._land_by_crawls_munich_and_posts_state_ids` | `..._unknown_land_exits_2_and_sends_no_request` |
| All states | `..._land_all_posts_each_state_under_its_jurisdiction` | `..._goes_on_after_a_state_fails_and_exits_1` |
| Tasks | `..._queues_a_page_fetch_and_a_harvest_task` | `test_pvog_state_row_gets_no_enrich_task` |
| State id | `..._prints_the_region_id_for_a_state_code` | `..._exits_1_when_no_region_has_the_code` |
| Workflow | `..._crawls_all_states_when_catalogue_states_is_all` | `test_an_unset_variable_leaves_only_the_federal_crawl` |
| Documents | The docs tests pass | A broken relative link fails `test_discovery_online_docs_relative_links_resolve` |

## Review gate

- I5: a state run builds only `pvog:{state}:lb:` ids. A federal run builds the same ids as before.
- A state run posts no row whose `arsFederalstate` differs from `[state code]`.
- A record under several leaf codes is posted once, and `source_paths` holds every path. `_pvog_source_path` is
  unchanged.
- The 16 ARS values match item 1.
- No default page cap exists. Each crawl prints `truncated=`.
- No test reaches the network or waits for a real retry delay or spacing pause.
- The default request interval is 1 second.
- `git diff --name-only feat/regional-coverage...HEAD` lists only paths under `touches`.
- I7: no lock file changed.

## Out of scope

- Production crawls, the two repository variables and enabling the workflow. L2 owns them.
- Municipalities (E1 and L4).
- Items, entries and the harvest task (D1). State labels on pages (D3). Browsing by life situation (D4).
- LLM extraction of state pages (O-2: `DISCOVERY_LLM_SCHEDULE` stays paused).

## Verification

```bash
# Run from the repository root. Run one gate at a time.
(cd apps/api && { [ -d .venv ] || uv venv; } && uv pip install -e ".[dev]")
(cd apps/discovery-ingest && { [ -d .venv ] || uv venv; } && uv pip install -e ".[dev]")

(cd apps/discovery-ingest && .venv/bin/python -m pytest -q)
(cd apps/discovery-ingest && .venv/bin/python -m discovery_ingest pvog run --land XX; echo "exit $?")

docker compose up -d --wait db
docker compose exec -T db psql -U postgres -c "CREATE DATABASE redtape_pytest;" || true
(cd apps/api && PYTHONPATH=. REQUIRE_DB=1 \
  DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest \
  .venv/bin/python -m pytest -q tests/test_discovery_fanout.py tests/test_print_jurisdiction_id.py \
  tests/test_discovery_machine_api.py tests/test_architecture.py tests/test_feature_layout.py \
  tests/test_discovery_docs_sync.py tests/test_discovery_operations_runbook.py tests/test_crawlers_docs.py)

./ci.sh
git status --porcelain -- '*uv.lock' '*package-lock.json'
```

Expected: both `pytest` commands pass. The `--land XX` command names the valid values and prints `exit 2`. `./ci.sh`
exits 0. The last command prints nothing. `CREATE DATABASE` can report that the database exists.

## Refactor report

Each entry gives the smells found in the containing entity, then the refactoring applied, or the reason that no change was needed. The hash names the commit that holds the change.

1. State table: no change needed. The table is data: one enum and one mapping of sixteen entries, with no branch.
2. Retry and request spacing: a page walk nested four levels deep, reduced to three (`53e75d11`). The v7 URL builder took five arguments, now three with a `V7Query` value object (`2e443101`).
3. Unusable portal URL: the link rules sat in `models.py`, moved to `pvog/links.py` (`8db05be3`). The rule functions are guard chains with one return per guard: no change.
4. Row targets, external ids and paths: the duplicate-row rule moved into `_keep_row` (`690e71fc`), and the record mapping moved to `pvog/mapping.py` (`2d2da5ad`). `map_pvog_record` is 21 lines of field assignments with one concern: no change.
5. State rows in the source: `PvogSource` moved out of `catalogue.py` (`bb9c1d9d`). `batches` has one loop and one error mapping: no change. `ingest` nested three levels after the move, now split into `_report_skips` and `_post_batch` (`faceec56`).
6. Report truncation: `CrawlMeter` has three fields and two methods, one concern: no change. The report line held a result-is-None switch, split in item 8 (`cf89f3fe`).
7. One state: the first `selection.py` branched on the land in a chain. Replaced by the factory in item 8 (`ffc7f14f`). The state-id checks stay in `selection.py` (108 lines, one dataclass and one error type): not split.
8. All states: `pvog_run` held two try blocks, now `_targets_or_fail` and `_crosswalk_or_fail` (`231ab648`). `run_crawl` took four arguments, now a `CrawlRun` (`cf89f3fe`). The report line split into `failed_report_line` and `posted_report_line` (`cf89f3fe`). The selection is a factory of three variants (`ffc7f14f`).
9. No FIM task: `_fim_enrich_spec` held three guard exits next to the spec build. The key lookup moved to `_enrich_key` (`f1ead070`). `fanout.py` is 103 lines.
10. Jurisdiction id: parsing, lookup and output are separate units (`e656ceaf`).
11. Catalogue workflow: no change needed. The change is YAML, and the step and the job limit carry no logic.
12. Documentation: text only. No refactor.

Observed, not changed: `pvog/models.py` is 274 lines (259 at the loop head). Its split into a package touches every import of the module, so it is a separate change. `_collect_leaf_paths` in `models.py` (23 lines), `_draft` in `harvest/pvog.py` (15 lines) and `config.py` (118 lines, 112 at the loop head) predate this chapter.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-c2`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
