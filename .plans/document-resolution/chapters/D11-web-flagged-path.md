---
name: Chapter D11 - web flagged resolved read path
overview: "Adds one source selector to the web documents feature, so that the list reads /api/v1/documents only when VITE_DOCUMENTS_SOURCE is resolved, and reads /api/v1/candidates otherwise."
id: D11
depends_on: [D10]
touches:
  - apps/web/src/features/documents/
  - apps/web/src/vite-env.d.ts
  - apps/web/src/features/candidates/
execution: chapter-implementer
isProject: false
---

# D11 - web flagged resolved read path

**Depends on:** D10 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D11, the web reads `/api/v1/documents` when `VITE_DOCUMENTS_SOURCE` is `resolved`. It reads `/api/v1/candidates` in every other case, including when the variable is unset. An unknown value fails at config parse.

## Read first

- 00-architecture.md: Decided, API and web. Read invariant I6 and decision D-13.
- 01-rollout.md: Loop settings and the per-chapter gate.
- `apps/web/src/features/documents/services/documentsApi.ts` and `apps/web/src/features/documents/services/documentMapper.ts`. The source selector changes them.

## Coordination scope

**Edit:**

- `apps/web/src/features/documents/` (the API client, the mapper, the components and the tests)
- `apps/web/src/vite-env.d.ts`: the type of `VITE_DOCUMENTS_SOURCE`
- `apps/web/src/features/candidates/`: only when the detail link needs it

**Do not edit:**

- `apps/api/` and `apps/discovery-ingest/`.

## Work items

1. **Loop 1: source selector.**
   - Red, happy: `renders cards from /api/v1/documents and links to /documents/:id when the source is resolved`.
   - Red, negative: `still calls /api/v1/candidates when the flag is unset`. This test is the regression guard.
   - Green: `documentsApi.ts` and `documentMapper.ts` pick the source through one selector. The selector reads `VITE_DOCUMENTS_SOURCE`.
   - Refactor: remove the flag branching from the components. Only the selector reads the variable.
2. **Loop 2: config, detail and badge.**
   - Red, happy: `shows group and variants on the detail page`.
   - Red, negative: `rejects an unknown VITE_DOCUMENTS_SOURCE value at config parse`.
   - Green: type the variable in `vite-env.d.ts`. The config parser accepts `candidates` and `resolved` only. The rating badge reads the discounted confidence from the card.
   - Refactor: keep the parser and the selector in one module.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Source | `renders cards from /api/v1/documents and links to /documents/:id when the source is resolved` | `still calls /api/v1/candidates when the flag is unset` |
| Config and detail | `shows group and variants on the detail page` | `rejects an unknown VITE_DOCUMENTS_SOURCE value at config parse` |

## Review gate

- With the variable unset, the web calls `/api/v1/candidates` only.
- No component reads `VITE_DOCUMENTS_SOURCE` directly.
- `npm run lint`, `npm run format:check`, `npm run typecheck` and `npm test` pass.
- `./ci.sh` exits 0.

## Out of scope

- Changing the value of the variable. D14 owns the flip.
- The API. D8 to D10 own it.

## Verification

```bash
# Run from the repository root.
(cd apps/web && npx vitest run src/features/documents)
(cd apps/web && npm run typecheck)
./ci.sh
```

Expected: the document tests pass. The typecheck exits 0. `./ci.sh` exits 0.

## Refactor report

_To be written by the implementer. State what the refactor pass changed, or "no refactor needed" with the reason._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/document-resolution-d11`.
- Commit the red tests first, then the green change.
- Run the local gate on the chapter branch, with the loop branch merged in. It passes when `./ci.sh` exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
