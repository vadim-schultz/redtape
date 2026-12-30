---
name: Chapter R1 - Release 1: limits and states
overview: "Merge the limit removal and the crawl of all states into main."
id: R1
depends_on: [N1, N2, N3, N4, N5, C2, D0, L1]
touches: []
execution: chief-of-staff
isProject: false
---

# R1 - Release 1: limits and states

**Depends on:** N1, N2, N3, N4, N5, C2, D0, L1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`main` holds the code with no spend cap, no size cap and no Azure Translator, and the crawler can read all 16 states. No production
crawl of a state has run.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants and Cutover. If this chapter and the architecture disagree,
  the architecture wins.
- [01-rollout.md](../01-rollout.md): the per-chapter gate and the final gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-11 to N-13 and O-5.
- The chief-of-staff git model, sections Local gate and Release, and the host workflow, section Release pull request.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the result in the run ledger.

**Do not edit:**

- Every chapter file and every chapter branch.

## Work items

The chief of staff runs every step, from the repository root. No implementer runs this chapter.

1. Confirm that the run ledger rows N1, N2, N3, N4, N5, C2, D0, L1 show `done`, and that the final gate of the rollout holds.
2. Check out the loop branch with `git checkout feat/regional-coverage` and confirm that its working tree is clean.
3. Run the local gate on the loop branch head with `./ci.sh`. Record `local gate: ./ci.sh @ <sha>` in the run
   ledger. Stop when it fails.
4. Confirm that `gh run list --status in_progress` and `gh run list --status queued` show no discovery run, and
   that `systemctl --user is-active redtape-s12-backfill` does not print `active`. The merge redeploys the API.
   Confirm too that the offload run ledger records S12 as passed (N-20). N2 removes the budget ledger, which
   `apps/api/scripts/backfill_common.py` uses.
5. Tell the user what the merge does: it deploys the API, keeps the `discovery_budget_ledger` table (N6 drops it in its own release, N-33), and lets
   every enabled schedule run with no cap. `llm` then claims every translation task
   (N-30).
   Ask for a go-ahead for the merge, for disabling the weekly catalogue
   workflow (N-12), and for pausing `DISCOVERY_LLM_SCHEDULE` and `PIPELINE_ORCHESTRATOR`, because the
   orchestrator has its own LLM stage (O-2). Stop without the go-ahead.
6. Run `gh workflow disable discovery-catalogue.yml`. Confirm with `gh workflow list --all` that it shows
   `disabled_manually`. Do not merge without this.
7. When the owner agreed, run `gh variable set <NAME> --body paused` for `DISCOVERY_LLM_SCHEDULE` and for
   `PIPELINE_ORCHESTRATOR`. Record the old values.
8. Push the loop branch with `git push -u origin feat/regional-coverage`.
9. Open the pull request with `gh pr create --base main --head feat/regional-coverage --title "<subject>" --body
   "<body>"`.
10. Watch the remote checks with `gh pr checks --watch`. This is the remote run.
11. Merge with `gh pr merge --merge`, without `--delete-branch`. Then run `git checkout main && git pull`.
12. The owner confirms on the Render dashboard that the merge commit is deployed. The API runs
   `alembic upgrade head` at its start. Call `/health` and record the answer.
13. Run `gh variable list` and record each schedule variable. Report to the user which workflows now run with no
   cap. List the Azure and tail values that the owner can now delete (N4, work item 5).

If remote CI fails:

1. Reproduce the failure locally with the command that the failed check ran.
2. Fix it on the loop branch.
3. Rerun the local gate and record the new `local gate` line.
4. Push the loop branch. This is the second remote run.
5. Ask the user before a third remote run. Push nothing until the user answers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gate | `./ci.sh` exits 0 on the loop branch head | The gate fails: stop before the push. Nothing is pushed. |
| Remote CI | Every check passes before the merge | A check fails: follow the remote-failure steps. |
| Catalogue workflow | `disabled_manually` before the merge | Still active: do not merge. |
| Deploy | `/health` answers after the deploy | The deploy fails: stop. Report the Render log. Fix forward. |

## Review gate

- The rows N1, N2, N3, N4, N5, C2, D0, L1 show `done`, and the local gate is recorded on the loop branch head.
- The pull request base is `main`, and its head is `feat/regional-coverage`.
- The count of remote runs is recorded. A third remote run has the user's answer.
- L1 is `done`: the providers are upgraded before the caps go (N-11).
- The `Discovery catalogue` workflow was disabled before the merge. L2 enables it again.

## Out of scope

- Chapter implementation.
- Production crawls and data. L2 owns them.

## Verification

```bash
# Run from the repository root.
./ci.sh
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
gh workflow list --all
```

Expected: `./ci.sh` exits 0. The pull request has `state` `MERGED` and `baseRefName` `main`. Each workflow has the
state that the work items set.

## Refactor report

_no refactor needed: this chapter changes no code._

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`.
- Create no chapter branch. The release runs from the loop branch head.
- Commit nothing on `main`. The pull request is the only change to it.
- No tag is created (N-13).
- Do not force-push and do not skip hooks.
