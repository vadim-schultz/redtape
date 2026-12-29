---
name: Chapter D2 - Linking worker
overview: "Link each distinct entry text to registry items with two models, behind a measured gate and an approved version, and add the owner-approved second list."
id: D2
depends_on: [D1]
touches: ["apps/discovery-ingest/", "apps/api/app/features/items/", "apps/api/tests/", "docs/", ".plans/regional-coverage/probes/linking/", "apps/api/app/schema/items/", "apps/api/app/config.py", "apps/api/.env.example", "apps/api/scripts/export_machine_contract.py", "apps/web/src/test/contract/openapi.schemas.json", ".plans/features-layering/inventory.md"]
execution: chapter-implementer
isProject: false
---

# D2 - Linking worker

**Depends on:** D1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The `items` commands link entry texts to registry items. The API stores a decision only from the approved linker
version. A second list of common documents can be proposed, approved by the owner and added.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants (I1, I4, I6, I10), Data model, Machine routes and Decided. If
  this chapter and the architecture disagree, the architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-4, N-9, N-10, N-16, N-17, N-22, N-23, N-25, O-3 and O-6.
- [probes/linking/README.md](../probes/linking/README.md), `run.py`, `cf.py`, `retry.py`, `retrieve.py`, `score.py`.
- [D1](D1-registry-entries.md): the `items` CLI group, the client class, the wire models and the naming-model setting.
  Use the names that D1 gave them.

## Coordination scope

**Add:**

- `apps/discovery-ingest/discovery_ingest/linking/` (split, retrieval, prompts, chat, decision, due rule, gate, run,
  key, second list, settings; one concern per module)
- `apps/discovery-ingest/discovery_ingest/cli/items/link_commands.py`
- `apps/discovery-ingest/tests/test_linking_*.py`, `tests/linking_fakes.py`
- `docs/operations/linking.md`, `.plans/regional-coverage/probes/linking/pair.py`

**Edit:**

- `apps/api/app/features/items/`, `apps/api/app/config.py`, `apps/api/.env.example`, `apps/api/tests/`
- D1's `items` CLI group and client class, `tests/cli_contract.py`, `tests/test_cli_contract.py`,
  `tests/test_api_contract.py`, `apps/discovery-ingest/README.md`
- `docs/document-journey/README.md`, the probe `README.md`
- The new routes also need `apps/api/app/schema/items/`, `apps/api/scripts/export_machine_contract.py`,
  `apps/web/src/test/contract/openapi.schemas.json`, `.plans/features-layering/inventory.md`.

**Do not edit:**

- Alembic migrations and `apps/api/app/models/` (D1). Every other file of `apps/web/` (D3, D4). Both `uv.lock` files.

## Fixed rules of the linker

**Settings** (environment): `LINK_FINDER_MODEL` = `@cf/deepseek-ai/deepseek-v4.1-flash-1214`,
`LINK_CONFIRM_MODEL` = `@cf/zai-org/glm-5.3`, `LINK_EMBEDDING_MODEL` = `@cf/baai/bge-m3`. Do not reuse
`EMBEDDING_MODEL`, which belongs to search. `LINK_CONCURRENCY` = 8 (at least 1) is the number of entries that are
decided at the same time. `--concurrency` overrides it.

**Pipeline** for one distinct entry text:

1. Split the text at the word `oder`, with the pattern `(?<!-)\s+oder\s+`. Drop empty parts. "Bundes- oder
   Landesfinanzbehörden" stays one part.
2. Embed each part (first 2,000 characters). Take the 10 nearest item names by cosine similarity. Merge the lists of
   the parts, without duplicates, best score first. Only items with `item_kind = 'document'` are candidates.
3. Ask the finder once, with the **whole** entry and the merged list.
4. Only when the finder names a link, ask the confirmer with the **same** prompt and list. The links are the
   intersection of the two answers. The probe measured this. There is no separate confirm prompt.

**Due rule** (N-23). `candidates_sha256` is the SHA-256 of the sorted candidate ids. An entry is due when one of these
is true:

- it has no decision;
- the decision has another linker version;
- the decision has another candidate hash, so an item that was added later reaches the entry;
- the decision is `invalid` and has fewer than 3 attempts.

**Prompts.** Copy `SYSTEM` from `probes/linking/run.py` without any change:

```text
You get one entry from the list of required documents of a German public service, and a numbered list of documents
that public authorities issue. Choose the listed documents that the entry asks the applicant to provide. Choose a
document only when the entry names it or a synonym of it. An application form, a general word, a related topic or a
document of the same family is not a match. Most entries match nothing. Answer with JSON only: {"ids": [numbers]}
and use {"ids": []} when nothing matches.
```

