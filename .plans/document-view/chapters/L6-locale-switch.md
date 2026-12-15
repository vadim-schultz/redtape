---
name: Chapter L6 - Locale-switch completeness
overview: "Adds the locale to the document detail query key, and an architecture test that fails when a locale-sending query has no locale in its key."
id: L6
depends_on: ["V5", "L5b"]
touches: ["apps/web/src/app/queryKeys.ts", "apps/web/src/architecture.test.ts", "apps/web/src/features/documents/hooks/useDocumentDetailQuery.ts", "apps/web/src/features/candidates/hooks/", "apps/web/src/features/auth/hooks/useMe.ts", "apps/web/src/features/suggestions/hooks/useSuggestionDetailQuery.ts"]
execution: chapter-implementer
isProject: false
---

# L6 - Locale-switch completeness

**Depends on:** V5, L5b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After L6, `queryKeys.documents.detail` takes the locale, so a cached entry in another language is never shown after a switch (I3). An architecture test fails whenever a query whose service sends a locale has no locale in its key. The seven-locale manual check is part of the gate, and it is recorded as "not verified" if the owner does not run it (O-4).

## Read first

- [00-architecture.md](../00-architecture.md): I3.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- `apps/web/CLAUDE.md`: the rules for query keys and hooks.

## Coordination scope

**Edit:**

- `apps/web/src/app/queryKeys.ts` (the document detail key takes the locale)
- `apps/web/src/architecture.test.ts` (the new locale-key check)
- `apps/web/src/features/documents/hooks/useDocumentDetailQuery.ts` (passes the locale into the key)
- `apps/web/src/features/candidates/hooks/` (the candidate detail hook passes the locale into its key, if it does not already)

**Do not edit:**

- The API.
- The i18n bundles.

## Work items

1. **Loop 1: the key.**
   - Red, happy: `test_documents_detail_key_includes_the_locale` asserts that the document detail key holds the locale.
   - Red, negative: `test_architecture_fails_when_a_locale_query_key_omits_the_locale` asserts that a fixture query with a locale and no locale in its key fails the architecture check.
   - Green: add the locale to the key. Update the hook. Add the architecture check, which scans the query services for a locale parameter.
   - Refactor: one key factory per entity, `withLocale(key, locale)`. Walk the audit over `queryKeys.ts`.
2. **Loop 2: no stale language after a switch.**
   - Red, happy partner (added at conversion): `test_same_locale_reuses_the_cached_detail` asserts that a second visit in the same locale reuses the cache. This partner is not in the plan.
   - Red, negative: `test_switching_locale_shows_no_stale_language_content` asserts that after a switch, the page shows only the new locale's text.
   - Green: the switch changes the key, so the cached entry of the other locale is not read.
   - Refactor: no branch in the hook for the switch. The key does the work.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Key | `test_documents_detail_key_includes_the_locale` | `test_architecture_fails_when_a_locale_query_key_omits_the_locale` |
| Switch | `test_same_locale_reuses_the_cached_detail` (partner, added at conversion) | `test_switching_locale_shows_no_stale_language_content` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The architecture check passes on the whole web tree.
- The manual seven-locale check is recorded by the owner, or as "not verified" (O-4).

## Out of scope

- The API cache headers.
- Translation content: L1 to L5b.

## Verification

```bash
cd apps/web && npx vitest run src/architecture.test.ts src/features/documents src/features/candidates
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

Manual check, after the gate. The owner switches each of the seven locales on the list, a candidate page and a document page. The expected result: no German or English text remains, except the disclaimer wording, quoted official text, and untranslated fallbacks marked by `lang`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l6` on branch `feat/document-view-l6` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
