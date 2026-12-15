---
name: Chapter N1 - No hard daily neuron ceiling
overview: "Removes the daily neuron cap from the budget ledger and from the translation drain's stop, so spending is governed by the owner's monitoring, not by an application limit."
id: N1
depends_on: []
touches: ["apps/api/app/config.py", "apps/api/app/features/discovery/domain/budget_resources.py", "apps/api/app/features/discovery/domain/budget_status.py", "apps/api/app/features/discovery/services/budgets.py", "apps/api/app/features/discovery/repositories/", "apps/api/tests/features/discovery/", "apps/discovery-ingest/discovery_ingest/budget.py", "apps/discovery-ingest/discovery_ingest/budget_models.py", "apps/discovery-ingest/discovery_ingest/operations/translate_ui.py", "apps/discovery-ingest/discovery_ingest/translation/meter.py", "apps/discovery-ingest/tests/", "apps/api/app/schema/discovery/budgets.py", "apps/api/app/schema/discovery/flow.py", "apps/api/app/features/discovery/services/budget_access.py", "apps/api/app/features/discovery/flow/domain/facts.py", "apps/api/tests/test_discovery_budgets.py", "apps/api/tests/test_discovery_budgets_api.py", "apps/api/tests/test_budget_caps_ratio.py", "apps/discovery-ingest/discovery_ingest/worker/translate_meter.py", "apps/discovery-ingest/tests/test_translate_drain.py", "apps/api/.env.example", "apps/api/tests/test_discovery_operations_runbook.py", "docs/operations/deployment-checklist.md", "docs/operations/scheduled-jobs.md", "docs/operations/crawlers-operator-checklist.md"]
execution: chapter-implementer
isProject: false
---

# N1 - No hard daily neuron ceiling

**Depends on:** none, but it starts only after L4 and K4 integrate (shared touches) · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After N1, no application limit stops Workers AI neuron spending. The owner monitors usage in the Cloudflare dashboard (D-16). The daily neuron allotment `budget_neurons_daily` (9,500 today) no longer refuses a reservation, and the translation drain no longer stops on the day's neurons. Two stops stay: an explicit operator exhaust (the kill switch) and an explicit per-run budget the operator passes. Neither is a default ceiling.

## Read first

- [gaps-and-decisions.md](../gaps-and-decisions.md): D-14 and D-16.
- The run ledger, 2026-12-14 entries: the configured values (`budget_neurons_daily` 9,500, the drain's default run budget 3,000).
- `apps/api/app/features/discovery/services/budgets.py`: `reserve` refuses when the amount passes the cap or the ledger refuses it.
- `apps/discovery-ingest/discovery_ingest/operations/translate_ui.py`: the drain stops when the day's neurons are at or below the query-embedding floor.

## Coordination scope

**Edit:**

- `apps/api/app/config.py`: `budget_neurons_daily` has no ceiling. Its default is removed, or it reads as unlimited. Choose one and say which.
- `apps/api/app/features/discovery/domain/budget_resources.py`: the NEURONS cap is unlimited.
- `apps/api/app/features/discovery/domain/budget_status.py` and `services/budgets.py`: an unlimited cap is a valid status. Usage is still recorded.
- `apps/api/app/features/discovery/repositories/`: the ledger reserve grants an unlimited resource without a cap check, and still adds the amount.
- `apps/discovery-ingest/discovery_ingest/budget.py`, `budget_models.py`: a remaining value of "unlimited" is valid, and the guard does not stop on it.
- `apps/discovery-ingest/discovery_ingest/operations/translate_ui.py` and `translation/meter.py`: the drain does not stop on the day's neurons when the day is unlimited. The query-embedding floor no longer applies when the day is unlimited.

**Add:** tests in `apps/api/tests/features/discovery/` and `apps/discovery-ingest/tests/`, in the existing files where they exist.

**Do not edit:** the translation feature itself (L4 owns it), the candidate card text, the lock files, `.plans/`.

**Keep:** the explicit `exhaust` call still refuses every reservation until its period ends. The explicit per-run budget the operator passes still stops that run.

## Work items

1. **Loop 1: the API ledger has no ceiling.**
   - Red, happy: `test_neuron_reservation_is_granted_above_the_old_daily_allotment` asserts that a reservation of 20,000 neurons on a day with no usage is granted and is recorded in the ledger.
   - Red, negative: `test_neuron_reservation_is_refused_after_an_explicit_exhaust` asserts that after `exhaust` on the day, a reservation is refused and the ledger is unchanged.
   - Green: the NEURONS spec has no cap; `reserve` grants without a cap check and adds the amount.
   - Refactor: one function decides the cap check for every resource (a capped resource checks, an unlimited one does not). Walk the audit over `budgets.py` and the ledger repository.
2. **Loop 2: the translation drain has no daily stop.**
   - Red, happy: `test_drain_does_not_stop_when_the_day_has_no_neuron_ceiling` asserts that a drain run continues past the old 9,500-neuron day with the budget unlimited.
   - Red, negative: `test_drain_still_stops_when_the_day_is_exhausted` asserts that an exhausted day stops the run with the existing stop reason.
   - Green: the guard reads an unlimited remaining value as "no stop".
   - Refactor: the stop decision is one predicate over the remaining value. Walk the audit over `translate_ui.py` and `meter.py`.
3. **Config and status.** Add a test that the settings no longer carry a daily neuron ceiling, and that the budget status returns an unlimited cap. Keep the change to the two places above.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| API ledger | `test_neuron_reservation_is_granted_above_the_old_daily_allotment` | `test_neuron_reservation_is_refused_after_an_explicit_exhaust` |
| Drain | `test_drain_does_not_stop_when_the_day_has_no_neuron_ceiling` | `test_drain_still_stops_when_the_day_is_exhausted` |

## Review gate

- Each loop's red tests failed for the stated reason before the green change.
- The OpenAPI snapshot is regenerated on the chapter branch if the budget status schema changed. A nullable cap is additive only if no existing field is removed or made required. Report the diff.
- The local gate passes.

## Out of scope

- Changing the per-run budget default in the drain (`DEFAULT_NEURON_BUDGET`). The operator sets it at P1.
- Changing the query-embedding floor setting beyond the no-ceiling case.
- Any production read or write. The owner monitors the Cloudflare dashboard.

## Verification

```bash
cd apps/api && uv run pytest tests/features/discovery -q -k "budget or neuron"
cd apps/discovery-ingest && uv run pytest tests -q -k "budget or meter or translate_ui"
cd apps/discovery-ingest && uv run pytest tests/test_translate_drain.py -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: both narrow selections pass. The gate exits 0. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-n1` on branch `feat/document-view-n1` from the loop head after L4 and K4 integrate.
- Commit the red tests first, then the green change.
- Run the narrow commands, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
