# Hybrid search: the production switch and rollback

Hybrid search adds a vector leg to the candidate search. The vector leg finds candidates whose meaning matches the
query, even when no keyword matches. The keyword leg is unchanged. The two legs are fused with Reciprocal Rank Fusion.

The switch is one API variable. Its default is `false`, which keeps keyword-only search. The owner sets the value on the
`redtape-api` service on Render. No code change is needed.

Related: [translation-engines.md](translation-engines.md) (the shared neuron ledger).

## Switch on

1. On Render, open the `redtape-api` service and set `SEARCH_HYBRID_ENABLED` to `true`.
2. Let the service redeploy. Wait until the new instance serves requests.
3. Run the verification below. Record the `search_mode` value and one `similarity` value in the run ledger.

## Verify

```bash
curl -sS -G "$DISCOVERY_API_URL/api/v1/candidates/" \
  --data-urlencode "q=Gewerbe anmelden" \
  --data-urlencode "limit=3"
```

The response is a list with two fields that matter here:

| Field | Where | Expected after the switch |
| --- | --- | --- |
| `search_mode` | Top level of the list | `"hybrid"`. A `"keyword"` value means the vector leg did not run. |
| `similarity` | Each item | A number from 0 to 1 for an item that has a vector hit. `null` for an item that has none. |

The query `Gewerbe anmelden` must return at least one item. If `search_mode` is `"keyword"` after the switch, roll back
and record the reason in the run ledger.

The `search_mode` field has three values:

| Value | Meaning |
| --- | --- |
| `browse` | The request has no query. |
| `hybrid` | The keyword and vector legs both ran, and their results are fused. |
| `keyword` | Keyword search alone answers. With the switch off, the legacy title match runs. With the switch on, full-text search runs when no query vector exists. |

## Variables

These variables are read by the API. Each has a default in `apps/api/app/config.py`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SEARCH_HYBRID_ENABLED` | `false` | Turns on the vector leg. Off keeps keyword-only search. |
| `SEARCH_MIN_SIMILARITY` | `0.3` | The lowest cosine similarity that a vector hit may have. Set by the search evaluation. |
| `SEARCH_TOP_N` | `50` | The number of candidates that each leg returns. |
| `SEARCH_FUSED_TOP_K` | `100` | The number of candidates kept after the two legs are fused. |
| `RRF_K` | `60` | The constant `k` in the fusion score `1 / (k + rank)`. |
| `QUERY_EMBED_TIMEOUT_S` | `1.2` | The time limit for embedding one query. On expiry, the search answers with keyword results. |
| `QUERY_EMBED_CACHE_SIZE` | `512` | The number of query vectors kept in memory. `0` turns the cache off. |
| `QUERY_EMBED_NEURONS` | `0.1` | The neurons reserved on the shared ledger for each uncached query embedding. |
| `QUERY_EMBED_BREAKER_FAILURES` | `3` | The number of consecutive embedding misses that open the circuit breaker. |
| `QUERY_EMBED_BREAKER_COOLDOWN_S` | `30` | The seconds the open breaker skips the embedder before it lets one probe through. |

The switch changes only `SEARCH_HYBRID_ENABLED`. Do not change the other variables with it. The embedding model is
`@cf/qwen/qwen3-embedding-0.6b`. Documents and queries must use the same model.

## Failure behaviour

A query never fails because of the vector leg. The search answers with keyword results in each of these cases:

- The neuron reservation is refused, because the shared ledger has no neurons left for the day.
- The embedder does not answer within `QUERY_EMBED_TIMEOUT_S`.
- The embedder fails, and the breaker opens after `QUERY_EMBED_BREAKER_FAILURES` misses. The breaker skips the embedder
  for `QUERY_EMBED_BREAKER_COOLDOWN_S` seconds, then lets one probe through.

In each case, `search_mode` is `"keyword"`. Each uncached query embedding reserves `QUERY_EMBED_NEURONS` on the ledger
before the call. The ledger is the same daily neuron ledger that extraction and embedding use.

## Rollback

1. On Render, set `SEARCH_HYBRID_ENABLED` to `false` on the `redtape-api` service.
2. Let the service redeploy.
3. Run the verification command. `search_mode` must be `"keyword"`.
4. Record the rollback and its reason in the run ledger.

Rollback needs no data change. The vector column stays in place, and the switch off restores the legacy title match that
ran before the switch.
