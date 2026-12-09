---
name: Chapter D1 - Operations docs
overview: "Updates the operator docs for the candidate view, document resolution, translation engines and locales, and adds this package to the plans index."
id: D1
depends_on: ["V5", "V6", "S2", "L4", "L5b", "L6", "K2", "K4"]
touches: ["docs/operations/candidate-view.md", "docs/operations/document-resolution.md", "docs/operations/translation-engines.md", "docs/operations/locales.md", ".plans/README.md"]
execution: chapter-implementer
isProject: false
---

# D1 - Operations docs

**Depends on:** V5, V6, S2, L4, L5b, L6, K2, K4 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After D1, the four operator docs describe the shipped behavior. `candidate-view.md` covers the shared card kit and the inline text. `document-resolution.md` covers the document detail fields, the related section, the summary ladder, and `resolution_group_threshold`. `translation-engines.md` covers the inline columns and the document unit. `locales.md` covers the disclaimer and `text_locale`. `.plans/README.md` gets an index entry for this package.

## Read first

- [00-architecture.md](../00-architecture.md): the invariants and the API contract.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- `apps/api/app/config.py` for the setting names. `resolution_group_threshold` is at line 222 of that file at the time of writing. Check it again.

## Coordination scope

**Edit:**

- `docs/operations/candidate-view.md`
- `docs/operations/document-resolution.md`
- `docs/operations/translation-engines.md`
- `docs/operations/locales.md`
- `.plans/README.md` (one index entry for `document-view/`)

**Do not edit:** any code, any test, any other chapter.

## Work items

No TDD loop applies. This is a docs-only change (C-13).

1. Read each doc. Replace the parts that describe removed behavior: the popover, the per-item machine note and the requirements section.
2. Add the new behavior: the related section, the summary ladder, the `text_locale` contract, the disclaimer, and the page-level categories.
3. State each setting by its exact name, as `config.py` defines it.
4. Add the index entry to `.plans/README.md` with a link to `document-view/00-architecture.md` and `document-view/01-rollout.md`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Links | Every relative link in the four docs and the README resolves. | A link to a removed file or component fails the check. |
| Removed names | No doc names `TranslationPopover` or the removed machine-note keys as current behavior. | `grep -rn "TranslationPopover\|machine_note\|document_stale" docs .plans/README.md` returns no hits. |

## Review gate

- The link check passes.
- The removed-name check returns no hits.
- Each setting name matches `config.py`.

## Out of scope

- Writing new operator runbooks. The package adds none.
- The production runs in P1.

## Verification

```bash
# Run from the repository root of the chapter worktree.
grep -rn "TranslationPopover\|machine_note\|document_stale" docs .plans/README.md || echo "no hits"
grep -n "resolution_group_threshold" apps/api/app/config.py
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the grep prints "no hits", the setting is found in `config.py`, and the gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-d1` on branch `feat/document-view-d1` from the loop head.
- Commit the doc changes, then run the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- Use the commit subject `docs(plans): index the document view package` for the README entry and `docs: update operator docs for document view` for the operator docs, or one `docs` commit if the chief prefers.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
