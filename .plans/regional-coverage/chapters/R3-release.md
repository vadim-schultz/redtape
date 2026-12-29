---
name: Chapter R3 - Release 3: linked content and retirement
overview: "Merge the linked content, the source survey and the retirement of the old layers into main."
id: R3
depends_on: [E2, E3, X1]
touches: []
execution: chief-of-staff
isProject: false
---

# R3 - Release 3: linked content and retirement

**Depends on:** E2, E3, X1 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`main` holds no code of the old resolution layers, and it stores the content that service descriptions link to.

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

1. Confirm that the run ledger rows E2, E3, X1 show `done`, and that the final gate of the rollout holds.
2. Check out the loop branch with `git checkout feat/regional-coverage` and confirm that its working tree is clean.
3. Run the local gate on the loop branch head with `./ci.sh`. Record `local gate: ./ci.sh @ <sha>` in the run
   ledger. Stop when it fails.
4. Confirm that `gh run list --status in_progress` and `gh run list --status queued` show no discovery run, and
   that `systemctl --user is-active redtape-s12-backfill` does not print `active`. The merge redeploys the API.
5. List every table and column that the X1 migration drops, with its production row count, read-only. Ask the
   owner to confirm that a database backup exists and that the listed data may be lost. A drop cannot be undone
   without the backup. Stop without the acknowledgment.
6. Push the loop branch with `git push -u origin feat/regional-coverage`.
7. Open the pull request with `gh pr create --base main --head feat/regional-coverage --title "<subject>" --body
   "<body>"`.
8. Watch the remote checks with `gh pr checks --watch`. This is the remote run.
9. Merge with `gh pr merge --merge`, without `--delete-branch`. Then run `git checkout main && git pull`.
10. The owner confirms on the Render dashboard that the merge commit is deployed. The API runs
   `alembic upgrade head` at its start. Call `/health` and record the answer.
11. The owner searches the web app once and opens one page.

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
| Destructive migration | The owner acknowledged the listed loss and a backup exists | Missing: do not merge. |
| Public site | Search and pages work after the deploy | A failure: fix forward or restore from the backup. |

## Review gate

- The rows E2, E3, X1 show `done`, and the local gate is recorded on the loop branch head.
- The pull request base is `main`, and its head is `feat/regional-coverage`.
- The count of remote runs is recorded. A third remote run has the user's answer.
- The ledger holds the owner's acknowledgment and its date.

## Out of scope

- Chapter implementation.
- New sources. L4 owns their load.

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
