---
name: Chapter L5e - Remove the popover's i18n keys
overview: "Removes the two translation keys that only the popover used, from the fallback bundles and from the API seed mirror, in one change, so the parity test still holds."
id: L5e
depends_on: ["L5b"]
touches: ["apps/web/src/i18n/fallback/", "apps/api/scripts/seed_data/translations/"]
execution: chapter-implementer
isProject: false
---

# L5e - Remove the popover's i18n keys

**Depends on:** L5b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After L5b, `documents.translation_open` and `documents.translation_error` have no caller. They remain in all seven fallback bundles. After L5e, both keys are gone from the fallback bundles and from the API seed mirror, in one change.

## Read first

- `apps/web/src/i18n/fallback/`: the seven bundles and `fallback.test.ts`. The test requires each bundle to be byte-equal with its seed file.
- `apps/api/scripts/seed_data/translations/*.json`: the seed mirror. It is in the API tree, but this chapter edits only the data files there.
- [00-architecture.md](../00-architecture.md): C-6, the shared merge file rule for the fallback bundles.

## Coordination scope

**Edit:** the seven fallback bundles and the matching seed mirror files, nothing else.

**Do not edit:** any Python or TypeScript code. The API tests and the web code stay as they are.

**Order:** V5 also touches `apps/web/src/i18n/fallback/`. Integrate L5e before V5 starts, or V5 rebases on L5e.

## Work items

1. **Loop 1: the keys are gone from every mirror.**
   - Red, happy: `test_popover_keys_absent_from_every_bundle` asserts that `documents.translation_open` and `documents.translation_error` are absent in all seven fallback bundles and in every seed file.
   - Red, negative: `test_no_production_code_uses_popover_keys` asserts that no file under `apps/web/src` references either key. This guard passes before the change, because L5b left no caller. Prove it with a mutation check instead: a temporary reference to either key in production code must make it fail. Revert the mutation before committing.
   - Green: remove both keys from every fallback bundle and every seed file, so the byte-equality test still holds.
   - Refactor: no code to refactor. Confirm the parity test and `fallback.test.ts` both pass.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Keys | `test_popover_keys_absent_from_every_bundle` | `test_no_production_code_uses_popover_keys` |

## Review gate

- The seven fallback bundles and the seed mirror are byte-equal, as `fallback.test.ts` requires.
- No production code references either key.

## Verification

```bash
cd apps/web && npx vitest run src/i18n
cd apps/api && uv run pytest tests -k translation --no-cov
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow runs pass. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. Expected: no refactor needed, because the change is data only._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l5e` on branch `feat/document-view-l5e` from the loop head.
- Commit the red tests first, then the green change.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
