---
name: Chapter R1 - release and live check
overview: "Runs the release gate, opens the one pull request into main, merges it after remote CI passes, and checks the live rating on the documents page and the candidates API."
id: R1
depends_on: [W3]
touches: []
execution: chief-of-staff
isProject: false
---

# R1 - release and live check

**Depends on:** W3 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

The release branch `main` holds the whole package after this chapter. The live documents page shows one dot per card. The live candidates API returns `rating` and `flags`.

## Read first

- 01-rollout.md: Local gates, and the Final gate.
- The chief-of-staff git model, sections Local gate and Release.
- The chief-of-staff host workflow, section Release pull request.
- The probe-environment rule in the memory index. Source `~/.config/redtape/probe.env` only for a named probe. Never put its values in `ci.sh` or in pytest. Never print them.

## Coordination scope

The chief of staff runs every step. No chapter-implementer runs this chapter.

**Add:** None.

**Edit:** None. The chief of staff records the result in the run ledger.

**Do not edit:** Every chapter file, and every chapter branch.

## Work items

Run each step from the loop worktree, `.worktrees/unified-rating`.

1. Run the release gate on the loop branch head under the shared lock:

```bash
flock "$(git rev-parse --git-common-dir)/ci-gate.lock" ./ci.sh
```

Record `local gate: ./ci.sh @ <sha>` in the run ledger. Stop when it fails.

If a stage fails on the unreachable registry host in `apps/discovery-ingest/uv.lock`, use the fallback in CLAUDE.md. Name the fallback in the ledger. Do not commit a lock change.

2. Push the loop branch with `git push -u origin feat/unified-rating`. This is the first push of the package.
3. Open one pull request into `main`:

```bash
gh pr create --base main --head feat/unified-rating --title "feat: unified document rating" --body "<body>"
```

The body summarizes the six chapters and names the decisions O1 to O5. It ends with the line `🤖 Generated with [Claude Code](https://claude.com/claude-code)`.

4. Watch the remote checks with `gh pr checks --watch`.
5. When every check passes, merge with `gh pr merge --merge`. Do not pass `--delete-branch`. Then run `git pull --ff-only` in the main checkout, `/mnt/projects/redtape`.
6. After the merge and the Render deploy, check the live site in a browser. Use the checklist below. If no browser tool is available, hand the checklist to the user.
   - Each card on `https://redtape.cc/documents` shows one small color dot. It shows no ring.
   - Mouse-over on the dot shows the steps table, with check marks. It shows no number.
   - In a search, the popover also shows the match word.
   - Hover and click on the dot do not open the document.
7. Check the live API with `curl -sS "https://redtape.cc/api/v1/candidates?limit=1"`. The first item has `rating` and `flags`. The free hosting plan may need a wait to wake the service. Retry once after a short wait. Record the new OpenAPI sha256 in the ledger.

If remote CI fails:

1. Reproduce the failure with the command that the failed check ran.
2. Fix it on the loop branch, in the loop worktree.
3. Rerun the loop gate and record the new `local gate` line.
4. Push the loop branch. This is the second remote run.
5. Ask the user before a third remote run. Push nothing until the user answers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gate | `./ci.sh` exits 0 on the loop branch head | The gate fails. Stop before the push. Nothing is pushed or merged. |
| Remote CI | `gh pr checks --watch` reports every check as passed | A check fails. Follow the remote-failure steps above. |
| Live page | Each card shows one dot. The popover shows the steps table, and no number is visible. | A ring, a caption or a number is visible. Stop and report. |
| Live API | The first item has `rating` and `flags` | A field is missing. Stop and report. |

## Review gate

- Every chapter row in the run ledger shows `done`. The local gate is recorded on the loop branch head.
- The pull request base is `main`. Its head is `feat/unified-rating`.
- The count of remote runs is recorded. A third remote run has the user's answer.
- The new OpenAPI sha256 is recorded.

## Out of scope

- Chapter implementation. The chapters own it.
- Repository settings and rulesets. The repository owner sets them.
- A release tag. The plan names no version. Decision O4 holds it: no tag.

## Verification

```bash
# Run from the loop worktree.
flock "$(git rev-parse --git-common-dir)/ci-gate.lock" ./ci.sh
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
curl -sS "https://redtape.cc/api/v1/candidates?limit=1"
```

Expected: `./ci.sh` exits 0. The pull request has `state` `MERGED`, `baseRefName` `main` and `headRefName` `feat/unified-rating`. The first item in the API response has `rating` and `flags`.

## Refactor report

_No refactor needed. This chapter changes no code._

## Git workflow

- Work on the loop branch in the loop worktree. Create no chapter branch.
- Commit nothing new on the loop branch. The pull request carries the whole package.
- Do not force-push, and do not skip hooks.
