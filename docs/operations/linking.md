# Linking entries to documents

The linker reads the entry texts of the registry (the German names of required documents). For each entry it
proposes the registry documents that the entry asks for. A link is kept only when two models both name it. The
results are stored as decisions with their links.

This page covers the commands, the key file, the gate, the due rule, and how the owner approves a linker version.
The probe and its results are in `.plans/regional-coverage/probes/linking/`.

## Commands

All commands run from `apps/discovery-ingest` with `python -m discovery_ingest items <command>`. They read the API
with the machine key, and they call Workers AI with the Cloudflare variables. Exit 2 means a usage or refusal error,
before any model call.

| Command | Writes | Calls Workers AI |
| --- | --- | --- |
| `sample-key --out F [--size 400] [--seed 7]` | a new key file | embeddings |
| `eval --key F [--report R]` | the gate report | embeddings, finder, confirmer |
| `link [--max-entries N] [--concurrency N]` | decisions and links | embeddings, finder, confirmer |
| `propose-private --out F [--top 500]` | a new TSV | naming model |
| `apply-private --file F` | document items | none |

- `sample-key` draws distinct entry texts, weighted by their service count, with the seed. It writes one row per text
  with no label. It never overwrites a file.
- `eval` checks the key before any model call. It refuses an unlabelled row, and a required or acceptable name that is
  no registry document. It prints the linker version, the figures and `passed`. It exits 0 on pass, 1 on fail, and
  it writes the report in both cases. The default report is `~/redtape-probes/regional-coverage/linking/gate-report.json`.
- `link` reads the approved linker version from the first page of the entries. When none is approved, it prints
  `skipped: no approved linker version` and exits 0. When the approved version differs from this code, it exits 1
  before any model call. A run prints one JSON report: `entries`, `due`, `decided`, `links`, `invalid`, `failed`,
  `gone` and `stop_reason`. It exits 1 on a stop error (`quota exceeded`, `auth refused`, `model request failed`,
  `approval changed`).
- `propose-private` names the private candidates. These are decided entries of the approved version with no link. It
  names the `--top` texts with the highest service count, forty per call, and drops names that the registry already
  holds (in any case). It writes one row per name with an empty `approved` column. It never overwrites a file.
- `apply-private` reads the reviewed TSV. It checks every row before any write: `approved` is `yes`, `no` or empty,
  and each `yes` row has a valid name. Then it puts the `yes` rows as document items with no keys, and prints the
  names that the registry refused. It links nothing. The next `link` run decides those entries again.

## Key file

The key is a JSON Lines file, one row per entry. Keep it outside the repository, in
`~/redtape-probes/regional-coverage/linking/`. The repository does not hold a key, a report or a TSV.

```json
{"n": 0, "entry": "Dokument A oder Dokument B", "offered": ["Dokument A"], "required": null, "acceptable": [], "checked_by_owner": false}
```

- `offered` holds the names that retrieval offered when the key was drawn.
- `required` holds the registry names that the entry asks for. `null` means not labelled. An empty list means that the
  entry asks for no document.
- `acceptable` holds names that a person would also accept. A link to an acceptable name is not wrong.
- `checked_by_owner` is `true` for a row that the owner has checked.

### Labelling

A person labels every row before `eval` runs. Use the match rule of the linker prompt: an entry matches a document only
when it names the document or a synonym. An application form, a general word or a related topic is not a match. Do not
use the finder or the confirmer output as a label. The owner then checks at least 100 rows: first every row with a
link, then random others. Set `checked_by_owner` on each checked row.

If the pipeline changes after someone reads the mistakes, draw a new key with another seed.

## The gate

`R` is the required names of a row, `A` the acceptable names, and `C` the names the pipeline links.

- **Wrong links:** the sum of `|C − (R ∪ A)|` over all rows, divided by the number of entries. At most 3 percent.
- **Found links:** the sum of `|C ∩ R|`, divided by the sum of `|R|`. At least 80 percent. A key with no required name
  fails.
- **Size and checks:** at least 400 entries, and at least 100 rows with `checked_by_owner`.

The gate uses integers. For 400 entries, at most 12 wrong links pass, and 13 fail.

The gate differs from `probes/linking/score.py` in these ways:

- `score.py` prints wrong links as a count. The gate divides the count of links by the number of entries.
- `score.py` scores one model. The gate scores the split, the retrieval, the finder and the confirmer together.
- The probe key held positions in the offered list, so retrieval misses were invisible. The new key holds names. A
  required name that retrieval misses counts as not found.
- A number outside the offered list counts as wrong in `score.py`. The pipeline drops it.
- Both count the required links of an invalid reply as not found. `score.py` precision is not part of the gate.

The gate report holds `linker_version`, the three models (finder, confirmer and embedding), `key_sha256`, `entries`,
`checked_by_owner`, `wrong_links`, `required_links`, `found_links`, `invalid_replies`, `mistakes` and `passed`. No
other command reads it.

## Linker version

The linker version is `link-` and twelve hexadecimal digits of a SHA-256 over the three models, `top_k`, the split
pattern, the system prompt, the user template and the two token limits. A change to any of them gives a new version.
Run `eval` again for the new version before it is approved.

## The due rule

An entry is due when it has no decision, when its decision was made with another linker version, or with another list
of candidate ids. An invalid reply is due again while it has fewer than three attempts for the same inputs. When the
inputs change, the attempts start again at one. A new registry document changes the candidate list, so a decided
entry becomes due again. The next `link` run decides it.

## Approve a linker version (I4)

The API reads the setting `APPROVED_LINKER_VERSION`. Its default is unset, and no file in the repository sets it. The
owner sets it only for a version that passed `eval`.

1. Run `eval` for the current code. Check that `passed` is `true` and that `linker_version` is the one to approve.
2. Set `APPROVED_LINKER_VERSION` to that version in the API environment, and restart the API.
3. Run `link`. The decision route accepts only that version. It refuses every other version with 409.

When the approval changes during a run, the next write returns 409, and the run stops with `approval changed`.

## Operations notes

- `link` decides entries in a pool of `LINK_CONCURRENCY` workers (default 8). A stop error starts no further entry.
  Calls in flight finish and write.
- All chat calls share one start pacer, at 3 seconds between starts. The value follows the Workers AI limit of 20
  requests per minute per model for paid models. The limits page (read 2026-12-31, page date 2026-12-11) does not
  say which models count as paid. Check the page before you change the interval:
  https://developers.cloudflare.com/workers-ai/platform/limits/.
- Run one `link` at a time. Two runs can decide the same entry. The decision write keys on the text hash, so the last
  write wins and its links replace the earlier ones, with no duplicate row. The `attempts` count can then be lower than
  the number of tries, so an invalid entry can take more than three tries.
- A retryable failure waits 3 seconds, then 6 seconds, before its next try. When the third try fails too, the run
  stops. A failure that is not retryable makes the reply invalid, and the run goes on. A quota error and an auth error
  also stop the run.
- The models are set by `LINK_FINDER_MODEL`, `LINK_CONFIRM_MODEL` and `LINK_EMBEDDING_MODEL`. Each change gives a new
  linker version.
