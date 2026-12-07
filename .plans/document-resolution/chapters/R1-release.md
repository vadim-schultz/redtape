---
name: Chapter R1 - release
overview: "Opens one pull request from the loop branch into main, watches its remote checks and merges it. Creates no tag, because the repository has none."
id: R1
depends_on: [D14, D15]
touches: []
execution: chief-of-staff
isProject: false
---

# R1 - release

**Depends on:** D14, D15 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

The `main` branch holds the whole suite after this chapter. One pull request from the loop branch into `main` runs remote CI. The merge puts the suite on `main`. No tag is created (C-5).

## Read first

- 01-rollout.md: the per-chapter gate and the final gate.
- The chief-of-staff git model, sections Local gate and Release. The local gate is defined there and only there.
- The chief-of-staff host workflow, section Release pull request.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the result in the run ledger.

**Do not edit:**

- Every chapter file and every chapter branch. Each chapter is integrated before this chapter runs.

## Work items

The chief of staff runs every step from the repository root. No implementer runs this chapter.

1. Confirm that every chapter row in the run ledger shows `done`. Confirm that D14 has a recorded result. A fail needs the user's decision before the release. Confirm that the final gate in the rollout holds.
2. Check out the loop branch with `git checkout feat/document-resolution`. Confirm that its working tree is clean.
3. Run the local gate on the loop branch head with `./ci.sh`. Record `local gate: ./ci.sh @ <sha>` in the run ledger. Stop when it fails.
4. Push the loop branch with `git push -u origin feat/document-resolution`. This is the first push of the suite.
5. Open the pull request into `main` with `gh pr create --base main --head feat/document-resolution --title "<subject>" --body "<body>"`.
6. Watch the remote checks with `gh pr checks --watch`. This is the remote run.
7. Merge the pull request with `gh pr merge --merge`, without `--delete-branch`. Then run `git checkout main && git pull`.
8. Create no tag. The repository has no release tags (C-5). Record "no tag" in the run ledger.

If remote CI fails:

1. Reproduce the failure locally with the command that the failed check ran.
2. Fix it on the loop branch.
3. Rerun the local gate and record the new `local gate` line.
4. Push the loop branch. This is the second remote run.
5. Ask the user before a third remote run. Push nothing until the user answers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gate | `./ci.sh` exits 0 on the loop branch head. | The gate fails. Stop before the push. Nothing is pushed or merged. |
| Remote CI | `gh pr checks --watch` reports every check as passed before the merge. | A check fails. Follow the remote-failure steps in Work items. |

## Review gate

- Every chapter row in the run ledger shows `done`. The local gate is recorded on the loop branch head.
- The pull request base is `main`, and its head is `feat/document-resolution`.
- The number of remote runs is recorded. A third remote run has the user's answer.

## Out of scope

- Chapter implementation. The chapters own it.
- Repository settings and rulesets. The repository owner sets them.

## Verification

```bash
# Run from the repository root.
./ci.sh
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
```

Expected: `./ci.sh` exits 0. The pull request has `state` `MERGED` and `baseRefName` `main`.

## Refactor report

_Not applicable. This chapter runs the release steps and changes no code._

## Git workflow

- Check out the loop branch with `git checkout feat/document-resolution`.
- Create no chapter branch. The release runs from the loop branch head.
- Commit nothing on `main`. The pull request is the only change to it.
- Do not force-push and do not skip hooks.
