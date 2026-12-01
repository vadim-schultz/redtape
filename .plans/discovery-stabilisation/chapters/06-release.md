---
name: Chapter C6 - Release
overview: "Opens the one pull request from the loop branch into main, watches the remote checks and tags the release after they pass."
id: C6
depends_on: [C1, C2, C3, C4, C5]
touches: []
execution: chief-of-staff
isProject: false
---

# C6 - Release

**Depends on:** C1, C2, C3, C4, C5 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The release branch, `main`, holds the whole package after this chapter. One pull request from the loop branch into `main` runs remote CI, and a tag on the merged commit starts the release workflow.

## Read first

- [01-rollout.md](../01-rollout.md): the per-chapter gate and the final gate.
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

1. Confirm that every chapter row in `run-ledger.md` shows `done`, and that the final gate in the rollout holds.
2. Check out the loop branch with `git checkout feat/plans-discovery-stabilisation`, and confirm that its working tree is clean.
3. Run the local gate on the loop branch head with `./ci.sh all`. Record `local gate: ./ci.sh all @ <sha>` in the run ledger. Stop when it fails.
4. Push the loop branch with `git push -u origin feat/plans-discovery-stabilisation`.
5. Open the pull request into `main` with `gh pr create --base main --head feat/plans-discovery-stabilisation --title "<subject>" --body "<body>"`.
6. Watch the remote checks with `gh pr checks --watch`.
7. Merge the pull request with `gh pr merge --merge`, without `--delete-branch`. Then run `git checkout main && git pull`.
8. Tag the release with `git tag -a v<VERSION> -m "v<VERSION>"` and push it with `git push origin v<VERSION>`.

If remote CI fails:

1. Reproduce the failure locally with the command that the failed check ran.
2. Fix it on the loop branch.
3. Rerun the local gate and record the new `local gate` line.
4. Push the loop branch. This is the second remote run.
5. Ask the user before a third remote run. Push nothing until the user answers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gate | `./ci.sh all` exits 0 on the loop branch head | The gate fails: stop before the push. Nothing is pushed or tagged. |
| Remote CI | `gh pr checks --watch` reports every check as passed before the merge | A check fails: follow the remote-failure steps in Work items. |

## Review gate

- Every chapter row in the run ledger shows `done`, and the local gate is recorded on the loop branch head.
- The pull request base is `main`, and its head is the loop branch.
- The count of remote runs is recorded. A third remote run has the user's answer.

## Out of scope

- Chapter implementation. The chapters own it.
- Repository settings and rulesets. The repository owner sets them.

## Verification

```bash
# Run from the repository root.
./ci.sh all
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
git tag --list 'v*'
```

Expected: `./ci.sh all` exits 0. The pull request has `state` `MERGED` and `baseRefName` `main`. The new tag appears in the list.

## Refactor report

No refactor needed. The chapter adds no code.

## Git workflow

- Check out the loop branch with `git checkout feat/plans-discovery-stabilisation`.
- Create no chapter branch. The release runs from the loop branch head.
- Commit nothing on `main`. The pull request is the only change to it.
- Do not force-push and do not skip hooks.
