# Discovery stabilisation - gaps and decisions

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| DEC-1 | Remove the `extract_page` stage from the flow and the worker. Keep the enum value in the database. | No host extractors are registered, so the stage never receives tasks. Dropping an enum value needs a type rebuild. | C1 |
| DEC-2 | Cap embedding batches at 20 texts, in code and in the scheduled workflow. | Batches of 50 failed with Cloudflare error 3030 ("input too big"). Batches of 20 succeeded in the live check of 2026-11-30. | C2 |
| DEC-3 | Keep banner handling on the screenshot path only. | The text path already removes cookie and consent widgets in `clean_dom`. | C4 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| OPEN-1 | Answered on 1 December 2026: use up the Azure allowance first, then continue with the Workers AI `llm` engine. Status: Azure run in progress; Render variable not yet changed. Enable all six translation locales on Render (`en tr ru uk pl ro`)? Six locales multiply the Azure character use. The Azure F0 allowance is 2 million characters a month, and the ledger cap is 1.9 million. The S1 price is not verified. The flow reports 9,515 ready card translations, but the translation summary reports 3,775 pending for `tr` and `uk` only. The two figures need reconciling. | Owner | C3 | Keep `tr` and `uk`. |
| OPEN-2 | Answered on 1 December 2026: the Workers AI `llm` engine after the Azure allowance is used up. Question: which Azure plan should carry the extra locales: S1 pay-as-you-go, or the Workers AI `llm` engine for the tail locales? The `llm` engine is cheaper, but its translation quality has not been measured against Azure in this repository. | Owner | C3 | Azure only, with the current cap. |
| OPEN-3 | Answered on 1 December 2026: the canary set is the 15 source pages in chapter C4 (baseline: 5 of 15 show a leftover banner). Question: which banner strategy should chapter C4 implement? The recommended set is: a larger CMP list, a short wait for late banners, removal of fixed-position overlays that carry consent text, and button matching in all seven site languages. The alternative is a rejection-first strategy. | Owner | C4 | The recommended set, with a leftover target of at most 5 percent of canary pages. The 5 percent is a proposal; the owner sets the number. |
| OPEN-4 | Answered on 1 December 2026: turn it on. Status: local tests pass; the owner sets `SEARCH_HYBRID_ENABLED=true` on Render. Question: switch hybrid search on in production (`SEARCH_HYBRID_ENABLED=true` on the API service on Render)? The switch is one variable. The rollback is setting it back to `false`. | Owner | C5 (switch step) | Keep it off until C5 passes. Status: `SEARCH_HYBRID_ENABLED` is set to `false` on Render. |
| OPEN-5 | Answered on 1 December 2026: yes, check robots.txt before collecting evidence. Done on branch `fix/discovery-sweep-robots` (500334b8). Question: should the screenshot sweep skip URLs that robots.txt disallows? In one overnight run, 77 of 100 claimed captures failed this way. The sweep runs before the drain checks robots.txt, so the claims are wasted. This item is not in the five items of this package. | Owner | None yet. A chapter C7 would block the release. | Add a chapter C7 before the release. |
| OPEN-6 | Resolved on 1 December 2026: the owner deleted the repository variable `DISCOVERY_EXTRACT_SCHEDULE`. | Owner | None | Nothing to do. |
| OPEN-7 | Clean up the 743 failed LLM tasks from the Qwen era? They are superseded and no longer claimable by the current key. | Owner | None | Leave them as they are. |
| OPEN-8 | Review a sample of llama-3.3-70b extractions before any candidate is emitted. Recall is 0.38, and about a quarter of its quotes are not in the source text. | Owner | Emit (not in this package) | No emit until the review is done. |
| OPEN-9 | Accept the 553 failed render tasks as final? Most failed on robots.txt disallows or on permanent errors. | Owner | None | Accept them. |
| OPEN-10 | Retry the 64 transient fetch failures after 11:11 UTC on 1 December, with the requeue route? The route returns only transient failures that are older than 24 hours. The LLM failures have no failure class, so the route never returns them. | Operator | None | Run the route after 11:11 UTC. |
