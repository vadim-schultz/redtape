---
name: Chapter R1 - Release, expand step
overview: "The release opens the one pull request from the loop branch into main that carries the expand code, runs remote CI once, and tags the release after the checks pass."
id: R1
depends_on: [S1, S2, S3, S4, S5, S6, S7, S9, S10, S11, S13]
touches: []
execution: chief-of-staff
isProject: false
---

# R1 - Release, expand step

**Depends on:** S1, S2, S3, S4, S5, S6, S7, S9, S10, S11, S13 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

The release branch, `main`, holds the expand code after this chapter: the store, the writers to R2 with pointer columns, the readers that prefer the pointer and fall back to the column, the backfill and verify scripts, the writer guard and the runbook. The old columns stay in place. The release tag starts the release workflow. The version tag is decided at this gate (D-12).

## Read first

- `01-rollout.md`: Final gate, Preconditions and Live gates.
- The chief-of-staff git model, sections Local gate and Release. The local gate is defined there and only there.
- The chief-of-staff host workflow, section Release pull request.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the result in `run-ledger.md`.

**Do not edit:**

- Every chapter file and every chapter branch. Each chapter is integrated before this chapter runs.

## Work items

The chief of staff runs every step, from the repository root. No implementer runs this chapter.

1. Confirm that every chapter row in the run ledger for S1 to S7, S9, S10, S11 and S13 shows `done`, and that the final gate in the rollout holds.
2. Check out the loop branch with `git checkout feat/static-content-offload` and confirm that its working tree is clean.
3. Run the local gate on the loop branch head with `./ci.sh`. Record `local gate: ./ci.sh @ <sha>` in the run ledger. Stop when it fails.
4. Ask the owner for the version tag (D-12). The repository has no `v*` tags yet.
5. Push the loop branch with `git push -u origin feat/static-content-offload`. This is the first push of the suite.
6. Open the pull request into `main` with `gh pr create --base main --head feat/static-content-offload --title "<subject>" --body "<body>"`. The subject follows Conventional Commits. The body ends with the attribution line.
7. Watch the remote checks with `gh pr checks --watch`. This is the remote run.
8. Merge the pull request with `gh pr merge --merge`, without `--delete-branch`. Then run `git checkout main && git pull`.
9. Tag the release with `git tag -a v<VERSION> -m "v<VERSION>"` and push it with `git push origin v<VERSION>`. The tag starts the release workflow.
10. Record the pull request URL, the merge commit and the tag in the run ledger.

If remote CI fails:

1. Reproduce the failure locally with the command that the failed check ran.
2. Fix it on the loop branch.
3. Rerun the local gate and record the new `local gate` line.
4. Push the loop branch. This is the second remote run.
5. Ask the user before a third remote run. Push nothing until the user answers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gate | `./ci.sh` exits 0 on the loop branch head | The gate fails: stop before the push. Nothing is pushed or tagged. |
| Remote CI | `gh pr checks --watch` reports every check as passed before the merge | A check fails: follow the remote-failure steps in Work items. |

## Review gate

- Every chapter row in the run ledger shows `done`, and the local gate is recorded on the loop branch head.
- The pull request base is `main`, and its head is the loop branch.
- The count of remote runs is recorded. A third remote run has the user's answer.
- The version tag came from the owner.

## Out of scope

- Chapter implementation. The chapters own it.
- The live cutover. S12 owns it, after this release deploys.
- Repository settings and rulesets. The repository owner sets them.

## Verification

```bash
# Run from the repository root.
./ci.sh
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
git tag --list 'v*'
```

Expected: `./ci.sh` exits 0. The pull request has `state` `MERGED` and `baseRefName` `main`. The new tag appears in the list.

## Refactor report

_Not applicable. This chapter changes no code. The refactor reports belong to the chapters._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`.
- Create no chapter branch. The release runs from the loop branch head.
- Commit nothing on `main`. The pull request is the only change to it.
- Do not force-push and do not skip hooks.
