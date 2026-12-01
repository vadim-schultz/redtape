# Discovery stabilisation - architecture

This work package removes a dead pipeline stage, shrinks the embedding batch, enables all translation locales, makes the cookie-banner handling more robust, and turns on hybrid search.

## Purpose

After the first live LLM pass on 2026-11-30, the discovery flow showed five problems:

- The `extract_page` stage is dead. No host extractors are registered, so no task is ever created.
- Embedding batches of 50 texts failed with Cloudflare error 3030 ("input too big"). Batches of 20 succeeded.
- Only the Turkish and Ukrainian translation locales are active. The code default already lists all six target locales.
- Screenshots still show cookie and consent banners on some pages. The current handling hides a fixed list of banners and clicks a fixed list of accept buttons. It does not wait for late banners, and it matches button text only in English and German.
- Semantic search is off in production. Every search response reports `search_mode: keyword`, so queries with no keyword match return nothing.

This package covers those five items. It does not cover:

- The screenshot sweep, which queues captures for pages that robots.txt disallows. This is an open decision in `gaps-and-decisions.md`.
- Translation spend beyond the Azure cap. The Azure S1 price is not verified, so the locale chapter waits for the owner's decision.
- The stale `DISCOVERY_EXTRACT_SCHEDULE` repository variable. This is also an open decision.

## Invariants

| ID | Invariant | Check that enforces it |
| --- | --- | --- |
| INV-1 | No stage reads or writes `extract_page` after chapter C1. | Flow topology test in chapter C1, and a drain test that asserts no `extract_page` task is created. |
| INV-2 | An embedding request carries at most 20 texts, in code and in the scheduled workflow. | Embedding batch test in chapter C2, and the workflow default test. |
| INV-3 | Azure character use stays within the monthly ledger cap. | Existing ledger check, unchanged. Chapter C3 requires the owner to confirm the cap before it runs. |
| INV-4 | The screenshot path never sends a banner-clicking script to a page that robots.txt disallows. | Existing robots check, unchanged. Chapter C4 does not touch it. |
| INV-5 | Hybrid search returns a vector leg only when a query vector exists. | Existing search fallback tests, run in chapter C5 before the production switch. |

## Decided

- The `extract_page` value stays in the database enum. Dropping an enum value needs a type rebuild, and the historical rows must still load. Chapter C1 removes the stage, the worker and the enqueue path, and leaves the enum alone.
- Embedding batches are capped at 20 texts. The cap applies to the code default and to the scheduled workflow. Other drains keep their own batch sizes.
- Banner handling stays on the screenshot path only. The text path already removes cookie and consent widgets in `clean_dom`.
- The test-driven loop applies to chapters C1, C2 and C4, which change behavior. Chapters C3 and C5 change configuration and documentation. They use document checks instead, as the rules allow for config and docs work.

## Open

The open questions and their defaults are in `gaps-and-decisions.md`.
