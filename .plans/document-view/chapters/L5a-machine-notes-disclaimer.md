---
name: Chapter L5a - Machine notes out, disclaimer in
overview: "Removes the per-item machine and stale notes, and shows one disclaimer in the app for machine-translated locales."
id: L5a
depends_on: ["V4"]
touches: ["apps/web/src/i18n/fallback/", "apps/web/src/components/data-display/TranslationPopover/TranslationBody.tsx", "apps/web/src/components/data-display/DocumentTranslationSection/DocumentReady.tsx", "apps/web/src/components/data-display/DocumentTranslationSection/DocumentStateNote.tsx", "apps/web/src/components/layout/AppLayout.tsx", "apps/web/src/components/layout/MachineTranslationDisclaimer.tsx", "apps/api/scripts/seed_data/translations/", "apps/web/src/components/data-display/DocumentTranslationSection/DocumentTranslationSection.test.tsx", "apps/web/src/components/data-display/TranslationPopover/TranslationPopover.test.tsx", "apps/web/src/components/layout/AppLayout.test.tsx"]
execution: chapter-implementer
isProject: false
---

# L5a - Machine notes out, disclaimer in

**Depends on:** V4 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After L5a, the keys `translation_machine_note`, `translation_stale_note`, `document_machine_note` and `document_stale` are gone from all seven locale bundles, and no component renders them. One footer disclaimer appears for non-German locales when `supported_locale.machine_translated` is true (D-7). The disclaimer is one component, `MachineTranslationDisclaimer`, which lives in the layout folder (I4).

## Read first

- [00-architecture.md](../00-architecture.md): I4.
- [01-rollout.md](../01-rollout.md): the per-chapter gate.
- `apps/web/src/i18n/fallback/fallback.test.ts` checks that the locale bundles hold the same keys. Keep it green.

## Coordination scope

**Edit:**

- `apps/web/src/i18n/fallback/` (remove the four keys and add the disclaimer key in all seven bundles; shared merge file, C-6)
- `apps/web/src/components/data-display/TranslationPopover/TranslationBody.tsx` (remove the note rendering)
- `apps/web/src/components/data-display/DocumentTranslationSection/DocumentReady.tsx` and `DocumentStateNote.tsx` (remove the notes)
- `apps/web/src/components/layout/AppLayout.tsx` (mounts the disclaimer; O-8)

**Add:**

- `apps/web/src/components/layout/MachineTranslationDisclaimer.tsx` (new)

**Do not edit:**

- `TranslationPopover` as a whole. L5b removes it later.
- The API.

## Work items

1. **Loop 1: the footer disclaimer.**
   - Red, happy: `test_footer_shows_the_disclaimer_for_a_machine_translated_locale`.
   - Red, negative: `test_footer_hides_the_disclaimer_for_german`.
   - Green: `MachineTranslationDisclaimer` reads the locale's `machine_translated` flag. `AppLayout` mounts it.
   - Refactor: one predicate, `showsMachineDisclaimer(locale)`, in the component file. Walk the audit over `AppLayout`.
2. **Loop 2: no per-item note.**
   - Red, happy partner (added at conversion): `test_translation_body_renders_the_text_without_a_note` asserts that the body renders the text.
   - Red, negative: `test_no_machine_note_renders_in_the_translation_body` asserts that no machine or stale wording renders in the body or the section.
   - Green: delete the note branches in `TranslationBody`, `DocumentReady` and `DocumentStateNote`, and delete the four keys from all seven bundles.
   - Refactor: after the note branches go, check each remaining component for a branch that has one arm left. Flatten it. Keep each component flat.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Footer | `test_footer_shows_the_disclaimer_for_a_machine_translated_locale` | `test_footer_hides_the_disclaimer_for_german` |
| No note | `test_translation_body_renders_the_text_without_a_note` (partner, added at conversion) | `test_no_machine_note_renders_in_the_translation_body` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The four keys are absent from all seven bundles. `grep -rn "machine_note\|stale_note\|document_stale" apps/web/src` returns no hits outside the tests that assert their absence.
- The locale parity tests stay green.

## Out of scope

- Removing the translation button and the popover: L5b.
- Inline text: L2 and L5b.

## Verification

```bash
cd apps/web && npx vitest run src/i18n src/components/layout src/components/data-display
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: vitest passes. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l5a` on branch `feat/document-view-l5a` from the loop head.
- Commit the red tests first, then the green change.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