The text is one line in the code. The user message is `Entry: {entry}\n\nDocuments:\n{listing}`, where `listing`
holds one `{i}. {name}` line per candidate, from 1. The condition of an entry is not part of the prompt, so one
decision serves every row with that text (N-22).

**Request** (as `cf.chat`): `CloudflareTransport.post("chat", body)` with `model`, `messages`, `temperature` 0 and
`max_tokens` 4096. Send no `response_format`, so do not use `CloudflareReasoningClient`. Read
`choices[0].message.content`. Take the last match of `\{[^{}]*"ids"[^{}]*\}`. When there is none, ask once more with
16000 tokens (`retry.py`). Still none: the reply is **invalid**, which is not the same as `[]`. Drop numbers outside
the list.

**Errors.** `LlmQuotaExceeded` and `LlmAuthError` stop the run. A retryable `LlmRequestError` gets three tries and
then stops the run. A non-retryable one counts as an invalid reply.

**Linker version:** `link-` plus 12 hex characters of a SHA-256 over the three models, `top_k`, the split pattern, the
system prompt, the user template and both token limits. Any change to one of them needs a new `items eval`.

## The gate

`R` = required names of a key row, `A` = acceptable names, `C` = names the pipeline links.

- **Wrong links:** sum of `|C − (R ∪ A)|`, divided by the number of entries. At most 3 percent (12 on 400 entries).
- **Found links:** sum of `|C ∩ R|`, divided by the sum of `|R|`. At least 80 percent. A key with no `R` fails.
- Also required: at least 400 entries, and at least 100 rows with `checked_by_owner` (O-3).

Compute with integers (`wrong * 100 <= 3 * entries`). Differences from `probes/linking/score.py`, to state in the
runbook:

- `score.py` prints wrong links as a count. The gate divides that count of links (not of entries) by the entries.
- `score.py` scores one model. The gate scores split, retrieval, finder and confirmer together.
- The probe key holds positions in the offered list, so retrieval misses were invisible. The new key holds names. A
  required name that retrieval misses counts as not found.
- A number outside the list counts as wrong in `score.py`. The pipeline drops it.
- Both count the required links of an invalid reply as not found. `score.py` precision is not part of the gate.

**I4 in code** (N-25).

- `items eval` writes a gate report: `linker_version`, the three models, `key_sha256`, `entries`,
  `checked_by_owner`, `wrong_links`, `required_links`, `found_links`, `invalid_replies`, `mistakes`, `passed`. It
  prints the version, the figures and `passed`. No other command reads the report.
- The API setting `APPROVED_LINKER_VERSION` (`approved_linker_version`, default unset) names the one version that may
  write. The owner sets it for a version that passed (L3).
- The decision route refuses every other version with 409. `GET /entries` returns the setting.
- `items link` reads the setting from the first page, before any embedding or model call. When it is unset, the
  command prints `skipped: no approved linker version` and exits 0. When it differs, the command exits 1.

## Key file

JSON Lines, one row per entry, kept **outside the repository** in `~/redtape-probes/regional-coverage/linking/`
(`key.jsonl`, the gate report and the TSV). The repository is public and already quotes 120 entries (O-6). Add none.

```json
{"n": 0, "entry": "Personalausweis oder Reisepass", "offered": ["Personalausweis"], "required": null, "acceptable": [], "checked_by_owner": false}
```

- `required: null` means not labelled. `required` and `acceptable` hold registry names, also names not in `offered`.
  Make the real key only after the registry that the gate runs on exists (L3).
- `items sample-key` draws distinct entry texts weighted by their service count, seed 7, as `retrieve.py` does.
- A person or the chief of staff pre-labels every row, by the match rule of the prompt, before `items eval` runs on
  it. Output of the finder or confirmer is never a label source. The owner then checks at least 100 rows: all rows
  with a link first, then random others. L3 does this work.
- If someone changes the pipeline after reading the `mistakes`, draw a new key with another seed.

## Work items

Each step: red tests first, then green, then refactor the whole containing function or class.

| Command | Writes | Calls Cloudflare |
| --- | --- | --- |
| `items sample-key --out F [--size 400] [--seed 7]` | key file | embeddings |
| `items eval --key F [--report R]` | gate report | embeddings, finder, confirmer |
| `items link [--max-entries N] [--concurrency N]` | decisions | embeddings, finder, confirmer |
| `items propose-private --out F [--top 500]` | TSV | naming model |
| `items apply-private --file F` | items | none |

`R` defaults to `~/redtape-probes/regional-coverage/linking/gate-report.json`.

No test calls a network. Use `httpx.MockTransport` or fake ports. A fake fails the test on any unexpected call.

