---
name: Chapter R1 - Release
overview: "Opens one pull request from the loop branch into main, watches its remote checks, and merges it after the owner's go. Creates no tag, because the repository has none."
id: R1
depends_on: ["D1", "K5", "K2c"]
touches: []
execution: chief-of-staff
isProject: false
---

# R1 - Release

**Depends on:** D1, K5 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`main` holds the whole package after this chapter. One pull request from `feat/document-view` into `main` runs remote CI once. The merge follows the owner's go. No tag is created (C-10). K5 counts as complete when it ran, or when the ledger records it as not run (O-6).

## Read first

- [01-rollout.md](../01-rollout.md): the per-chapter gate and the final gate.
- The chief-of-staff git model, sections Local gate and Release. The local gate is defined there and only there.
- The chief-of-staff host workflow, section Release pull request.

## Coordination scope

**Add:** none.

**Edit:** none. The chief of staff records the result in the run ledger.

**Do not edit:** every chapter file and every chapter branch. Each chapter is integrated before this chapter runs.

## Work items

The chief of staff runs every step from the repository root. No implementer runs this chapter.

1. Confirm that every chapter row in the run ledger shows `done`, or `not run` for K5 with the reason. Confirm that the final gate in the rollout holds.
2. In the loop worktree `/mnt/projects/redtape-wt/document-view`, confirm that the branch is `feat/document-view` and the working tree is clean.
3. Run the local gate on the loop branch head: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. Record `local gate: ./ci.sh @ <sha>` in the ledger. Stop when it fails.
4. Run the live counts, read-only, in one command with the probe environment sourced inside it. Record the singleton parity result over 200 documents (I2), the category coverage against the K0 baseline, the translation coverage per locale, and the database size against `DB_SOFT_LIMIT_BYTES` (I6). Counts only.
5. Push the loop branch with `git push -u origin feat/document-view`. This is the first push of the package.
6. Open the pull request with `gh pr create --base main --head feat/document-view --title "<subject>" --body "<body>"`. The body ends with the generated-with line for Claude Code.
7. Watch the remote checks with `gh pr checks --watch`. This is the remote run.
8. Merge only after the owner's go, with `gh pr merge --merge`, without `--delete-branch`. Then confirm the merge with `gh pr view`. Do not switch branches in `/mnt/projects/redtape`.
9. Create no tag. Record "no tag" in the ledger (C-10).

If remote CI fails:

1. Reproduce the failure locally with the command that the failed check ran.
2. Fix it on the loop branch.
3. Rerun the local gate and record the new `local gate` line.
4. Push the loop branch. This is the second remote run.
5. Ask the owner before a third remote run. Push nothing until the owner answers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gate | `./ci.sh` exits 0 on the loop branch head under the gate lock | The gate fails: stop before the push. Nothing is pushed. |
| Parity and coverage | The 200-document parity result is 200 of 200, with the coverage numbers recorded | A mismatch is recorded with its document count, and the owner decides before step 5. |
| Remote CI | `gh pr checks --watch` reports every check as passed before the merge | A check fails: follow the remote-failure steps. |

## Review gate

- Every chapter row shows `done`, or K5 shows `not run` with its reason.
- The pull request base is `main`, and its head is `feat/document-view`.
- The count of remote runs is recorded. A third remote run has the owner's answer.
- The owner's go is recorded before the merge.

## Out of scope

- Chapter implementation: the chapters own it.
- The post-release live steps: P1.
- Repository settings and rulesets: the repository owner sets them.

## Verification

```bash
# Run from the repository root.
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
git tag --list 'v*'
```

Expected: the gate exits 0. The pull request has `state` `MERGED` and `baseRefName` `main`. The tag list is empty, as before.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Work in the loop worktree. Create no chapter branch. The release runs from the loop branch head.
- Commit nothing on `main`. The pull request is the only change to it.
- Do not force-push and do not skip hooks.
