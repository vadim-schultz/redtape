---
name: Chapter R2 - Release, contract step
overview: "The second release opens one pull request into main that carries the contract code and its column drops, after the S12 gate passes, and tags the release once the checks pass."
id: R2
depends_on: [S14]
touches: []
execution: chief-of-staff
isProject: false
---

# R2 - Release, contract step

**Depends on:** S14 · **Architecture:** `00-architecture.md` · **Rollout:** `01-rollout.md`

## Goal

The release branch, `main`, holds the contract code after this chapter. The readers read only pointers. The column drops are part of the Alembic history, and they run on the first boot after deploy. The release runs only after the S12 gate is recorded as passed (D-11, P-3).

## Read first

- `01-rollout.md`: Final gate (contract), Live gates, S15.
- `chapters/S14-contract-code.md`: the revisions and the stop conditions.
- The chief-of-staff git model, sections Local gate and Release.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the result in `run-ledger.md`.

**Do not edit:**

- Every chapter file and every chapter branch.

## Work items

The chief of staff runs every step, from the repository root. No implementer runs this chapter.

1. Confirm that S12 shows `passed` in the run ledger, with the verify output and the sample comparison. Stop when it does not.
2. Confirm that S14 is integrated into the loop branch and that `./ci.sh` passed on the loop branch head.
3. Tell the owner the date of the deploy. The first boot after the deploy runs the column drops.
4. Run the local gate on the loop branch head with `./ci.sh`. Record `local gate: ./ci.sh @ <sha>` in the run ledger. Stop when it fails.
5. Push the loop branch with `git push -u origin feat/static-content-offload`. The loop branch holds `main` with the R1 merge in its history, so this push is a fast-forward. Stop if it is not.
6. Open the pull request into `main` with `gh pr create --base main --head feat/static-content-offload --title "<subject>" --body "<body>"`. The body states that the first boot after deploy drops the moved columns, and it names the S12 ledger entry.
7. Watch the remote checks with `gh pr checks --watch`.
8. Merge the pull request with `gh pr merge --merge`, without `--delete-branch`. Then run `git checkout main && git pull`.
9. Tag the release with `git tag -a v<VERSION> -m "v<VERSION>"` and push it. The version comes from the owner (D-12).
10. Record the pull request URL, the merge commit and the tag in the run ledger.

If remote CI fails, follow the same steps as R1. Ask the user before a third remote run.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| S12 gate recorded | The ledger shows S12 `passed` with the verify output. | The ledger shows no S12 pass: stop before the push. |
| Local gate | `./ci.sh` exits 0 on the loop branch head | The gate fails: stop before the push. Nothing is pushed or tagged. |
| Remote CI | `gh pr checks --watch` reports every check as passed before the merge | A check fails: follow the remote-failure steps. |

## Review gate

- S12 is recorded as passed, and S14 is integrated.
- The pull request base is `main`, and its head is the loop branch.
- The owner knows the deploy date, because the first boot drops the columns.

## Out of scope

- The disk reclaim. S15 owns it, after this release deploys.
- Chapter implementation. The chapters own it.

## Verification

```bash
# Run from the repository root.
./ci.sh
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
git tag --list 'v*'
```

Expected: `./ci.sh` exits 0. The pull request has `state` `MERGED` and `baseRefName` `main`. The new tag appears in the list.

## Refactor report

_Not applicable. This chapter changes no code. The refactor reports belong to S14._

## Git workflow

- Check out the loop branch with `git checkout feat/static-content-offload`.
- Create no chapter branch. The release runs from the loop branch head.
- Commit nothing on `main`. The pull request is the only change to it.
- Do not force-push and do not skip hooks.