1. **List entries.** `GET /entries?limit=&cursor=` returns one row for each distinct `text_sha256` of
   `service_requirement`, in hash order: `text_sha256`, `text`, `service_count` and `decision` or null
   (`linker_version`, `candidates_sha256`, `outcome`, `attempts`, `link_count`). The response also holds
   `approved_linker_version` and `next_cursor`.
   Red: `test_entries_lists_each_distinct_text_once_with_its_decision`,
   `test_entries_refuses_a_missing_machine_key_and_a_bad_limit`.
   Refactor: keep the query in a repository and the handler at one call.
2. **Store a decision.** `PUT /entries/{text_sha256}/decision` with `linker_version` (1 to 64 characters),
   `candidates_sha256`, `outcome` (`decided` or `invalid`), `attempts` (1 to 3) and
   `links[{document_id, finder_model, confirmer_model}]`. It upserts the decision row first, so that row orders two
   writers. With `decided`, it then replaces the links, in the same transaction. With `invalid`, it writes the decision
   row only, and the stored links stay. The same body twice gives the same state.
   Red: `test_put_decision_replaces_links_and_stores_an_empty_decision`,
   `test_an_invalid_decision_keeps_the_stored_links`,
   `test_put_decision_refuses_without_writes` (409 for an unapproved version, 404 for a text that no row holds, 422
   for a link to a document that is not a registry document item, or for links with `invalid`).
   Refactor: one validation function and one write function.
3. **Client and contract.** Add both routes to D1's client, pair the wire models in `export_machine_contract.py`,
   regenerate the fixture and `openapi.schemas.json`. Red: `test_client_pages_entries_and_puts_decisions`,
   `test_client_raises_on_a_refused_decision`. Refactor: share the paging loop if D1 has one.
4. **Split and retrieve.** Embed with `CloudflareEmbeddingClient(settings, model=...)` in batches of
   `EMBED_BATCH_LIMIT`. Plain Python is enough for the cosine.
   Red: `test_each_alternative_brings_its_nearest_names`,
   `test_hyphenated_oder_is_not_split_and_an_empty_registry_stops_before_a_call`.
   Refactor: split, ranking and merge are separate functions.
5. **Ask one model.** A `Chooser` port with a Cloudflare adapter.
   Red: `test_chooser_sends_the_probe_prompt_and_reads_ids`,
   `test_reply_without_ids_is_retried_once_then_invalid`. Refactor: separate request, retry and parsing.
6. **Decide.** Finder, then confirmer. Before the first model call, page all entries, retrieve the candidates of each
   and keep the due entries. `--max-entries` counts due entries. An invalid reply is stored with `invalid`. Its
   `attempts` is one more than that of an `invalid` decision with the same version and candidates, else 1.
   Red: `test_confirmed_intersection_is_the_link`, `test_no_finder_link_means_no_confirmer_call`,
   `test_an_invalid_reply_is_stored_with_one_more_attempt`, `test_a_new_candidate_makes_a_decided_entry_due`,
   `test_an_unchanged_entry_and_a_third_invalid_reply_are_not_due`.
   Refactor: the due rule is one pure function.
7. **Gate and version.** Pure functions. Red: `test_gate_passes_at_exactly_both_bounds`,
   `test_gate_fails_on_13_wrong_79_percent_99_checked_or_no_required_link`,
   `test_linker_version_changes_with_each_input`. Refactor: one predicate per condition, listed in a tuple.
8. **`sample-key` and `eval`.** `eval` exits 0 on pass and 1 on fail, and writes the report in both cases.
   Red: `test_sample_key_writes_weighted_unlabelled_rows`, `test_sample_key_never_overwrites_a_file`,
   `test_eval_writes_counts_and_mistakes`,
   `test_eval_refuses_unlabelled_or_unknown_names_before_a_model_call` (exit 2).
   Refactor: separate key reading, scoring and report writing.
9. **`link`.** Check the approved version as "I4 in code" states. A 404 on write means that no row holds the text any
   more; count it and continue. A 409 means that the approval changed; stop. Print one JSON report: entries, due,
   decided, links, invalid, failed, gone and stop reason. Share one `StartPacer` between the threads. Check the
   Workers AI request rate limit with the `docs-lookup` skill before you set its interval.
   Red: `test_link_writes_confirmed_links_and_empty_decisions`,
   `test_link_with_an_unapproved_version_calls_no_model_and_writes_nothing`,
   `test_link_with_no_approved_version_says_so_and_exits_0`, `test_link_stops_on_quota`.
   Refactor: one handler for each entry outcome; the loop only dispatches.
