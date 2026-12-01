---
name: Chapter C3 - Enable all translation locales
overview: "Sets the production translation target locales to all six supported locales after the owner approves the Azure cost."
id: C3
depends_on: []
touches:
  - docs/operations/translation-engines.md
execution: chief-of-staff
isProject: false
---

# C3 - Enable all translation locales

**Depends on:** OPEN-1 and OPEN-2 answered · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After this chapter, the production API translates cards and snapshots into all six target locales: `en`, `tr`, `ru`, `uk`, `pl` and `ro`. The translation summary lists all six.

## Read first

- [00-architecture.md](../00-architecture.md): sections Invariants (INV-3) and Open.
- [gaps-and-decisions.md](../gaps-and-decisions.md): OPEN-1 and OPEN-2. This chapter does not run until both are answered.
- [translation-engines.md](../../../docs/operations/translation-engines.md): the locale and engine settings.

## Coordination scope

**Add:**

- None.

**Edit:**

- `docs/operations/translation-engines.md`: record the production value of `TRANSLATION_TARGET_LOCALES` and the approved Azure cap.

**Do not edit:**

- `apps/api/app/config.py`: the code default already lists all six locales. The change is a production variable, not code.
- Any translation engine code.

## Work items

This chapter is a live configuration change. It has no code change and no red tests, so the TDD loop does not apply. The chief of staff runs these steps in order.

1. Confirm that OPEN-1 and OPEN-2 are answered in `gaps-and-decisions.md`. Stop if either is open.
2. Read the current Azure ledger with `GET /api/v1/discovery/machine/budgets`. Record the `azure_translator_chars` cap and usage.
3. Set `TRANSLATION_TARGET_LOCALES` to `en tr ru uk pl ro` on the Render API service. The owner makes this change, unless the chief of staff has Render access.
4. Wait for the API to redeploy. Read `GET /api/v1/discovery/machine/translations/summary`. Confirm that all six locales appear.
5. Record the values and the time in `docs/operations/translation-engines.md`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Locale list | The summary lists `en`, `tr`, `ru`, `uk`, `pl` and `ro` | An unknown locale, such as `de`, is refused at startup. The existing `_check_translation_targets` test covers it. |
| Azure cap | The ledger cap equals the approved value | Usage above the cap stops new translation, and the ledger refuses reservations |
| Document | `translation-engines.md` records the production value and the date | The document still shows `tr uk` as the production value: stop and fix the document |

## Review gate

- OPEN-1 and OPEN-2 are answered in `gaps-and-decisions.md`.
- The translation summary lists six locales.
- `translation-engines.md` records the change.
- The local gate passes on the chapter branch. The change has no code, so the gate checks only the document.

## Out of scope

- The Azure S1 price. OPEN-2 owns the plan choice, and the price is not verified in this package.
- The Workers AI `llm` engine for tail locales. OPEN-2 owns it.

## Verification

```bash
# Run from the repository root, with the probe credentials loaded.
curl -sS -H "X-API-Key: $DISCOVERY_API_KEY" "$DISCOVERY_API_URL/api/v1/discovery/machine/translations/summary"
curl -sS -H "X-API-Key: $DISCOVERY_API_KEY" "$DISCOVERY_API_URL/api/v1/discovery/machine/budgets"
```

Expected: the summary lists six locales. The budget read shows the approved cap for `azure_translator_chars`.

## Refactor report

No refactor needed. The chapter adds no code.

## Git workflow

- Check out the loop branch with `git checkout feat/plans-discovery-stabilisation`.
- Create the chapter branch with `git checkout -b docs/discovery-enable-locales`.
- Commit the document change.
- Run the local gate on the chapter branch.
- Do not push, and do not open a pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
