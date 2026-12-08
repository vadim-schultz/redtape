# Document resolution - architecture

Resolve candidates into documents, so the public list shows one entry for each document type instead of one entry for each wording.

## Purpose

The public `/documents` list reads `GET /api/v1/candidates`. A candidate is one document name in one jurisdiction. Institutions word the same document in different ways, so one document appears many times in the list.

This work package adds a resolution step. The step groups candidates into documents. The public list then shows documents. Candidates stay as the building blocks behind them.

The accepted plan is kept in [plan.md](plan.md). Its decisions, D-1 to D-14, and its open questions, O-1 to O-7, are in [gaps-and-decisions.md](gaps-and-decisions.md).

Out of scope (D-14): a knowledge graph, person-level resolution, ontology learning, a review interface, changes to `llm_extract`, retiring `/candidates`, and populating `document_requirement`.

The design relies on these facts. They were checked in the code at `main` commit `e8da0bf6`, dated 2026-12-07.

- `GET /api/v1/documents` reads the `document` table, which is empty. The web list reads `GET /api/v1/candidates`.
- `candidate_embedding` holds one `HALFVEC(1024)` row for each candidate and locale. It has an HNSW cosine index. The embedded text is the title plus up to four mention excerpts.
- `Category` is the topic tree. It answers "which area of life". It does not identify a document.
- `LeasedQueue` is generic over the work-task tables.

## Invariants

| ID | Invariant and its check |
| --- | --- |
| I1 | Every document-like candidate is in exactly one live document. A sentence fragment (a clause that names no document type) is in none and stays a candidate (D-15). Check: `document_member.candidate_id` is the primary key. D13 counts orphans among document-like candidates and expects 0. |
| I2 | A one-member document shows the same card as its candidate. Check: `test_singleton_document_card_equals_candidate_card` in D8. D13 samples 200 cards. |
| I3 | A document id never changes meaning. A merge tombstones the loser and redirects. Check: D4 and D9 tests. A merge target must be live, so no cycles form. |
| I4 | Aliases never enter candidate search text or embeddings. Check: the D10 test shows that `search/domain/text.build` is unchanged and that an alias leaves `content_hash` equal. |
| I5 | The `llm_extract` schema, its prompt and `DISCOVERY_LLM_MODEL` do not change. Check: the review gate of every chapter. |
| I6 | The `/api/v1/candidates` contract does not change. The OpenAPI diff is additive. The web default stays `candidates`. Check: the OpenAPI export diff in D8 to D10, and the D11 default test. |
| I7 | Confidence stays in [0, 1]. The discount never raises it. A singleton discount is the identity. Check: the D2 property tests. |
| I8 | LLM calls happen only in the ambiguous band, inside the neuron ledger. No Azure. Each run records its neurons. Database growth stays below `DB_SOFT_LIMIT_BYTES` with a margin. Check: the D6 budget test and the D13 report. |
| I9 | The feature follows the layer guards. Services, repositories and domain do not import Litestar. `LITESTAR_HUBS` does not grow. Public symbols have docstrings. Types are strict, with no `Any`. A closed outcome set is a discriminated union. Check: `tests/test_architecture.py`, `ruff check` and `mypy`. |
| I10 | Every chapter passes `./ci.sh` in its own worktree. Chapters never push. No lock file changes. Installs use the public registries. Check: the per-chapter gate. |
| I11 | Production reads and runs (D0, D7, D13, D14 and R1) belong to the chief of staff. The probe environment is sourced inside the one command that needs it, and no value is printed. Check: the chapter scope. |
| I12 | A re-run is idempotent. The same inputs and `algorithm_version` give no new rows. Check: the D4 test. |

## Decided

The decision IDs refer to [gaps-and-decisions.md](gaps-and-decisions.md). This section gives the design that the chapters implement.

### Data model