10. **Bounded concurrency.** `link` decides the due entries in a thread pool of `LINK_CONCURRENCY` workers, because
    serial calls take about 10 hours for 10,000 entries. A stop error cancels the entries that have not started. Calls
    in flight finish and write. Tests use a fake chooser that counts the calls in flight, with a `threading.Barrier`
    that has a timeout. Red: `test_three_entries_are_in_flight_at_once_and_never_more`,
    `test_zero_concurrency_exits_2_before_a_call_and_a_quota_error_starts_no_new_entry`.
    Refactor: keep the pool in one runner, apart from the decision.
11. **`propose-private`.** Page all entries. Keep those with a `decided` decision of the approved version and no link. Send the
    `--top` texts with the highest service count to D1's naming model, 40 per call, with this new (unmeasured) system
    prompt: "You get numbered entries from lists of required documents of German public services. For each entry, give
    the short German name of the document the applicant must bring, when a private person or body can issue or write
    it (for example 'Wohnungsgeberbestätigung', 'Vollmacht', 'Arbeitgeberbescheinigung'). Use null for an application
    form, a general word, a fragment or anything else. Answer with JSON only: {\"<number>\": \"<name or null>\"}".
    Drop existing items. Group by name. TSV columns: `approved`, `name`, `mentions` (the sum of the service counts),
    `examples` (no tabs or newlines). `approved` is empty. Do not overwrite a file.
    Red: `test_propose_private_writes_grouped_names_by_mentions`,
    `test_propose_private_drops_existing_names_and_keeps_an_existing_file`.
    Refactor: separate selection, naming, grouping and TSV writing.
12. **`apply-private`.** The owner writes `yes` or `no` in `approved`. Validate the whole file first. Upsert `yes`
    rows through `PUT /` with `item_kind=document` and `keys=[]`, and print the refused names. The command links
    nothing. The next `items link` finds the new candidates and decides those entries again.
    Red: `test_apply_private_adds_only_the_approved_items`,
    `test_apply_private_rejects_a_bad_row_before_any_write`.
    Refactor: separate reading, validation and posting.
13. **Documents.** Write `docs/operations/linking.md` (commands, key format, labelling, gate, differences, the due
    rule, I4 and how to approve a version). Update the journey README and the ingest README. Add `probes/linking/pair.py`,
    which prints the figures of the intersection of the two result files, because `score.py` scores single models only.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Routes | `test_put_decision_replaces_links_and_stores_an_empty_decision` | `test_put_decision_refuses_without_writes` |
| Split | `test_each_alternative_brings_its_nearest_names` | `test_hyphenated_oder_is_not_split_and_an_empty_registry_stops_before_a_call` |
| Confirm | `test_confirmed_intersection_is_the_link` | `test_no_finder_link_means_no_confirmer_call` |
| Due rule | `test_a_new_candidate_makes_a_decided_entry_due` | `test_an_unchanged_entry_and_a_third_invalid_reply_are_not_due` |
| Concurrency | `test_three_entries_are_in_flight_at_once_and_never_more` | `test_zero_concurrency_exits_2_before_a_call_and_a_quota_error_starts_no_new_entry` |
| Gate | `test_gate_passes_at_exactly_both_bounds` | `test_gate_fails_on_13_wrong_79_percent_99_checked_or_no_required_link` |
| I4 | `test_link_writes_confirmed_links_and_empty_decisions` | `test_link_with_an_unapproved_version_calls_no_model_and_writes_nothing` |
| Second list | `test_apply_private_adds_only_the_approved_items` | `test_apply_private_rejects_a_bad_row_before_any_write` |
| Probe figures | `pair.py` prints 0 wrong and 21 of 25 found | A missing result file: it exits non-zero |

## Review gate

- The system prompt in the code equals `SYSTEM` of `probes/linking/run.py`.
- One route writes decisions and links, and it refuses an unapproved version.
- The diff holds no key file, no gate report, no TSV and no new PVOG quotation. Test entries are invented.
- No test reaches Cloudflare or production, and none reads `probe.env`.

## Out of scope

- Tables, item naming and entry storage (D1). Pages (D3). Translation and search (D4).
- The real key, its labels, the owner check, the gate run, the approval and the production linking run (L3).
- Workflows. No schedule runs these commands.

## Verification

```bash
# Run from the repository root.
./ci.sh
(cd apps/discovery-ingest && uv run python -m discovery_ingest items --help)
python3 .plans/regional-coverage/probes/linking/pair.py
git status --short
```

Expected: `./ci.sh` exits 0. The help lists `name`, `sample-key`, `eval`, `link`, `propose-private` and
`apply-private`. `pair.py` prints 0 wrong and 21 of 25 found. `git status` shows no key, report or TSV file.

## Refactor report

_<WHAT THE REFACTOR PASS CHANGED, OR "no refactor needed" WITH THE REASON>_

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`.
- Create the chapter branch with `git checkout -b feat/regional-coverage-d2`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch with `git merge --no-ff`.
