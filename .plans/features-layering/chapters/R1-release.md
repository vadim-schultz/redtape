---
name: Chapter R1 - Release
overview: "Runs the final gate on the loop branch, opens the release pull request to main, merges it on green, and checks production against the baseline."
id: R1
depends_on: [Z1]
touches: []
execution: chief-of-staff
isProject: false
---

# R1 - Release

**Depends on:** Z1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`refactor/features-layering` merges into `main` after the final gate passes and the required checks are green. Then the production check confirms that the live app matches the C0 baseline.

## Read first

- 01-rollout.md: Final gate.
- gaps-and-decisions.md: D3, D9, O3, O6 and O7.
- The run ledger. Every chapter from C0 to Z1 must show `done`.

## Coordination scope

**Edit:** `.plans/features-layering/run-ledger.md`. The chief of staff records each result there.

**Do not edit:** any code, doc or chapter file. R1 changes no code.

**Owner:** the chief of staff runs every step. No chapter implementer takes part in R1 (the chief-of-staff skill).

## Work items

1. Confirm that Z1 is merged. Its row in the ledger reads `done`. Then run `./ci.sh` at the head of `refactor/features-layering`. Record the result.
2. Run the Final gate in [01-rollout.md](../01-rollout.md), items 1 to 7. Record each result in the ledger. If any item fails, stop and report it. Do not open the release pull request.
3. Check the O3 condition. No `discovery-translate` or `discovery-llm` run may be in progress. If you cannot confirm that, ask the user before you merge.
4. Open the release pull request: `gh pr create --base main --head refactor/features-layering --title "refactor(features): controller, service and repository layout"`. Write the body to a file in the scratch directory, and pass it with `--body-file`. The body lists the chapters that merged, the C0 baseline values, and the Final gate results. End the body with the attribution line that the session specifies.
5. Wait until every required check passes. Do not merge while a check is red or pending.
6. Merge on green: `gh pr merge <number> --merge` (D3).
7. Run the live check (O7). Request `GET <production base URL>/health` and confirm a 200 response. Confirm that the OpenAPI document that the deployment serves has the same hash as the C0 baseline. If the production URL is not known, ask the user. If the hash differs, report it. Do not revert `main` without the user's decision.
8. Record in the ledger's Final gate row: the release pull request URL, the merge commit SHA, and the live check result.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Final gate | All seven items pass | Any item fails: stop. No pull request is opened. |
| Pull request body | The body lists the merged chapters, the baseline and the Final gate results | A missing section: fix the body before you open the pull request |
| Merge | The pull request merges after every required check passes | A check is red or pending: do not merge |
| O3 condition | No `discovery-translate` or `discovery-llm` run is in progress | A run is active, or its status is unknown: wait, or ask the user |
| Live check (I5) | `/health` returns 200, and the deployed OpenAPI hash equals the C0 baseline | A different hash: report it. Do not revert without the user's decision. |

## Review gate

- The ledger records the release pull request URL, the merge commit SHA, and each Final gate result.
- The pull request body and every other text the chief writes follow the `technical-writing` skill.
- The `editorial gate` and `language gate` passes run on the pull request body before the chief opens it (D16).

## Out of scope

- Any code change.
- Any chapter. A chapter implementer does not open or merge the release pull request.
- Any queue-drain run. The chief waits only for the O3 runs.

## Verification

```bash
# Run from the chief of staff's worktree root.
./ci.sh
gh pr view <number> --json url,state,mergeCommit
curl -sS -o /dev/null -m 10 -w '%{http_code}\n' "<production base URL>/health"
```

Expected: `./ci.sh` exits 0. After the merge, `gh pr view` reports the state `MERGED` and gives a merge commit SHA. The health request prints `200`. The OpenAPI hash equals the C0 baseline.

## Refactor report

_Not applicable. R1 changes no code._

## Git workflow

- Open the release pull request from `refactor/features-layering` into `main` with `gh pr create --base main`.
- Merge it with `gh pr merge --merge` after the required checks pass (D3).
- Implementers do not open or merge this pull request.
- The only commit in R1 is the ledger update, if the ledger is on the loop branch. Commit it as `docs(plans): record features-layering release`.