| Table | Purpose |
| --- | --- |
| `document` (extended) | New nullable or defaulted columns: `group_id`, `merged_into_id`, `resolution_confidence` (0 to 1, default 1), `origin` (`suggestion` or `resolved`) and `representative_candidate_id`. Existing code keeps working. |
| `document_member` | `candidate_id` is the primary key, so each candidate belongs to one document. Also `document_id`, `confidence`, `method`, `run_id` and `decided_at`. |
| `document_alias` | `(document_id, locale, text, normalized_text, source, confidence)`. Unique per `(document_id, locale, normalized_text)`. |
| `document_group` | `code` (kebab case) and `label_i18n`. A group is never empty, and it never has one member. |
| `resolution_run` | `algorithm_version`, `calibration_version`, `params`, counts and status. |
| `resolution_decision` | Append-only record for each candidate and run: outcome, raw score, confidence, evidence (JSONB) and an optional adjudication (model, prompt version and verdict). |
| `resolution_task` | Dedicated leased queue with the same columns as `EmbeddingTask`, plus `kind` (`candidate` or `group`). One open task for each `(candidate_id, kind)`. |

All new tables are small. D0 measures the headroom against `DB_SOFT_LIMIT_BYTES`.

### Pipeline

```text
candidate (new, or text_hash changed)
  -> normalize name                          domain, pure
  -> retrieve: exact alias hit
               + k nearest assigned members by candidate_embedding (locale de)
  -> evidence per (candidate, document):     alias, title cosine, best-member cosine,
               category agreement, edge-neighborhood Jaccard, jurisdiction, URL overlap
  -> raw score; cannot-link pairs score 0
  -> band
       >= accept   : join the document            (auto)
       <  floor    : new singleton document       (auto)
       in between  : closed-set LLM check         (worker, at most 5 documents or "none")
  -> calibrate raw score -> assignment confidence
  -> apply: join, create, or merge documents (tombstone and redirect)
  -> recompute document resolution_confidence, scope (LCA), representative and aliases
```

Rules that keep the pipeline safe without reviewers:

- No orphans. Every candidate ends in exactly one document. A candidate with no match becomes a singleton document.
- The floor and accept thresholds come from the gold set (D0 and D7). Below the floor, the pipeline proposes no merge.
- Hysteresis. A candidate moves to another document only when the new confidence beats the old one by a margin.
- Determinism. The same inputs and `algorithm_version` give the same assignments. A re-run creates no rows.
- No new vector table in version 1. Retrieval uses the existing `candidate_embedding` rows and the HNSW index. The exact scan in `search/repositories/vector_scan.py` serves small sets.

### Confidence

```text
resolution_confidence(document) = mean of member assignment confidences, weighted by mention_count
                                  (a singleton is 1.0)
document.confidence = best category score over members      (same "selected codes, else overall" rule)
                      x resolution_confidence
```

`score`, ordering and `rating` follow without new weights, so the unified rating keeps working. The discount never raises a confidence.

Parity rule (I2): a document with one member shows exactly the card that its candidate shows today. The members endpoint shows each member's own confidence, so a wrongly absorbed candidate stays findable.

### API and web

- `GET /api/v1/documents` returns cards with the fields that the web list uses: rating, confidence, categories, flags, translation summary and `group`. It takes the same list-query contract as candidates: `q`, `sort_by`, `filter[category]` and paging.
- `GET /api/v1/documents/{id}` adds ingress and egress lifted to documents, sources, screenshots from the representative, aliases and the group.
- `GET /api/v1/documents/{id}/members` lists the candidates behind a document, with each candidate's confidence and method.
- A tombstoned id returns a redirect to its survivor in one hop.
- `/api/v1/candidates/*` does not change. The web reads documents only when the build variable `VITE_DOCUMENTS_SOURCE` is `resolved`. The default stays `candidates` until D14.

## Open

The open questions O-1 to O-7 are in [gaps-and-decisions.md](gaps-and-decisions.md). Two of them shape the design. O-2 decides whether title-only vectors are needed. D0 answers it. O-5 sets the cutover thresholds, which D0 informs.
