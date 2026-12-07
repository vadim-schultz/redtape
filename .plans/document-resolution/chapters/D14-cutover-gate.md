---
name: Chapter D14 - cutover gate
overview: "Checks the shadow report against the cutover thresholds. A pass asks the user before the public list switches to documents. A fail keeps the list on candidates."
id: D14
depends_on: [D11, D13]
touches:
  - .plans/document-resolution/run-ledger.md
execution: chief-of-staff
isProject: false
---

# D14 - cutover gate

**Depends on:** D11, D13 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

After D14, the public list either reads documents, or it stays on candidates. The build variable `VITE_DOCUMENTS_SOURCE` controls the switch. Rollback sets the same variable back to `candidates`.

## Read first

- 00-architecture.md: Decided, API and web. Read invariant I6 and decision D-13.
- The D13 report and its query dates.
- Open question O-5 in [gaps-and-decisions.md](../gaps-and-decisions.md): the default thresholds apply unless the owner changes them.

## Coordination scope

**Edit:**

- `.plans/document-resolution/run-ledger.md`

**Change outside the repository:**

- The value of `VITE_DOCUMENTS_SOURCE` in the web build configuration. This value is set in the host settings. It is not a repository path. Record the change in the ledger.

**Do not edit:**

- Repository code, workflows and `ci.sh`.

## Work items

1. **Compare the report with the thresholds.** The default thresholds are these:
   - gold-set merge precision of at least 0.97.
   - zero orphans.
   - parity of 100% on the sample.
   - list latency within 20% of the value before the run.

   Record each comparison in the run ledger.
2. **Handle a fail.** Leave `VITE_DOCUMENTS_SOURCE` at `candidates`. Report the misses. Stop.
3. **Handle a pass.** Ask the user before the flip. The flip changes the public site. Do not set the variable without the user's answer.
4. **After the user says yes.** Set `VITE_DOCUMENTS_SOURCE` to `resolved` in the build configuration. Deploy the web build. Smoke-test these routes: the list, the detail page, search, the tombstone redirect, and the old `/candidates/:id` links.
5. **Roll back when a smoke test fails.** Set `VITE_DOCUMENTS_SOURCE` back to `candidates`. Record the failure in the ledger.

Use only the probe variable names in the live checks. Never print a value.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Gate | All four thresholds are met. The chief asks the user. | Any threshold is missed. The variable stays `candidates`. |
| Smoke test | Each listed route returns its expected page. The old `/candidates/:id` links still resolve. | A broken route or a broken old link triggers rollback. |

## Review gate

- The ledger holds the comparison for each threshold, with the report and its date.
- The user answered before the flip.
- The smoke test result is recorded for each route.
- `./ci.sh` is unchanged, and it exits 0 on the loop branch.

## Out of scope

- Repository changes. The chapters before D14 own them.
- Threshold changes. Changing a threshold needs the owner's decision (O-5).

## Verification

```bash
# Run from the repository root. Replace <url> with each route from the smoke test.
curl -sS -o /dev/null -m 10 -w '%{http_code}\n' <url>
./ci.sh
```

Expected: each smoke route returns the status code of its expected page. `./ci.sh` exits 0.

## Refactor report

_Not applicable. The chief of staff runs this chapter. It changes no repository code._

## Git workflow

- The chief of staff runs this chapter on the loop branch. Create no chapter branch.
- Commit the ledger update on the loop branch, with the Conventional Commit `docs(plans): record the cutover gate result`.
- Do not push, and do not open a pull request.
